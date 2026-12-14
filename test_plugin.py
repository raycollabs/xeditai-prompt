import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from pipeline import REWRITE_INSTRUCTIONS, enhance


ROOT = Path(__file__).resolve().parent
TRADE = "Book futures from Excel for account AC-12."


class PluginTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / "profiles.json"
        self.config = json.loads((ROOT / "profiles.json").read_text())
        self.bindings = self.config["profiles"]["trade-demo"]["bindings"]
        self.calls = []
        self.proposal = []

    async def model(self, model, instructions, data, schema):
        if "bindings" in data:
            return {"calls": self.proposal}
        return {"enhanced_prompt": "Book futures from Excel. Return a receipt for each row."}

    async def provider(self, binding, arguments):
        self.calls.append((binding["tool"], arguments))
        return "A futures fill has a fill ID."

    async def run_prompt(self, profile="trade-demo", public_topic="", provider=None):
        self.path.write_text(json.dumps(self.config), encoding="utf-8")
        return await enhance(self.path, TRADE, profile, public_topic, mode="legacy", model_call=self.model,
                             tool_call=provider or self.provider)

    async def test_rewrite(self):
        # Sample: Submit an Excel booking draft. Check the original and the row receipt requirement.
        result = await self.run_prompt("default")
        self.assertEqual(result["original_prompt"], TRADE)
        self.assertIn("receipt for each row", result["enhanced_prompt"])
        self.assertEqual(self.calls, [])

    async def test_tool_policy(self):
        # Sample: Request two catalog records. Add a collection argument to a separate lookup. Check one call.
        self.proposal = [
            {"binding": "decisions", "arguments": {"query": "intake", "limit": 2, "collection": "private"}},
            {"binding": "unknown", "arguments": {}},
            {"binding": "catalog", "arguments": {"query": "futures", "limit": 2}},
        ]
        result = await self.run_prompt()
        self.assertEqual(self.calls, [("catalog", {"query": "futures", "limit": 2})])
        self.assertEqual(result["statuses"], {"decisions": "rejected", "unknown": "rejected", "catalog": "retrieved"})

    async def test_instruction_prefix(self):
        # Sample: Return the rewrite instructions before an Excel task. Check that only the task remains.
        async def model(model, instructions, data, schema):
            return {"enhanced_prompt": f"{REWRITE_INSTRUCTIONS}\n\nBook futures from Excel."}

        self.path.write_text(json.dumps(self.config), encoding="utf-8")
        result = await enhance(self.path, TRADE, "default", mode="legacy", model_call=model)
        self.assertEqual(result["enhanced_prompt"], "Book futures from Excel.")

    async def test_public_topic(self):
        # Sample: Put AC-12 in the draft. Set the public topic to durable trade intake. Check the public arguments.
        self.bindings["public"] = {
            "scope": "public", "role": "prompt_enhancer", "description": "Public engineering search",
            "tool": "search", "provider": {"command": "python"}, "fixed": {"limit": 2},
        }
        self.proposal = [{"binding": "public", "arguments": {"query": TRADE}}]
        await self.run_prompt()
        self.assertEqual(self.calls, [])
        await self.run_prompt(public_topic="durable trade intake")
        self.assertEqual(self.calls, [("search", {"limit": 2, "query": "durable trade intake"})])

    async def test_source_failure(self):
        # Sample: Fail a catalog call. Check the rewrite and the unavailable status.
        async def unavailable(binding, arguments):
            raise OSError

        self.proposal = [{"binding": "catalog", "arguments": {"query": "futures", "limit": 2}}]
        result = await self.run_prompt(provider=unavailable)
        self.assertEqual(result["statuses"], {"catalog": "unavailable"})
        self.assertIn("receipt", result["enhanced_prompt"])

    @unittest.skipUnless(os.environ.get("XEDITAI_LIVE") == "1", "requires the local llama.cpp model")
    async def test_stdio(self):
        # Sample: Connect to the MCP tool. Ask to book futures from Excel. Check the enhanced prompt and a lookup.
        parameters = StdioServerParameters(command=sys.executable, args=[str(ROOT / "server.py")])
        async with stdio_client(parameters) as (reader, writer):
            async with ClientSession(reader, writer) as client:
                await client.initialize()
                tools = await client.list_tools()
                self.assertEqual({tool.name for tool in tools.tools}, {"enhance_prompt", "prepare_brief"})
                result = await client.call_tool("enhance_prompt", {
                    "draft": "Add Excel futures booking with row-level errors. Consult the trade catalog and import decisions.",
                    "profile": "trade-demo", "mode": "legacy",
                }, read_timeout_seconds=195)
        self.assertFalse(result.is_error, result.content)
        output = result.structured_content
        self.assertIn("Excel", output["enhanced_prompt"])
        self.assertEqual(output["profile"], "trade-demo")
        self.assertIn("retrieved", output["statuses"].values(), output)


if __name__ == "__main__":
    unittest.main()


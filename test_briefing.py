import json
from pathlib import Path
import sys
import unittest
from unittest.mock import AsyncMock

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from briefing import build_brief


CONFIG = Path(__file__).with_name("profiles.json")
DRAFT = "Let me submit a batch of trades through Kafka and keep entering orders."
PRIVATE_RULE = "Private routing rule R-BOOK-123. A receipt is durable before the queue sends a command."
BRIEF = "Save accepted orders and their outbox entries in one transaction. Return receipt IDs before booking starts."


def call(binding, query):
    return {"action": "lookup", "binding": binding, "arguments": {"query": query, "limit": 1}}


def done(text, *sources):
    return {"action": "finish", "instructions": [{"text": text, "sources": list(sources)}]}


class TestBriefHandoff(unittest.IsolatedAsyncioTestCase):
    async def test_dispatches_only_implementation_brief(self):
        # Sample: Read a private receipt rule. Send the brief. Check that the request includes only the receipt instructions.
        model = AsyncMock(side_effect=[call("catalog", "batch receipting"), done(BRIEF, "source-1")])
        result = await build_brief(CONFIG, DRAFT, "trade-demo", model_call=model,
                                   tool_call=AsyncMock(return_value=PRIVATE_RULE))
        implement = AsyncMock(return_value="completed")
        self.assertEqual(await result.dispatch(implement), "completed")
        implement.assert_awaited_once_with(BRIEF)
        self.assertEqual(result.evidence[0]["text"], PRIVATE_RULE)
        self.assertEqual(result.sources, (("source-1",),))

    async def test_returns_blocking_question(self):
        # Sample: Ask for an exercise button. Ask which workflow is approved. Check that dispatch stays idle.
        model = AsyncMock(return_value={"action": "clarify", "question": "Which exercise workflow is approved?"})
        result = await build_brief(CONFIG, "Add an exercise button.", "trade-demo", model_call=model)
        implement = AsyncMock()
        await result.dispatch(implement)
        self.assertEqual(result.status, "clarification")
        implement.assert_not_awaited()

    async def test_blocks_copied_source(self):
        # Sample: Copy the private receipt rule into the brief. Check that the implementer gets no request.
        model = AsyncMock(side_effect=[call("catalog", "batch receipting"), done(PRIVATE_RULE, "source-1"),
                                       done(PRIVATE_RULE, "draft")])
        result = await build_brief(CONFIG, DRAFT, "trade-demo", model_call=model,
                                   tool_call=AsyncMock(return_value=PRIVATE_RULE))
        self.assertEqual((result.status, result.text), ("unavailable", ""))
        self.assertEqual(model.await_count, 3)
        implement = AsyncMock()
        await result.dispatch(implement)
        implement.assert_not_awaited()

    async def test_repairs_copied_source_once(self):
        # Sample: Copy the receipt rule. Retain the booking rule during the retry. Check that only the new brief is sent.
        second_rule = "The booking worker runs after the receipt is returned."
        draft = done(PRIVATE_RULE, "source-1")
        draft["instructions"].append({"text": BRIEF, "sources": ["source-2"]})
        model = AsyncMock(side_effect=[call("catalog", "batch receipting"), call("decisions", "booking worker"),
                                       draft, done(BRIEF, "source-2")])
        provider = AsyncMock(side_effect=[PRIVATE_RULE, second_rule])
        result = await build_brief(CONFIG, DRAFT, "trade-demo", model_call=model, tool_call=provider)
        profile, instructions, data, schema = model.await_args.args
        self.assertIn("copied private wording", instructions)
        self.assertEqual(data["tools"], {})
        self.assertEqual(data["tool_results"][0]["status"], "withheld")
        self.assertEqual(data["tool_results"][0]["text"], "")
        self.assertEqual(data["tool_results"][1]["text"], second_rule)
        self.assertEqual(data["revision_basis"], [BRIEF])
        self.assertEqual([variant["properties"]["action"]["const"] for variant in schema["oneOf"]], ["finish"])
        self.assertEqual(provider.await_count, 2)
        implement = AsyncMock()
        await result.dispatch(implement)
        implement.assert_awaited_once_with(BRIEF)


class TestToolLoop(unittest.IsolatedAsyncioTestCase):
    async def test_selects_next_call_from_evidence(self):
        # Sample: Find a booking service. Look up replay for that service. Check for both calls and the replay test.
        async def model(_, instructions, data, schema):
            rows = data["tool_results"]
            if not rows:
                return call("catalog", "batch booking service")
            if len(rows) == 1:
                return call("decisions", f"{rows[0]['text']} replay")
            return done("Restart the booking worker. Check that replay creates one trade per order.", "source-2")

        provider = AsyncMock(side_effect=["Service batch-intake", "Store one trade per receipt across retry."])
        result = await build_brief(CONFIG, DRAFT, "trade-demo", model_call=model, tool_call=provider)
        self.assertEqual(provider.await_args_list[1].args[1]["query"], "Service batch-intake replay")
        self.assertEqual(result.status, "ready")
        self.assertIn("replay", result.text)

    async def test_finishes_without_unneeded_lookup(self):
        # Sample: Request the label Submit batch. Check the brief and zero tool calls.
        model = AsyncMock(return_value=done("Change the button label to Submit batch.", "draft"))
        provider = AsyncMock()
        result = await build_brief(CONFIG, "Rename the button to Submit batch.", "trade-demo",
                                   model_call=model, tool_call=provider)
        self.assertEqual(result.status, "ready")
        provider.assert_not_awaited()

    async def test_fixed_retrieval_uses_same_brief_boundary(self):
        # Sample: Look up batch receipts by fixed query. Check that the model gets the result and no tool choices.
        model = AsyncMock(return_value=done(BRIEF, "source-1"))
        result = await build_brief(CONFIG, DRAFT, "trade-demo", model_call=model,
                                   tool_call=AsyncMock(return_value=PRIVATE_RULE),
                                   reference_calls=[call("catalog", "batch receipting")])
        self.assertEqual(model.await_args.args[2]["tools"], {})
        self.assertEqual(result.text, BRIEF)

    async def test_workflow_lookup_reads_approved_fixture(self):
        # Sample: Request the Kafka workflow. Find the restart and replay check in the returned fixture.
        params = StdioServerParameters(command=sys.executable, args=[
            "-B", str(CONFIG.with_name("booking_workflows.py")),
        ])
        async with stdio_client(params) as streams:
            async with ClientSession(streams[0], streams[1]) as session:
                await session.initialize()
                response = await session.call_tool("workflow_spec", {"workflow": "multi_order_booking"})
        self.assertFalse(response.is_error)
        payload = response.structured_content or json.loads(response.content[0].text)
        records = payload["result"]
        self.assertIn("outbox record", records[0]["span"])
        self.assertIn("recover_duplicate", {item["id"] for item in records[1]["checks"]})
        self.assertIn("quantity, price, target book", records[2]["span"])
        partial = json.loads(records[3]["span"])
        self.assertEqual(partial["booking_quantity"], "confirmed executed quantity only")
        self.assertEqual(partial["row_status"], "Partially Booked")

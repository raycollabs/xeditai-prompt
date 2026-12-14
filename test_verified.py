import unittest
from pathlib import Path
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from pipeline import SEMANTIC_REVIEW, enhance, enhance_final

CONFIG = Path(__file__).with_name("profiles.json")


class PromptHandoffTest(unittest.IsolatedAsyncioTestCase):
    async def call(self, **arguments):
        params = StdioServerParameters(command=sys.executable, args=[str(CONFIG.with_name("server.py"))])
        async with stdio_client(params) as (reader, writer):
            async with ClientSession(reader, writer) as client:
                await client.initialize()
                result = await client.call_tool("enhance_prompt", {"mode": "passthrough", **arguments})
        self.assertFalse(result.is_error, result.content)
        return result.structured_content

    async def test_passthrough(self):
        # Sample: Protect migrations.sql in a prior turn. Ask for a parser fix. Check both in the final prompt.
        result = await self.call(draft="Fix the parser.", prior_turns=["Protect migrations.sql."])
        self.assertEqual(result["enhanced_prompt"],
                         "Prior user turns, oldest first:\nProtect migrations.sql.\n\nCurrent draft:\nFix the parser.")
        self.assertEqual(result["original_prompt"], "Fix the parser.")

    async def test_no_context(self):
        # Sample: Submit a parser task without prior turns. Check identical output.
        result = await self.call(draft="Fix the parser.")
        self.assertEqual(result["enhanced_prompt"], "Fix the parser.")

    async def test_fallback_keeps_context(self):
        # Sample: Supply a protected file and an invalid model response. Check the protected file in the final prompt.
        async def model(*args):
            return {}

        result = await enhance_final(CONFIG, "Fix the parser.", "default",
                                     prior_turns=["Protect migrations.sql."], model_call=model)
        self.assertEqual(result["statuses"]["enhancement"], "fallback")
        self.assertIn("Protect migrations.sql.", result["enhanced_prompt"])
        self.assertTrue(result["enhanced_prompt"].endswith("Fix the parser."))


class VerifiedTest(unittest.IsolatedAsyncioTestCase):
    async def test_partial_source_validation(self):
        # Sample: Give one correct quote and one false quote. Check that the correct item stays.
        async def model(model, instructions, data, schema):
            if schema is SEMANTIC_REVIEW:
                self.assertEqual(len(data["proposed_additions"]), 1)
                return {"verdict": "pass", "reason": "The source supports the check."}
            return {"items": [
                {"kind": "check", "source": "turn:1", "quote": "Check 7 units.", "text": "Check 7 units."},
                {"kind": "check", "source": "turn:1", "quote": "Check 13 units.", "text": "Check 13 units."},
            ]}
        result = await enhance_final(CONFIG, "Implement the consumer.", "default",
                                     prior_turns=["Check 7 units."], model_call=model)
        self.assertEqual(result["statuses"]["citation_validation"], "discarded_invalid_items")
        self.assertIn("Check 7 units. [Source: turn:1]", result["enhanced_prompt"])
        self.assertNotIn("13 units", result["enhanced_prompt"])

    async def test_source_schema(self):
        # Sample: Give one prior turn. Check that draft and turn:1 are valid citation IDs.
        async def model(model, instructions, data, schema):
            source = schema["properties"]["items"]["items"]["properties"]["source"]
            self.assertEqual(source["enum"], ["", "draft", "turn:1"])
            return {"items": []}
        await enhance(CONFIG, "Use version 2.", "default", prior_turns=["Use version 1."], model_call=model)

    async def test_acceptance_check_for_code_draft(self):
        # Sample: Ask for two Python blocks. Propose a stock check. Check the code request and the addition.
        draft = "Return two Python code blocks for the stock consumer and its tests."
        turn = "Start with 4 units. Return 3 units. Check 7 units."

        async def model(model, instructions, data, schema):
            if schema is SEMANTIC_REVIEW:
                self.assertIn("valid prose acceptance criteria", instructions)
                self.assertEqual(data["draft"], draft)
                self.assertEqual(data["proposed_additions"][0]["text"], turn)
                return {"verdict": "pass", "reason": "The balance check is supported."}
            return {"items": [{"kind": "check", "source": "turn:1", "quote": turn, "text": turn}]}

        result = await enhance_final(CONFIG, draft, "default", prior_turns=[turn], model_call=model)
        self.assertEqual(result["statuses"]["enhancement"], "augmented")
        self.assertIn(draft, result["enhanced_prompt"])
        self.assertIn(f"{turn} [Source: turn:1]", result["enhanced_prompt"])

    async def test_reference(self):
        # Sample: Supply a 3-unit debit in turn 1. Check the source and stock of 7.
        async def model(model, instructions, data, schema):
            if schema is SEMANTIC_REVIEW:
                return {"verdict": "pass", "reason": "The reservation arithmetic is correct."}
            return {"items": [{"kind": "check", "source": "turn:1",
                               "text": "Reserve 3 of 10 units. Check 7.",
                               "quote": "Reserve 3 of 10 units."}]}
        draft = "Use Kafka to implement the stock reservation."
        result = await enhance(CONFIG, draft, "default", prior_turns=["Reserve 3 of 10 units."], model_call=model)
        self.assertTrue(result["enhanced_prompt"].startswith(draft))
        self.assertIn("Check 7. [Source: turn:1", result["enhanced_prompt"])

    async def test_unknown_reference(self):
        # Sample: Cite absent turn 2. Check the original draft and fallback status.
        async def model(model, instructions, data, schema):
            return {"items": [{"kind": "check", "source": "turn:2", "text": "Check 7.", "quote": "7"}]}
        result = await enhance(CONFIG, "Reserve stock.", "default", model_call=model)
        self.assertEqual(result["enhanced_prompt"], "Reserve stock.")
        self.assertEqual(result["statuses"]["enhancement"], "fallback")

    async def test_current_draft(self):
        # Sample: Correct the worker limit from 5 to 3. Check the new limit in the draft.
        async def model(model, instructions, data, schema):
            self.assertIn("current draft takes priority", instructions)
            self.assertEqual(data["prior_user_turns"]["turn:1"], "Use limit 5.")
            return {"items": []}
        draft = "Set the limit to 3."
        result = await enhance(CONFIG, draft, "default", prior_turns=["Use limit 5."], model_call=model)
        self.assertEqual(result["enhanced_prompt"], draft)

    async def test_fast_path(self):
        # Sample: Mark a draft as ready. Check zero calls and identical text.
        async def model(*args):
            self.fail("The model was called")
        result = await enhance(CONFIG, "Reserve 3 of 10. Check 7.", "default", mode="passthrough", model_call=model)
        self.assertEqual(result["enhanced_prompt"], result["original_prompt"])

    async def test_assumptions_and_questions(self):
        # Sample: Ask for a rule about stock. Check that the question has its own section.
        async def model(*args):
            if args[-1] is SEMANTIC_REVIEW:
                return {"verdict": "pass", "reason": "The debit is unresolved."}
            return {"items": [{"kind": "question", "source": "", "quote": "",
                               "text": "Does a reservation debit stock?"}]}
        result = await enhance(CONFIG, "Update the stock.", "default", model_call=model)
        self.assertIn("Open questions\n- Does a reservation debit stock?", result["enhanced_prompt"])

    async def reject_semantic(self, draft, turns, proposed, quote):
        async def model(model, instructions, data, schema):
            if schema is SEMANTIC_REVIEW:
                self.assertEqual(data["proposed_additions"][0]["text"], proposed)
                self.assertEqual(list(data["prior_user_turns"].values()), turns)
                return {"verdict": "reject", "reason": "The proposed check changes the rule."}
            return {"items": [{"kind": "check", "source": "turn:1", "text": proposed, "quote": quote}]}
        result = await enhance(CONFIG, draft, "default", prior_turns=turns, model_call=model)
        self.assertEqual(result["enhanced_prompt"], draft)
        self.assertEqual(result["statuses"]["enhancement"], "semantic_rejection")
        self.assertIn("changes the rule", result["review_note"])

    async def test_inversion(self):
        # Sample: Reserve 3 of 10 units. Propose 13 units. Check rejection.
        rule = "Reserve 3 of 10 units. Check 7 units."
        await self.reject_semantic("Implement reservations.", [rule], "Check 13 units.", rule)

    async def test_stale(self):
        # Sample: Change a limit from 5 to 3. Propose 5. Check rejection.
        rule = "Set the limit to 5."
        await self.reject_semantic("Implement the limit.", [rule, "Set the limit to 3 instead."], rule, rule)

    async def test_units(self):
        # Sample: Set 250 milliseconds. Propose 250 seconds. Check rejection.
        rule = "Set the timeout to 250 milliseconds."
        await self.reject_semantic("Implement the timeout.", [rule], "Set 250 seconds.", rule)

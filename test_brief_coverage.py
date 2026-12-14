import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import AsyncMock

from brief_coverage import CLAUSES, KAFKA_RULE, PARTIAL_FACTS, PARTIAL_RECORD, REPLAY_CHECK, REPLAY_RECORD
from briefing import build_brief


LOOKUP = {"action": "lookup", "binding": "workflow_spec", "arguments": {"workflow": "multi_order_booking"}}
DONE = {"action": "finish", "instructions": [{"text": "Show the order status.", "sources": ["draft"]}]}
APPROVED = " ".join(CLAUSES.values())
SOURCE = "Private implementation source. Do not disclose this private paragraph."
RECORDS = json.dumps({"result": [{"id": PARTIAL_RECORD, "span": json.dumps(PARTIAL_FACTS)},
                                 {"id": REPLAY_RECORD, "checks": [REPLAY_CHECK]},
                                 {"id": "private-paragraph", "span": SOURCE}]})


def draft(text):
    return {"action": "finish", "instructions": [{"text": text, "sources": ["draft"]}]}


class TestBriefCoverage(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        workspace = self.enterContext(TemporaryDirectory())
        self.profile = Path(workspace) / "profile.json"
        self.profile.write_text(json.dumps({
            "model": {"url": "http://127.0.0.1:11528/v1/chat/completions"},
            "profiles": {"kafka": {"revision": "test", "brief_coverage": KAFKA_RULE, "bindings": {
                "workflow_spec": {"scope": "private", "role": "semantic_lookup", "description": "Read the workflow.",
                                  "provider": {"command": "{python}"},
                                  "arguments": {"type": "object", "additionalProperties": False,
                                                "required": ["workflow"], "properties": {"workflow": {"type": "string"}}}},
            }}},
        }), encoding="utf-8")

    async def check_brief(self, actions, evidence=RECORDS):
        model = AsyncMock(side_effect=actions)
        result = await build_brief(self.profile, "Queue trade orders.", "kafka", model_call=model,
                                   tool_call=AsyncMock(return_value=evidence))
        return result, model

    async def test_repairs_missing_coverage(self):
        # Sample: Omit the partial-fill behavior. Rewrite with all eight clauses. Check the brief sent.
        result, model = await self.check_brief([LOOKUP, DONE, draft(APPROVED)])
        implement = AsyncMock()
        await result.dispatch(implement)
        implement.assert_awaited_once_with(APPROVED)
        self.assertEqual(model.await_count, 3)
        self.assertEqual(model.await_args.args[2]["missing_handoff_clauses"], list(CLAUSES))

    async def test_blocks_incomplete_rewrite(self):
        # Sample: Omit the remainder in the rewrite. Check that no brief reaches the implementer.
        text = " ".join(clause for key, clause in CLAUSES.items() if key != "remaining_quantity")
        result, _ = await self.check_brief([LOOKUP, DONE, draft(text)])
        implement = AsyncMock()
        await result.dispatch(implement)
        implement.assert_not_awaited()
        self.assertEqual(result.coverage_gaps, ("remaining_quantity",))

    async def test_requires_verified_workflow(self):
        # Sample: Return all eight clauses without a workflow lookup. Check that the handoff closes.
        result, model = await self.check_brief([draft(APPROVED)])
        self.assertEqual(result.status, "unavailable")
        self.assertEqual(result.coverage_gaps, ("unverified_workflow",))
        self.assertEqual(model.await_count, 1)

    async def test_requires_retained_fill(self):
        text = " ".join(value for key, value in CLAUSES.items() if key != "retained_fill")
        result, _ = await self.check_brief([LOOKUP, draft(text), draft(text)])
        self.assertEqual(result.status, "unavailable")
        self.assertEqual(result.coverage_gaps, ("retained_fill",))

    async def test_requires_replay_boundary(self):
        # Sample: Include only the partial-fill clauses. Check that commit, acknowledgement, and replay are still required.
        text = " ".join(list(CLAUSES.values())[:4])
        result, _ = await self.check_brief([LOOKUP, draft(text), draft(text)])
        self.assertEqual(result.status, "unavailable")
        self.assertEqual(result.coverage_gaps, ("acknowledgement_boundary", "restart_delivery", "retained_fill", "replay_outcome"))

    async def test_checks_disclosure_after_coverage_rewrite(self):
        # Sample: Add the required clauses and copy a private paragraph. Check that no brief reaches the implementer.
        result, _ = await self.check_brief([LOOKUP, DONE, draft(f"{APPROVED} {SOURCE}")])
        self.assertEqual((result.status, result.text), ("unavailable", ""))
        self.assertEqual(result.copied_sources, ("source-1",))

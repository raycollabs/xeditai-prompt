from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from tunrai_application import APPLICATION_POLICIES, CONTEXT_RECORDS, PROMPT_CHECKS, context_rules, policy_rules, prompt_rules
from tunrai_starter import read_starter, local_evidence


TUNRAI = Path(__file__).resolve().parent / "vendor/xeditai-prompt-reader" / "tunrai"


class TestApplicationKnowledge(unittest.TestCase):
    def test_context_pins_scope_and_digest(self):
        # Sample: Read the queue progress record. Change its scope or digest. Check that each change is refused.
        plan, key, expected = CONTEXT_RECORDS["queue_replay"]
        row = {"application_id": "trading", "digest": expected, "kind": "progress", "revision": 1,
               "value": {"step": "Run queue tests.", "result": "Replay passed.", "evidence": ["private-trace"]}}
        store = Mock()
        store.read.return_value = row
        [result] = context_rules(store, "queue_replay")
        store.read.assert_called_once_with(plan, key)
        self.assertEqual(result["span"], "Run queue tests. Replay passed.")
        for changed in ({"application_id": "foreign"}, {"digest": "changed"}):
            with self.subTest(changed=changed):
                store.read.return_value = row | changed
                with self.assertRaisesRegex(ValueError, "profile pin"):
                    context_rules(store, "queue_replay")

    def test_prompt_reads_published_checks(self):
        # Sample: Request retry guidance. Check the saved-response question and the requested prompt kind.
        kind, suffixes = PROMPT_CHECKS["command_retry"]
        knowledge = Mock()
        knowledge.checklist.return_value = [
            {"item_key": f"{kind}-{suffix}", "item_kind": "ASK", "digest": f"rev-{suffix}",
             "question_text": f"What is the rule for {suffix}?"}
            for suffix in suffixes
        ]
        rows = prompt_rules(knowledge, "command_retry")
        self.assertEqual(rows[2]["id"], "idempotent-command-first-answer")
        self.assertEqual(rows[2]["revision"], "rev-first-answer")
        knowledge.checklist.assert_called_once_with(kind)

    def test_guidelines_exclude_generic_rules(self):
        # Sample: Offer a generic and an application cutoff rule. Check that the application rule returns.
        read_view = Mock()
        policy_id = APPLICATION_POLICIES["close_correctness"]
        specific = {"policyId": policy_id, "scope": "trading", "packId": "durai.app.trading-reporting",
                    "packVersion": "4", "digest": "record-digest", "rule": "Pin the event cutoff."}
        read_view.return_value = {"policies": [specific | {"scope": "*"}, specific]}
        [row] = policy_rules(read_view, "close_correctness")
        self.assertEqual(row["span"], "Pin the event cutoff.")
        read_view.assert_called_once_with("trading-reporting-v4", "coding-worker", revision=1, require_projection=True)


class TestStarter(unittest.TestCase):
    def test_package_rejects_another_profile(self):
        # Sample: Seal a package for inventory. Open it as trading. Check that the profile check fails.
        with patch.object(sys, "path", [str(TUNRAI), *sys.path]):
            from tunrai.files import export_package
            with TemporaryDirectory() as folder:
                path = Path(folder) / "wrong.sqlite"
                checksum = export_package(path, {"application/evidence.json": b"{}"},
                                          {"format": "xeditai-application-starter/v1", "application": "inventory"})
                with self.assertRaisesRegex(ValueError, "application or path set"):
                    read_starter(path, checksum)

    def test_local_guidance_stays_scoped(self):
        # Sample: Add a synthetic closing rule. Check its local scope. Try to replace a domain rule and check refusal.
        evidence = {"application_guidelines": {"close_correctness": []}}
        local_evidence(evidence, {"application_guidelines": {"close_correctness": "Use a fixed close cutoff."}},
                       lambda value: "pinned")
        [row] = evidence["application_guidelines"]["close_correctness"]
        self.assertEqual(row["locator"], "trading/starter/local.application_guidelines.close_correctness")
        with self.assertRaisesRegex(ValueError, "application guidance or context"):
            local_evidence(evidence, {"trade_booking_rules": {"equity/transaction": "Replace booking."}},
                           lambda value: "pinned")

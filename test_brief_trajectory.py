from hashlib import sha256
import json
import unittest

from brief_trajectory import compile_trajectory, verify_partitions


class TestBriefTrajectory(unittest.TestCase):
    def setUp(self):
        self.span = "Reservation Calendar owns room availability and its derived status cache."
        args = {"subject": "room holds"}
        self.row = {
            "id": "room-holds", "partition": "training_seed", "draft": "Refresh availability when a hold expires.",
            "toolDefinitions": {"project_context": {"description": "Read project context.", "arguments": {
                "type": "object", "additionalProperties": False, "required": ["subject"],
                "properties": {"subject": {"type": "string"}},
            }}},
            "modelLookups": [{"action": "lookup", "binding": "project_context", "arguments": args}],
            "toolEvidence": [{"id": "source-1", "binding": "project_context", "requested_arguments": args,
                              "status": "retrieved", "text": json.dumps({"result": [{"span": self.span}]})}],
            "target": {"action": "finish", "instructions": [{
                "text": "Refresh the affected room in the calendar when its hold expires.", "sources": ["source-1"],
            }]},
        }

    def test_checks_the_tool_receipt(self):
        # Sample: Look up room hold expiry. Replace the returned tool arguments. Check that compilation stops.
        self.row["toolEvidence"][0]["requested_arguments"] = {"subject": "different request"}
        with self.assertRaisesRegex(ValueError, "receipt differs"):
            compile_trajectory(self.row)

    def test_keeps_previous_evidence_in_input(self):
        # Sample: Read the room owner. Check that the owner appears in the next input and not in the assistant call.
        steps = compile_trajectory(self.row)
        self.assertIn(self.span, json.dumps(steps[1]["messages"]))
        self.assertNotIn(self.span, json.dumps(steps[1]["assistant"]))
        self.assertEqual(steps[-1]["assistant"]["tool_calls"][0]["function"]["name"], "submit_implementation_brief")

    def test_rejects_private_excerpt(self):
        # Sample: Copy the full credit-note source into the final brief. Check that compilation stops.
        self.row["target"]["instructions"][0]["text"] = self.span
        with self.assertRaisesRegex(ValueError, "private evidence boundary"):
            compile_trajectory(self.row)

    def test_rejects_reserved_training_draft(self):
        # Sample: Replace a training request with the frozen Kafka draft. Check that split validation stops.
        with self.assertRaisesRegex(ValueError, "reserved draft"):
            verify_partitions([self.row], ["  REFRESH availability when a hold expires. "])

    def test_rejects_frozen_draft_hash(self):
        # Sample: Add spaces and capitals to the frozen room request. Check that the hash still blocks training.
        frozen = sha256(self.row["draft"].lower().encode()).hexdigest()
        self.row["draft"] = self.row["draft"].upper() + "  "
        with self.assertRaisesRegex(ValueError, "reserved draft"):
            verify_partitions([self.row], [], {"excludedDraftHashes": [frozen]})

    def test_rejects_release_family(self):
        # Sample: Put a new payment capture request in training. Check that the reserved family blocks it.
        self.row["family"] = "payments.capture"
        with self.assertRaisesRegex(ValueError, "reserved draft"):
            verify_partitions([self.row], [], {"reservedFamilies": ["payments"]})

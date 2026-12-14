import unittest
import os
from tempfile import TemporaryDirectory
import json
from pathlib import Path
from unittest.mock import Mock

from tunrai_postgres import architecture_rules, retry_blueprint_evidence, trade_rules


class TestPostgresOntology(unittest.TestCase):
    def test_rejects_unpinned_blueprint(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "example.md"
            path.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "differs"):
                retry_blueprint_evidence(path)

    @unittest.skipUnless(os.environ.get("TUNRAI_BLUEPRINT"), "requires separately supplied retry blueprint")
    def test_reads_authoritative_retry_contract(self):
        # Sample: Open the pinned retry blueprint. Check the caller key, body digest, retained outcome and conflict.
        path = Path(os.environ["TUNRAI_BLUEPRINT"])
        record = retry_blueprint_evidence(path)
        rules = json.loads(record["span"])
        self.assertEqual(rules["key_issuer"], "caller")
        self.assertEqual(rules["identity_components"], ["application", "operation", "caller request key"])
        self.assertEqual(rules["request_digest"], "payload comparison only")
        self.assertEqual(rules["equal_retry"], "return committed outcome without a second effect")
        self.assertEqual(rules["changed_payload"], "conflict under the original identity")
        self.assertEqual(rules["commit_boundary"], "local effect and retained outcome commit before success")

    def test_returns_pinned_trade_rules(self):
        # Sample: Request equity transactions. Check for the input hash and the pinned exchange revision.
        reference = {"id": "durai.app.exchange-trading", "scope": "trading", "version": "exchange-1"}
        store = Mock()
        store.resolve.return_value = {"document": {"packs": [reference]}}
        store.get.return_value = {"records": [
            {"id": "rule.dao.equity", "digest": "dao-digest", "body": {"text": "Bind the operation to the input hash."}},
            {"id": "rule.design.equity", "digest": "design-digest", "body": {"text": "Keep execution and allocation identities separate."}},
            {"id": "source.evidence.span.6", "digest": "source-digest", "body": {"text": "Discovery notes"}},
        ]}
        result = trade_rules(store, "equity", "transaction")
        self.assertEqual([row["id"] for row in result], ["rule.dao.equity", "rule.design.equity"])
        self.assertEqual(result[0]["span"], "Bind the operation to the input hash.")
        self.assertEqual(result[0]["revision"], "3/exchange-1/dao-digest")
        store.resolve.assert_called_once_with("exchange-reference", revision=3)
        store.get.assert_called_once_with(reference)

    def test_filters_architecture_to_generic_policy(self):
        # Sample: Request queue runtime rules. Check that only the generic ownership policy returns.
        shared = {
            "policyId": "architecture.runtime-controls.default", "rule": "Give the booking record one owner.",
            "scope": "*", "packId": "durai.software-generation", "packVersion": "15", "digest": "shared-digest",
        }
        private = {**shared, "scope": "trading", "packId": "durai.app.trading-reporting"}
        read_view = Mock(return_value={"policies": [private, shared]})
        self.assertEqual(architecture_rules(read_view, "queue_runtime"), [{
            "id": "architecture.runtime-controls.default",
            "locator": "trading-reporting-v4/durai.software-generation/architecture.runtime-controls.default",
            "revision": "1/15/shared-digest", "span": "Give the booking record one owner.",
        }])
        read_view.assert_called_once_with("trading-reporting-v4", "coding-worker", revision=1, require_projection=True)

    def test_excludes_unpinned_trade_pack(self):
        # Sample: Give the trade reader a reporting pack. Check that the reader stops before returning records.
        store = Mock()
        store.resolve.return_value = {"document": {"packs": [
            {"id": "durai.app.trading-reporting", "scope": "trading", "version": "4"},
        ]}}
        with self.assertRaisesRegex(ValueError, "pinned trade binding"):
            trade_rules(store, "equity", "transaction")
        store.get.assert_not_called()

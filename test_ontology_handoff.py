import json
from pathlib import Path
import unittest

from pipeline import enhance_final

CONFIG = Path(__file__).with_name("profiles.json")
LOCATOR = "catalog.json#/rules/0"


class OntologyHandoffTests(unittest.IsolatedAsyncioTestCase):
    async def test_pinned_rule_survives_empty_rewrite(self):
        # Sample: Retrieve rule 0. Return no additions. Check rule 0 in the final prompt.
        async def model(*args):
            return {"items": []}

        async def tool(binding, arguments):
            self.assertEqual(arguments, {"query": "execution allocation", "limit": 1})
            return json.dumps({"result": [{"source": "ontology", "locator": LOCATOR,
                                           "span": "Keep execution and allocation identities separate.",
                                           "revision": "r1", "id": "rule-1"}]})

        result = await enhance_final(CONFIG, "Implement a ledger.", "trade-demo",
                                     ontology_query="execution allocation", ontology_locator=LOCATOR,
                                     model_call=model, tool_call=tool)
        self.assertEqual(result["statuses"]["ontology_handoff"], "included")
        self.assertIn("Keep execution and allocation identities separate.", result["enhanced_prompt"])

    async def test_wrong_locator_stops_handoff(self):
        # Sample: Request rule 0. Return rule 1. Check the tool refuses the handoff.
        async def model(*args):
            return {"items": []}

        async def tool(*args):
            return json.dumps({"result": [{"source": "ontology", "locator": "catalog.json#/rules/1"}]})

        with self.assertRaisesRegex(ValueError, "requested ontology rule"):
            await enhance_final(CONFIG, "Implement a ledger.", "trade-demo",
                                ontology_query="execution allocation", ontology_locator=LOCATOR,
                                model_call=model, tool_call=tool)

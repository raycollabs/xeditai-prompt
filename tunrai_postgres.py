import argparse
from functools import partial
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from typing import Literal

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from tunrai_application import ContextTopic, Evidence, GuidelineTopic, PromptTopic, context_rules, policy_rules, prompt_rules

TradeInstrument = Literal["equity", "future", "option"]
TradeFocus = Literal["transaction", "workflow", "valuation"]
ArchitectureFocus = Literal["queue_runtime", "workflow_boundaries", "data_access"]

TRADE_BINDING = "exchange-reference"
TRADE_REVISION = 3
TRADE_PACK = "durai.app.exchange-trading"
ARCHITECTURE_BINDING = "trading-reporting-v4"
ARCHITECTURE_REVISION = 1
GENERIC_PACK = "durai.software-generation"
RETRY_BLUEPRINT_SHA = "ff4435daa8c67331fb2e7117f0f0c6110950e621758cb1ce1b55ba638ef93ca5"

TRADE_LAYERS = {
    "transaction": ("dao", "design"),
    "workflow": ("design", "ui"),
    "valuation": ("service", "test"),
}
ARCHITECTURE_POLICIES = {
    "queue_runtime": "architecture.runtime-controls.default",
    "workflow_boundaries": "architecture.business-boundaries.default",
    "data_access": "architecture.data-access-paths.default",
}


def retry_blueprint_evidence(path: Path) -> Evidence:
    source = path.read_bytes()
    if sha256(source).hexdigest() != RETRY_BLUEPRINT_SHA:
        raise ValueError("The Tunrai retry blueprint differs from the profile pin")
    return {
        "id": "trade.equity.retry-blueprint",
        "locator": "tunrai/docs/idempotency-blueprint.md#transaction-contract",
        "revision": RETRY_BLUEPRINT_SHA,
        "span": json.dumps({
            "key_issuer": "caller",
            "identity_components": ["application", "operation", "caller request key"],
            "request_digest": "payload comparison only",
            "equal_retry": "return committed outcome without a second effect",
            "changed_payload": "conflict under the original identity",
            "concurrent_duplicate": "wait for the original claim and read its committed outcome",
            "commit_boundary": "local effect and retained outcome commit before success",
            "transient_retry": "keep the same operation, caller key and payload",
        }, separators=(",", ":")),
    }


def trade_rules(store, instrument: TradeInstrument, focus: TradeFocus, *, blueprint=None) -> list[Evidence]:
    binding = store.resolve(TRADE_BINDING, revision=TRADE_REVISION)
    references = [item for item in binding["document"]["packs"]
                  if item["id"] == TRADE_PACK and item["scope"] == "trading"]
    if len(references) != 1:
        raise ValueError("The pinned trade binding must contain one scoped exchange-trading pack")
    reference = references[0]
    pack = store.get(reference)
    records = {item["id"]: item for item in pack["records"]}
    result: list[Evidence] = []
    for layer in TRADE_LAYERS[focus]:
        id_ = f"rule.{layer}.{instrument}"
        record = records[id_]
        result.append({
            "id": id_,
            "locator": f"{TRADE_BINDING}/{TRADE_PACK}/{id_}",
            "revision": f"{TRADE_REVISION}/{reference['version']}/{record['digest']}",
            "span": record["body"]["text"],
        })
    if blueprint is not None and instrument == "equity" and focus == "transaction":
        result.append(retry_blueprint_evidence(blueprint))
    return result


def architecture_rules(read_view, focus: ArchitectureFocus) -> list[Evidence]:
    view = read_view(ARCHITECTURE_BINDING, "coding-worker", revision=ARCHITECTURE_REVISION,
                     require_projection=True)
    policy_id = ARCHITECTURE_POLICIES[focus]
    matches = [
        policy for policy in view["policies"]
        if policy["policyId"] == policy_id and policy["scope"] == "*" and policy["packId"] == GENERIC_PACK
    ]
    if len(matches) != 1:
        raise ValueError("The pinned generic architecture policy is unavailable")
    policy = matches[0]
    return [{
        "id": policy_id,
        "locator": f"{ARCHITECTURE_BINDING}/{GENERIC_PACK}/{policy_id}",
        "revision": f"{ARCHITECTURE_REVISION}/{policy['packVersion']}/{policy['digest']}",
        "span": policy["rule"],
    }]


def build_server(readers, name="tunrai-postgres"):
    server = MCPServer(name)
    annotations = ToolAnnotations(readOnlyHint=True, openWorldHint=False)

    @server.tool(structured_output=True, annotations=annotations)
    def trade_booking_rules(instrument: TradeInstrument, focus: TradeFocus) -> list[Evidence]:
        return readers["trade_booking_rules"](instrument, focus)

    @server.tool(structured_output=True, annotations=annotations)
    def architecture_guidance(focus: ArchitectureFocus) -> list[Evidence]:
        return readers["architecture_guidance"](focus)

    @server.tool(structured_output=True, annotations=annotations)
    def project_context(topic: ContextTopic) -> list[Evidence]:
        return readers["project_context"](topic)

    @server.tool(structured_output=True, annotations=annotations)
    def prompt_guidance(topic: PromptTopic) -> list[Evidence]:
        return readers["prompt_guidance"](topic)

    @server.tool(structured_output=True, annotations=annotations)
    def application_guidelines(topic: GuidelineTopic) -> list[Evidence]:
        return readers["application_guidelines"](topic)

    return server


def configure_postgres(tunrai, settings, port):
    sys.path.insert(0, str(tunrai.resolve()))
    os.environ["PGOPTIONS"] = "-c default_transaction_read_only=on"
    os.environ["TUNRAI_DB_HOST"] = "127.0.0.1"
    os.environ["TUNRAI_DB_PORT"] = str(port)
    os.environ["TUNRAI_SETTINGS"] = str(settings.resolve())


def postgres_readers(database="tunrai_local", blueprint=None):
    from tunrai.context_store import ContextStore
    from tunrai.ontology_delivery import agent_view
    from tunrai.packs import PackStore
    from tunrai.prompt_enhancer import DbKnowledge
    from tunrai.db import ROOT

    store = PackStore(database=database)
    view = partial(agent_view, database=database, role="tunrai_runtime")
    return {
        "trade_booking_rules": partial(trade_rules, store, blueprint=blueprint or ROOT / "docs" / "idempotency-blueprint.md"),
        "architecture_guidance": partial(architecture_rules, view),
        "project_context": partial(context_rules, ContextStore(database=database)),
        "prompt_guidance": partial(prompt_rules, DbKnowledge(database=database)),
        "application_guidelines": partial(policy_rules, view),
    }


def database_name(value):
    import re
    if not re.fullmatch(r"tunrai_(?:local|test|restore_[a-f0-9]{12})", value):
        raise argparse.ArgumentTypeError("Expected a local Tunrai database")
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tunrai", type=Path, required=True)
    parser.add_argument("--settings", type=Path, required=True)
    parser.add_argument("--port", type=int, default=54410)
    parser.add_argument("--database", type=database_name, default="tunrai_local")
    parser.add_argument("--blueprint", type=Path)
    args = parser.parse_args()
    configure_postgres(args.tunrai, args.settings, args.port)
    build_server(postgres_readers(args.database, args.blueprint)).run()


if __name__ == "__main__":
    main()

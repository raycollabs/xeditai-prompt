import argparse
import asyncio
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

import httpx2

from briefing import build_brief
from brief_coverage import KAFKA_RULE
from providers import brief_action, lookup
from serve import ADAPTER, verify
from tunrai_postgres import database_name


ROOT = Path(__file__).resolve().parent

PROFILE = "trade-booking-application-pg"
FIXTURES = ROOT / "fixtures"


def regression_tasks(config):
    profile = "trade-booking-pilot-regression"
    current = config["profiles"][PROFILE]
    config["profiles"][profile] = {**current, "bindings": {**current["bindings"], "workflow_spec": {
        "role": "semantic_lookup", "scope": "private", "tool": "workflow_spec",
        "description": "Read the locked workflow specification for Kafka batch booking, live P&L, or reviewed T+1 lots.",
        "provider": {"command": "{python}", "cwd": str(ROOT), "args": ["-B", "booking_workflows.py"]},
        "arguments": {"type": "object", "additionalProperties": False, "required": ["workflow"],
                      "properties": {"workflow": {"enum": [
                          "multi_order_booking", "live_pnl_and_risk", "t1_risk_to_order",
                      ]}}},
    }}}
    drafts = json.loads((FIXTURES / "regression.json").read_text(encoding="utf8"))
    kafka_profile = "trade-booking-pilot-kafka"
    config["profiles"][kafka_profile] = {**config["profiles"][profile], "brief_coverage": KAFKA_RULE}
    return [{"id": name, **text, "profile": kafka_profile if name == "kafka" else profile, "expected": "ready"}
            for name, text in drafts.items()]


async def run(args):
    url = urlsplit(args.endpoint)
    if url.scheme != "http" or url.hostname not in {"127.0.0.1", "::1", "localhost"}:
        raise ValueError("Use a local shadow endpoint")

    config = json.loads((ROOT / "profiles.json").read_text(encoding="utf8"))
    profile = json.loads((FIXTURES / "postgres.json").read_text(encoding="utf8"))
    for binding in profile["bindings"].values():
        provider = binding["provider"]
        provider["cwd"] = str(ROOT)
        provider["args"].extend(["--tunrai", str(ROOT / "vendor/xeditai-prompt-reader/tunrai"),
                                 "--settings", str(args.settings.resolve(strict=True)),
                                 "--database", args.database, "--port", str(args.port),
                                 "--blueprint", str(args.blueprint.resolve(strict=True))])
    config["profiles"][PROFILE] = profile
    model_update = {"url": args.endpoint.rstrip("/") + "/v1/chat/completions"}
    if args.legacy_lora:
        model_update["lora"] = [{"id": 0, "scale": 1.0}]
    config["model"].update(**model_update)
    tasks = regression_tasks(config)
    results = []
    async with httpx2.AsyncClient(base_url=args.endpoint, timeout=10, trust_env=False) as client:
        adapters = (await client.get("/lora-adapters")).raise_for_status().json()
        if args.legacy_lora:
            if len(adapters) != 1 or adapters[0]["id"] != 0 or adapters[0]["scale"] != 1.0:
                raise ValueError("Expected only revision 7 at scale 1")
            active = Path(adapters[0]["path"])
            if active.stat().st_size != ADAPTER.stat().st_size:
                raise ValueError("Unexpected adapter size")
            if sha256(active.read_bytes()).hexdigest() != "7207bd8350f842b40e990d1f3457535143488f11a6eaff77f1507c21ead99ca6":
                verify(active, ADAPTER.name)
        elif adapters:
            raise ValueError("Unexpected external adapter")
        with TemporaryDirectory() as directory:
            profile_path = Path(directory) / "profile.json"
            profile_path.write_text(json.dumps(config), encoding="utf-8")
            for task in tasks:
                usage, scales, actions = [], [], []

                async def record(model, instructions, data, schema):
                    result = await brief_action(model, instructions, data, schema, usage=usage)
                    slot = (await client.get("/slots")).raise_for_status().json()[0]
                    scale = slot["params"].get("lora", [])
                    if args.legacy_lora:
                        if scale != [{"id": 0, "scale": 1.0}]:
                            raise RuntimeError("The current request did not use the pilot at scale 1")
                    elif scale:
                        raise RuntimeError("Unexpected adapter")
                    actions.append(result)
                    scales.append(scale)
                    return result

                brief = await build_brief(profile_path, task["draft"], task["profile"],
                                          prior_turns=task.get("prior", ()), model_call=record, tool_call=lookup)
                bindings_used = [entry["binding"] for entry in brief.evidence if entry["status"] == "retrieved"]
                digest = sha256(brief.text.encode()).hexdigest()
                passed = (brief.status == "ready" and not brief.coverage_gaps and digest == task["sha256"]
                          and bindings_used == task["bindings"] and len(bindings_used) == len(brief.evidence))
                results.append(dict(case=task["id"], passed=passed, sha256=digest, bindings=bindings_used))
                print(json.dumps(results[-1]), flush=True)
    if len(results) != 3 or not all(row["passed"] for row in results):
        raise SystemExit("Incomplete regression or unexpected output")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--endpoint", default="http://127.0.0.1:11527")
    parser.add_argument("--settings", type=Path, required=True)
    parser.add_argument("--blueprint", type=Path, required=True)
    parser.add_argument("--port", type=int, default=54410)
    parser.add_argument("--database", type=database_name, required=True)
    parser.add_argument("--legacy-lora", action="store_true")
    asyncio.run(run(parser.parse_args()))

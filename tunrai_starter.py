import argparse
from functools import partial
import json
from pathlib import Path
import sys
from typing import get_args

from tunrai_application import APPLICATION, ContextTopic, GuidelineTopic, PromptTopic
from tunrai_postgres import (
    ARCHITECTURE_BINDING, ARCHITECTURE_REVISION, GENERIC_PACK, TRADE_BINDING, TRADE_PACK, TRADE_REVISION,
    ArchitectureFocus, TradeFocus, TradeInstrument, build_server, configure_postgres, postgres_readers,
)


PROFILE_FORMAT = "xeditai-application-starter/v1"
PACK_FILES = {
    "ontology/trade.json": (TRADE_BINDING, TRADE_REVISION, APPLICATION, TRADE_PACK),
    "ontology/generic.json": (ARCHITECTURE_BINDING, ARCHITECTURE_REVISION, "*", GENERIC_PACK),
}
EVIDENCE_FILE = "application/evidence.json"
CHOICES = {
    "trade_booking_rules": [(instrument, focus) for instrument in get_args(TradeInstrument)
                            for focus in get_args(TradeFocus)],
    "architecture_guidance": [(focus,) for focus in get_args(ArchitectureFocus)],
    "project_context": [(topic,) for topic in get_args(ContextTopic)],
    "prompt_guidance": [(topic,) for topic in get_args(PromptTopic)],
    "application_guidelines": [(topic,) for topic in get_args(GuidelineTopic)],
}
LOCAL_MODULES = {"project_context", "application_guidelines"}


def local_evidence(evidence, additions, digest):
    if not isinstance(additions, dict):
        raise ValueError("Supply a local application object")
    for module, topics in additions.items():
        if module not in LOCAL_MODULES or not isinstance(topics, dict):
            raise ValueError("Use local application guidance or context")
        for topic, span in topics.items():
            if (topic not in evidence[module] or not isinstance(span, str)
                    or not 1 <= len(span.strip()) <= 600):
                raise ValueError("Supply a known topic and up to 600 characters of local guidance")
            id_ = f"local.{module}.{topic}"
            evidence[module][topic].append({
                "id": id_, "locator": f"{APPLICATION}/starter/{id_}",
                "revision": digest(span), "span": span.strip(),
            })


def export_starter(path, additions):
    from tunrai.common import canonical, digest
    from tunrai.files import export_package
    from tunrai.packs import PackStore

    store = PackStore()
    readers = postgres_readers()
    evidence = {
        module: {"/".join(args): readers[module](*args) for args in choices}
        for module, choices in CHOICES.items()
    }
    local_evidence(evidence, additions, digest)
    files = {EVIDENCE_FILE: canonical(evidence)}
    pins = {}
    for name, (binding, revision, scope, pack_id) in PACK_FILES.items():
        bound = store.resolve(binding, revision=revision)
        matches = [ref for ref in bound["document"]["packs"] if ref["scope"] == scope and ref["id"] == pack_id]
        if len(matches) != 1:
            raise ValueError("The starter must contain the configured application and generic packs")
        pins[name] = matches[0]
        files[name] = canonical(store.get(matches[0]))
    return export_package(path, files, {"format": PROFILE_FORMAT, "application": APPLICATION, "packs": pins})


def read_starter(path, expected_digest):
    from tunrai.files import import_package
    from tunrai.packs import validate_pack

    if path.is_symlink() or path.stat().st_size > 16 * 1024 * 1024:
        raise ValueError("Use a regular starter package of at most 16 MiB")
    files, manifest = import_package(path, expected_digest)
    binding = manifest["bindings"]
    if (binding.get("format") != PROFILE_FORMAT or binding.get("application") != APPLICATION
            or set(files) != {EVIDENCE_FILE, *PACK_FILES} or set(binding["packs"]) != set(PACK_FILES)):
        raise ValueError("The starter application or path set differs from the profile")
    for name, (_, _, scope, pack_id) in PACK_FILES.items():
        pin = binding["packs"][name]
        pack = json.loads(files[name])
        if (pin["scope"] != scope or pin["id"] != pack_id or pack["id"] != pack_id
                or pack["version"] != pin["version"] or validate_pack(pack) != pin["digest"]):
            raise ValueError("The starter pack differs from its pin")
    evidence = json.loads(files[EVIDENCE_FILE])
    if set(evidence) != set(CHOICES) or any(
        set(evidence[module]) != {"/".join(args) for args in choices}
        for module, choices in CHOICES.items()
    ):
        raise ValueError("The starter capability set differs from the profile")

    def lookup(module, *args):
        return evidence[module]["/".join(args)]

    return {module: partial(lookup, module) for module in CHOICES}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tunrai", type=Path, required=True)
    parser.add_argument("--package", type=Path, required=True)
    subparsers = parser.add_subparsers(dest="operation", required=True)
    output = subparsers.add_parser("export")
    output.add_argument("--settings", type=Path, required=True)
    output.add_argument("--port", type=int, default=54410)
    output.add_argument("--additions", type=Path)
    serve = subparsers.add_parser("serve")
    serve.add_argument("--digest", required=True)
    args = parser.parse_args()
    if args.operation == "export":
        additions = json.loads(args.additions.read_text(encoding="utf-8-sig")) if args.additions else {}
        configure_postgres(args.tunrai, args.settings, args.port)
        print(export_starter(args.package, additions))
    else:
        sys.path.insert(0, str(args.tunrai.resolve()))
        build_server(read_starter(args.package, args.digest), "tunrai-starter").run()


if __name__ == "__main__":
    main()

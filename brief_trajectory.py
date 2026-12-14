import argparse
from hashlib import sha256
import json
from pathlib import Path

from jsonschema import Draft202012Validator

from briefing import INSTRUCTIONS, MAX_CALLS, MAX_RESULT_CHARS, actions, finish
from providers import TERMINAL_TOOLS, native_brief_prompt


def validate_action(action, schema):
    Draft202012Validator(schema).validate(action)


def validate_brief(action, evidence):
    status = "ready" if action["action"] == "finish" else "clarification"
    if finish(action, evidence).status != status:
        raise ValueError("The target crosses the private evidence boundary")


def verify_partitions(rows, excluded, release=None):
    forbidden = {" ".join(draft.casefold().split()) for draft in excluded}
    release = release or {}
    reserved_families = set(release.get("reservedFamilies", ()))
    sealed_drafts = set(release.get("excludedDraftHashes", ()))
    seen = set()
    for row in rows:
        draft = " ".join(row["draft"].casefold().split())
        family = row.get("family", "").split(".", 1)[0]
        reserved = (draft in forbidden or sha256(draft.encode()).hexdigest() in sealed_drafts
                    or family in reserved_families)
        if not draft or draft in seen or (row["partition"] == "training_seed" and reserved):
            raise ValueError(f"Duplicate or reserved draft: {row['id']}")
        seen.add(draft)


def compile_trajectory(row):
    bindings = row["toolDefinitions"]
    steps = row["modelLookups"]
    evidence = row["toolEvidence"]
    target = row["target"]
    if len(steps) != len(evidence) or len(steps) > MAX_CALLS or target.get("action") not in TERMINAL_TOOLS:
        raise ValueError(f"Invalid trajectory shape: {row['id']}")
    prior = {f"turn:{index}": text for index, text in enumerate(row.get("priorTurns", ()), 1)}
    result = []
    history = []
    for step, action in enumerate([*steps, target]):
        offered = bindings if step < MAX_CALLS else {}
        source_ids = ["draft", *prior, *(item["id"] for item in history if item["status"] == "retrieved")]
        schema = actions(offered, source_ids)
        validate_action(action, schema)
        messages, tools = native_brief_prompt(INSTRUCTIONS, {
            "draft": row["draft"], "prior_turns": prior, "tools": offered, "tool_results": history,
        }, schema)

        if step < len(steps):
            if action["action"] != "lookup":
                raise ValueError("Expected a lookup before the terminal action")
            call_name = action["binding"]
            arguments = action["arguments"]
            validate_action(arguments, bindings[call_name]["arguments"])
            receipt = evidence[step]
            if (receipt["id"] != f"source-{step + 1}" or receipt["binding"] != call_name
                    or receipt["requested_arguments"] != arguments or len(receipt["text"]) > MAX_RESULT_CHARS
                    or receipt["status"] not in {"retrieved", "empty", "unavailable"}
                    or bool(receipt["text"]) != (receipt["status"] == "retrieved")):
                raise ValueError(f"Tool receipt differs from call {step + 1} in {row['id']}")
            history.append(receipt)
        else:
            validate_brief(action, history)
            call_name = TERMINAL_TOOLS[action["action"]]
            arguments = {name: value for name, value in action.items() if name != "action"}

        result.append({
            "case": row["id"], "partition": row["partition"], "step": step + 1,
            "messages": messages, "tools": tools,
            "assistant": {"role": "assistant", "content": "", "tool_calls": [{
                "id": f"source-{step + 1}", "type": "function",
                "function": {"name": call_name, "arguments": json.dumps(arguments)},
            }]},
        })
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("corpus", type=Path)
    parser.add_argument("partition", choices=("training_seed", "development"))
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    data = json.loads(args.corpus.read_text(encoding="utf-8-sig"))
    verify_partitions(data["trajectories"], data["excludedDrafts"], data.get("releaseSeal"))
    selected = [row for row in data["trajectories"] if row["partition"] == args.partition]
    steps = [step for row in selected for step in compile_trajectory(row)]
    with args.out.open("x", encoding="utf-8", newline="\n") as stream:
        for step in steps:
            stream.write(json.dumps(step, ensure_ascii=False) + "\n")
    print(f"{len(selected)} trajectories, {len(steps)} supervised assistant calls")


if __name__ == "__main__":
    main()

from typing import Literal, TypedDict


ContextTopic = Literal["queue_replay", "report_access"]
PromptTopic = Literal["command_retry", "event_intake", "ledger"]
GuidelineTopic = Literal["close_correctness", "report_access", "report_shape"]

APPLICATION = "trading"
POLICY_BINDING = "trading-reporting-v4"
POLICY_REVISION = 1
CONTEXT_RECORDS = {
    "queue_replay": (
        "plan_durai_phase3_outbox_inbox_2026-11-18", "progress/002",
        "a96b88a62d46c2b6e0d2485a237d6ff9179622263b9b613da0a233bce6d6a73a",
    ),
    "report_access": (
        "durai-trading-reporting-ontology-2026-11-27", "progress/004",
        "7bc5161e6582cb0fb944bc665172a4a85a4b8b01e8d6765fd553b5bc805888a2",
    ),
}
PROMPT_CHECKS = {
    "command_retry": ("idempotent-command", ("key-source", "different-body", "first-answer", "simultaneous")),
    "event_intake": ("event-intake", ("event-id", "duplicates", "order", "replay")),
    "ledger": ("ledger-computation", ("balance-rule", "corrections", "two-times")),
}
APPLICATION_POLICIES = {
    "close_correctness": "trading.reporting.eod.correctness",
    "report_access": "trading.reporting.eod.governance",
    "report_shape": "trading.reporting.eod.star-default",
}


class Evidence(TypedDict):
    id: str
    locator: str
    revision: str
    span: str


def context_rules(store, topic: ContextTopic) -> list[Evidence]:
    plan, key, expected = CONTEXT_RECORDS[topic]
    row = store.read(plan, key)
    if row["application_id"] != APPLICATION or row["digest"] != expected or row["kind"] != "progress":
        raise ValueError("Project context differs from the application profile pin")
    value = row["value"]
    return [{
        "id": f"context.{topic}",
        "locator": f"{APPLICATION}/{plan}/{key}",
        "revision": f"{row['revision']}/{expected}",
        "span": f"{value['step']} {value['result']}",
    }]


def prompt_rules(knowledge, topic: PromptTopic) -> list[Evidence]:
    kind, suffixes = PROMPT_CHECKS[topic]
    published = {row["item_key"]: row for row in knowledge.checklist(kind) if row["item_kind"] == "ASK"}
    return [{
        "id": key,
        "locator": f"tunrai_prompt/published_checklist/{kind}/{key}",
        "revision": published[key]["digest"],
        "span": published[key]["question_text"],
    } for key in (f"{kind}-{suffix}" for suffix in suffixes)]


def policy_rules(read_view, topic: GuidelineTopic) -> list[Evidence]:
    view = read_view(POLICY_BINDING, "coding-worker", revision=POLICY_REVISION, require_projection=True)
    expected = APPLICATION_POLICIES[topic]
    rows = [row for row in view["policies"] if row["policyId"] == expected
            and row["scope"] == APPLICATION and row["packId"] == "durai.app.trading-reporting"]
    if len(rows) != 1:
        raise ValueError("The bound application guideline is unavailable")
    row = rows[0]
    return [{
        "id": expected,
        "locator": f"{POLICY_BINDING}/{row['packId']}/{expected}",
        "revision": f"{POLICY_REVISION}/{row['packVersion']}/{row['digest']}",
        "span": row["rule"],
    }]

import json


KAFKA_RULE = "kafka_partial_fill"
PARTIAL_RECORD = "booking-fixture/multi_order_booking/partial-confirmation"
REPLAY_RECORD = "booking-fixture/multi_order_booking/checks"
REPLAY_CHECK = {
    "id": "recover_duplicate",
    "given": "A worker commits a trade and stops before acknowledging the message",
    "expect": "Replay returns the original booking result. There is one trade.",
}
PARTIAL_FACTS = {
    "event": "exchange confirms some units and ends the current execution",
    "booking_quantity": "confirmed executed quantity only",
    "remaining_quantity": "requested quantity less confirmed executed quantity",
    "row_status": "Partially Booked",
    "sibling_rows": "continue independently",
}
CLAUSES = {
    "confirmed_quantity": "When the exchange acknowledges a partial fill, book only the confirmed quantity.",
    "remaining_quantity": "Show the unfilled remainder as requested quantity minus confirmed quantity.",
    "row_status": "Set that order row to Partially Booked.",
    "sibling_rows": "Continue processing sibling rows independently.",
    "acknowledgement_boundary": "Acknowledge a Kafka delivery only after the trade and its retained result commit.",
    "restart_delivery": "Keep unacknowledged deliveries recoverable after a worker restart.",
    "retained_fill": "On redelivery, check the retained result before changing row status or contacting the exchange. Preserve the committed status and quantities and acknowledge without repeating execution, even if the exchange is offline.",
    "replay_outcome": "If the worker stops after commit and before acknowledgement, redeliver the same request, return the original result, and keep exactly one trade.",
}


def verified_workflow(evidence):
    for row in evidence:
        if (row["status"] != "retrieved" or row["binding"] != "workflow_spec"
                or row.get("arguments") != {"workflow": "multi_order_booking"}):
            continue
        try:
            records = {item["id"]: item for item in json.loads(row["text"])["result"]}
            return (json.loads(records[PARTIAL_RECORD]["span"]) == PARTIAL_FACTS
                    and REPLAY_CHECK in records[REPLAY_RECORD]["checks"])
        except (AttributeError, KeyError, TypeError, ValueError):
            return False
    return False


def missing_clauses(text):
    normalized = " ".join(text.casefold().split())
    return tuple(key for key, clause in CLAUSES.items() if clause.casefold() not in normalized)

import json
from pathlib import Path
from typing import Literal

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations
from brief_coverage import PARTIAL_FACTS, PARTIAL_RECORD


def main():
    path = Path(__file__).resolve().parent / "fixtures/workflows.json"
    cases = {row["id"]: row for row in json.loads(path.read_text(encoding="utf-8-sig"))["fixtures"]}
    server = MCPServer("booking-workflows")

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True))
    def workflow_spec(workflow: Literal["multi_order_booking", "live_pnl_and_risk", "t1_risk_to_order"]):
        row = cases[workflow]
        records = [{
            "id": f"booking-fixture/{workflow}/context",
            "span": " ".join(row["prior_turns"]),
        }, {
            "id": f"booking-fixture/{workflow}/checks",
            "checks": row["checks"],
        }, {
            "id": f"booking-fixture/{workflow}/requirements",
            "span": row["draft"],
        }]
        if workflow == "multi_order_booking":
            records.append({
                "id": PARTIAL_RECORD,
                "span": json.dumps(PARTIAL_FACTS, separators=(",", ":")),
            })
        return {"result": records}

    server.run()


if __name__ == "__main__":
    main()

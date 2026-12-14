from mcp.server.mcpserver import MCPServer

server = MCPServer("trade-demo")


@server.tool(structured_output=True)
def catalog(query: str, limit: int) -> list[dict]:
    entries = [
        {"source": "demo-catalog/futures", "text": "A futures fill records a contract, quantity and fill ID."},
        {"source": "demo-catalog/booking", "text": "The authenticated booker and imported trader are distinct."},
    ]
    return entries[:limit] if set(query.lower().split()) & {"futures", "trade", "booking", "fill", "excel"} else []


@server.tool(structured_output=True)
def decisions(query: str, limit: int) -> list[dict]:
    entries = [
        {"source": "demo-decisions/durable-intake", "text": "Persist accepted rows before acknowledging a batch."},
        {"source": "demo-decisions/receipts", "text": "Give each accepted row a stable receipt and independent result."},
    ]
    return entries[:limit] if set(query.lower().split()) & {"import", "booking", "receipts", "intake", "excel"} else []


@server.tool(structured_output=True)
def advisor(query: str, limit: int) -> list[dict]:
    entries = [
        {"source": "demo-advisor/recovery", "text": "Recommend a restart test that checks the same fill is booked once."},
        {"source": "demo-advisor/partial-failure", "text": "Recommend a test with one invalid row and one valid row."},
    ]
    return entries[:limit] if set(query.lower().split()) & {"worker", "booking", "batch", "import", "recovery", "excel"} else []


if __name__ == "__main__":
    server.run()

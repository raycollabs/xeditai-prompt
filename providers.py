import json
import sys
import anyio
import httpx2
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamable_http_client


async def complete(model, instructions, data, schema):
    body = {
        "model": model["name"],
        "messages": [{"role": "system", "content": instructions},
                     {"role": "user", "content": json.dumps(data, ensure_ascii=False)}],
        "temperature": 0,
        "max_tokens": 1600,
        "response_format": {"type": "json_schema", "json_schema": {"schema": schema}},
    }
    if "lora" in model:
        body["lora"] = model["lora"]
    with anyio.fail_after(95):
        async with httpx2.AsyncClient(timeout=90, trust_env=False) as client:
            response = await client.post(model["url"], json=body)
            response.raise_for_status()
    return json.loads(response.json()["choices"][0]["message"]["content"])


TERMINAL_TOOLS = {"finish": "submit_implementation_brief", "clarify": "ask_user_to_clarify"}


def native_brief_prompt(instructions, data, schema):
    request = {"draft": data["draft"], "prior_turns": data["prior_turns"]}
    messages = [{"role": "system", "content": instructions},
                {"role": "user", "content": json.dumps(request, ensure_ascii=False)}]
    for row in data["tool_results"]:
        messages.extend([
            {"role": "assistant", "content": "", "tool_calls": [{
                "id": row["id"], "type": "function", "function": {
                    "name": row["binding"], "arguments": json.dumps(row["requested_arguments"]),
                },
            }]},
            {"role": "tool", "tool_call_id": row["id"], "content": json.dumps({
                "source": row["id"], "status": row["status"], "result": row["text"],
            }, ensure_ascii=False)},
        ])
    revision = {}
    if data.get("revision_basis"):
        revision["prior_candidate_instructions"] = data["revision_basis"]
    if data.get("required_handoff_clauses"):
        revision["required_handoff_clauses"] = data["required_handoff_clauses"]
        revision["missing_handoff_clauses"] = data["missing_handoff_clauses"]
    if revision:
        messages.append({"role": "user", "content": json.dumps(revision, ensure_ascii=False)})

    tools = [
        {"type": "function", "function": {"name": name, "description": item["description"],
                                         "parameters": item["arguments"]}}
        for name, item in data["tools"].items()
    ]
    for variant in schema["oneOf"]:
        action = variant["properties"]["action"]["const"]
        if action in TERMINAL_TOOLS:
            parameters = {
                "type": "object", "additionalProperties": False,
                "required": [name for name in variant["required"] if name != "action"],
                "properties": {name: spec for name, spec in variant["properties"].items() if name != "action"},
            }
            tools.append({"type": "function", "function": {
                "name": TERMINAL_TOOLS[action], "description": (
                    "Send direct implementation and acceptance instructions."
                    if action == "finish" else "Ask one question about a blocking decision."
                ), "parameters": parameters,
            }})
    return messages, tools


async def brief_action(model, instructions, data, schema, *, usage=None):
    if model.get("briefing_transport") == "structured":
        return await complete(model, instructions, data, schema)
    messages, tools = native_brief_prompt(instructions, data, schema)
    body = {
        "model": model["name"], "messages": messages, "tools": tools, "tool_choice": "required",
        "parallel_tool_calls": False, "temperature": 0, "max_tokens": 1600,
    }
    if "lora" in model:
        body["lora"] = model["lora"]
    with anyio.fail_after(95):
        async with httpx2.AsyncClient(timeout=90, trust_env=False) as client:
            response = await client.post(model["url"], json=body)
            response.raise_for_status()
    result = response.json()
    if usage is not None:
        usage.append(result.get("usage"))
    calls = result["choices"][0]["message"].get("tool_calls", [])
    if len(calls) != 1:
        raise ValueError("Expected one briefing tool call")
    function = calls[0]["function"]
    name = function["name"]
    arguments = json.loads(function["arguments"])
    if not isinstance(arguments, dict):
        raise ValueError("Expected object arguments")
    for action, tool in TERMINAL_TOOLS.items():
        if name == tool:
            return {**arguments, "action": action}
    return {"action": "lookup", "binding": name, "arguments": arguments}


async def lookup(binding, arguments):
    provider = binding["provider"]
    if "url" in provider:
        transport = streamable_http_client(provider["url"])
    else:
        transport = stdio_client(StdioServerParameters(
            command=sys.executable if provider["command"] == "{python}" else provider["command"],
            args=provider.get("args", []),
            cwd=provider.get("cwd"),
        ))
    with anyio.fail_after(binding.get("timeout", 10)):
        async with transport as streams:
            async with ClientSession(streams[0], streams[1]) as session:
                await session.initialize()
                result = await session.call_tool(binding["tool"], arguments)
    if result.is_error:
        raise RuntimeError("Lookup tool returned an error")
    if result.structured_content is not None:
        if result.structured_content == {"result": []}:
            return ""
        return json.dumps(result.structured_content, ensure_ascii=False)
    return "\n".join(item.text for item in result.content if item.type == "text")

import argparse
from pathlib import Path
from typing import NotRequired, TypedDict

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from briefing import build_brief
from pipeline import enhance_final


class EnhancedPrompt(TypedDict):
    enhanced_prompt: str
    original_prompt: str
    profile: str
    revision: str
    evidence: list[dict[str, str]]
    statuses: dict[str, str]
    review_note: NotRequired[str]


class BriefResult(TypedDict):
    status: str
    text: str


def build_server(config):
    server = MCPServer("xeditai-prompt")

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=True))
    async def enhance_prompt(draft: str, profile: str = "default", public_topic: str = "",
                             prior_turns: list[str] | None = None, mode: str = "verified",
                             ontology_query: str = "", ontology_locator: str = "") -> EnhancedPrompt:
        return await enhance_final(config, draft, profile, public_topic, prior_turns=prior_turns or (), mode=mode,
                                   ontology_query=ontology_query, ontology_locator=ontology_locator)

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=True))
    async def prepare_brief(draft: str, profile: str = "default", public_topic: str = "",
                            prior_turns: list[str] | None = None) -> BriefResult:
        result = await build_brief(config, draft, profile, public_topic, prior_turns=prior_turns or ())
        return {"status": result.status, "text": result.text}

    return server


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, default=Path(__file__).with_name("profiles.json"))
    arguments = parser.parse_args()
    build_server(arguments.config.resolve()).run()

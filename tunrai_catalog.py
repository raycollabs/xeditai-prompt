import argparse
from pathlib import Path
import sys

from mcp.server.mcpserver import MCPServer


def build_server(tunrai, repository, catalog_path, revision):
    sys.path.insert(0, str(tunrai))
    from tunrai.evidence_assistant.coding import CodingProfile, OntologyLookup, RepositoryContext

    profile = CodingProfile(revision, repository, (catalog_path,), catalog_path, "xeditai-prompt")
    server = MCPServer("tunrai-catalog")

    @server.tool(structured_output=True)
    def ontology_lookup(query: str, limit: int) -> list[dict]:
        if not 1 <= limit <= 5:
            raise ValueError("Set limit from 1 to 5")
        return list(OntologyLookup(RepositoryContext(profile)).lookup(query, limit, request=query))

    return server


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--tunrai", type=Path, required=True)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--catalog", required=True)
    parser.add_argument("--revision", required=True)
    args = parser.parse_args()
    build_server(args.tunrai.resolve(), args.repository.resolve(), args.catalog, args.revision).run()

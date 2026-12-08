"""CLI utility to initialize or inspect the Neo4j Knowledge Graph schema."""

from __future__ import annotations

import argparse
import json
import sys

from repodetective.db.neo4j_client import Neo4jClient
from repodetective.graph.schema import DEFAULT_EMBEDDING_DIMS, apply_schema, get_schema_status


def main() -> int:
    parser = argparse.ArgumentParser(description="Initialize or inspect Neo4j KG schema.")
    parser.add_argument(
        "--dims",
        type=int,
        default=DEFAULT_EMBEDDING_DIMS,
        help="Vector embedding dimensions (default: 768 for text-embedding-004).",
    )
    parser.add_argument(
        "--status-only",
        action="store_true",
        help="Only inspect current constraints and indexes without modifying the database.",
    )
    args = parser.parse_args()

    try:
        with Neo4jClient() as client:
            if args.status_only:
                output = get_schema_status(client)
            else:
                result = apply_schema(client, embedding_dims=args.dims)
                status = get_schema_status(client)
                output = {
                    **result,
                    "constraint_count": len(status["constraints"]),
                    "index_count": len(status["indexes"]),
                }
        print(json.dumps(output, indent=2, default=str))
        return 0
    except Exception as exc:
        print(json.dumps({"error": str(exc)}, indent=2), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

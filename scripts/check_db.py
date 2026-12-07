"""CLI utility to verify Neo4j connectivity."""

import json
import sys

from repodetective.db.neo4j_client import Neo4jClient


def main() -> int:
    """Check Neo4j connectivity and print status as JSON."""
    try:
        with Neo4jClient() as client:
            status = client.verify_connectivity()
        print(json.dumps(status, indent=2))
        return 0 if status.get("connected") else 1
    except Exception as exc:
        print(json.dumps({"connected": False, "error": str(exc)}, indent=2), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

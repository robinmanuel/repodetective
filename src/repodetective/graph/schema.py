"""Neo4j Knowledge Graph schema: constraints, property indexes, full-text, and vector indexes."""

from __future__ import annotations

from typing import Any

from repodetective.db.neo4j_client import Neo4jClient

DEFAULT_EMBEDDING_DIMS = 768

UNIQUENESS_CONSTRAINTS: list[str] = [
    "CREATE CONSTRAINT project_name_unique IF NOT EXISTS FOR (n:Project) REQUIRE n.name IS UNIQUE",
    "CREATE CONSTRAINT version_id_unique IF NOT EXISTS FOR (n:Version) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT api_id_unique IF NOT EXISTS FOR (n:API) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT feature_id_unique IF NOT EXISTS FOR (n:Feature) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT issue_id_unique IF NOT EXISTS FOR (n:Issue) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT release_id_unique IF NOT EXISTS FOR (n:Release) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT docpage_url_unique IF NOT EXISTS FOR (n:DocPage) REQUIRE n.url IS UNIQUE",
    "CREATE CONSTRAINT chunk_id_unique IF NOT EXISTS FOR (n:Chunk) REQUIRE n.chunk_id IS UNIQUE",
    "CREATE CONSTRAINT claim_id_unique IF NOT EXISTS FOR (n:Claim) REQUIRE n.claim_id IS UNIQUE",
]

PROPERTY_INDEXES: list[str] = [
    "CREATE INDEX chunk_version_idx IF NOT EXISTS FOR (n:Chunk) ON (n.version)",
    "CREATE INDEX chunk_source_type_idx IF NOT EXISTS FOR (n:Chunk) ON (n.source_type)",
    "CREATE INDEX docpage_version_idx IF NOT EXISTS FOR (n:DocPage) ON (n.version)",
    "CREATE INDEX claim_version_idx IF NOT EXISTS FOR (n:Claim) ON (n.version)",
    "CREATE INDEX version_semver_idx IF NOT EXISTS FOR (n:Version) ON (n.version)",
    "CREATE INDEX api_name_idx IF NOT EXISTS FOR (n:API) ON (n.name)",
]

FULLTEXT_INDEXES: list[str] = [
    (
        "CREATE FULLTEXT INDEX chunk_fulltext_idx IF NOT EXISTS "
        "FOR (n:Chunk) ON EACH [n.text, n.title]"
    ),
    (
        "CREATE FULLTEXT INDEX api_fulltext_idx IF NOT EXISTS "
        "FOR (n:API|Feature) ON EACH [n.name, n.qualified_name]"
    ),
]


def build_vector_index_cypher(embedding_dims: int = DEFAULT_EMBEDDING_DIMS) -> str:
    """Return the Cypher statement to create the Chunk vector index."""
    if embedding_dims <= 0:
        raise ValueError("embedding_dims must be a positive integer")
    return (
        "CREATE VECTOR INDEX chunk_embedding_idx IF NOT EXISTS "
        "FOR (n:Chunk) ON (n.embedding) "
        "OPTIONS {indexConfig: {"
        f"`vector.dimensions`: {embedding_dims}, "
        "`vector.similarity_function`: 'cosine'"
        "}}"
    )


def get_schema_statements(embedding_dims: int = DEFAULT_EMBEDDING_DIMS) -> list[str]:
    """Return all idempotent Cypher schema DDL statements in application order."""
    return [
        *UNIQUENESS_CONSTRAINTS,
        *PROPERTY_INDEXES,
        *FULLTEXT_INDEXES,
        build_vector_index_cypher(embedding_dims=embedding_dims),
    ]


def apply_schema(
    client: Neo4jClient, embedding_dims: int = DEFAULT_EMBEDDING_DIMS
) -> dict[str, Any]:
    """Apply all Neo4j constraints and indexes idempotently."""
    statements = get_schema_statements(embedding_dims=embedding_dims)
    for stmt in statements:
        client.execute_write(stmt)
    return {
        "applied_statements": len(statements),
        "embedding_dims": embedding_dims,
    }


def get_schema_status(client: Neo4jClient) -> dict[str, list[dict[str, Any]]]:
    """Inspect existing constraints and indexes in Neo4j."""
    constraints = client.execute_read("SHOW CONSTRAINTS YIELD name, type, labelsOrTypes, properties")
    indexes = client.execute_read(
        "SHOW INDEXES YIELD name, type, entityType, labelsOrTypes, properties, state"
    )
    return {
        "constraints": constraints,
        "indexes": indexes,
    }

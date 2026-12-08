"""Tests for Neo4j Knowledge Graph schema DDL and application."""

from unittest.mock import MagicMock

import pytest

from repodetective.graph.schema import (
    FULLTEXT_INDEXES,
    PROPERTY_INDEXES,
    UNIQUENESS_CONSTRAINTS,
    apply_schema,
    build_vector_index_cypher,
    get_schema_statements,
    get_schema_status,
)


def test_get_schema_statements_includes_all_categories():
    stmts = get_schema_statements(embedding_dims=768)
    expected_count = len(UNIQUENESS_CONSTRAINTS) + len(PROPERTY_INDEXES) + len(FULLTEXT_INDEXES) + 1
    assert len(stmts) == expected_count
    assert all("IF NOT EXISTS" in s for s in stmts)
    assert "`vector.dimensions`: 768" in stmts[-1]
    assert "`vector.similarity_function`: 'cosine'" in stmts[-1]


def test_build_vector_index_cypher_rejects_non_positive_dims():
    with pytest.raises(ValueError, match="positive integer"):
        build_vector_index_cypher(0)


def test_apply_schema_executes_every_statement():
    mock_client = MagicMock()
    result = apply_schema(mock_client, embedding_dims=768)
    expected_stmts = get_schema_statements(768)
    assert result == {"applied_statements": len(expected_stmts), "embedding_dims": 768}
    assert mock_client.execute_write.call_count == len(expected_stmts)


def test_get_schema_status_queries_constraints_and_indexes():
    mock_client = MagicMock()
    mock_client.execute_read.side_effect = [
        [{"name": "chunk_id_unique"}],
        [{"name": "chunk_embedding_idx"}],
    ]
    status = get_schema_status(mock_client)
    assert status["constraints"] == [{"name": "chunk_id_unique"}]
    assert status["indexes"] == [{"name": "chunk_embedding_idx"}]
    assert mock_client.execute_read.call_count == 2

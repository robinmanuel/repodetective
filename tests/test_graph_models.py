"""Tests for Knowledge Graph domain models."""

from repodetective.graph.models import (
    ChunkRecord,
    EntityRecord,
    NodeLabel,
    RelationshipRecord,
    RelType,
    SourceType,
)


def test_chunk_record_defaults():
    chunk = ChunkRecord(
        chunk_id="sqlalchemy:2.0:doc:1",
        text="create_engine() creates an Engine instance.",
        version="2.0",
        source_type=SourceType.DOCS,
        source_url="https://docs.sqlalchemy.org/en/20/core/engines.html",
        title="Engine Configuration",
    )
    assert chunk.project == "sqlalchemy"
    assert chunk.chunk_index == 0
    assert chunk.embedding is None
    assert chunk.metadata == {}


def test_entity_and_relationship_records():
    api = EntityRecord(
        id="sqlalchemy:create_engine",
        label=NodeLabel.API,
        name="create_engine",
        properties={"qualified_name": "sqlalchemy.create_engine"},
    )
    rel = RelationshipRecord(
        source_id=api.id,
        source_label=NodeLabel.API,
        rel_type=RelType.INTRODUCED_IN,
        target_id="sqlalchemy:1.4",
        target_label=NodeLabel.VERSION,
        evidence_chunk_id="sqlalchemy:1.4:doc:0",
    )
    assert rel.rel_type == RelType.INTRODUCED_IN
    assert rel.evidence_chunk_id == "sqlalchemy:1.4:doc:0"

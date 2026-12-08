"""Typed domain models for the Version-Aware Knowledge Graph."""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class NodeLabel(StrEnum):
    """Canonical Neo4j node labels."""

    PROJECT = "Project"
    VERSION = "Version"
    API = "API"
    FEATURE = "Feature"
    ISSUE = "Issue"
    RELEASE = "Release"
    DOC_PAGE = "DocPage"
    CHUNK = "Chunk"
    CLAIM = "Claim"


class RelType(StrEnum):
    """Canonical Neo4j relationship types."""

    HAS_VERSION = "HAS_VERSION"
    INTRODUCED_IN = "INTRODUCED_IN"
    REMOVED_IN = "REMOVED_IN"
    DEPRECATED_IN = "DEPRECATED_IN"
    DOCUMENTED_IN = "DOCUMENTED_IN"
    FIXED_IN = "FIXED_IN"
    RELATED_TO = "RELATED_TO"
    HAS_CHUNK = "HAS_CHUNK"
    SUPPORTED_BY = "SUPPORTED_BY"
    MENTIONS = "MENTIONS"


class SourceType(StrEnum):
    """Supported technical documentation and metadata sources."""

    DOCS = "docs"
    GITHUB_ISSUE = "github_issue"
    GITHUB_RELEASE = "github_release"
    CHANGELOG = "changelog"


class ChunkRecord(BaseModel):
    """Normalized document chunk ready for graph storage, indexing, and retrieval."""

    chunk_id: str
    text: str
    project: str = "sqlalchemy"
    version: str
    source_type: SourceType
    source_url: str
    title: str = ""
    chunk_index: int = 0
    embedding: list[float] | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class EntityRecord(BaseModel):
    """Graph entity extracted from technical sources."""

    id: str
    label: NodeLabel
    name: str
    project: str = "sqlalchemy"
    properties: dict[str, Any] = Field(default_factory=dict)


class RelationshipRecord(BaseModel):
    """Directed graph relationship with optional provenance metadata."""

    source_id: str
    source_label: NodeLabel
    rel_type: RelType
    target_id: str
    target_label: NodeLabel
    evidence_chunk_id: str | None = None
    source_url: str | None = None
    properties: dict[str, Any] = Field(default_factory=dict)

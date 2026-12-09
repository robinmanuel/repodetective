"""Normalized raw document models, cleaning, deduplication, and chunking."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Iterable

from pydantic import BaseModel, Field

from repodetective.graph.models import ChunkRecord, SourceType


class RawDocument(BaseModel):
    """Normalized source record prior to chunking."""

    doc_id: str
    project: str = "sqlalchemy"
    version: str
    source_type: SourceType
    source_url: str
    title: str = ""
    content: str
    metadata: dict[str, Any] = Field(default_factory=dict)

    @property
    def content_hash(self) -> str:
        """Stable SHA-256 hash of normalized content and version."""
        payload = f"{self.version}|{self.source_type.value}|{self.content}".encode("utf-8")
        return hashlib.sha256(payload).hexdigest()


def normalize_version(raw_version: str) -> str:
    """Normalize a version string (e.g. 'rel_2_0_30', 'v2.0.30', '20') to major.minor."""
    cleaned = raw_version.strip().lower()
    if cleaned in {"14", "1.4"}:
        return "1.4"
    if cleaned in {"20", "2.0"}:
        return "2.0"

    underscore_match = re.search(r"(\d+)[_.](\d+)", cleaned)
    if underscore_match:
        return f"{underscore_match.group(1)}.{underscore_match.group(2)}"
    return cleaned or "unknown"


def clean_text(text: str) -> str:
    """Clean extracted text while preserving paragraph and code-block structure."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def deduplicate_documents(documents: Iterable[RawDocument]) -> list[RawDocument]:
    """Deduplicate documents by doc_id and content hash, preserving first occurrence."""
    seen_ids: set[str] = set()
    seen_hashes: set[str] = set()
    unique: list[RawDocument] = []

    for doc in documents:
        content_hash = doc.content_hash
        if doc.doc_id in seen_ids or content_hash in seen_hashes:
            continue
        seen_ids.add(doc.doc_id)
        seen_hashes.add(content_hash)
        unique.append(doc)
    return unique


def split_text_into_chunks(
    text: str,
    chunk_size: int = 1200,
    chunk_overlap: int = 200,
) -> list[str]:
    """Split text into overlapping character chunks, preferring paragraph/line boundaries."""
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if chunk_overlap < 0 or chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be >= 0 and < chunk_size")

    cleaned = clean_text(text)
    if not cleaned:
        return []
    if len(cleaned) <= chunk_size:
        return [cleaned]

    chunks: list[str] = []
    start = 0
    step = chunk_size - chunk_overlap

    while start < len(cleaned):
        end = min(start + chunk_size, len(cleaned))
        if end < len(cleaned):
            # Prefer splitting on a paragraph or newline boundary within the second half.
            boundary = cleaned.rfind("\n\n", start + chunk_size // 2, end)
            if boundary == -1:
                boundary = cleaned.rfind("\n", start + chunk_size // 2, end)
            if boundary == -1:
                boundary = cleaned.rfind(" ", start + chunk_size // 2, end)
            if boundary > start:
                end = boundary

        piece = cleaned[start:end].strip()
        if piece:
            chunks.append(piece)

        if end >= len(cleaned):
            break
        start = max(start + step, end - chunk_overlap)

    return chunks


def chunk_documents(
    documents: Iterable[RawDocument],
    chunk_size: int = 1200,
    chunk_overlap: int = 200,
) -> list[ChunkRecord]:
    """Convert deduplicated RawDocuments into version-tagged ChunkRecords."""
    unique_docs = deduplicate_documents(documents)
    records: list[ChunkRecord] = []

    for doc in unique_docs:
        pieces = split_text_into_chunks(
            doc.content, chunk_size=chunk_size, chunk_overlap=chunk_overlap
        )
        for idx, piece in enumerate(pieces):
            records.append(
                ChunkRecord(
                    chunk_id=f"{doc.doc_id}#chunk-{idx}",
                    text=piece,
                    project=doc.project,
                    version=doc.version,
                    source_type=doc.source_type,
                    source_url=doc.source_url,
                    title=doc.title,
                    chunk_index=idx,
                    metadata={**doc.metadata, "doc_id": doc.doc_id},
                )
            )
    return records


def save_jsonl(records: Iterable[BaseModel], path: Path) -> int:
    """Write Pydantic models to a JSONL file and return the record count."""
    path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with path.open("w", encoding="utf-8") as fh:
        for record in records:
            fh.write(record.model_dump_json() + "\n")
            count += 1
    return count


def load_jsonl(path: Path, model_cls: type[BaseModel]) -> list[Any]:
    """Load Pydantic models from a JSONL file."""
    if not path.exists():
        return []
    items: list[Any] = []
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            stripped = line.strip()
            if stripped:
                items.append(model_cls.model_validate(json.loads(stripped)))
    return items

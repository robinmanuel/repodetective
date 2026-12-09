"""Data collection, cleaning, deduplication, and chunking pipelines."""

from repodetective.ingestion.docs_scraper import DEFAULT_DOC_SEEDS, DocsScraper
from repodetective.ingestion.github_ingestor import GitHubIngestor
from repodetective.ingestion.preprocessor import (
    RawDocument,
    chunk_documents,
    clean_text,
    deduplicate_documents,
    load_jsonl,
    normalize_version,
    save_jsonl,
    split_text_into_chunks,
)

__all__ = [
    "DEFAULT_DOC_SEEDS",
    "DocsScraper",
    "GitHubIngestor",
    "RawDocument",
    "chunk_documents",
    "clean_text",
    "deduplicate_documents",
    "load_jsonl",
    "normalize_version",
    "save_jsonl",
    "split_text_into_chunks",
]

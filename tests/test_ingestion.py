"""Tests for ingestion preprocessing, docs scraper, and GitHub ingestor."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from repodetective.config import Settings
from repodetective.graph.models import ChunkRecord, SourceType
from repodetective.ingestion.docs_scraper import (
    DocsScraper,
    extract_doc_content,
    infer_doc_source_type,
)
from repodetective.ingestion.github_ingestor import GitHubIngestor, infer_version_from_issue
from repodetective.ingestion.preprocessor import (
    RawDocument,
    chunk_documents,
    deduplicate_documents,
    load_jsonl,
    normalize_version,
    save_jsonl,
    split_text_into_chunks,
)


def test_normalize_version_variants():
    assert normalize_version("14") == "1.4"
    assert normalize_version("20") == "2.0"
    assert normalize_version("rel_2_0_30") == "2.0"
    assert normalize_version("v1.4.52") == "1.4"
    assert normalize_version("") == "unknown"


def test_deduplicate_and_chunk_documents(tmp_path: Path):
    doc1 = RawDocument(
        doc_id="doc-1",
        version="2.0",
        source_type=SourceType.DOCS,
        source_url="https://docs.sqlalchemy.org/en/20/core/engines.html",
        title="Engine",
        content=("Paragraph one about create_engine.\n\n" * 30).strip(),
    )
    # Duplicate by content hash (same version/source_type/content, different doc_id)
    doc_dup = doc1.model_copy(update={"doc_id": "doc-1-dup"})

    unique = deduplicate_documents([doc1, doc_dup])
    assert len(unique) == 1

    chunks = chunk_documents(unique, chunk_size=300, chunk_overlap=50)
    assert len(chunks) > 1
    assert all(c.version == "2.0" for c in chunks)
    assert all(c.chunk_id.startswith("doc-1#chunk-") for c in chunks)

    out_path = tmp_path / "chunks.jsonl"
    assert save_jsonl(chunks, out_path) == len(chunks)
    loaded = load_jsonl(out_path, ChunkRecord)
    assert len(loaded) == len(chunks)
    assert loaded[0].chunk_id == chunks[0].chunk_id


def test_split_text_validation():
    with pytest.raises(ValueError):
        split_text_into_chunks("hello", chunk_size=0)
    with pytest.raises(ValueError):
        split_text_into_chunks("hello", chunk_size=100, chunk_overlap=100)


def test_extract_doc_content_strips_nav_and_preserves_code():
    html = """
    <html>
      <head><title>Engine Configuration</title></head>
      <body>
        <nav>Sidebar links</nav>
        <div role="main">
          <h1>Engine Configuration</h1>
          <p>Use create_engine to connect.</p>
          <pre>engine = create_engine("sqlite://")</pre>
        </div>
      </body>
    </html>
    """
    title, text = extract_doc_content(html, "https://docs.sqlalchemy.org/en/20/core/engines.html")
    assert title == "Engine Configuration"
    assert "Sidebar links" not in text
    assert 'engine = create_engine("sqlite://")' in text
    assert "```" in text


def test_docs_scraper_with_mock_transport():
    html = """
    <html><head><title>Migration 2.0</title></head>
    <body><main><p>Session.query is legacy in 2.0.</p></main></body></html>
    """

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=html)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    with DocsScraper(http_client=client) as scraper:
        docs = scraper.scrape_version(
            version="2.0",
            seed_urls=["https://docs.sqlalchemy.org/en/20/changelog/migration_20.html"],
            max_pages=5,
        )

    assert len(docs) == 1
    assert docs[0].version == "2.0"
    assert docs[0].source_type == SourceType.CHANGELOG
    assert "Session.query is legacy in 2.0." in docs[0].content
    assert infer_doc_source_type("https://docs.sqlalchemy.org/en/20/core/engines.html") == SourceType.DOCS


def test_github_ingestor_issues_and_releases():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/releases"):
            if request.url.params.get("page") == "1":
                return httpx.Response(
                    200,
                    text=json.dumps(
                        [
                            {
                                "tag_name": "rel_2_0_30",
                                "name": "2.0.30",
                                "body": "Fixed asyncpg pool issue.",
                                "html_url": "https://github.com/sqlalchemy/sqlalchemy/releases/tag/rel_2_0_30",
                                "published_at": "2024-05-01T00:00:00Z",
                                "prerelease": False,
                            }
                        ]
                    ),
                )
            return httpx.Response(200, text="[]")

        if request.url.path.endswith("/issues"):
            if request.url.params.get("page") == "1":
                return httpx.Response(
                    200,
                    text=json.dumps(
                        [
                            {
                                "number": 1001,
                                "title": "Engine connect_args behavior in 2.0",
                                "body": "Details about connect_args.",
                                "state": "closed",
                                "html_url": "https://github.com/sqlalchemy/sqlalchemy/issues/1001",
                                "milestone": {"title": "2.0.x"},
                                "labels": [{"name": "bug"}],
                                "comments": 0,
                            },
                            {
                                "number": 1002,
                                "title": "PR should be excluded",
                                "body": "PR body",
                                "pull_request": {"url": "https://api.github.com/..."},
                            },
                        ]
                    ),
                )
            return httpx.Response(200, text="[]")
        return httpx.Response(404)

    client = httpx.Client(
        base_url="https://api.github.com",
        transport=httpx.MockTransport(handler),
    )
    settings = Settings(_env_file=None)
    with GitHubIngestor(settings=settings, http_client=client) as gh:
        releases = gh.fetch_releases(max_releases=5)
        issues = gh.fetch_issues(max_issues=5)

    assert len(releases) == 1
    assert releases[0].version == "2.0"
    assert releases[0].source_type == SourceType.GITHUB_RELEASE

    assert len(issues) == 1
    assert issues[0].version == "2.0"
    assert issues[0].source_type == SourceType.GITHUB_ISSUE
    assert infer_version_from_issue({"title": "Bug in 1.4", "labels": []}) == "1.4"

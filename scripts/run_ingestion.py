"""CLI pipeline to ingest SQLAlchemy docs, changelogs, and GitHub issues/releases."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from repodetective.ingestion import (
    DocsScraper,
    GitHubIngestor,
    RawDocument,
    chunk_documents,
    deduplicate_documents,
    save_jsonl,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run RepoDetective data ingestion pipeline.")
    parser.add_argument(
        "--versions",
        nargs="+",
        default=["1.4", "2.0"],
        help="SQLAlchemy doc versions to scrape (default: 1.4 2.0).",
    )
    parser.add_argument("--max-pages", type=int, default=10, help="Max doc pages per version.")
    parser.add_argument("--crawl", action="store_true", help="Follow same-version doc links.")
    parser.add_argument("--max-issues", type=int, default=30, help="Max GitHub issues to fetch.")
    parser.add_argument("--max-releases", type=int, default=20, help="Max GitHub releases.")
    parser.add_argument("--skip-docs", action="store_true", help="Skip docs scraping.")
    parser.add_argument("--skip-github", action="store_true", help="Skip GitHub ingestion.")
    parser.add_argument("--chunk-size", type=int, default=1200)
    parser.add_argument("--chunk-overlap", type=int, default=200)
    parser.add_argument("--raw-out", type=Path, default=Path("data/raw/documents.jsonl"))
    parser.add_argument("--chunks-out", type=Path, default=Path("data/processed/chunks.jsonl"))
    args = parser.parse_args()

    raw_docs: list[RawDocument] = []

    if not args.skip_docs:
        with DocsScraper() as scraper:
            for version in args.versions:
                raw_docs.extend(
                    scraper.scrape_version(
                        version=version,
                        max_pages=args.max_pages,
                        crawl_links=args.crawl,
                    )
                )

    if not args.skip_github:
        with GitHubIngestor() as gh:
            raw_docs.extend(gh.fetch_releases(max_releases=args.max_releases))
            raw_docs.extend(gh.fetch_issues(max_issues=args.max_issues))

    unique_docs = deduplicate_documents(raw_docs)
    chunks = chunk_documents(
        unique_docs, chunk_size=args.chunk_size, chunk_overlap=args.chunk_overlap
    )

    raw_count = save_jsonl(unique_docs, args.raw_out)
    chunk_count = save_jsonl(chunks, args.chunks_out)

    print(
        json.dumps(
            {
                "raw_documents": raw_count,
                "chunks": chunk_count,
                "raw_out": str(args.raw_out),
                "chunks_out": str(args.chunks_out),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

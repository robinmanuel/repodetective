"""GitHub REST API ingestor for issues, comments, and releases."""

from __future__ import annotations

import re
from typing import Any

import httpx

from repodetective.config import Settings, get_settings
from repodetective.graph.models import SourceType
from repodetective.ingestion.preprocessor import RawDocument, clean_text, normalize_version

GITHUB_API_BASE = "https://api.github.com"


def infer_version_from_issue(issue: dict[str, Any]) -> str:
    """Infer target SQLAlchemy major.minor version from milestone, labels, or text."""
    milestone = issue.get("milestone") or {}
    milestone_title = str(milestone.get("title") or "")
    if milestone_title:
        norm = normalize_version(milestone_title)
        if norm != "unknown":
            return norm

    for label in issue.get("labels", []):
        name = str(label.get("name") or "")
        match = re.search(r"\b(1\.4|2\.0|2\.1)\b", name)
        if match:
            return match.group(1)

    body = f"{issue.get('title', '')}\n{issue.get('body', '')}"
    match = re.search(r"\b(1\.4|2\.0|2\.1)\b", body)
    if match:
        return match.group(1)
    return "unknown"


class GitHubIngestor:
    """Fetches GitHub issues, comments, and releases for a repository."""

    def __init__(
        self,
        repo: str = "sqlalchemy/sqlalchemy",
        settings: Settings | None = None,
        http_client: httpx.Client | None = None,
        timeout: float = 20.0,
    ) -> None:
        self.repo = repo
        self._settings = settings or get_settings()
        self._owns_client = http_client is None

        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "RepoDetective/0.1",
        }
        if self._settings.github_token:
            headers["Authorization"] = f"Bearer {self._settings.github_token}"

        self._client = http_client or httpx.Client(
            base_url=GITHUB_API_BASE,
            headers=headers,
            timeout=timeout,
        )

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def __enter__(self) -> GitHubIngestor:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def fetch_releases(self, max_releases: int = 30) -> list[RawDocument]:
        """Fetch GitHub releases and normalize them into RawDocuments."""
        docs: list[RawDocument] = []
        page = 1
        per_page = min(max_releases, 100)

        while len(docs) < max_releases:
            resp = self._client.get(
                f"/repos/{self.repo}/releases",
                params={"per_page": per_page, "page": page},
            )
            resp.raise_for_status()
            items: list[dict[str, Any]] = resp.json()
            if not items:
                break

            for rel in items:
                tag = str(rel.get("tag_name") or rel.get("name") or "")
                body = clean_text(str(rel.get("body") or ""))
                if not body:
                    continue
                version = normalize_version(tag)
                docs.append(
                    RawDocument(
                        doc_id=f"{self.repo}:release:{tag}",
                        project=self.repo.split("/")[-1],
                        version=version,
                        source_type=SourceType.GITHUB_RELEASE,
                        source_url=str(rel.get("html_url") or ""),
                        title=str(rel.get("name") or tag),
                        content=body,
                        metadata={
                            "tag": tag,
                            "published_at": rel.get("published_at"),
                            "prerelease": bool(rel.get("prerelease")),
                        },
                    )
                )
                if len(docs) >= max_releases:
                    break
            page += 1

        return docs

    def fetch_issues(
        self,
        state: str = "all",
        max_issues: int = 50,
        include_comments: bool = False,
        exclude_pull_requests: bool = True,
    ) -> list[RawDocument]:
        """Fetch GitHub issues (and optionally comments) into RawDocuments."""
        docs: list[RawDocument] = []
        page = 1
        per_page = min(max_issues, 100)

        while len(docs) < max_issues:
            resp = self._client.get(
                f"/repos/{self.repo}/issues",
                params={
                    "state": state,
                    "per_page": per_page,
                    "page": page,
                    "sort": "updated",
                    "direction": "desc",
                },
            )
            resp.raise_for_status()
            items: list[dict[str, Any]] = resp.json()
            if not items:
                break

            for issue in items:
                is_pr = "pull_request" in issue
                if exclude_pull_requests and is_pr:
                    continue

                number = issue["number"]
                title = str(issue.get("title") or "").strip()
                body = clean_text(str(issue.get("body") or ""))
                parts = [f"# {title}", body] if body else [f"# {title}"]

                if include_comments and int(issue.get("comments") or 0) > 0:
                    parts.extend(self._fetch_issue_comments(number))

                content = clean_text("\n\n".join(parts))
                if not content:
                    continue

                docs.append(
                    RawDocument(
                        doc_id=f"{self.repo}:issue:{number}",
                        project=self.repo.split("/")[-1],
                        version=infer_version_from_issue(issue),
                        source_type=SourceType.GITHUB_ISSUE,
                        source_url=str(issue.get("html_url") or ""),
                        title=title,
                        content=content,
                        metadata={
                            "number": number,
                            "state": issue.get("state"),
                            "is_pull_request": is_pr,
                            "labels": [lbl.get("name") for lbl in issue.get("labels", [])],
                            "milestone": (issue.get("milestone") or {}).get("title"),
                        },
                    )
                )
                if len(docs) >= max_issues:
                    break
            page += 1

        return docs

    def _fetch_issue_comments(self, issue_number: int, max_comments: int = 10) -> list[str]:
        """Fetch up to max_comments comments for a given issue."""
        resp = self._client.get(
            f"/repos/{self.repo}/issues/{issue_number}/comments",
            params={"per_page": max_comments},
        )
        resp.raise_for_status()
        comments = resp.json()
        formatted: list[str] = []
        for comment in comments:
            user = (comment.get("user") or {}).get("login", "unknown")
            body = clean_text(str(comment.get("body") or ""))
            if body:
                formatted.append(f"Comment by {user}:\n{body}")
        return formatted

"""SQLAlchemy versioned documentation and changelog scraper."""

from __future__ import annotations

import hashlib
from collections import deque
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup, Tag

from repodetective.graph.models import SourceType
from repodetective.ingestion.preprocessor import RawDocument, clean_text, normalize_version

DEFAULT_DOC_SEEDS: dict[str, list[str]] = {
    "1.4": [
        "https://docs.sqlalchemy.org/en/14/core/engines.html",
        "https://docs.sqlalchemy.org/en/14/orm/session_basics.html",
        "https://docs.sqlalchemy.org/en/14/changelog/migration_14.html",
        "https://docs.sqlalchemy.org/en/14/changelog/changelog_14.html",
    ],
    "2.0": [
        "https://docs.sqlalchemy.org/en/20/core/engines.html",
        "https://docs.sqlalchemy.org/en/20/orm/session_basics.html",
        "https://docs.sqlalchemy.org/en/20/changelog/migration_20.html",
        "https://docs.sqlalchemy.org/en/20/changelog/changelog_20.html",
    ],
}


def _strip_noise(soup: BeautifulSoup) -> None:
    """Remove navigation, scripts, styles, and sidebar elements in-place."""
    for tag_name in ("script", "style", "nav", "aside", "footer", "header"):
        for el in soup.find_all(tag_name):
            el.decompose()
    for selector in (".sphinxsidebar", ".related", ".headerlink", "#sidebar"):
        for el in soup.select(selector):
            el.decompose()


def extract_doc_content(html: str, url: str) -> tuple[str, str]:
    """Extract (title, cleaned_text) from a Sphinx/HTML documentation page."""
    soup = BeautifulSoup(html, "html.parser")
    _strip_noise(soup)

    title = ""
    if soup.title and soup.title.string:
        title = soup.title.string.strip()

    main: Tag | None = (
        soup.find("div", attrs={"role": "main"})
        or soup.find("main")
        or soup.find("article")
        or soup.body
    )
    if main is None:
        return title, ""

    # Preserve code block boundaries with newlines before extracting text.
    for pre in main.find_all("pre"):
        pre.insert_before("\n```\n")
        pre.insert_after("\n```\n")

    raw_text = main.get_text(separator="\n")
    return title, clean_text(raw_text)


def extract_same_prefix_links(html: str, base_url: str, allowed_prefix: str) -> list[str]:
    """Extract normalized HTTP links that stay under the allowed URL prefix."""
    soup = BeautifulSoup(html, "html.parser")
    links: list[str] = []
    seen: set[str] = set()

    for anchor in soup.find_all("a", href=True):
        href = str(anchor["href"]).split("#")[0].strip()
        if not href:
            continue
        absolute = urljoin(base_url, href)
        parsed = urlparse(absolute)
        clean_url = f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
        if clean_url.startswith(allowed_prefix) and clean_url.endswith(".html"):
            if clean_url not in seen:
                seen.add(clean_url)
                links.append(clean_url)
    return links


def infer_doc_source_type(url: str) -> SourceType:
    """Classify a documentation URL as changelog or general documentation."""
    lowered = url.lower()
    if "changelog" in lowered or "migration" in lowered:
        return SourceType.CHANGELOG
    return SourceType.DOCS


class DocsScraper:
    """Fetches and normalizes versioned SQLAlchemy documentation pages."""

    def __init__(
        self,
        http_client: httpx.Client | None = None,
        timeout: float = 20.0,
    ) -> None:
        self._owns_client = http_client is None
        self._client = http_client or httpx.Client(
            timeout=timeout,
            follow_redirects=True,
            headers={"User-Agent": "RepoDetective/0.1 (+https://github.com/sqlalchemy/sqlalchemy)"},
        )

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def __enter__(self) -> DocsScraper:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def scrape_version(
        self,
        version: str,
        seed_urls: list[str] | None = None,
        max_pages: int = 20,
        crawl_links: bool = False,
    ) -> list[RawDocument]:
        """Scrape documentation pages for a given SQLAlchemy version."""
        norm_version = normalize_version(version)
        urls = seed_urls or DEFAULT_DOC_SEEDS.get(norm_version, [])
        if not urls:
            return []

        version_slug = "14" if norm_version == "1.4" else "20" if norm_version == "2.0" else norm_version
        allowed_prefix = f"https://docs.sqlalchemy.org/en/{version_slug}/"

        queue: deque[str] = deque(urls)
        visited: set[str] = set()
        docs: list[RawDocument] = []

        while queue and len(docs) < max_pages:
            url = queue.popleft()
            if url in visited:
                continue
            visited.add(url)

            response = self._client.get(url)
            response.raise_for_status()

            title, text = extract_doc_content(response.text, url)
            if text:
                url_hash = hashlib.sha256(url.encode("utf-8")).hexdigest()[:12]
                docs.append(
                    RawDocument(
                        doc_id=f"sqlalchemy:{norm_version}:doc:{url_hash}",
                        project="sqlalchemy",
                        version=norm_version,
                        source_type=infer_doc_source_type(url),
                        source_url=url,
                        title=title,
                        content=text,
                        metadata={"url_path": urlparse(url).path},
                    )
                )

            if crawl_links:
                for link in extract_same_prefix_links(response.text, url, allowed_prefix):
                    if link not in visited:
                        queue.append(link)

        return docs

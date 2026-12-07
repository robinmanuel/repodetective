"""Neo4j database client wrapper with connectivity verification."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Iterator

from neo4j import Driver, GraphDatabase, Session

from repodetective.config import Settings, get_settings


class Neo4jClient:
    """Thin lifecycle and query wrapper around the official Neo4j Python driver."""

    def __init__(self, settings: Settings | None = None, driver: Driver | None = None) -> None:
        self._settings = settings or get_settings()
        self._driver = driver

    @property
    def driver(self) -> Driver:
        """Lazily initialize and return the Neo4j driver."""
        if self._driver is None:
            self._driver = GraphDatabase.driver(
                self._settings.neo4j_uri,
                auth=(self._settings.neo4j_user, self._settings.neo4j_password),
            )
        return self._driver

    def close(self) -> None:
        """Close the underlying Neo4j driver if initialized."""
        if self._driver is not None:
            self._driver.close()
            self._driver = None

    def __enter__(self) -> Neo4jClient:
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.close()

    @contextmanager
    def session(self) -> Iterator[Session]:
        """Yield a Neo4j session bound to the configured database."""
        with self.driver.session(database=self._settings.neo4j_database) as session:
            yield session

    def verify_connectivity(self) -> dict[str, Any]:
        """Verify Neo4j connectivity and return basic server health info."""
        self.driver.verify_connectivity()
        with self.session() as session:
            record = session.run("RETURN 1 AS ok").single()
            ok = bool(record and record["ok"] == 1)
        return {
            "connected": ok,
            "uri": self._settings.neo4j_uri,
            "database": self._settings.neo4j_database,
        }

    def execute_read(
        self, query: str, parameters: dict[str, Any] | None = None
    ) -> list[dict[str, Any]]:
        """Execute a read Cypher query and return rows as dictionaries."""
        with self.session() as session:
            result = session.run(query, parameters or {})
            return [record.data() for record in result]

    def execute_write(
        self, query: str, parameters: dict[str, Any] | None = None
    ) -> list[dict[str, Any]]:
        """Execute a write Cypher query and return rows as dictionaries."""
        with self.session() as session:
            result = session.run(query, parameters or {})
            return [record.data() for record in result]

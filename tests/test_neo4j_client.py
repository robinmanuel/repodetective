"""Tests for the Neo4j client wrapper."""

from unittest.mock import MagicMock

from repodetective.config import Settings
from repodetective.db.neo4j_client import Neo4jClient


def _make_mock_driver(records=None):
    mock_driver = MagicMock()
    mock_session = MagicMock()
    mock_driver.session.return_value.__enter__.return_value = mock_session
    if records is not None:
        mock_result = MagicMock()
        mock_result.single.return_value = records[0] if records else None
        mock_result.__iter__.return_value = iter(records)
        mock_session.run.return_value = mock_result
    return mock_driver, mock_session


def test_verify_connectivity_success():
    record = MagicMock()
    record.__getitem__.side_effect = lambda k: 1 if k == "ok" else None
    mock_driver, _ = _make_mock_driver(records=[record])

    settings = Settings(_env_file=None)
    with Neo4jClient(settings=settings, driver=mock_driver) as client:
        status = client.verify_connectivity()

    assert status["connected"] is True
    assert status["uri"] == "bolt://localhost:7687"
    assert status["database"] == "neo4j"
    mock_driver.verify_connectivity.assert_called_once()
    mock_driver.close.assert_called_once()


def test_execute_read_returns_dicts():
    row = MagicMock()
    row.data.return_value = {"name": "SQLAlchemy"}
    mock_driver, mock_session = _make_mock_driver(records=[row])

    settings = Settings(_env_file=None)
    client = Neo4jClient(settings=settings, driver=mock_driver)
    rows = client.execute_read("MATCH (p:Project) RETURN p.name AS name")

    assert rows == [{"name": "SQLAlchemy"}]
    mock_session.run.assert_called_once_with("MATCH (p:Project) RETURN p.name AS name", {})

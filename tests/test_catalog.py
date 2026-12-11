import sqlite3
import pytest
from orvexa.catalog import Catalog


def test_restart_and_scoped_drafts(tmp_path):
    path = tmp_path / "catalog.sqlite"
    c = Catalog(path)
    a, b = c.create_project("Research"), c.create_project("Development")
    x, y = c.create_session(a, "One"), c.create_session(b, "Two")
    exact = "  Hola — λ\n日本語  "
    c.save_draft(a, x, exact)
    c.select(x)
    c.rename_project(a, "Research renamed")
    c.rename_session(a, x, "One renamed")
    c = Catalog(path)
    assert c.selected() == x
    assert c.projects() == [(a, "Research renamed"), (b, "Development")]
    assert c.sessions(a) == [(x, "One renamed", exact)]
    assert c.sessions(b) == [(y, "Two", "")]
    with pytest.raises(ValueError):
        c.save_draft(b, x, "wrong owner")
    with pytest.raises(ValueError):
        c.rename_session(b, x, "wrong owner")
    assert c.sessions(a)[0][2] == exact


def test_invalid_and_foreign_ids(tmp_path):
    c = Catalog(tmp_path / "catalog.sqlite")
    with pytest.raises(ValueError):
        c.create_project(" ")
    with pytest.raises(sqlite3.IntegrityError):
        c.create_session("missing", "test")
    with pytest.raises(sqlite3.IntegrityError):
        c.select("missing")
    assert c.selected() is None


def test_unknown_schema(tmp_path):
    path = tmp_path / "catalog.sqlite"
    c = Catalog(path)
    db = sqlite3.connect(path)
    db.execute("PRAGMA user_version=999")
    db.close()
    with pytest.raises(ValueError, match="unsupported"):
        Catalog(path)

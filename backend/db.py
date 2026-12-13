"""Stockage SQLite des analyses et des resultats par module."""
import sqlite3
from contextlib import closing
from datetime import UTC, datetime

from backend.schemas import ModuleResult

DEFAULT_DB = "codeliedetector.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS analyses(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL,
    requirement TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS module_results(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    analysis_id INTEGER NOT NULL REFERENCES analyses(id) ON DELETE CASCADE,
    module TEXT NOT NULL,
    status TEXT NOT NULL,
    data TEXT NOT NULL
);
"""


def _connect(path):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(path=DEFAULT_DB):
    """Cree les tables SQLite si elles n'existent pas."""
    with closing(_connect(path)) as conn, conn:
        conn.executescript(SCHEMA)


def create_analysis(code, requirement="", path=DEFAULT_DB):
    """Enregistre une nouvelle analyse (statut CREATED) et retourne son identifiant."""
    now = datetime.now(UTC).isoformat()
    with closing(_connect(path)) as conn, conn:
        cur = conn.execute(
            "INSERT INTO analyses(code, requirement, status, created_at) VALUES (?,?,?,?)",
            (code, requirement, "CREATED", now))
        return cur.lastrowid


def set_status(analysis_id, status, path=DEFAULT_DB):
    """Met a jour le statut d'une analyse (CREATED, RUNNING, DONE)."""
    with closing(_connect(path)) as conn, conn:
        conn.execute("UPDATE analyses SET status=? WHERE id=?", (status, analysis_id))


def get_analysis(analysis_id, path=DEFAULT_DB):
    """Retourne une analyse sous forme de dictionnaire, ou None si elle n'existe pas."""
    with closing(_connect(path)) as conn:
        row = conn.execute("SELECT * FROM analyses WHERE id=?", (analysis_id,)).fetchone()
        return dict(row) if row else None


def save_module_result(analysis_id, result, path=DEFAULT_DB):
    """Enregistre le resultat d'un module (JSON) pour une analyse."""
    with closing(_connect(path)) as conn, conn:
        conn.execute(
            "INSERT INTO module_results(analysis_id, module, status, data) VALUES (?,?,?,?)",
            (analysis_id, result.module, result.status.value, result.model_dump_json()))


def get_module_results(analysis_id, path=DEFAULT_DB):
    """Retourne les resultats des modules d'une analyse, dans l'ordre d'enregistrement."""
    with closing(_connect(path)) as conn:
        rows = conn.execute(
            "SELECT data FROM module_results WHERE analysis_id=? ORDER BY id",
            (analysis_id,)).fetchall()
        return [ModuleResult.model_validate_json(r["data"]) for r in rows]


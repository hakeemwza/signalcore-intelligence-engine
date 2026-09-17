"""SQLite-backed persistence for canonical Signal records (Task 21).

Uses only the standard-library `sqlite3` module -- no ORM, no external
dependency. Stores enough canonical fields to query without deserializing
the full JSON, plus the complete validated Signal JSON itself as the
source of truth for that record.

This module does NOT perform deduplication itself -- see
app.persistence.dedup.insert_if_new, which composes this store with
app.persistence.fingerprint. SignalStore's own `insert_signal` will raise
on a fingerprint collision (enforced by a UNIQUE constraint) rather than
silently overwriting, so accidental double-inserts fail loudly.
"""

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

_SCHEMA = """
CREATE TABLE IF NOT EXISTS signals (
    signal_id       TEXT PRIMARY KEY,
    fingerprint     TEXT NOT NULL UNIQUE,
    source_url      TEXT NOT NULL,
    source_platform TEXT NOT NULL,
    title           TEXT NOT NULL,
    published_at    TEXT,
    ingested_at     TEXT,
    signal_json     TEXT NOT NULL,
    stored_at       TEXT NOT NULL,
    updated_at      TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_signals_fingerprint ON signals(fingerprint);
CREATE INDEX IF NOT EXISTS idx_signals_stored_at ON signals(stored_at);
"""


class DuplicateFingerprintError(Exception):
    """Raised by insert_signal() if the fingerprint already exists.
    Callers wanting dedup-with-lookup behavior should use
    app.persistence.dedup.insert_if_new instead of catching this directly."""


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _row_to_record(row: sqlite3.Row) -> Dict[str, Any]:
    return {
        "signal_id": row["signal_id"],
        "fingerprint": row["fingerprint"],
        "source_url": row["source_url"],
        "source_platform": row["source_platform"],
        "title": row["title"],
        "published_at": row["published_at"],
        "ingested_at": row["ingested_at"],
        "signal": json.loads(row["signal_json"]),
        "stored_at": row["stored_at"],
        "updated_at": row["updated_at"],
    }


class SignalStore:
    """A small, direct sqlite3 wrapper. No ORM."""

    def __init__(self, db_path: Union[str, Path]):
        self.db_path = str(db_path)
        self._conn = sqlite3.connect(self.db_path)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(_SCHEMA)
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "SignalStore":
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self.close()

    def insert_signal(self, signal: Dict[str, Any], fingerprint: str) -> Dict[str, Any]:
        """Insert a validated Signal dict. Raises DuplicateFingerprintError
        if the fingerprint already exists -- this method never silently
        overwrites or mutates an existing record."""
        now = _now_iso()
        try:
            self._conn.execute(
                """
                INSERT INTO signals (
                    signal_id, fingerprint, source_url, source_platform,
                    title, published_at, ingested_at, signal_json, stored_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    signal["signal_id"],
                    fingerprint,
                    signal["source"]["url"],
                    signal["source"]["platform"],
                    signal["content"]["title"],
                    signal.get("timestamps", {}).get("created_at"),
                    signal.get("timestamps", {}).get("ingested_at"),
                    json.dumps(signal),
                    now,
                    now,
                ),
            )
            self._conn.commit()
        except sqlite3.IntegrityError as exc:
            raise DuplicateFingerprintError(
                f"A signal with fingerprint '{fingerprint}' already exists."
            ) from exc

        return self.get_by_signal_id(signal["signal_id"])

    def get_by_signal_id(self, signal_id: str) -> Optional[Dict[str, Any]]:
        row = self._conn.execute(
            "SELECT * FROM signals WHERE signal_id = ?", (signal_id,)
        ).fetchone()
        return _row_to_record(row) if row else None

    def get_by_fingerprint(self, fingerprint: str) -> Optional[Dict[str, Any]]:
        row = self._conn.execute(
            "SELECT * FROM signals WHERE fingerprint = ?", (fingerprint,)
        ).fetchone()
        return _row_to_record(row) if row else None

    def list_recent(self, limit: int = 20) -> List[Dict[str, Any]]:
        """Recent signals ordered by STORAGE time (stored_at) -- when this
        record was written to the database. For ordering by the signal's
        own PUBLICATION time instead, see list_recent_by_published_at()."""
        rows = self._conn.execute(
            "SELECT * FROM signals ORDER BY stored_at DESC LIMIT ?", (limit,)
        ).fetchall()
        return [_row_to_record(row) for row in rows]

    def count(self) -> int:
        return self._conn.execute("SELECT COUNT(*) AS c FROM signals").fetchone()["c"]

    # -- Temporal queries (Task 22) -----------------------------------
    #
    # All of these operate on the `published_at` column, populated from
    # the signal's own timestamps.created_at (the source's publication
    # time), NOT stored_at/ingested_at (when Signalcore recorded it).
    # Timestamps are assumed to be normalized ISO 8601 UTC strings with a
    # 'Z' suffix (e.g. "2026-08-07T00:00:00Z"), consistent with every
    # timestamp already produced elsewhere in this repository -- this
    # format sorts and compares correctly as plain text, so no date
    # parsing is needed at the SQL level. Signals with a NULL published_at
    # are excluded from all of the range/ordering queries below (there is
    # nothing to compare), but remain retrievable via get_by_signal_id/
    # get_by_fingerprint/list_recent.

    def get_published_after(self, timestamp: str, limit: int = 100) -> List[Dict[str, Any]]:
        """Signals with published_at strictly after `timestamp`."""
        rows = self._conn.execute(
            "SELECT * FROM signals WHERE published_at IS NOT NULL AND published_at > ? "
            "ORDER BY published_at ASC LIMIT ?",
            (timestamp, limit),
        ).fetchall()
        return [_row_to_record(row) for row in rows]

    def get_published_before(self, timestamp: str, limit: int = 100) -> List[Dict[str, Any]]:
        """Signals with published_at strictly before `timestamp`."""
        rows = self._conn.execute(
            "SELECT * FROM signals WHERE published_at IS NOT NULL AND published_at < ? "
            "ORDER BY published_at DESC LIMIT ?",
            (timestamp, limit),
        ).fetchall()
        return [_row_to_record(row) for row in rows]

    def get_published_between(self, start: str, end: str, limit: int = 100) -> List[Dict[str, Any]]:
        """Signals with published_at in the inclusive range [start, end]."""
        rows = self._conn.execute(
            "SELECT * FROM signals WHERE published_at IS NOT NULL "
            "AND published_at >= ? AND published_at <= ? "
            "ORDER BY published_at ASC LIMIT ?",
            (start, end, limit),
        ).fetchall()
        return [_row_to_record(row) for row in rows]

    def get_by_source_platform(self, platform: str, limit: int = 100) -> List[Dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT * FROM signals WHERE source_platform = ? ORDER BY published_at DESC LIMIT ?",
            (platform, limit),
        ).fetchall()
        return [_row_to_record(row) for row in rows]

    def get_by_source_url(self, url: str, limit: int = 100) -> List[Dict[str, Any]]:
        from app.persistence.fingerprint import normalize_url

        normalized = normalize_url(url)
        rows = self._conn.execute(
            "SELECT * FROM signals WHERE lower(rtrim(source_url, '/')) = ? "
            "ORDER BY published_at DESC LIMIT ?",
            (normalized, limit),
        ).fetchall()
        return [_row_to_record(row) for row in rows]

    def list_recent_by_published_at(self, limit: int = 20) -> List[Dict[str, Any]]:
        """Recent signals ordered by PUBLICATION time (published_at), not
        storage time -- distinct from list_recent() above."""
        rows = self._conn.execute(
            "SELECT * FROM signals WHERE published_at IS NOT NULL "
            "ORDER BY published_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [_row_to_record(row) for row in rows]

    # -- Content/entity retrieval primitives (Task 22) -----------------
    #
    # sector, geography.country, and technology are optional fields that
    # live only inside the stored signal_json (there are no dedicated
    # columns for them). Per this task's explicit instruction to prefer
    # correctness over premature optimization, these are implemented by
    # retrieving candidate rows and filtering in Python against the
    # deserialized signal, rather than relying on SQLite's JSON1 extension
    # being present in every deployment target -- see
    # docs/persistence-and-scoring.md for the reasoning.

    def _all_records(self) -> List[Dict[str, Any]]:
        rows = self._conn.execute("SELECT * FROM signals").fetchall()
        return [_row_to_record(row) for row in rows]

    def get_by_sector(self, sector: str) -> List[Dict[str, Any]]:
        return [r for r in self._all_records() if r["signal"].get("sector") == sector]

    def get_by_country(self, country: str) -> List[Dict[str, Any]]:
        return [
            r for r in self._all_records()
            if r["signal"].get("geography", {}).get("country") == country
        ]

    def get_by_technology(self, technology: str) -> List[Dict[str, Any]]:
        """Matches either the signal's own `technology` field or an entry
        in metadata.tags (both are free-text in signal.schema.json; this
        does exact, case-sensitive matching against either)."""
        matches = []
        for r in self._all_records():
            signal = r["signal"]
            if signal.get("technology") == technology:
                matches.append(r)
                continue
            if technology in signal.get("metadata", {}).get("tags", []):
                matches.append(r)
        return matches

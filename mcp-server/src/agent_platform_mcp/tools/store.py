"""Local SQLite event storage with explicit metadata-only contracts."""

from __future__ import annotations

import json
import os
import sqlite3
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from agent_platform_mcp import config, events
from agent_platform_mcp.tools import pricing, projects
from agent_platform_mcp.tools.stdout_artifacts import _mask


class StoreError(RuntimeError):
    pass


ATTRIBUTION_SOURCE = "native-session-attribution"  # usage_attribution.SOURCE (that module imports this one)


PAYLOAD_FIELDS = {
    "run_started": {"selection", "workspace", "skill_versions_source", "source_session_id", "price_snapshot", "trace_id", "span_id",
                    "point", "session_workspace"},
    "run_ended": {"outcome", "reason", "duration_sec"},
    "handoff": {"from_agent", "to_agent", "purpose", "passed", "artifact_status", "verification_status", "policy_status"},
    "verification": {"profile_id", "status", "exit_code", "duration_sec", "code_fingerprint"},
    "usage": set(events.Usage.__dataclass_fields__),
    "review_result": set(events.ReviewResult.__dataclass_fields__),
}
SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
 run_id TEXT PRIMARY KEY, event_json TEXT NOT NULL, project_id TEXT, task_id TEXT NOT NULL,
 started_at TEXT NOT NULL, ended_at TEXT, outcome TEXT);
CREATE TABLE IF NOT EXISTS events (
 event_id TEXT PRIMARY KEY, run_id TEXT NOT NULL REFERENCES runs(run_id) ON DELETE CASCADE,
 event_type TEXT NOT NULL, ts TEXT NOT NULL, event_json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS usage (
 run_id TEXT PRIMARY KEY REFERENCES runs(run_id) ON DELETE CASCADE, payload_json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS review_results (
 decision_id TEXT PRIMARY KEY, project_id TEXT, task_id TEXT NOT NULL, role TEXT NOT NULL,
 review_cycle_id TEXT NOT NULL, attempt INTEGER NOT NULL, payload_json TEXT NOT NULL, ts TEXT NOT NULL,
 UNIQUE(review_cycle_id, role, attempt));
CREATE INDEX IF NOT EXISTS runs_project ON runs(project_id, started_at);
"""
# user_version 8 (DBA F-12): the FK cascade of `state prune` and the per-run event reads (llm_view, close-stale)
# search this index instead of scanning every event. Rolling back to code that knows only version 7 needs both
# `DROP INDEX events_run; PRAGMA user_version=7;` (ADR-015); dropping only the index on a version 8 DB is
# repaired the next time a writer opens it (DBA F-15).
EVENTS_INDEX = "CREATE INDEX IF NOT EXISTS events_run ON events(run_id, ts);"
# Frozen DDL of removed features (refactor/remove-unused-features). The migrations below still create these
# tables so a fresh DB matches an existing one and user_version stays 8; nothing writes to them any more.
# Never edit the text: it must stay byte-identical to what earlier versions executed.
LEGACY_EVIDENCE_SCHEMA = """
CREATE TABLE evidence (
 id TEXT PRIMARY KEY, project_id TEXT, task_id TEXT NOT NULL, workspace TEXT NOT NULL,
 ac_id TEXT NOT NULL, verify_run_id TEXT REFERENCES runs(run_id), profile_id TEXT,
 status TEXT NOT NULL, code_fingerprint TEXT NOT NULL, criteria_hash TEXT NOT NULL, ts TEXT NOT NULL,
 profile_hash TEXT);
CREATE INDEX evidence_task ON evidence(workspace, task_id, ac_id);
"""
LEGACY_ACTIONS_SCHEMA = """
CREATE TABLE actions (
 action_id TEXT PRIMARY KEY, run_id TEXT NOT NULL REFERENCES runs(run_id),
 kind TEXT NOT NULL, idempotency_key TEXT NOT NULL UNIQUE, status TEXT NOT NULL,
 ts TEXT NOT NULL, target_json TEXT NOT NULL, confirmed_by TEXT, ref TEXT);
"""
LEGACY_CONTINUATIONS_SCHEMA = """
CREATE TABLE continuations (
 parent_run_id TEXT PRIMARY KEY REFERENCES runs(run_id),
 child_run_id TEXT NOT NULL UNIQUE REFERENCES runs(run_id));
"""
LEGACY_FEEDBACK_SCHEMA = '''CREATE TABLE feedback (
 id TEXT PRIMARY KEY, workspace TEXT NOT NULL, project_id TEXT,
 source_kind TEXT NOT NULL, source_id TEXT, backend TEXT, kind TEXT NOT NULL,
 summary_hash TEXT NOT NULL, created_at REAL NOT NULL);
 CREATE INDEX feedback_workspace ON feedback(workspace,created_at);'''
LEGACY_IMPROVEMENTS_SCHEMA = 'CREATE TABLE improvements (id TEXT PRIMARY KEY, workspace TEXT NOT NULL, payload_json TEXT NOT NULL);'


def terminal_state(outcome: str | None) -> str:
    """The recovery state of a run without a run_control row: `abandoned` (state close-stale) is `cancelled` (REVIEW N-10)."""
    return "cancelled" if outcome == "abandoned" else outcome or "running"


def _json(value) -> str:
    return json.dumps(value, sort_keys=True, allow_nan=False)


def _timestamp(value: str) -> str:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise ValueError("timestamp requires timezone")
    return parsed.astimezone(timezone.utc).isoformat()


class Store:
    def __init__(self, path: Path):
        self.path = path
        self.connection = None
        try:
            projects._safe_storage(path)
            if path.suffix != ".db":
                raise ValueError("state storage requires a .db path")
            path.parent.mkdir(parents=True, exist_ok=True)
            for suffix in ("-journal", "-wal", "-shm"):
                projects._safe_storage(Path(str(path) + suffix))
            fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
            os.close(fd)
            self.connection = sqlite3.connect(path, timeout=5)
            self.connection.row_factory = sqlite3.Row
            self.connection.execute("PRAGMA foreign_keys=ON")
            version = self.connection.execute("PRAGMA user_version").fetchone()[0]
            if version not in range(SCHEMA_VERSION + 1):
                raise ValueError("unsupported state schema version")
            if version == 0:
                self.connection.executescript("BEGIN IMMEDIATE;" + SCHEMA + "PRAGMA user_version=1;COMMIT;")
            if version in (0, 1):
                self.connection.executescript("BEGIN IMMEDIATE;" + LEGACY_EVIDENCE_SCHEMA + "PRAGMA user_version=2;COMMIT;")
            if version in (0, 1, 2):
                from agent_platform_mcp.tools.recovery import SCHEMA as RECOVERY_SCHEMA
                self.connection.executescript("BEGIN IMMEDIATE;" + RECOVERY_SCHEMA + "PRAGMA user_version=3;COMMIT;")
            if version in (0, 1, 2, 3):
                self.connection.executescript("BEGIN IMMEDIATE;" + LEGACY_ACTIONS_SCHEMA + "PRAGMA user_version=4;COMMIT;")
            if version in (0, 1, 2, 3, 4):
                self.connection.executescript("BEGIN IMMEDIATE;" + LEGACY_CONTINUATIONS_SCHEMA + "PRAGMA user_version=5;COMMIT;")
            if version in (0, 1, 2, 3, 4, 5):
                self.connection.executescript("BEGIN IMMEDIATE;" + LEGACY_FEEDBACK_SCHEMA + "PRAGMA user_version=6;COMMIT;")
            if version in (0, 1, 2, 3, 4, 5, 6):
                self.connection.executescript("BEGIN IMMEDIATE;" + LEGACY_IMPROVEMENTS_SCHEMA + "PRAGMA user_version=7;COMMIT;")
            if version in (0, 1, 2, 3, 4, 5, 6, 7):
                self.connection.executescript("BEGIN IMMEDIATE;" + EVENTS_INDEX + "PRAGMA user_version=8;COMMIT;")
            elif not self.connection.execute("SELECT 1 FROM sqlite_master WHERE type='index' AND name='events_run'").fetchone():
                # A version 8 DB that lost only its index (a partial rollback, DBA F-15). Checked first: the DDL
                # takes the write lock even when the index exists.
                self.connection.executescript("BEGIN IMMEDIATE;" + EVENTS_INDEX + "COMMIT;")
        except (OSError, sqlite3.Error, ValueError) as exc:
            self.close()
            raise StoreError(f"state storage unavailable: {type(exc).__name__}") from exc

    def close(self):
        if self.connection is not None:
            self.connection.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def record_event(self, event: events.RunEvent) -> bool:
        encoded = self._checked(event)
        try:
            with self.connection:
                self.connection.execute("BEGIN IMMEDIATE")
                return self.apply_event(event, encoded)
        except sqlite3.IntegrityError as exc:
            raise ValueError("conflicting event or run identity") from exc
        except sqlite3.Error as exc:
            raise StoreError("event storage failed") from exc

    def _checked(self, event: events.RunEvent) -> str:
        errors = events.validate(event)
        if errors:
            raise ValueError("; ".join(errors))
        if set(event.payload) - PAYLOAD_FIELDS[event.event_type]:
            raise ValueError("event payload contains unsupported or raw fields")
        if 'selection' in event.payload:
            from agent_platform_mcp.tools.routing import validate_selection
            validate_selection(event.payload['selection'])
            if event.payload['selection']['cli'] != event.backend or event.payload['selection']['model'] != event.model:
                raise ValueError('selection differs from run backend/model')
        if event.event_type == "run_started" and event.payload.get("price_snapshot") is not None:
            pricing.validate_snapshot(event.payload["price_snapshot"])
            if event.payload["price_snapshot"]["model"] != event.model:
                raise ValueError("price snapshot model differs from run")
        if any(isinstance(value, str) and len(value) > 1024 for value in event.payload.values()):
            raise ValueError("event metadata string too long")
        # `abandoned` is only written by `state close-stale` for an open run that lost its `state end` (DBA F-7).
        if event.event_type == "run_ended" and event.payload.get("outcome") not in {"completed", "failed", "interrupted", "cancelled", "abandoned"}:
            raise ValueError("invalid run outcome")
        encoded = _json(asdict(event))
        if _mask(encoded) != encoded:
            raise ValueError("suspected secret in event metadata")
        return encoded

    def apply_event(self, event: events.RunEvent, encoded: str | None = None) -> bool:
        """The write of record_event inside the caller's open write transaction (state close-stale, REVIEW N-11)."""
        encoded = encoded or self._checked(event)
        existing = self.connection.execute("SELECT event_json FROM events WHERE event_id=?", (event.event_id,)).fetchone()
        if existing:
            if existing[0] != encoded:
                raise ValueError("event id reused with different content")
            return False
        if event.event_type == "run_started":
            self.connection.execute("INSERT INTO runs(run_id,event_json,project_id,task_id,started_at) VALUES(?,?,?,?,?)",
                                    (event.run_id, encoded, event.project_id, event.task_id, _timestamp(event.ts)))
        else:
            run = self.run(event.run_id)
            for key in ("project_id", "task_id", "role", "backend", "model"):
                if run[key] != getattr(event, key):
                    raise ValueError(f"event {key} differs from run")
            if event.event_type == "run_ended":
                if run["ended_at"]:
                    raise ValueError("run is already ended")
                if _timestamp(event.ts) < run["ts"]:
                    raise ValueError("run end precedes start")
                self.connection.execute("UPDATE runs SET ended_at=?,outcome=? WHERE run_id=?",
                                        (_timestamp(event.ts), event.payload["outcome"], event.run_id))
                control = "cancelled" if event.payload["outcome"] == "abandoned" else event.payload["outcome"]  # a terminal recovery state
                # The recovery reason changes only with the state: an end that leaves it as it was (`waiting` on a
                # completed end, or already the end's state) keeps the reason its transition recorded (REVIEW N-17).
                # SET expressions read the row before the update, so `state` here is the old state.
                self.connection.execute("UPDATE run_control SET state=CASE WHEN state='waiting' AND ?='completed' THEN state ELSE ? END,"
                                        "heartbeat_at=?,reason=CASE WHEN (state='waiting' AND ?='completed') OR state=? THEN reason "
                                        "ELSE ? END WHERE run_id=?",
                                        (event.payload["outcome"], control, _timestamp(event.ts),
                                         event.payload["outcome"], control, event.payload.get("reason"), event.run_id))
            elif event.event_type == "usage":
                self._usage(event.run_id, events.Usage(**event.payload))
            elif event.event_type == "review_result":
                self._review(events.ReviewResult(**event.payload), event.project_id, event.task_id, event.ts)
        self.connection.execute("INSERT INTO events VALUES(?,?,?,?,?)",
                                (event.event_id, event.run_id, event.event_type, _timestamp(event.ts), encoded))
        return True

    def _usage(self, run_id: str, usage: events.Usage):
        errors = events.validate_usage(usage)
        if errors:
            raise ValueError("; ".join(errors))
        if usage.source.startswith("codex-json:"):
            for row in self.connection.execute("SELECT run_id,payload_json FROM usage WHERE run_id<>?", (run_id,)):
                if json.loads(row[1])["source"] == usage.source:
                    raise ValueError("native source event is already attributed to another run")
        existing = self.connection.execute("SELECT payload_json FROM usage WHERE run_id=?", (run_id,)).fetchone()
        if existing:
            previous = json.loads(existing[0])
            rank = {"unavailable": 0, "partial": 1, "full": 2}
            # A native-session attribution is derived: a measured snapshot (state import) replaces it,
            # and attributed_usage never writes over that snapshot again (REVIEW L-4).
            derived = previous["source"] == ATTRIBUTION_SOURCE and usage.completeness != "unavailable"
            if not derived and rank[usage.completeness] < rank[previous["completeness"]]:
                return
            counts = ("input_tokens", "output_tokens", "cache_read_tokens", "cache_write_tokens")
            if not derived and any(previous[key] is not None and previous[key] != getattr(usage, key) for key in counts):
                raise ValueError("usage snapshot already recorded; conflicting source/counts")
        self.connection.execute("INSERT OR REPLACE INTO usage VALUES(?,?)", (run_id, _json(asdict(usage))))

    def record_usage(self, run_id: str, usage: events.Usage):
        self.run(run_id)
        try:
            with self.connection:
                self.connection.execute("BEGIN IMMEDIATE")
                self._usage(run_id, usage)
        except sqlite3.Error as exc:
            raise StoreError("usage storage failed") from exc

    def attributed_usage(self, usages: dict[str, events.Usage]) -> list[str]:
        """Native-session attribution (usage_attribution.SOURCE) replaces only the start placeholder or an
        earlier attribution, so its sum can shrink or grow on re-collection. Other recorded usage is kept.
        All runs of one transcript are written in one transaction (DBA F-3); returns the ids of the runs changed."""
        encoded = {}
        for run_id, usage in usages.items():
            errors = events.validate_usage(usage)
            if errors:
                raise ValueError("; ".join(errors))
            encoded[run_id] = _json(asdict(usage))
        if not encoded:
            return []
        changed = []
        try:
            with self.connection:
                self.connection.execute("BEGIN IMMEDIATE")
                for run_id, value in sorted(encoded.items()):
                    existing = self.connection.execute("SELECT payload_json FROM usage WHERE run_id=?", (run_id,)).fetchone()
                    previous = json.loads(existing[0]) if existing else None
                    if previous is not None and previous["completeness"] != "unavailable" and previous["source"] != ATTRIBUTION_SOURCE:
                        continue
                    if existing and existing[0] == value:
                        continue
                    self.connection.execute("INSERT OR REPLACE INTO usage VALUES(?,?)", (run_id, value))
                    changed.append(run_id)
            return changed
        except sqlite3.IntegrityError as exc:
            raise ValueError("unknown run id") from exc
        except sqlite3.Error as exc:
            raise StoreError("usage storage failed") from exc

    def _review(self, result: events.ReviewResult, project_id: str | None, task_id: str, ts: str) -> bool:
        errors = events.validate_review(result)
        if errors:
            raise ValueError("; ".join(errors))
        encoded = _json(asdict(result))
        if _mask(encoded) != encoded:
            raise ValueError("suspected secret in review metadata")
        old = self.connection.execute("SELECT * FROM review_results WHERE decision_id=?", (result.decision_id,)).fetchone()
        if old:
            if old["payload_json"] != encoded or old["project_id"] != project_id or old["task_id"] != task_id:
                raise ValueError("decision id reused with different content")
            return False
        self.connection.execute("INSERT INTO review_results VALUES(?,?,?,?,?,?,?,?)",
                                (result.decision_id, project_id, task_id, result.role, result.review_cycle_id,
                                 result.attempt, encoded, _timestamp(ts)))
        return True

    def record_review(self, result: events.ReviewResult, project_id: str | None, task_id: str) -> bool:
        if result.run_id:
            run = self.run(result.run_id)
            if (run["project_id"], run["task_id"], run["role"]) != (project_id, task_id, result.role):
                raise ValueError("review context differs from run")
        try:
            with self.connection:
                self.connection.execute("BEGIN IMMEDIATE")
                return self._review(result, project_id, task_id, datetime.now(timezone.utc).isoformat())
        except sqlite3.IntegrityError as exc:
            raise ValueError("review attempt already has a decision") from exc
        except sqlite3.Error as exc:
            raise StoreError("review storage failed") from exc

    def run(self, run_id: str) -> dict:
        row = self.connection.execute("SELECT * FROM runs WHERE run_id=?", (run_id,)).fetchone()
        if row is None:
            raise ValueError("unknown run id")
        control = self.connection.execute("SELECT state,heartbeat_at,reason FROM run_control WHERE run_id=?", (run_id,)).fetchone()
        return {**json.loads(row["event_json"]), "ts": row["started_at"], "ended_at": row["ended_at"], "outcome": row["outcome"],
                "state": control["state"] if control else terminal_state(row["outcome"]),
                "control": dict(control) if control else None}

    def runs(self, project_id: str | None = None, since: str | None = None) -> list[dict]:
        since = _timestamp(since) if since else None
        rows = self.connection.execute("SELECT run_id FROM runs WHERE (? IS NULL OR project_id=?) AND (? IS NULL OR started_at>=?) ORDER BY started_at,run_id",
                                       (project_id, project_id, since, since))
        return [self.run(row[0]) for row in rows.fetchall()]


def default_path() -> Path:
    """The state DB path without opening it (lock files and sibling DBs live next to it)."""
    return Path(os.environ.get("AGENT_PLATFORM_STATE_DB", config.ROOT / ".local/state.db")).absolute()


def open(path: str | Path | None = None) -> Store:
    return Store(Path(path).absolute() if path else default_path())


SCHEMA_VERSION = 8  # the user_version Store migrates to
# Read-only readers need every table, not the index: 7 differs from 8 only by events_run, so a report still
# reads a DB no writer has migrated yet. Older versions lack tables and stay "not current".
READABLE_VERSIONS = (7, SCHEMA_VERSION)


def open_readonly(path: str | Path | None = None) -> tuple[sqlite3.Connection | None, str | None]:
    """Read-only (`mode=ro`) connection to an existing current-schema DB, else (None, reason).

    Never creates, migrates or write-locks the file; the caller closes the connection."""
    target = Path(path).absolute() if path else default_path()
    try:
        projects._safe_storage(target)
        if target.suffix != ".db" or not target.is_file():
            return None, "no state db"
        connection = sqlite3.connect(f"{target.as_uri()}?mode=ro", uri=True, timeout=5)
    except (OSError, sqlite3.Error, ValueError) as exc:
        raise StoreError(f"state storage unavailable: {type(exc).__name__}") from exc
    try:
        if connection.execute("PRAGMA user_version").fetchone()[0] not in READABLE_VERSIONS:
            connection.close()
            return None, "state schema not current"
    except sqlite3.Error as exc:
        connection.close()
        raise StoreError(f"state storage unavailable: {type(exc).__name__}") from exc
    return connection, None

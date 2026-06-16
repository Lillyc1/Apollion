"""Persistent SQLite-backed memory store — the foundation of Lyanna's memory."""
from __future__ import annotations
import json
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

from ..core.types import Memory, MemoryType


class MemoryStore:
    """Low-level storage engine. All memory types build on top of this."""

    def __init__(self, db_path: str):
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self._init_schema()

    def _init_schema(self):
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS memories (
                id            TEXT PRIMARY KEY,
                type          TEXT NOT NULL,
                content       TEXT NOT NULL,
                tags          TEXT NOT NULL DEFAULT '[]',
                salience      REAL NOT NULL DEFAULT 1.0,
                emotional_weight REAL NOT NULL DEFAULT 0.0,
                created_at    TEXT NOT NULL,
                last_accessed TEXT NOT NULL,
                access_count  INTEGER NOT NULL DEFAULT 0,
                source        TEXT NOT NULL DEFAULT '',
                metadata      TEXT NOT NULL DEFAULT '{}',
                linked_ids    TEXT NOT NULL DEFAULT '[]',
                pinned        INTEGER NOT NULL DEFAULT 0
            );

            CREATE INDEX IF NOT EXISTS idx_mem_type     ON memories(type);
            CREATE INDEX IF NOT EXISTS idx_mem_salience ON memories(salience DESC);
            CREATE INDEX IF NOT EXISTS idx_mem_created  ON memories(created_at DESC);

            CREATE TABLE IF NOT EXISTS consolidations (
                id              TEXT PRIMARY KEY,
                performed_at    TEXT NOT NULL,
                processed_count INTEGER NOT NULL,
                insights_count  INTEGER NOT NULL,
                summary         TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS performance_log (
                id              TEXT PRIMARY KEY,
                goal_id         TEXT NOT NULL,
                attempt_number  INTEGER NOT NULL,
                success         INTEGER NOT NULL,
                quality_score   REAL NOT NULL,
                efficiency      REAL NOT NULL,
                creativity      REAL NOT NULL,
                timestamp       TEXT NOT NULL,
                notes           TEXT NOT NULL DEFAULT ''
            );
        """)
        self.conn.commit()

    # ── CRUD ─────────────────────────────────────────────────────────────────

    def save(self, memory: Memory) -> Memory:
        self.conn.execute("""
            INSERT OR REPLACE INTO memories
            (id, type, content, tags, salience, emotional_weight,
             created_at, last_accessed, access_count, source,
             metadata, linked_ids, pinned)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (
            memory.id,
            memory.type.value,
            memory.content,
            json.dumps(memory.tags),
            memory.salience,
            memory.emotional_weight,
            memory.created_at.isoformat(),
            memory.last_accessed.isoformat(),
            memory.access_count,
            memory.source,
            json.dumps(memory.metadata),
            json.dumps(memory.linked_ids),
            int(memory.pinned),
        ))
        self.conn.commit()
        return memory

    def get(self, memory_id: str) -> Optional[Memory]:
        row = self.conn.execute(
            "SELECT * FROM memories WHERE id = ?", (memory_id,)
        ).fetchone()
        return self._row_to_memory(row) if row else None

    def delete(self, memory_id: str):
        self.conn.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
        self.conn.commit()

    # ── Search ───────────────────────────────────────────────────────────────

    def search(
        self,
        query: str,
        memory_type: Optional[MemoryType] = None,
        limit: int = 15,
        min_salience: float = 0.0,
    ) -> list[Memory]:
        """Keyword-based relevance search with salience weighting."""
        keywords = [k.lower() for k in query.split() if len(k) > 2]

        sql = "SELECT * FROM memories WHERE salience >= ?"
        params: list = [min_salience]

        if memory_type:
            sql += " AND type = ?"
            params.append(memory_type.value)

        if keywords:
            clauses = []
            for kw in keywords:
                clauses.append("(LOWER(content) LIKE ? OR LOWER(tags) LIKE ?)")
                params += [f"%{kw}%", f"%{kw}%"]
            sql += " AND (" + " OR ".join(clauses) + ")"

        sql += " ORDER BY salience DESC, access_count DESC LIMIT ?"
        params.append(limit)

        rows = self.conn.execute(sql, params).fetchall()
        memories = [self._row_to_memory(r) for r in rows]

        for m in memories:
            self._touch(m.id)

        return memories

    def get_recent(
        self, n: int = 20, memory_type: Optional[MemoryType] = None
    ) -> list[Memory]:
        sql = "SELECT * FROM memories"
        params: list = []
        if memory_type:
            sql += " WHERE type = ?"
            params.append(memory_type.value)
        sql += " ORDER BY created_at DESC LIMIT ?"
        params.append(n)
        return [self._row_to_memory(r) for r in self.conn.execute(sql, params).fetchall()]

    def get_by_type(self, memory_type: MemoryType) -> list[Memory]:
        rows = self.conn.execute(
            "SELECT * FROM memories WHERE type = ? ORDER BY salience DESC",
            (memory_type.value,),
        ).fetchall()
        return [self._row_to_memory(r) for r in rows]

    def count(self, memory_type: Optional[MemoryType] = None) -> int:
        if memory_type:
            return self.conn.execute(
                "SELECT COUNT(*) FROM memories WHERE type = ?",
                (memory_type.value,),
            ).fetchone()[0]
        return self.conn.execute("SELECT COUNT(*) FROM memories").fetchone()[0]

    # ── Salience management ───────────────────────────────────────────────────

    def decay_all(self, factor: float = 0.997):
        """Apply time-decay to non-pinned memories."""
        self.conn.execute(
            "UPDATE memories SET salience = MAX(0.01, salience * ?) WHERE pinned = 0",
            (factor,),
        )
        self.conn.commit()

    def boost(self, memory_id: str, amount: float = 0.05):
        self.conn.execute(
            "UPDATE memories SET salience = MIN(1.0, salience + ?) WHERE id = ?",
            (amount, memory_id),
        )
        self.conn.commit()

    # ── Performance log ────────────────────────────────────────────────────────

    def log_performance(
        self,
        goal_id: str,
        attempt: int,
        success: bool,
        quality: float,
        efficiency: float,
        creativity: float,
        notes: str = "",
    ):
        self.conn.execute("""
            INSERT INTO performance_log
            (id, goal_id, attempt_number, success, quality_score,
             efficiency, creativity, timestamp, notes)
            VALUES (?,?,?,?,?,?,?,?,?)
        """, (
            str(uuid.uuid4()),
            goal_id,
            attempt,
            int(success),
            quality,
            efficiency,
            creativity,
            datetime.utcnow().isoformat(),
            notes,
        ))
        self.conn.commit()

    def get_recent_performance(self, n: int = 20) -> list[dict]:
        rows = self.conn.execute(
            "SELECT * FROM performance_log ORDER BY timestamp DESC LIMIT ?", (n,)
        ).fetchall()
        return [dict(r) for r in rows]

    # ── Internal ───────────────────────────────────────────────────────────────

    def _touch(self, memory_id: str):
        self.conn.execute(
            "UPDATE memories SET last_accessed = ?, access_count = access_count + 1 WHERE id = ?",
            (datetime.utcnow().isoformat(), memory_id),
        )
        self.conn.commit()

    def _row_to_memory(self, row) -> Memory:
        return Memory(
            id=row["id"],
            type=MemoryType(row["type"]),
            content=row["content"],
            tags=json.loads(row["tags"]),
            salience=row["salience"],
            emotional_weight=row["emotional_weight"],
            created_at=datetime.fromisoformat(row["created_at"]),
            last_accessed=datetime.fromisoformat(row["last_accessed"]),
            access_count=row["access_count"],
            source=row["source"],
            metadata=json.loads(row["metadata"]),
            linked_ids=json.loads(row["linked_ids"]),
            pinned=bool(row["pinned"]),
        )

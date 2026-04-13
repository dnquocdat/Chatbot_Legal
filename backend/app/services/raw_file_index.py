import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Dict, Iterable, List, Optional


class RawFileIndexManager:
    """Manage a SQLite index for raw files and processed chunks."""

    def __init__(self, db_path: str = "data/raw_file_index.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = self._create_connection()
        self._init_db()

    def _create_connection(self) -> sqlite3.Connection:
        """Create a persistent SQLite connection with performance pragmas."""
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON;")
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        return conn

    def _connect(self) -> sqlite3.Connection:
        """Return the persistent connection (backward-compatible name)."""
        return self._conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS files (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    filename TEXT NOT NULL UNIQUE,
                    source_path TEXT NOT NULL,
                    processed_path TEXT,
                    size_bytes INTEGER,
                    mtime REAL,
                    status TEXT NOT NULL DEFAULT 'uploaded',
                    total_chunks INTEGER NOT NULL DEFAULT 0,
                    last_error TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS chunks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    file_id INTEGER NOT NULL,
                    chunk_id INTEGER NOT NULL,
                    start_char INTEGER,
                    end_char INTEGER,
                    source TEXT,
                    text_preview TEXT,
                    created_at TEXT NOT NULL,
                    UNIQUE(file_id, chunk_id),
                    FOREIGN KEY(file_id) REFERENCES files(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS ingest_jobs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    filename TEXT NOT NULL,
                    status TEXT NOT NULL,
                    error TEXT,
                    created_at TEXT NOT NULL,
                    finished_at TEXT
                );

                CREATE INDEX IF NOT EXISTS idx_files_status ON files(status);
                CREATE INDEX IF NOT EXISTS idx_files_updated_at ON files(updated_at);
                CREATE INDEX IF NOT EXISTS idx_chunks_file_id ON chunks(file_id);
                CREATE INDEX IF NOT EXISTS idx_ingest_filename ON ingest_jobs(filename);
                """
            )

    def _utc_now(self) -> str:
        return datetime.utcnow().isoformat()

    def ensure_file_record(self, filename: str, source_path: str) -> None:
        p = Path(source_path)
        stat = p.stat() if p.exists() else None
        now = self._utc_now()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO files (
                    filename, source_path, size_bytes, mtime, status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, 'uploaded', ?, ?)
                ON CONFLICT(filename) DO UPDATE SET
                    source_path=excluded.source_path,
                    size_bytes=excluded.size_bytes,
                    mtime=excluded.mtime,
                    status='uploaded',
                    updated_at=excluded.updated_at,
                    last_error=NULL
                """,
                (
                    filename,
                    source_path,
                    stat.st_size if stat else None,
                    stat.st_mtime if stat else None,
                    now,
                    now,
                ),
            )

    def mark_processing(self, filename: str) -> None:
        now = self._utc_now()
        with self._connect() as conn:
            conn.execute(
                "UPDATE files SET status='processing', updated_at=? WHERE filename=?",
                (now, filename),
            )

    def mark_indexed(
        self,
        filename: str,
        processed_path: str,
        chunks: Iterable[Dict[str, object]],
    ) -> None:
        now = self._utc_now()
        with self._connect() as conn:
            row = conn.execute("SELECT id FROM files WHERE filename=?", (filename,)).fetchone()
            if row is None:
                return

            file_id = row["id"]
            conn.execute("DELETE FROM chunks WHERE file_id=?", (file_id,))

            chunk_rows: List[tuple] = []
            for idx, chunk in enumerate(chunks):
                if isinstance(chunk, dict):
                    chunk_rows.append(
                        (
                            file_id,
                            int(chunk.get("chunk_id", idx)),
                            chunk.get("start_char"),
                            chunk.get("end_char"),
                            str(processed_path),
                            str(chunk.get("text", ""))[:200],
                            now,
                        )
                    )
                else:
                    chunk_rows.append((file_id, idx, None, None, str(processed_path), str(chunk)[:200], now))

            if chunk_rows:
                conn.executemany(
                    """
                    INSERT INTO chunks (
                        file_id, chunk_id, start_char, end_char, source, text_preview, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    chunk_rows,
                )

            conn.execute(
                """
                UPDATE files
                SET status='indexed', processed_path=?, total_chunks=?, last_error=NULL, updated_at=?
                WHERE id=?
                """,
                (str(processed_path), len(chunk_rows), now, file_id),
            )

    def mark_error(self, filename: str, error: str) -> None:
        now = self._utc_now()
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE files
                SET status='error', last_error=?, updated_at=?
                WHERE filename=?
                """,
                (error[:1000], now, filename),
            )

    def delete_file(self, filename: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM files WHERE filename=?", (filename,))

    def get_file_record(self, filename: str) -> Optional[Dict[str, object]]:
        """Return a file row as dict, or None if not found."""
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM files WHERE filename=?", (filename,)).fetchone()
            return dict(row) if row else None

    def start_job(self, filename: str) -> int:
        now = self._utc_now()
        with self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO ingest_jobs(filename, status, created_at) VALUES (?, 'running', ?)",
                (filename, now),
            )
            return int(cur.lastrowid)

    def finish_job(self, job_id: int, status: str, error: Optional[str] = None) -> None:
        now = self._utc_now()
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE ingest_jobs
                SET status=?, error=?, finished_at=?
                WHERE id=?
                """,
                (status, error[:1000] if error else None, now, job_id),
            )

    def get_index_health(self) -> Dict[str, object]:
        with self._connect() as conn:
            summary = conn.execute(
                """
                SELECT
                    COUNT(*) AS total_files,
                    SUM(CASE WHEN status='indexed' THEN 1 ELSE 0 END) AS indexed_files,
                    SUM(CASE WHEN status='processing' THEN 1 ELSE 0 END) AS processing_files,
                    SUM(CASE WHEN status IN ('uploaded', 'processing') THEN 1 ELSE 0 END) AS pending_files,
                    SUM(CASE WHEN status='error' THEN 1 ELSE 0 END) AS error_files,
                    COALESCE(SUM(total_chunks), 0) AS total_chunks,
                    MAX(updated_at) AS last_sync
                FROM files
                """
            ).fetchone()

            pending_files = int(summary["pending_files"] or 0)
            error_files = int(summary["error_files"] or 0)

            return {
                "total_files": int(summary["total_files"] or 0),
                "indexed_files": int(summary["indexed_files"] or 0),
                "processing_files": int(summary["processing_files"] or 0),
                "pending_files": pending_files,
                "error_files": error_files,
                "total_chunks": int(summary["total_chunks"] or 0),
                "last_sync": summary["last_sync"],
                "status": "degraded" if error_files > 0 else ("syncing" if pending_files > 0 else "healthy"),
            }

    def list_indexed_filenames(self) -> List[str]:
        with self._connect() as conn:
            rows = conn.execute("SELECT filename FROM files WHERE status='indexed'").fetchall()
            return [str(r["filename"]) for r in rows]

import os
import json
import sqlite3
import uuid
import hashlib
import secrets
from datetime import datetime
from typing import Optional, List, Dict, Any

current_dir = os.path.dirname(os.path.abspath(__file__))
backend_dir = os.path.dirname(current_dir)

DB_DIR = "/tmp/dms_store" if os.environ.get("VERCEL") else os.path.join(backend_dir, "data_store")
os.makedirs(DB_DIR, exist_ok=True)
DB_PATH = os.path.join(DB_DIR, "dms_app.db")


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.scrypt(password.encode("utf-8"), salt=salt.encode("utf-8"), n=16384, r=8, p=1)
    return f"{salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt, expected_hex = stored_hash.split("$", 1)
        dk = hashlib.scrypt(password.encode("utf-8"), salt=salt.encode("utf-8"), n=16384, r=8, p=1)
        return secrets.compare_digest(dk.hex(), expected_hex)
    except Exception:
        return False


def init_db():
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                email TEXT UNIQUE NOT NULL,
                full_name TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'all_employees',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                title TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS messages (
                id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                citations_json TEXT NOT NULL DEFAULT '[]',
                timings_json TEXT,
                standalone_query TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                FOREIGN KEY (session_id) REFERENCES sessions (id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS feedback (
                id TEXT PRIMARY KEY,
                user_id TEXT,
                message_id TEXT NOT NULL,
                rating TEXT NOT NULL,
                query TEXT NOT NULL DEFAULT '',
                answer TEXT NOT NULL DEFAULT '',
                role TEXT NOT NULL DEFAULT 'all_employees',
                citations_json TEXT NOT NULL DEFAULT '[]',
                timings_json TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE SET NULL
            );

            CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id, updated_at DESC);
            CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id, created_at ASC);
            CREATE INDEX IF NOT EXISTS idx_feedback_created ON feedback(created_at DESC);
            """
        )

        # Seed default demo accounts if users table is empty
        count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if count == 0:
            now = datetime.utcnow().isoformat()
            demo_users = [
                ("admin@dms.internal", "Aarav Mehta", "Admin@123", "admin"),
                ("exec@dms.internal", "Elena Vance", "Exec@123", "management"),
                ("eng@dms.internal", "Marcus Chen", "Eng@123", "engineering"),
                ("hr@dms.internal", "Priya Nair", "Hr@123", "hr"),
                ("fin@dms.internal", "David Park", "Fin@123", "finance"),
                ("employee@dms.internal", "Sam Rivera", "Emp@123", "all_employees"),
            ]
            for email, name, pwd, role in demo_users:
                conn.execute(
                    "INSERT INTO users (id, email, full_name, password_hash, role, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (str(uuid.uuid4()), email, name, hash_password(pwd), role, now),
                )


def _user_row_to_dict(row: sqlite3.Row) -> Dict[str, Any]:
    return {
        "id": row["id"],
        "email": row["email"],
        "full_name": row["full_name"],
        "role": row["role"],
        "created_at": row["created_at"],
    }


def create_user(email: str, full_name: str, password: str, role: str = "all_employees") -> Dict[str, Any]:
    now = datetime.utcnow().isoformat()
    user_id = str(uuid.uuid4())
    email_norm = email.strip().lower()
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO users (id, email, full_name, password_hash, role, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, email_norm, full_name.strip(), hash_password(password), role, now),
        )
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return _user_row_to_dict(row)


def authenticate_user(email: str, password: str) -> Optional[Dict[str, Any]]:
    email_norm = email.strip().lower()
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (email_norm,)).fetchone()
    if not row or not verify_password(password, row["password_hash"]):
        return None
    return _user_row_to_dict(row)


def get_user_by_id(user_id: str) -> Optional[Dict[str, Any]]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return _user_row_to_dict(row) if row else None


def get_user_by_email(email: str) -> Optional[Dict[str, Any]]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (email.strip().lower(),)).fetchone()
    return _user_row_to_dict(row) if row else None


def list_all_users() -> List[Dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM users ORDER BY created_at ASC").fetchall()
    return [_user_row_to_dict(r) for r in rows]


def update_user_role(user_id: str, new_role: str) -> Optional[Dict[str, Any]]:
    with get_conn() as conn:
        conn.execute("UPDATE users SET role = ? WHERE id = ?", (new_role, user_id))
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return _user_row_to_dict(row) if row else None


def create_session(user_id: str, title: str = "New chat") -> Dict[str, Any]:
    sid = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO sessions (id, user_id, title, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
            (sid, user_id, title.strip() or "New chat", now, now),
        )
    return {"id": sid, "user_id": user_id, "title": title, "created_at": now, "updated_at": now, "message_count": 0}


def list_sessions(user_id: str) -> List[Dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT s.id, s.user_id, s.title, s.created_at, s.updated_at,
                   COUNT(m.id) AS message_count
            FROM sessions s
            LEFT JOIN messages m ON m.session_id = s.id
            WHERE s.user_id = ?
            GROUP BY s.id
            ORDER BY s.updated_at DESC
            """,
            (user_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def get_session(session_id: str, user_id: str) -> Optional[Dict[str, Any]]:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM sessions WHERE id = ? AND user_id = ?",
            (session_id, user_id),
        ).fetchone()
    return dict(row) if row else None


def rename_session(session_id: str, user_id: str, title: str) -> Optional[Dict[str, Any]]:
    now = datetime.utcnow().isoformat()
    with get_conn() as conn:
        conn.execute(
            "UPDATE sessions SET title = ?, updated_at = ? WHERE id = ? AND user_id = ?",
            (title.strip() or "New chat", now, session_id, user_id),
        )
        row = conn.execute(
            "SELECT * FROM sessions WHERE id = ? AND user_id = ?",
            (session_id, user_id),
        ).fetchone()
    return dict(row) if row else None


def delete_session(session_id: str, user_id: str) -> bool:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM sessions WHERE id = ? AND user_id = ?", (session_id, user_id))
    return cur.rowcount > 0


def add_message(
    session_id: str,
    role: str,
    content: str,
    citations: Optional[List[Dict[str, Any]]] = None,
    timings: Optional[Dict[str, Any]] = None,
    standalone_query: str = "",
    message_id: Optional[str] = None,
) -> Dict[str, Any]:
    mid = message_id or str(uuid.uuid4())
    now = datetime.utcnow().isoformat()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO messages (id, session_id, role, content, citations_json, timings_json, standalone_query, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                mid,
                session_id,
                role,
                content,
                json.dumps(citations or []),
                json.dumps(timings) if timings is not None else None,
                standalone_query or "",
                now,
            ),
        )
        conn.execute("UPDATE sessions SET updated_at = ? WHERE id = ?", (now, session_id))
    return {
        "id": mid,
        "session_id": session_id,
        "role": role,
        "content": content,
        "citations": citations or [],
        "timings": timings,
        "standalone_query": standalone_query or "",
        "created_at": now,
    }


def list_messages(session_id: str) -> List[Dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM messages WHERE session_id = ? ORDER BY created_at ASC",
            (session_id,),
        ).fetchall()
    result = []
    for r in rows:
        result.append(
            {
                "id": r["id"],
                "session_id": r["session_id"],
                "role": r["role"],
                "content": r["content"],
                "citations": json.loads(r["citations_json"] or "[]"),
                "timings": json.loads(r["timings_json"]) if r["timings_json"] else None,
                "standalone_query": r["standalone_query"] or "",
                "created_at": r["created_at"],
            }
        )
    return result


def record_feedback_db(
    user_id: Optional[str],
    message_id: str,
    rating: str,
    query: str,
    answer: str,
    role: str,
    citations: Optional[List[Dict[str, Any]]] = None,
    timings: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    fid = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO feedback (id, user_id, message_id, rating, query, answer, role, citations_json, timings_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                fid,
                user_id,
                message_id,
                rating,
                query,
                answer,
                role,
                json.dumps(citations or []),
                json.dumps(timings) if timings is not None else None,
                now,
            ),
        )
    return {"id": fid, "message_id": message_id, "rating": rating, "created_at": now}


def list_feedback_db(limit: int = 100) -> List[Dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT f.*, u.email AS user_email, u.full_name AS user_name
            FROM feedback f
            LEFT JOIN users u ON u.id = f.user_id
            ORDER BY f.created_at DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    out = []
    for r in rows:
        out.append(
            {
                "id": r["id"],
                "user_email": r["user_email"] or "anonymous",
                "user_name": r["user_name"] or "Unknown",
                "message_id": r["message_id"],
                "rating": r["rating"],
                "query": r["query"],
                "answer": r["answer"],
                "role": r["role"],
                "citations": json.loads(r["citations_json"] or "[]"),
                "timings": json.loads(r["timings_json"]) if r["timings_json"] else None,
                "created_at": r["created_at"],
            }
        )
    return out

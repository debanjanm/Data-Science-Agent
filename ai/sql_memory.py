"""Query memory for the NL-to-SQL pipeline: a small SQLite store of verified
(question -> SQL) pairs, retrieved by TF-IDF similarity as few-shot examples.
"""

import logging
import sqlite3
from datetime import datetime, timezone
from typing import Any

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

logger = logging.getLogger(__name__)

# ─────────────────────── query memory DDL ─────────────────────────────

_MEMORY_DDL = """
CREATE TABLE IF NOT EXISTS query_examples (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    dataset       TEXT    NOT NULL,
    question      TEXT    NOT NULL,
    sql           TEXT    NOT NULL,
    result_preview TEXT,
    created_at    TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_qex_dataset ON query_examples(dataset);
"""


def _memory_conn(memory_db: str) -> sqlite3.Connection:
    conn = sqlite3.connect(memory_db, check_same_thread=False)
    conn.executescript(_MEMORY_DDL)
    conn.commit()
    return conn


# ─────────────────────── few-shot memory ──────────────────────────────


def save_query(
    question: str,
    sql: str,
    dataset_label: str,
    result_preview: str = "",
    memory_db: str = "agent_memory.db",
) -> None:
    """Persist a verified (question → SQL) pair so future queries can use it as a few-shot example."""
    try:
        conn = _memory_conn(memory_db)
        conn.execute(
            "INSERT INTO query_examples (dataset, question, sql, result_preview, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                dataset_label,
                question,
                sql,
                result_preview[:600],
                datetime.now(timezone.utc).isoformat(),
            ),
        )
        conn.commit()
        conn.close()
        logger.info("Saved successful query to memory: %s…", question[:60])
    except Exception:
        logger.exception("Failed to save query to memory")


def retrieve_few_shots(
    question: str,
    dataset_label: str,
    memory_db: str = "agent_memory.db",
    top_k: int = 4,
    min_score: float = 0.05,
) -> list[dict[str, str]]:
    """
    Retrieve the top-k most semantically similar past (question, SQL) pairs
    using TF-IDF cosine similarity. Falls back gracefully if the table is empty.
    """
    try:
        conn = _memory_conn(memory_db)
        rows = conn.execute(
            "SELECT question, sql FROM query_examples "
            "WHERE dataset = ? ORDER BY id DESC LIMIT 100",
            (dataset_label,),
        ).fetchall()
        conn.close()

        if not rows:
            return []

        past_questions = [r[0] for r in rows]
        past_sqls = [r[1] for r in rows]

        # TF-IDF over past questions + current question (appended last)
        vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
        corpus = past_questions + [question]
        tfidf_matrix = vectorizer.fit_transform(corpus)
        scores = cosine_similarity(tfidf_matrix[-1:], tfidf_matrix[:-1])[0]

        top_indices = scores.argsort()[::-1][:top_k]
        return [
            {
                "question": past_questions[i],
                "sql": past_sqls[i],
                "score": round(float(scores[i]), 3),
            }
            for i in top_indices
            if scores[i] >= min_score
        ]
    except Exception:
        logger.exception("Few-shot retrieval failed")
        return []


# ─────────────────── convenience: list memory stats ───────────────────


def memory_stats(memory_db: str = "agent_memory.db") -> dict[str, Any]:
    """Return a summary of the query memory store."""
    try:
        conn = _memory_conn(memory_db)
        total = conn.execute("SELECT COUNT(*) FROM query_examples").fetchone()[0]
        by_dataset = conn.execute(
            "SELECT dataset, COUNT(*) FROM query_examples GROUP BY dataset ORDER BY 2 DESC"
        ).fetchall()
        recent = conn.execute(
            "SELECT question, sql, created_at FROM query_examples ORDER BY id DESC LIMIT 5"
        ).fetchall()
        conn.close()
        return {
            "total_examples": total,
            "by_dataset": {r[0]: r[1] for r in by_dataset},
            "recent": [{"question": r[0], "sql": r[1], "at": r[2]} for r in recent],
        }
    except Exception as exc:
        return {"error": str(exc)}

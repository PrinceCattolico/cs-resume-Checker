from __future__ import annotations

from contextlib import contextmanager
import json
import re
import sqlite3
from pathlib import Path
from typing import Any, Iterator

from .config import PROJECT_ROOT, get_db_path
from .matcher import MatchResult, analyze_match, extract_skills

SQL_DIR = PROJECT_ROOT / "sql"


@contextmanager
def connect(db_path: str | Path | None = None) -> Iterator[sqlite3.Connection]:
    resolved = get_db_path(db_path)
    conn = sqlite3.connect(str(resolved))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: str | Path | None = None) -> Path:
    resolved = get_db_path(db_path)
    schema_sql = (SQL_DIR / "schema.sql").read_text(encoding="utf-8")
    with connect(resolved) as conn:
        conn.executescript(schema_sql)
    return resolved


def load_analytics_queries() -> dict[str, str]:
    raw = (SQL_DIR / "analytics.sql").read_text(encoding="utf-8")
    pattern = re.compile(r"--\s*\[query:\s*([a-zA-Z0-9_]+)\s*\]")
    matches = list(pattern.finditer(raw))
    queries: dict[str, str] = {}
    for idx, match in enumerate(matches):
        name = match.group(1)
        start = match.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(raw)
        sql = raw[start:end].strip()
        queries[name] = sql
    return queries


def _upsert_skill(conn: sqlite3.Connection, canonical_name: str, category: str) -> int:
    conn.execute(
        "INSERT OR IGNORE INTO skills (canonical_name, category) VALUES (?, ?)",
        (canonical_name, category),
    )
    row = conn.execute(
        "SELECT id FROM skills WHERE canonical_name = ?",
        (canonical_name,),
    ).fetchone()
    return int(row["id"])


def save_match_run(
    resume_text: str,
    job_description: str,
    job_title: str,
    company: str = "Unspecified",
    location: str = "Remote",
    resume_label: str = "My Resume",
    version_tag: str = "v1",
    source_filename: str | None = None,
    source_url: str | None = None,
    db_path: str | Path | None = None,
) -> tuple[int, MatchResult]:
    init_db(db_path)
    result = analyze_match(resume_text, job_description)
    job_skills = extract_skills(job_description)

    with connect(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO resumes (label, version_tag, source_filename, raw_text, word_count)
            VALUES (?, ?, ?, ?, ?)
            """,
            (resume_label, version_tag, source_filename, resume_text, result.word_count),
        )
        resume_id = int(cur.lastrowid)

        cur = conn.execute(
            """
            INSERT INTO job_postings (title, company, location, source_url, raw_description)
            VALUES (?, ?, ?, ?, ?)
            """,
            (job_title, company, location, source_url, job_description),
        )
        job_id = int(cur.lastrowid)

        for skill_name, category in job_skills.items():
            skill_id = _upsert_skill(conn, skill_name, category)
            conn.execute(
                "INSERT OR IGNORE INTO job_skills (job_id, skill_id, importance) VALUES (?, ?, 'required')",
                (job_id, skill_id),
            )

        cur = conn.execute(
            """
            INSERT INTO match_runs (
                resume_id, job_id, overall_score, skill_score, keyword_score, structure_score,
                matched_skill_count, missing_skill_count, recommendations_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                resume_id,
                job_id,
                result.overall_score,
                result.skill_score,
                result.keyword_score,
                result.structure_score,
                len(result.matched_skills),
                len(result.missing_skills),
                json.dumps(result.recommendations),
            ),
        )
        match_id = int(cur.lastrowid)

        for status, items in (
            ("matched", result.matched_skills),
            ("missing", result.missing_skills),
            ("bonus", result.bonus_skills),
        ):
            for skill_name, category in items:
                skill_id = _upsert_skill(conn, skill_name, category)
                conn.execute(
                    """
                    INSERT OR IGNORE INTO match_skill_details (match_run_id, skill_id, status)
                    VALUES (?, ?, ?)
                    """,
                    (match_id, skill_id, status),
                )

    return match_id, result


def seed_demo_data(db_path: str | Path | None = None) -> int:
    init_db(db_path)
    with connect(db_path) as conn:
        existing = conn.execute("SELECT COUNT(*) AS cnt FROM match_runs").fetchone()["cnt"]
        if existing > 0:
            return 0

        seed_sql = (SQL_DIR / "seed.sql").read_text(encoding="utf-8")
        conn.executescript(seed_sql)

        resume_row = conn.execute("SELECT * FROM resumes ORDER BY id ASC LIMIT 1").fetchone()
        jobs = conn.execute("SELECT * FROM job_postings ORDER BY id ASC").fetchall()

        created = 0
        for job in jobs:
            result = analyze_match(resume_row["raw_text"], job["raw_description"])
            job_skills = extract_skills(job["raw_description"])

            for skill_name, category in job_skills.items():
                skill_id = _upsert_skill(conn, skill_name, category)
                conn.execute(
                    "INSERT OR IGNORE INTO job_skills (job_id, skill_id, importance) VALUES (?, ?, 'required')",
                    (job["id"], skill_id),
                )

            cur = conn.execute(
                """
                INSERT INTO match_runs (
                    resume_id, job_id, overall_score, skill_score, keyword_score, structure_score,
                    matched_skill_count, missing_skill_count, recommendations_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    resume_row["id"],
                    job["id"],
                    result.overall_score,
                    result.skill_score,
                    result.keyword_score,
                    result.structure_score,
                    len(result.matched_skills),
                    len(result.missing_skills),
                    json.dumps(result.recommendations),
                ),
            )
            match_id = int(cur.lastrowid)
            for status, items in (
                ("matched", result.matched_skills),
                ("missing", result.missing_skills),
                ("bonus", result.bonus_skills),
            ):
                for skill_name, category in items:
                    skill_id = _upsert_skill(conn, skill_name, category)
                    conn.execute(
                        "INSERT OR IGNORE INTO match_skill_details (match_run_id, skill_id, status) VALUES (?, ?, ?)",
                        (match_id, skill_id, status),
                    )
            created += 1

    return created


def run_named_query(name: str, db_path: str | Path | None = None) -> list[dict[str, Any]]:
    queries = load_analytics_queries()
    if name not in queries:
        raise KeyError(f"Unknown analytics query: {name}")
    init_db(db_path)
    with connect(db_path) as conn:
        rows = conn.execute(queries[name]).fetchall()
    return [dict(r) for r in rows]


def get_match_history(db_path: str | Path | None = None) -> list[dict[str, Any]]:
    init_db(db_path)
    with connect(db_path) as conn:
        rows = conn.execute("SELECT * FROM v_match_summary ORDER BY match_id DESC").fetchall()
    return [dict(r) for r in rows]


def get_match_detail(match_id: int, db_path: str | Path | None = None) -> dict[str, Any] | None:
    init_db(db_path)
    with connect(db_path) as conn:
        summary = conn.execute(
            """
            SELECT v.*, mr.recommendations_json
            FROM v_match_summary v
            JOIN match_runs mr ON mr.id = v.match_id
            WHERE v.match_id = ?
            """,
            (match_id,),
        ).fetchone()
        if not summary:
            return None
        skill_rows = conn.execute(
            """
            SELECT s.canonical_name AS skill, s.category, msd.status
            FROM match_skill_details msd
            JOIN skills s ON s.id = msd.skill_id
            WHERE msd.match_run_id = ?
            ORDER BY msd.status, s.category, s.canonical_name
            """,
            (match_id,),
        ).fetchall()

    data = dict(summary)
    data["recommendations"] = json.loads(data.pop("recommendations_json", "[]"))
    data["matched_skills"] = [dict(r) for r in skill_rows if r["status"] == "matched"]
    data["missing_skills"] = [dict(r) for r in skill_rows if r["status"] == "missing"]
    data["bonus_skills"] = [dict(r) for r in skill_rows if r["status"] == "bonus"]
    return data


def get_warehouse_stats(db_path: str | Path | None = None) -> dict[str, Any]:
    init_db(db_path)
    with connect(db_path) as conn:
        row = conn.execute(
            """
            SELECT
                (SELECT COUNT(*) FROM match_runs) AS total_runs,
                (SELECT COUNT(*) FROM job_postings) AS total_jobs,
                (SELECT COUNT(*) FROM skills) AS tracked_skills,
                (SELECT ROUND(AVG(overall_score), 1) FROM match_runs) AS avg_score,
                (SELECT ROUND(MAX(overall_score), 1) FROM match_runs) AS best_score
            """
        ).fetchone()
    return {
        "total_runs": row["total_runs"] or 0,
        "total_jobs": row["total_jobs"] or 0,
        "tracked_skills": row["tracked_skills"] or 0,
        "avg_score": row["avg_score"] if row["avg_score"] is not None else 0.0,
        "best_score": row["best_score"] if row["best_score"] is not None else 0.0,
    }

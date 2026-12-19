from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

from .config import get_flask_config
from .db import (
    get_match_history,
    init_db,
    run_named_query,
    save_match_run,
    seed_demo_data,
)
from .matcher import read_document_text


def _print_table(headers: list[str], rows: list[list[object]]) -> None:
    if not rows:
        print("  (no records found)")
        return
    str_rows = [[str(cell) for cell in row] for row in rows]
    widths = [max(len(h), *(len(r[i]) for r in str_rows)) for i, h in enumerate(headers)]
    sep = "+-" + "-+-".join("-" * w for w in widths) + "-+"
    fmt = "| " + " | ".join(f"{{:<{w}}}" for w in widths) + " |"
    print(sep)
    print(fmt.format(*headers))
    print(sep)
    for r in str_rows:
        print(fmt.format(*r))
    print(sep)


def cmd_init(args: argparse.Namespace) -> int:
    path = init_db(args.db)
    print(f"Initialized ATS SQLite warehouse at: {path}")
    return 0


def cmd_seed(args: argparse.Namespace) -> int:
    created = seed_demo_data(args.db)
    if created:
        print(f"Seeded demo resume + {created} scored job postings into SQL warehouse.")
    else:
        print("Database already contains match runs; skipping seed.")
    return 0


def cmd_match(args: argparse.Namespace) -> int:
    resume_text = read_document_text(args.resume)
    jd_text = read_document_text(args.jd)
    match_id, result = save_match_run(
        resume_text=resume_text,
        job_description=jd_text,
        job_title=args.title,
        company=args.company,
        location=args.location,
        resume_label=args.label,
        version_tag=args.version,
        source_filename=Path(args.resume).name,
        db_path=args.db,
    )

    print(f"\n=== ATS Match Result (Run #{match_id}) ===")
    print(f"Role:            {args.title} @ {args.company} ({args.location})")
    print(f"Overall Score:   {result.overall_score:.1f} / 100")
    print(f"  Skill Match:   {result.skill_score:.1f} / 100")
    print(f"  Keyword Fit:   {result.keyword_score:.1f} / 100")
    print(f"  ATS Structure: {result.structure_score:.1f} / 100")
    print(f"\nMatched Skills ({len(result.matched_skills)}): " + (", ".join(s for s, _ in result.matched_skills) or "None"))
    print(f"Missing Skills ({len(result.missing_skills)}): " + (", ".join(s for s, _ in result.missing_skills) or "None"))
    if result.top_missing_keywords:
        print("Missing Keywords: " + ", ".join(result.top_missing_keywords))
    print("\nRecommendations:")
    for tip in result.recommendations:
        print(f"  - {tip}")
    return 0


def cmd_gaps(args: argparse.Namespace) -> int:
    rows = run_named_query("top_missing_skills", args.db)
    print("\n=== Top Missing Skills Across Target Roles (SQL Analytics) ===")
    _print_table(
        ["Skill", "Category", "Missing In Jobs", "% of Jobs", "Avg Score When Missing"],
        [
            [r["skill"], r["category"], r["missing_in_jobs"], f"{r['pct_of_jobs']}%", r["avg_score_when_missing"]]
            for r in rows[: args.limit]
        ],
    )
    return 0


def cmd_history(args: argparse.Namespace) -> int:
    rows = get_match_history(args.db)
    print("\n=== Saved ATS Match History (Ranked by Fit) ===")
    _print_table(
        ["ID", "Rank", "Job Title", "Company", "Resume", "Overall", "Skills", "Missing"],
        [
            [
                r["match_id"],
                f"#{r['fit_rank']}",
                r["job_title"],
                r["company"],
                f"{r['resume_label']} ({r['version_tag']})",
                r["overall_score"],
                r["matched_skill_count"],
                r["missing_skill_count"],
            ]
            for r in rows
        ],
    )
    return 0


def cmd_export(args: argparse.Namespace) -> int:
    rows = get_match_history(args.db)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "match_id", "fit_rank", "resume_label", "version_tag", "job_title",
        "company", "location", "overall_score", "skill_score", "keyword_score",
        "structure_score", "matched_skill_count", "missing_skill_count", "matched_at",
    ]
    with out_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fieldnames})
    print(f"Exported {len(rows)} match runs to {out_path}")
    return 0


def cmd_web(args: argparse.Namespace) -> int:
    from .web import create_app

    host, port, debug = get_flask_config()
    if args.host:
        host = args.host
    if args.port:
        port = args.port
    app = create_app(args.db)
    print(f"Starting ATS Resume Matcher dashboard on http://{host}:{port}")
    app.run(host=host, port=port, debug=debug)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ats_matcher",
        description="ATS Resume Matcher & Skill-Gap Warehouse (Python + SQL)",
    )
    parser.add_argument("--db", default=None, help="Optional path to SQLite database file.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="Initialize the SQLite schema and views.")
    p_init.set_defaults(func=cmd_init)

    p_seed = sub.add_parser("seed", help="Load sample demo resume and job postings.")
    p_seed.set_defaults(func=cmd_seed)

    p_match = sub.add_parser("match", help="Score a resume file against a job description file.")
    p_match.add_argument("--resume", required=True, help="Path to resume (.txt, .md, .pdf, .docx).")
    p_match.add_argument("--jd", required=True, help="Path to job description (.txt, .md).")
    p_match.add_argument("--title", required=True, help="Job title.")
    p_match.add_argument("--company", default="Unspecified", help="Company name.")
    p_match.add_argument("--location", default="Remote", help="Job location.")
    p_match.add_argument("--label", default="My Resume", help="Label for this resume.")
    p_match.add_argument("--version", default="v1", help="Resume version tag (e.g. v1, v2).")
    p_match.set_defaults(func=cmd_match)

    p_gaps = sub.add_parser("gaps", help="Show top missing skills across all saved jobs.")
    p_gaps.add_argument("--limit", type=int, default=15, help="Max skills to show.")
    p_gaps.set_defaults(func=cmd_gaps)

    p_hist = sub.add_parser("history", help="List ranked ATS match history.")
    p_hist.set_defaults(func=cmd_history)

    p_exp = sub.add_parser("export", help="Export match history to CSV.")
    p_exp.add_argument("--out", default="exports/ats_matches.csv", help="Output CSV path.")
    p_exp.set_defaults(func=cmd_export)

    p_web = sub.add_parser("web", help="Launch the Flask web dashboard.")
    p_web.add_argument("--host", default=None, help="Host interface (default 127.0.0.1).")
    p_web.add_argument("--port", type=int, default=None, help="Port number (default 5001).")
    p_web.set_defaults(func=cmd_web)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())

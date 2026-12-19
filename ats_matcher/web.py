from __future__ import annotations

import csv
import io
from pathlib import Path

from flask import Flask, Response, jsonify, redirect, render_template, request, url_for

from .config import PROJECT_ROOT
from .db import (
    get_match_detail,
    get_match_history,
    get_warehouse_stats,
    init_db,
    load_analytics_queries,
    run_named_query,
    save_match_run,
    seed_demo_data,
)


def create_app(db_path: str | Path | None = None) -> Flask:
    app = Flask(
        __name__,
        template_folder=str(PROJECT_ROOT / "templates"),
        static_folder=str(PROJECT_ROOT / "static"),
    )
    app.config["DB_PATH"] = db_path
    init_db(db_path)

    @app.route("/", methods=["GET"])
    def index():
        db = app.config["DB_PATH"]
        stats = get_warehouse_stats(db)
        history = get_match_history(db)
        top_gaps = run_named_query("top_missing_skills", db)[:12]
        categories = run_named_query("skill_demand_by_category", db)
        sql_queries = load_analytics_queries()
        return render_template(
            "index.html",
            stats=stats,
            history=history,
            top_gaps=top_gaps,
            categories=categories,
            sql_queries=sql_queries,
        )

    @app.route("/match", methods=["POST"])
    def run_match():
        db = app.config["DB_PATH"]
        resume_text = request.form.get("resume_text", "").strip()
        jd_text = request.form.get("job_description", "").strip()
        job_title = request.form.get("job_title", "").strip() or "Target Role"
        company = request.form.get("company", "").strip() or "Unspecified"
        location = request.form.get("location", "").strip() or "Remote"
        resume_label = request.form.get("resume_label", "").strip() or "My Resume"
        version_tag = request.form.get("version_tag", "").strip() or "v1"

        if not resume_text or not jd_text:
            return redirect(url_for("index"))

        match_id, _ = save_match_run(
            resume_text=resume_text,
            job_description=jd_text,
            job_title=job_title,
            company=company,
            location=location,
            resume_label=resume_label,
            version_tag=version_tag,
            db_path=db,
        )
        return redirect(url_for("match_detail", match_id=match_id))

    @app.route("/match/<int:match_id>", methods=["GET"])
    def match_detail(match_id: int):
        db = app.config["DB_PATH"]
        detail = get_match_detail(match_id, db)
        if not detail:
            return redirect(url_for("index"))
        return render_template("detail.html", detail=detail)

    @app.route("/seed", methods=["POST"])
    def seed_route():
        seed_demo_data(app.config["DB_PATH"])
        return redirect(url_for("index"))

    @app.route("/export.csv", methods=["GET"])
    def export_csv():
        rows = get_match_history(app.config["DB_PATH"])
        buf = io.StringIO()
        fieldnames = [
            "match_id", "fit_rank", "resume_label", "version_tag", "job_title",
            "company", "location", "overall_score", "skill_score", "keyword_score",
            "structure_score", "matched_skill_count", "missing_skill_count", "matched_at",
        ]
        writer = csv.DictWriter(buf, fieldnames=fieldnames)
        writer.writeheader()
        for r in rows:
            writer.writerow({k: r.get(k, "") for k in fieldnames})
        return Response(
            buf.getvalue(),
            mimetype="text/csv",
            headers={"Content-Disposition": "attachment; filename=ats_match_history.csv"},
        )

    @app.route("/api/gaps", methods=["GET"])
    def api_gaps():
        db = app.config["DB_PATH"]
        return jsonify({
            "stats": get_warehouse_stats(db),
            "top_missing_skills": run_named_query("top_missing_skills", db),
        })

    return app

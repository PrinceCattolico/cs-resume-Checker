from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from ats_matcher.cli import main as cli_main
from ats_matcher.db import (
    get_match_detail,
    get_match_history,
    run_named_query,
    save_match_run,
    seed_demo_data,
)
from ats_matcher.matcher import analyze_match, extract_skills


class TestATSMatcher(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "test_ats.db"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_skill_extraction_and_synonyms(self) -> None:
        skills = extract_skills("Built pipelines using Python3, Postgres, K8s, and scikit-learn.")
        self.assertIn("Python", skills)
        self.assertIn("PostgreSQL", skills)
        self.assertIn("Kubernetes", skills)
        self.assertIn("Scikit-Learn", skills)

    def test_analyze_match_scoring(self) -> None:
        resume = """
        SUMMARY
        Python and SQL engineer.
        EXPERIENCE
        Built ETL pipelines reducing runtime by 40% across 50,000+ rows using Python, SQL, PostgreSQL, Git.
        EDUCATION
        B.S. Computer Science
        SKILLS
        Python, SQL, PostgreSQL, Git, Flask
        """
        jd = "Looking for Python, SQL, PostgreSQL, Docker, and dbt experience."
        res = analyze_match(resume, jd)
        self.assertGreater(res.overall_score, 50.0)
        matched_names = {name for name, _ in res.matched_skills}
        missing_names = {name for name, _ in res.missing_skills}
        self.assertEqual(matched_names, {"Python", "SQL", "PostgreSQL"})
        self.assertEqual(missing_names, {"Docker", "dbt"})

    def test_seed_and_sql_analytics(self) -> None:
        created = seed_demo_data(self.db_path)
        self.assertEqual(created, 3)

        history = get_match_history(self.db_path)
        self.assertEqual(len(history), 3)
        self.assertEqual(history[0]["fit_rank"] >= 1, True)

        gaps = run_named_query("top_missing_skills", self.db_path)
        self.assertGreater(len(gaps), 0)
        gap_skills = {row["skill"] for row in gaps}
        self.assertIn("Docker", gap_skills)

        detail = get_match_detail(history[0]["match_id"], self.db_path)
        self.assertIsNotNone(detail)
        self.assertIn("recommendations", detail)

    def test_save_match_and_cli_export(self) -> None:
        match_id, _ = save_match_run(
            resume_text="Experience: Built Python SQL apps with 30% speedup. Skills: Python, SQL. Education: BS.",
            job_description="Need Python, SQL, and AWS.",
            job_title="Backend Engineer",
            company="TestCo",
            db_path=self.db_path,
        )
        self.assertGreater(match_id, 0)

        out_csv = Path(self.tmp.name) / "out.csv"
        rc = cli_main(["--db", str(self.db_path), "export", "--out", str(out_csv)])
        self.assertEqual(rc, 0)
        self.assertTrue(out_csv.exists())
        self.assertIn("Backend Engineer", out_csv.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()

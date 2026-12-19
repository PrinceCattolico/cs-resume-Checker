from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

SKILL_TAXONOMY: dict[str, tuple[str, list[str]]] = {
    "Python": ("languages", ["python", "python3", "py"]),
    "SQL": ("databases", ["sql", "t-sql", "pl/sql", "ansi sql"]),
    "PostgreSQL": ("databases", ["postgresql", "postgres", "psql"]),
    "SQLite": ("databases", ["sqlite", "sqlite3"]),
    "MySQL": ("databases", ["mysql"]),
    "DuckDB": ("databases", ["duckdb"]),
    "MongoDB": ("databases", ["mongodb", "mongo"]),
    "Redis": ("databases", ["redis"]),
    "BigQuery": ("data_engineering", ["bigquery", "google bigquery"]),
    "Snowflake": ("data_engineering", ["snowflake"]),
    "dbt": ("data_engineering", ["dbt", "data build tool"]),
    "Apache Airflow": ("data_engineering", ["airflow", "apache airflow"]),
    "Apache Spark": ("data_engineering", ["spark", "pyspark", "apache spark"]),
    "ETL": ("data_engineering", ["etl", "elt", "data pipeline", "data pipelines"]),
    "Data Modeling": ("data_engineering", ["data modeling", "schema design", "dimensional modeling"]),
    "Pandas": ("data_science", ["pandas"]),
    "NumPy": ("data_science", ["numpy"]),
    "Scikit-Learn": ("data_science", ["scikit-learn", "sklearn"]),
    "PyTorch": ("data_science", ["pytorch"]),
    "TensorFlow": ("data_science", ["tensorflow"]),
    "Machine Learning": ("data_science", ["machine learning", "ml"]),
    "Tableau": ("analytics", ["tableau"]),
    "Power BI": ("analytics", ["power bi", "powerbi"]),
    "Excel": ("analytics", ["excel", "microsoft excel", "spreadsheets"]),
    "Streamlit": ("web_frameworks", ["streamlit"]),
    "Flask": ("web_frameworks", ["flask"]),
    "FastAPI": ("web_frameworks", ["fastapi"]),
    "Django": ("web_frameworks", ["django"]),
    "REST API": ("web_frameworks", ["rest api", "rest apis", "restful", "http api"]),
    "GraphQL": ("web_frameworks", ["graphql"]),
    "HTML": ("frontend", ["html", "html5"]),
    "CSS": ("frontend", ["css", "css3"]),
    "JavaScript": ("languages", ["javascript", "js"]),
    "TypeScript": ("languages", ["typescript", "ts"]),
    "React": ("frontend", ["react", "reactjs", "react.js"]),
    "Git": ("devops", ["git", "github", "gitlab", "version control"]),
    "Docker": ("devops", ["docker", "containers", "containerization"]),
    "Kubernetes": ("devops", ["kubernetes", "k8s"]),
    "CI/CD": ("devops", ["ci/cd", "github actions", "jenkins", "gitlab ci"]),
    "Linux": ("devops", ["linux", "unix", "bash", "shell scripting"]),
    "AWS": ("cloud", ["aws", "amazon web services", "s3", "ec2", "lambda"]),
    "GCP": ("cloud", ["gcp", "google cloud", "google cloud platform"]),
    "Azure": ("cloud", ["azure", "microsoft azure"]),
    "pytest": ("testing", ["pytest", "unit testing", "unittest", "automated testing"]),
    "Window Functions": ("databases", ["window functions", "ctes", "cte", "common table expressions"]),
    "Agile": ("collaboration", ["agile", "scrum", "kanban"]),
    "Stakeholder Communication": ("collaboration", ["stakeholders", "stakeholder", "cross-functional"]),
}

STOPWORDS = {
    "a", "about", "above", "across", "after", "all", "also", "an", "and", "any", "are", "as", "at",
    "be", "because", "been", "being", "between", "both", "build", "building", "but", "by", "can",
    "comfortable", "company", "create", "data", "day", "developing", "do", "each", "experience",
    "familiarity", "for", "from", "good", "great", "hands", "has", "have", "help", "in", "including",
    "into", "is", "it", "its", "job", "join", "knowledge", "looking", "make", "more", "must", "new",
    "of", "on", "one", "or", "other", "our", "out", "over", "own", "plus", "proficiency", "reliable",
    "requirements", "role", "seeking", "skills", "strong", "such", "team", "teams", "that", "the",
    "their", "them", "these", "they", "this", "through", "to", "tools", "up", "use", "using", "we",
    "well", "will", "with", "work", "working", "writing", "year", "years", "you", "your",
}

EXPECTED_SECTIONS = {
    "summary": ["summary", "profile", "objective", "about"],
    "experience": ["experience", "employment", "work history"],
    "projects": ["projects", "portfolio"],
    "education": ["education", "academic", "degree"],
    "skills": ["skills", "technologies", "technical skills", "tooling"],
}

ACTION_VERBS = {
    "built", "designed", "developed", "implemented", "automated", "reduced", "improved",
    "increased", "optimized", "created", "engineered", "led", "launched", "managed",
    "analyzed", "deployed", "streamlined", "migrated", "refactored", "delivered",
}


@dataclass
class MatchResult:
    overall_score: float
    skill_score: float
    keyword_score: float
    structure_score: float
    matched_skills: list[tuple[str, str]] = field(default_factory=list)
    missing_skills: list[tuple[str, str]] = field(default_factory=list)
    bonus_skills: list[tuple[str, str]] = field(default_factory=list)
    top_missing_keywords: list[str] = field(default_factory=list)
    recommendations: list[str] = field(default_factory=list)
    word_count: int = 0


def read_document_text(path: str | Path) -> str:
    file_path = Path(path)
    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    suffix = file_path.suffix.lower()
    if suffix in {".txt", ".md", ".rst", ".csv"}:
        return file_path.read_text(encoding="utf-8", errors="ignore")

    if suffix == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError as exc:
            raise RuntimeError(
                "PDF support requires 'pypdf'. Install it inside your venv: pip install pypdf"
            ) from exc
        reader = PdfReader(str(file_path))
        return "\n".join(page.extract_text() or "" for page in reader.pages)

    if suffix == ".docx":
        try:
            from docx import Document
        except ImportError as exc:
            raise RuntimeError(
                "DOCX support requires 'python-docx'. Install it inside your venv: pip install python-docx"
            ) from exc
        doc = Document(str(file_path))
        return "\n".join(p.text for p in doc.paragraphs)

    return file_path.read_text(encoding="utf-8", errors="ignore")


def extract_skills(text: str) -> dict[str, str]:
    lowered = text.lower()
    found: dict[str, str] = {}
    for canonical, (category, aliases) in SKILL_TAXONOMY.items():
        for alias in aliases:
            escaped = re.escape(alias)
            pattern = rf"(?<![a-z0-9]){escaped}(?![a-z0-9])"
            if re.search(pattern, lowered):
                found[canonical] = category
                break
    return found


def tokenize_keywords(text: str) -> list[str]:
    tokens = re.findall(r"[a-zA-Z][a-zA-Z0-9+#/.-]{1,}", text.lower())
    cleaned = []
    for tok in tokens:
        tok = tok.strip(".,;:/-")
        if len(tok) < 2 or tok in STOPWORDS or tok.isdigit():
            continue
        cleaned.append(tok)
    return cleaned


def cosine_similarity(counter_a: Counter[str], counter_b: Counter[str]) -> float:
    if not counter_a or not counter_b:
        return 0.0
    shared = set(counter_a) & set(counter_b)
    dot = sum(counter_a[k] * counter_b[k] for k in shared)
    norm_a = math.sqrt(sum(v * v for v in counter_a.values()))
    norm_b = math.sqrt(sum(v * v for v in counter_b.values()))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def evaluate_structure(resume_text: str) -> tuple[float, list[str]]:
    lowered = resume_text.lower()
    words = resume_text.split()
    word_count = len(words)
    points = 0.0
    tips: list[str] = []

    found_sections = []
    for sec_name, aliases in EXPECTED_SECTIONS.items():
        if any(re.search(rf"(?m)^\s*{re.escape(a)}\b", lowered) or a in lowered for a in aliases):
            found_sections.append(sec_name)
    points += min(40.0, (len(found_sections) / 4.0) * 40.0)
    missing_core = [s for s in ("experience", "skills", "education") if s not in found_sections]
    if missing_core:
        tips.append(f"Add clear ATS section heading(s): {', '.join(s.title() for s in missing_core)}.")

    metrics = re.findall(r"\b\d+(?:,\d{3})*(?:\.\d+)?(?:\+|%|\s*(?:k|m|x|hours|days|users|transactions|listings))\b|\$\d+", lowered)
    if len(metrics) >= 3:
        points += 30.0
    elif len(metrics) >= 1:
        points += 18.0
        tips.append("Add more quantified impact numbers (e.g., '% reduced', 'rows processed', '$ saved').")
    else:
        tips.append("Include measurable metrics (percentages, counts, latency/time savings) in bullet points.")

    tokens = set(re.findall(r"[a-z]+", lowered))
    verb_hits = len(tokens & ACTION_VERBS)
    points += min(15.0, (verb_hits / 4.0) * 15.0)
    if verb_hits < 3:
        tips.append("Start experience bullets with strong action verbs (Built, Automated, Optimized, Reduced).")

    if 100 <= word_count <= 1100:
        points += 15.0
    elif 50 <= word_count < 100 or 1100 < word_count <= 1500:
        points += 9.0
        tips.append(f"Resume length is {word_count} words; aim for ~300-800 concise, keyword-rich words.")
    else:
        points += 4.0
        tips.append(f"Resume length ({word_count} words) looks very short or overly long for a 1-2 page ATS resume.")

    return round(min(100.0, points), 1), tips


def analyze_match(resume_text: str, job_description: str) -> MatchResult:
    resume_skills = extract_skills(resume_text)
    job_skills = extract_skills(job_description)

    matched = sorted(
        [(name, cat) for name, cat in job_skills.items() if name in resume_skills],
        key=lambda item: (item[1], item[0]),
    )
    missing = sorted(
        [(name, cat) for name, cat in job_skills.items() if name not in resume_skills],
        key=lambda item: (item[1], item[0]),
    )
    bonus = sorted(
        [(name, cat) for name, cat in resume_skills.items() if name not in job_skills],
        key=lambda item: (item[1], item[0]),
    )

    resume_tokens = Counter(tokenize_keywords(resume_text))
    jd_tokens = Counter(tokenize_keywords(job_description))
    raw_cos = cosine_similarity(resume_tokens, jd_tokens)
    keyword_score = round(min(100.0, raw_cos * 145.0), 1)

    if job_skills:
        skill_score = round(100.0 * len(matched) / len(job_skills), 1)
    else:
        skill_score = keyword_score

    structure_score, structure_tips = evaluate_structure(resume_text)

    overall_score = round(
        (0.55 * skill_score) + (0.25 * keyword_score) + (0.20 * structure_score),
        1,
    )

    missing_kw_counts = [
        kw for kw, _ in jd_tokens.most_common(25) if kw not in resume_tokens
    ][:8]

    recommendations: list[str] = []
    if missing:
        top_missing_names = ", ".join(name for name, _ in missing[:5])
        recommendations.append(
            f"Address key missing skills if you have relevant experience or projects: {top_missing_names}."
        )
    if missing_kw_counts:
        recommendations.append(
            f"Mirror job terminology naturally where accurate: {', '.join(missing_kw_counts[:5])}."
        )
    recommendations.extend(structure_tips)
    if not recommendations:
        recommendations.append("Strong alignment! Tailor your top summary line directly to the role title.")

    return MatchResult(
        overall_score=overall_score,
        skill_score=skill_score,
        keyword_score=keyword_score,
        structure_score=structure_score,
        matched_skills=matched,
        missing_skills=missing,
        bonus_skills=bonus,
        top_missing_keywords=missing_kw_counts,
        recommendations=recommendations,
        word_count=len(resume_text.split()),
    )

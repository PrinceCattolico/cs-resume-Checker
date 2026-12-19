PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS resumes (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    label           TEXT NOT NULL,
    version_tag     TEXT NOT NULL DEFAULT 'v1',
    source_filename TEXT,
    raw_text        TEXT NOT NULL,
    word_count      INTEGER NOT NULL DEFAULT 0,
    created_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS job_postings (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    title           TEXT NOT NULL,
    company         TEXT NOT NULL DEFAULT 'Unspecified',
    location        TEXT NOT NULL DEFAULT 'Remote',
    source_url      TEXT,
    raw_description TEXT NOT NULL,
    created_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS skills (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    canonical_name  TEXT NOT NULL UNIQUE,
    category        TEXT NOT NULL DEFAULT 'general'
);

CREATE TABLE IF NOT EXISTS job_skills (
    job_id          INTEGER NOT NULL,
    skill_id        INTEGER NOT NULL,
    importance      TEXT NOT NULL DEFAULT 'required' CHECK (importance IN ('required', 'preferred')),
    PRIMARY KEY (job_id, skill_id),
    FOREIGN KEY (job_id) REFERENCES job_postings(id) ON DELETE CASCADE,
    FOREIGN KEY (skill_id) REFERENCES skills(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS match_runs (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    resume_id           INTEGER NOT NULL,
    job_id              INTEGER NOT NULL,
    overall_score       REAL NOT NULL CHECK (overall_score >= 0 AND overall_score <= 100),
    skill_score         REAL NOT NULL CHECK (skill_score >= 0 AND skill_score <= 100),
    keyword_score       REAL NOT NULL CHECK (keyword_score >= 0 AND keyword_score <= 100),
    structure_score     REAL NOT NULL CHECK (structure_score >= 0 AND structure_score <= 100),
    matched_skill_count INTEGER NOT NULL DEFAULT 0,
    missing_skill_count INTEGER NOT NULL DEFAULT 0,
    recommendations_json TEXT NOT NULL DEFAULT '[]',
    matched_at          TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    FOREIGN KEY (resume_id) REFERENCES resumes(id) ON DELETE CASCADE,
    FOREIGN KEY (job_id) REFERENCES job_postings(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS match_skill_details (
    match_run_id    INTEGER NOT NULL,
    skill_id        INTEGER NOT NULL,
    status          TEXT NOT NULL CHECK (status IN ('matched', 'missing', 'bonus')),
    PRIMARY KEY (match_run_id, skill_id),
    FOREIGN KEY (match_run_id) REFERENCES match_runs(id) ON DELETE CASCADE,
    FOREIGN KEY (skill_id) REFERENCES skills(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_match_runs_score ON match_runs(overall_score DESC);
CREATE INDEX IF NOT EXISTS idx_match_runs_resume ON match_runs(resume_id, matched_at);
CREATE INDEX IF NOT EXISTS idx_match_skill_status ON match_skill_details(status, skill_id);
CREATE INDEX IF NOT EXISTS idx_job_skills_skill ON job_skills(skill_id);

CREATE VIEW IF NOT EXISTS v_match_summary AS
SELECT
    mr.id AS match_id,
    r.label AS resume_label,
    r.version_tag,
    jp.id AS job_id,
    jp.title AS job_title,
    jp.company,
    jp.location,
    ROUND(mr.overall_score, 1) AS overall_score,
    ROUND(mr.skill_score, 1) AS skill_score,
    ROUND(mr.keyword_score, 1) AS keyword_score,
    ROUND(mr.structure_score, 1) AS structure_score,
    mr.matched_skill_count,
    mr.missing_skill_count,
    mr.matched_at,
    DENSE_RANK() OVER (ORDER BY mr.overall_score DESC) AS fit_rank
FROM match_runs mr
JOIN resumes r ON r.id = mr.resume_id
JOIN job_postings jp ON jp.id = mr.job_id;

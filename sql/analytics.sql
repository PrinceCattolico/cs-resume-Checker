-- [query: top_missing_skills]

WITH latest_per_job AS (
    SELECT
        mr.id,
        mr.job_id,
        mr.overall_score,
        ROW_NUMBER() OVER (PARTITION BY mr.job_id ORDER BY mr.matched_at DESC, mr.id DESC) AS rn
    FROM match_runs mr
),
active_runs AS (
    SELECT id, job_id, overall_score
    FROM latest_per_job
    WHERE rn = 1
),
total_jobs AS (
    SELECT COUNT(*) AS job_count FROM active_runs
)
SELECT
    s.canonical_name AS skill,
    s.category,
    COUNT(DISTINCT ar.job_id) AS missing_in_jobs,
    ROUND(100.0 * COUNT(DISTINCT ar.job_id) / NULLIF((SELECT job_count FROM total_jobs), 0), 1) AS pct_of_jobs,
    ROUND(AVG(ar.overall_score), 1) AS avg_score_when_missing
FROM match_skill_details msd
JOIN active_runs ar ON ar.id = msd.match_run_id
JOIN skills s ON s.id = msd.skill_id
WHERE msd.status = 'missing'
GROUP BY s.id, s.canonical_name, s.category
ORDER BY missing_in_jobs DESC, avg_score_when_missing ASC, s.canonical_name ASC;

-- [query: skill_demand_by_category]

SELECT
    s.category,
    COUNT(DISTINCT js.skill_id) AS unique_skills_requested,
    COUNT(*) AS total_mentions,
    SUM(CASE WHEN EXISTS (
        SELECT 1
        FROM match_skill_details msd
        WHERE msd.skill_id = js.skill_id AND msd.status = 'matched'
    ) THEN 1 ELSE 0 END) AS covered_mentions
FROM job_skills js
JOIN skills s ON s.id = js.skill_id
GROUP BY s.category
ORDER BY total_mentions DESC, s.category ASC;

-- [query: resume_progress_over_time]

SELECT
    mr.id AS match_id,
    r.label AS resume_label,
    r.version_tag,
    jp.title AS job_title,
    jp.company,
    ROUND(mr.overall_score, 1) AS overall_score,
    ROUND(
        mr.overall_score - LAG(mr.overall_score) OVER (
            PARTITION BY mr.job_id ORDER BY mr.matched_at ASC, mr.id ASC
        ),
        1
    ) AS score_delta,
    mr.matched_at
FROM match_runs mr
JOIN resumes r ON r.id = mr.resume_id
JOIN job_postings jp ON jp.id = mr.job_id
ORDER BY mr.matched_at DESC, mr.id DESC;

-- [query: top_matched_skills]

SELECT
    s.canonical_name AS skill,
    s.category,
    COUNT(DISTINCT msd.match_run_id) AS matched_runs
FROM match_skill_details msd
JOIN skills s ON s.id = msd.skill_id
WHERE msd.status = 'matched'
GROUP BY s.id, s.canonical_name, s.category
ORDER BY matched_runs DESC, s.canonical_name ASC
LIMIT 15;

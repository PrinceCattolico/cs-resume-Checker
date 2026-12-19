INSERT INTO resumes (label, version_tag, source_filename, raw_text, word_count) VALUES
(
    'Data & Python Resume',
    'v1',
    'sample_resume_v1.txt',
    'SUMMARY
Detail-oriented Python and SQL developer focused on data pipelines, analytics dashboards, and automation.

EXPERIENCE
Junior Data Analyst - Northstar Retail (2024 - 2026)
- Built Python ETL scripts and SQL reporting views that reduced weekly reporting time by 45%.
- Designed SQLite and PostgreSQL queries using CTEs and window functions for 120,000+ transactions.
- Created Flask internal dashboards and automated CSV exports with Git version control.

PROJECTS
Job Scout Aggregator - Python, SQL, REST APIs, Flask, HTML, CSS
- Automated job search collection and built keyword filtering for 500+ listings.

EDUCATION
B.S. in Computer Science

SKILLS
Python, SQL, PostgreSQL, SQLite, Flask, Git, Pandas, REST API, HTML, CSS, Excel',
    118
);

INSERT INTO job_postings (title, company, location, raw_description) VALUES
(
    'Junior Data Engineer',
    'Cascade Analytics',
    'Remote',
    'We are seeking a Junior Data Engineer to build reliable ETL pipelines and analytical warehouses.
Requirements:
- Strong Python and SQL proficiency (CTEs, window functions, schema design).
- Experience with PostgreSQL, Docker, and Git.
- Familiarity with dbt, Apache Airflow, and AWS or GCP cloud platforms.
- Experience with Pandas, pytest, and CI/CD pipelines is a plus.'
),
(
    'Python Backend & Data Developer',
    'Harbor FinTech',
    'Hybrid - Seattle, WA',
    'Join our engineering team building data-driven financial tools.
Requirements:
- 1+ years writing clean Python and relational SQL queries (PostgreSQL or SQLite).
- Experience developing REST APIs with Flask or FastAPI.
- Comfort with Git, unit testing (pytest), Docker, and Linux environments.
- Bonus: Redis, CI/CD, and cloud deployment experience.'
),
(
    'Analytics Engineer',
    'Summit Health Tech',
    'Remote',
    'Own analytics models and self-serve metrics across product teams.
Requirements:
- Expert SQL (window functions, data modeling) and Python scripting.
- Hands-on experience with dbt, BigQuery or Snowflake, and Git workflows.
- Ability to build dashboards (Tableau, Power BI, or Streamlit) and communicate with stakeholders.
- Familiarity with Apache Airflow and Pandas.'
);

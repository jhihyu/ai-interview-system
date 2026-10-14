import os
from pathlib import Path

from dotenv import load_dotenv
from supabase import create_client


BASE_DIR = Path(
    __file__
).resolve().parent

load_dotenv(
    BASE_DIR / ".env",
    override=True,
)

SUPABASE_URL = os.getenv(
    "SUPABASE_URL"
)

SUPABASE_SECRET_KEY = os.getenv(
    "SUPABASE_SECRET_KEY"
)


def get_supabase_client():
    if not SUPABASE_URL:
        raise RuntimeError(
            "沒有設定 SUPABASE_URL"
        )

    if not SUPABASE_SECRET_KEY:
        raise RuntimeError(
            "沒有設定 SUPABASE_SECRET_KEY"
        )

    return create_client(
        SUPABASE_URL,
        SUPABASE_SECRET_KEY,
    )


def save_interview_record(
    candidate_name,
    job_name,
    job_code,
    manager_score,
    hr_score,
    final_score,
    manager_answers,
    hr_answers,
    manager_evaluation,
    hr_evaluation,
):
    supabase = (
        get_supabase_client()
    )

    payload = {
        "candidate_name":
            candidate_name,
        "job_name":
            job_name,
        "job_code":
            job_code,
        "manager_score":
            manager_score,
        "hr_score":
            hr_score,
        "final_score":
            final_score,
        "manager_answers":
            manager_answers,
        "hr_answers":
            hr_answers,
        "manager_evaluation":
            manager_evaluation,
        "hr_evaluation":
            hr_evaluation,
    }

    result = (
        supabase
        .table(
            "interview_records"
        )
        .insert(
            payload
        )
        .execute()
    )

    return result

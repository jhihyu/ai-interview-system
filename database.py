import os
from dotenv import load_dotenv
from supabase import create_client


load_dotenv()


SUPABASE_URL = os.getenv(
    "SUPABASE_URL"
)

SUPABASE_SECRET_KEY = os.getenv(
    "SUPABASE_SECRET_KEY"
)


if not SUPABASE_URL:
    raise ValueError(
        "沒有讀到 SUPABASE_URL"
    )

if not SUPABASE_SECRET_KEY:
    raise ValueError(
        "沒有讀到 SUPABASE_SECRET_KEY"
    )


supabase = create_client(
    SUPABASE_URL,
    SUPABASE_SECRET_KEY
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
    hr_evaluation
):

    data = {
        "candidate_name": candidate_name,
        "job_name": job_name,
        "job_code": job_code,
        "manager_score": manager_score,
        "hr_score": hr_score,
        "final_score": final_score,
        "manager_answers": manager_answers,
        "hr_answers": hr_answers,
        "manager_evaluation": manager_evaluation,
        "hr_evaluation": hr_evaluation,
    }

    result = (
        supabase
        .table("interview_records")
        .insert(data)
        .execute()
    )

    return result
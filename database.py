# ============================================================
# database.py
#
# AI 輔助人才初篩系統
#
# Supabase 雲端資料儲存模組
#
# 功能：
# 1. 面試資料 → Supabase interviews table
# 2. AI 評分 → Supabase interviews table
# 3. WAV 錄音 → Supabase Storage / interview-audio
# 4. 提供 admin_app.py 查詢所有面試
# 5. 提供私有錄音 Signed URL
# ============================================================


import hashlib
import re

from copy import deepcopy
from datetime import datetime
from pathlib import Path

from supabase import create_client

from config import get_config


# ============================================================
# Supabase 設定
# ============================================================

SUPABASE_URL = get_config(
    "SUPABASE_URL"
)

SUPABASE_SECRET_KEY = get_config(
    "SUPABASE_SECRET_KEY"
)

SUPABASE_TABLE = (
    "interviews"
)

SUPABASE_AUDIO_BUCKET = (
    "interview-audio"
)


# ============================================================
# 檢查 Supabase 設定
# ============================================================

if not SUPABASE_URL:
    raise RuntimeError(
        "❌ 找不到 SUPABASE_URL"
    )

if not SUPABASE_SECRET_KEY:
    raise RuntimeError(
        "❌ 找不到 SUPABASE_SECRET_KEY"
    )


# ============================================================
# Supabase Client
# ============================================================

supabase = create_client(
    SUPABASE_URL,
    SUPABASE_SECRET_KEY,
)


# ============================================================
# JSON 安全轉換
# ============================================================

def make_json_serializable(
    value,
):

    if value is None:
        return None

    if isinstance(
        value,
        (
            str,
            int,
            float,
            bool,
        ),
    ):
        return value

    if isinstance(
        value,
        Path,
    ):
        return str(value)

    if isinstance(
        value,
        datetime,
    ):
        return value.isoformat()

    if isinstance(
        value,
        dict,
    ):
        return {
            str(key):
                make_json_serializable(item)
            for key, item
            in value.items()
        }

    if isinstance(
        value,
        (
            list,
            tuple,
        ),
    ):
        return [
            make_json_serializable(item)
            for item
            in value
        ]

    if hasattr(
        value,
        "model_dump",
    ):
        try:
            return make_json_serializable(
                value.model_dump()
            )
        except Exception:
            pass

    if hasattr(
        value,
        "dict",
    ):
        try:
            return make_json_serializable(
                value.dict()
            )
        except Exception:
            pass

    if hasattr(
        value,
        "item",
    ):
        try:
            return make_json_serializable(
                value.item()
            )
        except Exception:
            pass

    return str(value)


# ============================================================
# Storage 安全名稱
#
# 只允許：
# 英文
# 數字
# _
# -
# .
#
# 中文會自動轉成 hash
# ============================================================

def safe_filename(
    value,
):

    text = str(
        value
        or
        "unknown"
    ).strip()

    if not text:
        return "unknown"

    ascii_text = re.sub(
        r"[^A-Za-z0-9._-]+",
        "_",
        text,
    )

    ascii_text = re.sub(
        r"_+",
        "_",
        ascii_text,
    )

    ascii_text = (
        ascii_text
        .strip(
            "._-"
        )
    )

    # --------------------------------------------------------
    # 如果整個名稱都是中文
    # 轉完可能會變空
    # --------------------------------------------------------

    if not ascii_text:

        digest = hashlib.sha256(
            text.encode(
                "utf-8"
            )
        ).hexdigest()[:12]

        ascii_text = (
            f"user_{digest}"
        )

    return ascii_text


# ============================================================
# 產生 Session ID
# ============================================================

def generate_session_id():

    return (
        datetime.now()
        .strftime(
            "%Y%m%d_%H%M%S"
        )
    )


# ============================================================
# 檢查本機錄音是否存在
# ============================================================

def audio_file_exists(
    audio_path,
):

    if not audio_path:
        return False

    try:

        path = Path(
            audio_path
        )

        return (
            path.exists()
            and
            path.is_file()
        )

    except Exception:

        return False


# ============================================================
# 上傳單一錄音
# ============================================================

def upload_audio_file(
    *,
    audio_path,
    session_id,
    candidate_name,
    job_code,
):

    if not audio_file_exists(
        audio_path
    ):
        return ""

    local_path = Path(
        audio_path
    )

    session_safe = (
        safe_filename(
            session_id
        )
    )

    candidate_safe = (
        safe_filename(
            candidate_name
        )
    )

    job_safe = (
        safe_filename(
            job_code
        )
    )

    filename = (
        safe_filename(
            local_path.name
        )
    )

    storage_path = (
        f"{session_safe}/"
        f"{candidate_safe}/"
        f"{job_safe}/"
        f"{filename}"
    )

    try:

        with open(
            local_path,
            "rb",
        ) as audio_file:

            supabase.storage.from_(
                SUPABASE_AUDIO_BUCKET
            ).upload(

                path=storage_path,

                file=audio_file,

                file_options={
                    "content-type":
                        "audio/wav",

                    "cache-control":
                        "3600",

                    "upsert":
                        "true",
                },
            )

        print(
            "✅ 錄音已上傳：",
            storage_path,
        )

        return storage_path

    except Exception as e:

        print(
            "❌ 錄音上傳失敗：",
            audio_path,
            e,
        )

        return ""


# ============================================================
# 上傳整場面試錄音
# ============================================================

def upload_interview_audio(
    *,
    records,
    session_id,
    candidate_name,
    job_code,
):

    records_copy = deepcopy(
        records
        or
        []
    )

    for record in records_copy:

        # ----------------------------------------------------
        # 主回答錄音
        # ----------------------------------------------------

        main_audio_path = (
            record.get(
                "main_audio_path",
                "",
            )
        )

        if main_audio_path:

            storage_path = (
                upload_audio_file(
                    audio_path=
                        main_audio_path,

                    session_id=
                        session_id,

                    candidate_name=
                        candidate_name,

                    job_code=
                        job_code,
                )
            )

            record[
                "main_audio_storage_path"
            ] = (
                storage_path
            )

        else:

            record[
                "main_audio_storage_path"
            ] = ""

        # ----------------------------------------------------
        # 追問錄音
        # ----------------------------------------------------

        followups = (
            record.get(
                "followups",
                [],
            )
            or
            []
        )

        for followup in followups:

            followup_audio_path = (
                followup.get(
                    "audio_path",
                    "",
                )
            )

            if followup_audio_path:

                storage_path = (
                    upload_audio_file(
                        audio_path=
                            followup_audio_path,

                        session_id=
                            session_id,

                        candidate_name=
                            candidate_name,

                        job_code=
                            job_code,
                    )
                )

                followup[
                    "audio_storage_path"
                ] = (
                    storage_path
                )

            else:

                followup[
                    "audio_storage_path"
                ] = ""

    return records_copy


# ============================================================
# 建立 Signed URL
# ============================================================

def create_audio_signed_url(
    storage_path,
    expires_in=3600,
):

    if not storage_path:
        return ""

    try:

        result = (
            supabase
            .storage
            .from_(
                SUPABASE_AUDIO_BUCKET
            )
            .create_signed_url(
                storage_path,
                expires_in,
            )
        )

        if isinstance(
            result,
            dict,
        ):

            return (
                result.get(
                    "signedURL"
                )
                or
                result.get(
                    "signedUrl"
                )
                or
                ""
            )

        return ""

    except Exception as e:

        print(
            "❌ Signed URL 建立失敗：",
            storage_path,
            e,
        )

        return ""


# ============================================================
# 完整面試儲存
# ============================================================

def save_complete_interview(
    *,
    candidate_name,
    job_name,
    job_code,
    interview_records,
    evaluation_result,
    session_id=None,
):

    if not session_id:

        session_id = (
            generate_session_id()
        )

    interview_records = (
        make_json_serializable(
            interview_records
        )
    )

    evaluation_result = (
        make_json_serializable(
            evaluation_result
        )
    )

    # --------------------------------------------------------
    # 先上傳錄音
    # --------------------------------------------------------

    cloud_records = (
        upload_interview_audio(
            records=
                interview_records,

            session_id=
                session_id,

            candidate_name=
                candidate_name,

            job_code=
                job_code,
        )
    )

    now_iso = (
        datetime.now()
        .isoformat(
            timespec="seconds"
        )
    )

    # --------------------------------------------------------
    # Interview
    # --------------------------------------------------------

    interview_payload = {

        "candidate_name":
            candidate_name,

        "job_name":
            job_name,

        "job_code":
            job_code,

        "session_id":
            session_id,

        "interview_time":
            now_iso,

        "question_count":
            len(
                cloud_records
                or
                []
            ),

        "status":
            "completed",

        "records":
            cloud_records,
    }

    # --------------------------------------------------------
    # Evaluation
    # --------------------------------------------------------

    evaluation_payload = {

        "candidate_name":
            candidate_name,

        "job_name":
            job_name,

        "job_code":
            job_code,

        "session_id":
            session_id,

        "evaluation_time":
            now_iso,

        "evaluation":
            evaluation_result,
    }

    # --------------------------------------------------------
    # Overall Score
    # --------------------------------------------------------

    if isinstance(
        evaluation_result,
        dict,
    ):

        overall_score = (
            evaluation_result.get(
                "overall_score",
                0,
            )
        )

        screening_result = (
            evaluation_result.get(
                "screening_result",
                "",
            )
        )

        red_flags = (
            evaluation_result.get(
                "red_flags",
                [],
            )
        )

    else:

        overall_score = 0
        screening_result = ""
        red_flags = []

    # --------------------------------------------------------
    # Database Row
    # --------------------------------------------------------

    row = {

        "session_id":
            session_id,

        "candidate_name":
            candidate_name,

        "job_name":
            job_name,

        "job_code":
            job_code,

        "interview_time":
            now_iso,

        "question_count":
            len(
                cloud_records
                or
                []
            ),

        "status":
            "completed",

        "interview_data":
            interview_payload,

        "evaluation_data":
            evaluation_payload,

        "overall_score":
            overall_score,

        "screening_result":
            screening_result,

        "red_flags":
            red_flags,
    }

    # --------------------------------------------------------
    # Insert
    # --------------------------------------------------------

    try:

        response = (
            supabase
            .table(
                SUPABASE_TABLE
            )
            .insert(
                row
            )
            .execute()
        )

    except Exception as e:

        raise RuntimeError(
            "❌ Supabase 面試資料儲存失敗："
            f"{e}"
        )

    print(
        "✅ 面試資料已儲存到 Supabase：",
        session_id,
    )

    return {

        "success":
            True,

        "session_id":
            session_id,

        "database_response":
            make_json_serializable(
                response.data
                if hasattr(
                    response,
                    "data",
                )
                else
                response
            ),
    }


# ============================================================
# 讀取所有面試
# ============================================================

def list_interviews():

    try:

        response = (
            supabase
            .table(
                SUPABASE_TABLE
            )
            .select(
                "*"
            )
            .order(
                "created_at",
                desc=True,
            )
            .execute()
        )

    except Exception as e:

        print(
            "❌ Supabase 讀取面試列表失敗：",
            e,
        )

        return []

    rows = (
        response.data
        or
        []
    )

    results = []

    for row in rows:

        interview_data = (
            row.get(
                "interview_data",
                {},
            )
            or
            {}
        )

        evaluation_data = (
            row.get(
                "evaluation_data",
                {},
            )
            or
            {}
        )

        evaluation = (
            evaluation_data.get(
                "evaluation",
                {},
            )
            or
            {}
        )

        results.append(
            {

                "id":
                    row.get(
                        "id",
                        "",
                    ),

                "session_id":
                    row.get(
                        "session_id",
                        "",
                    ),

                "candidate_name":
                    row.get(
                        "candidate_name",
                        "",
                    ),

                "job_name":
                    row.get(
                        "job_name",
                        "",
                    ),

                "job_code":
                    row.get(
                        "job_code",
                        "",
                    ),

                "question_count":
                    row.get(
                        "question_count",
                        0,
                    ),

                "status":
                    row.get(
                        "status",
                        "",
                    ),

                "saved_at":
                    row.get(
                        "created_at",
                        "",
                    ),

                "overall_score":
                    row.get(
                        "overall_score",
                        0,
                    ),

                "screening_result":
                    row.get(
                        "screening_result",
                        "",
                    ),

                "red_flags":
                    row.get(
                        "red_flags",
                        [],
                    ),

                "interview":
                    interview_data,

                "evaluation":
                    evaluation,
            }
        )

    return results


# ============================================================
# 讀取單一 Session
# ============================================================

def get_interview_by_session(
    session_id,
):

    if not session_id:
        return None

    try:

        response = (
            supabase
            .table(
                SUPABASE_TABLE
            )
            .select(
                "*"
            )
            .eq(
                "session_id",
                session_id,
            )
            .limit(
                1
            )
            .execute()
        )

    except Exception as e:

        print(
            "❌ 查詢面試資料失敗：",
            e,
        )

        return None

    rows = (
        response.data
        or
        []
    )

    if not rows:
        return None

    return rows[0]


# ============================================================
# 下載私有 WAV bytes
# ============================================================

def download_audio_bytes(
    storage_path,
):

    if not storage_path:
        return None

    try:

        data = (
            supabase
            .storage
            .from_(
                SUPABASE_AUDIO_BUCKET
            )
            .download(
                storage_path
            )
        )

        return data

    except Exception as e:

        print(
            "❌ 錄音下載失敗：",
            storage_path,
            e,
        )

        return None


# ============================================================
# 相容舊函式
# ============================================================

def save_interview_data(
    *,
    candidate_name,
    job_name,
    job_code,
    interview_records,
    session_id=None,
):

    return {
        "success":
            False,

        "message":
            "新版請使用 save_complete_interview()",
    }


def save_evaluation_data(
    *,
    candidate_name,
    job_name,
    job_code,
    evaluation_result,
    session_id=None,
):

    return {
        "success":
            False,

        "message":
            "新版請使用 save_complete_interview()",
    }


# ============================================================
# 測試 Supabase 連線
# ============================================================

def test_supabase_connection():

    print(
        "===== Supabase 連線測試 ====="
    )

    print(
        "URL：",
        SUPABASE_URL,
    )

    print(
        "Table：",
        SUPABASE_TABLE,
    )

    print(
        "Storage：",
        SUPABASE_AUDIO_BUCKET,
    )

    try:

        (
            supabase
            .table(
                SUPABASE_TABLE
            )
            .select(
                "id"
            )
            .limit(
                1
            )
            .execute()
        )

        print(
            "✅ Supabase Database 連線成功"
        )

        return True

    except Exception as e:

        print(
            "❌ Supabase Database 連線失敗：",
            e,
        )

        return False


# ============================================================
# 單獨執行測試
# ============================================================

if __name__ == "__main__":

    test_supabase_connection()
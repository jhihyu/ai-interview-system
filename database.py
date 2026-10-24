# ============================================================
# database.py
#
# AI 輔助人才初篩系統
# 本機面試資料儲存模組
#
# 功能：
# 1. 建立每一場面試的資料夾
# 2. 儲存 interview.json
# 3. 儲存 evaluation.json
# 4. 保留錄音檔原本位置
# 5. 提供 admin_app.py 後續讀取
# ============================================================

import json

from datetime import datetime
from pathlib import Path


# ============================================================
# 專題根目錄
# ============================================================

BASE_DIR = (
    Path(__file__)
    .resolve()
    .parent
)


# ============================================================
# 面試資料根目錄
# ============================================================

INTERVIEW_ROOT = (
    BASE_DIR
    /
    "interviews"
    /
    "面試紀錄"
)


# ============================================================
# 確保資料夾存在
# ============================================================

INTERVIEW_ROOT.mkdir(
    parents=True,
    exist_ok=True,
)


# ============================================================
# JSON 轉換工具
#
# 有些 AI 回傳結果可能是：
# - Pydantic Model
# - dict
# - list
# - pandas / numpy 數值
#
# 這裡統一轉成可以寫入 JSON 的格式
# ============================================================

def make_json_serializable(
    value,
):

    # --------------------------------------------------------
    # None
    # --------------------------------------------------------

    if value is None:
        return None

    # --------------------------------------------------------
    # 基本型別
    # --------------------------------------------------------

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

    # --------------------------------------------------------
    # Path
    # --------------------------------------------------------

    if isinstance(
        value,
        Path,
    ):

        return str(
            value
        )

    # --------------------------------------------------------
    # datetime
    # --------------------------------------------------------

    if isinstance(
        value,
        datetime,
    ):

        return (
            value.isoformat()
        )

    # --------------------------------------------------------
    # dict
    # --------------------------------------------------------

    if isinstance(
        value,
        dict,
    ):

        return {
            str(key):
                make_json_serializable(
                    item
                )

            for key, item
            in value.items()
        }

    # --------------------------------------------------------
    # list / tuple
    # --------------------------------------------------------

    if isinstance(
        value,
        (
            list,
            tuple,
        ),
    ):

        return [
            make_json_serializable(
                item
            )

            for item
            in value
        ]

    # --------------------------------------------------------
    # Pydantic v2
    # --------------------------------------------------------

    if hasattr(
        value,
        "model_dump",
    ):

        try:

            return (
                make_json_serializable(
                    value.model_dump()
                )
            )

        except Exception:

            pass

    # --------------------------------------------------------
    # Pydantic v1
    # --------------------------------------------------------

    if hasattr(
        value,
        "dict",
    ):

        try:

            return (
                make_json_serializable(
                    value.dict()
                )
            )

        except Exception:

            pass

    # --------------------------------------------------------
    # numpy / pandas scalar
    # --------------------------------------------------------

    if hasattr(
        value,
        "item",
    ):

        try:

            return (
                make_json_serializable(
                    value.item()
                )
            )

        except Exception:

            pass

    # --------------------------------------------------------
    # 最後備援
    # --------------------------------------------------------

    return str(
        value
    )


# ============================================================
# 安全檔名
# ============================================================

def safe_filename(
    value,
):

    text = str(
        value or "unknown"
    ).strip()

    if not text:

        text = "unknown"

    invalid_chars = (
        '\\/:*?"<>|'
    )

    for char in invalid_chars:

        text = text.replace(
            char,
            "_",
        )

    text = (
        text
        .replace(
            "\n",
            "_",
        )
        .replace(
            "\r",
            "_",
        )
    )

    return text


# ============================================================
# 取得本次面試資料夾
#
# 優先使用 voice_interview.py 已建立的錄音資料夾
#
# 例如：
#
# 20261024_031512_1_AMHS
# ============================================================

def find_or_create_interview_folder(
    candidate_name,
    job_code,
    session_id=None,
):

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

    # --------------------------------------------------------
    # 如果有 session_id
    # 直接使用
    # --------------------------------------------------------

    if session_id:

        folder_name = (
            f"{session_id}_"
            f"{candidate_safe}_"
            f"{job_safe}"
        )

        folder = (
            INTERVIEW_ROOT
            /
            folder_name
        )

        folder.mkdir(
            parents=True,
            exist_ok=True,
        )

        return folder

    # --------------------------------------------------------
    # 嘗試找 voice_interview.py
    # 已經建立好的資料夾
    # --------------------------------------------------------

    pattern = (
        f"*_{candidate_safe}_{job_safe}"
    )

    folders = [
        path

        for path
        in INTERVIEW_ROOT.glob(
            pattern
        )

        if path.is_dir()
    ]

    if folders:

        # 找最新一個
        folders.sort(
            key=lambda path:
                path.stat().st_mtime,
            reverse=True,
        )

        return folders[0]

    # --------------------------------------------------------
    # 找不到就建立新的
    # --------------------------------------------------------

    session_id = (
        datetime.now()
        .strftime(
            "%Y%m%d_%H%M%S"
        )
    )

    folder_name = (
        f"{session_id}_"
        f"{candidate_safe}_"
        f"{job_safe}"
    )

    folder = (
        INTERVIEW_ROOT
        /
        folder_name
    )

    folder.mkdir(
        parents=True,
        exist_ok=True,
    )

    return folder


# ============================================================
# 儲存 JSON
# ============================================================

def save_json(
    file_path,
    data,
):

    file_path = Path(
        file_path
    )

    file_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    serializable_data = (
        make_json_serializable(
            data
        )
    )

    with open(
        file_path,
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            serializable_data,
            file,
            ensure_ascii=False,
            indent=4,
        )

    return str(
        file_path
    )


# ============================================================
# 儲存面試紀錄
#
# interview.json
# ============================================================

def save_interview_data(
    *,
    candidate_name,
    job_name,
    job_code,
    interview_records,
    session_id=None,
):

    interview_folder = (
        find_or_create_interview_folder(
            candidate_name=(
                candidate_name
            ),

            job_code=(
                job_code
            ),

            session_id=(
                session_id
            ),
        )
    )

    payload = {

        "candidate_name":
            candidate_name,

        "job_name":
            job_name,

        "job_code":
            job_code,

        "interview_time":
            datetime.now()
            .isoformat(
                timespec="seconds"
            ),

        "question_count":
            len(
                interview_records
                or []
            ),

        "status":
            "completed",

        "records":
            interview_records,
    }

    file_path = (
        interview_folder
        /
        "interview.json"
    )

    save_json(
        file_path,
        payload,
    )

    return {
        "folder":
            str(
                interview_folder
            ),

        "interview_path":
            str(
                file_path
            ),
    }


# ============================================================
# 儲存 AI 評分
#
# evaluation.json
# ============================================================

def save_evaluation_data(
    *,
    candidate_name,
    job_name,
    job_code,
    evaluation_result,
    session_id=None,
):

    interview_folder = (
        find_or_create_interview_folder(
            candidate_name=(
                candidate_name
            ),

            job_code=(
                job_code
            ),

            session_id=(
                session_id
            ),
        )
    )

    payload = {

        "candidate_name":
            candidate_name,

        "job_name":
            job_name,

        "job_code":
            job_code,

        "evaluation_time":
            datetime.now()
            .isoformat(
                timespec="seconds"
            ),

        "evaluation":
            evaluation_result,
    }

    file_path = (
        interview_folder
        /
        "evaluation.json"
    )

    save_json(
        file_path,
        payload,
    )

    return {
        "folder":
            str(
                interview_folder
            ),

        "evaluation_path":
            str(
                file_path
            ),
    }


# ============================================================
# 一次儲存整場面試
#
# 建議 candidate_app.py
# 最後直接呼叫這個函式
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

    # --------------------------------------------------------
    # 先確認同一個 folder
    # --------------------------------------------------------

    interview_folder = (
        find_or_create_interview_folder(
            candidate_name=(
                candidate_name
            ),

            job_code=(
                job_code
            ),

            session_id=(
                session_id
            ),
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

        "interview_time":
            datetime.now()
            .isoformat(
                timespec="seconds"
            ),

        "question_count":
            len(
                interview_records
                or []
            ),

        "status":
            "completed",

        "records":
            interview_records,
    }

    interview_path = (
        interview_folder
        /
        "interview.json"
    )

    save_json(
        interview_path,
        interview_payload,
    )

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

        "evaluation_time":
            datetime.now()
            .isoformat(
                timespec="seconds"
            ),

        "evaluation":
            evaluation_result,
    }

    evaluation_path = (
        interview_folder
        /
        "evaluation.json"
    )

    save_json(
        evaluation_path,
        evaluation_payload,
    )

    # --------------------------------------------------------
    # Summary
    #
    # admin_app.py 之後可以先讀這個
    # --------------------------------------------------------

    summary_payload = {

        "candidate_name":
            candidate_name,

        "job_name":
            job_name,

        "job_code":
            job_code,

        "question_count":
            len(
                interview_records
                or []
            ),

        "status":
            "completed",

        "folder":
            str(
                interview_folder
            ),

        "interview_file":
            str(
                interview_path
            ),

        "evaluation_file":
            str(
                evaluation_path
            ),

        "saved_at":
            datetime.now()
            .isoformat(
                timespec="seconds"
            ),
    }

    summary_path = (
        interview_folder
        /
        "summary.json"
    )

    save_json(
        summary_path,
        summary_payload,
    )

    return {

        "success":
            True,

        "folder":
            str(
                interview_folder
            ),

        "interview_path":
            str(
                interview_path
            ),

        "evaluation_path":
            str(
                evaluation_path
            ),

        "summary_path":
            str(
                summary_path
            ),
    }


# ============================================================
# 讀取單一 JSON
# ============================================================

def load_json(
    file_path,
):

    file_path = Path(
        file_path
    )

    if not file_path.exists():

        return None

    with open(
        file_path,
        "r",
        encoding="utf-8",
    ) as file:

        return json.load(
            file
        )


# ============================================================
# 讀取所有面試資料夾
#
# 之後 admin_app.py 會使用
# ============================================================

def list_interviews():

    results = []

    if not (
        INTERVIEW_ROOT.exists()
    ):

        return results

    folders = [
        path

        for path
        in INTERVIEW_ROOT.iterdir()

        if path.is_dir()
    ]

    folders.sort(
        key=lambda path:
            path.stat().st_mtime,
        reverse=True,
    )

    for folder in folders:

        summary_path = (
            folder
            /
            "summary.json"
        )

        interview_path = (
            folder
            /
            "interview.json"
        )

        evaluation_path = (
            folder
            /
            "evaluation.json"
        )

        summary = load_json(
            summary_path
        )

        if summary:

            results.append(
                summary
            )

        else:

            results.append(
                {
                    "folder":
                        str(
                            folder
                        ),

                    "interview_file":
                        (
                            str(
                                interview_path
                            )
                            if
                            interview_path.exists()
                            else
                            ""
                        ),

                    "evaluation_file":
                        (
                            str(
                                evaluation_path
                            )
                            if
                            evaluation_path.exists()
                            else
                            ""
                        ),
                }
            )

    return results
# ============================================================
# excel_report.py
#
# AI 輔助人才初篩系統
# Excel 評估報告
#
# 工作表：
# 1. Summary
# 2. Question_Scores
# 3. Interview_Record
# 4. HR_Report
# ============================================================


import re

from io import BytesIO
from pathlib import Path

import pandas as pd

from openpyxl.styles import (
    Alignment,
    Border,
    Font,
    PatternFill,
    Side,
)


# ============================================================
# 專題根目錄
# ============================================================

BASE_DIR = (
    Path(__file__)
    .resolve()
    .parent
)


# ============================================================
# Excel 報告輸出資料夾
# ============================================================

REPORT_DIR = (
    BASE_DIR
    /
    "reports"
    /
    "評分報告"
)


REPORT_DIR.mkdir(
    parents=True,
    exist_ok=True,
)


# ============================================================
# 五大核心維度
# ============================================================

CORE_DIMENSION_ZH = {

    "Communication":
        "溝通協作能力",

    "Problem_Solving":
        "問題解決能力",

    "Learning_Potential":
        "學習成長潛力",

    "Motivation_Stability":
        "工作動機與穩定性",

    "Integrity_Culture":
        "誠信當責與文化適配",
}


CORE_DIMENSION_ORDER = [

    "Communication",

    "Problem_Solving",

    "Learning_Potential",

    "Motivation_Stability",

    "Integrity_Culture",
]


# ============================================================
# 安全檔名
# ============================================================

def safe_filename(
    value,
):

    text = str(
        value
        or
        "未命名候選人"
    ).strip()

    text = re.sub(
        r'[\\/:*?"<>|]',
        "_",
        text,
    )

    text = re.sub(
        r"\s+",
        "_",
        text,
    )

    return (
        text
        or
        "未命名候選人"
    )


# ============================================================
# Pydantic / dict → dict
# ============================================================

def to_dict(
    value,
):

    if value is None:

        return {}

    if isinstance(
        value,
        dict,
    ):

        return value

    # --------------------------------------------------------
    # Pydantic v2
    # --------------------------------------------------------

    if hasattr(
        value,
        "model_dump",
    ):

        try:

            return (
                value.model_dump()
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
                value.dict()
            )

        except Exception:

            pass

    return {}


# ============================================================
# Excel Cell 安全轉換
# ============================================================

def normalize_cell_value(
    value,
):

    if value is None:

        return ""

    # --------------------------------------------------------
    # 基本數值型態
    # --------------------------------------------------------

    if isinstance(
        value,
        (
            int,
            float,
            bool,
        ),
    ):

        return value

    # --------------------------------------------------------
    # String
    # --------------------------------------------------------

    if isinstance(
        value,
        str,
    ):

        return value

    # --------------------------------------------------------
    # List
    # --------------------------------------------------------

    if isinstance(
        value,
        list,
    ):

        return "\n".join(
            str(
                item
            )
            for item
            in value
        )

    # --------------------------------------------------------
    # Dict
    # --------------------------------------------------------

    if isinstance(
        value,
        dict,
    ):

        return "\n".join(
            f"{key}：{item}"
            for key, item
            in value.items()
        )

    return str(
        value
    )


# ============================================================
# Excel 工作表格式
# ============================================================

def format_worksheet(
    worksheet,
    column_widths=None,
):

    # --------------------------------------------------------
    # 第一列固定
    # --------------------------------------------------------

    worksheet.freeze_panes = (
        "A2"
    )

    # --------------------------------------------------------
    # Auto Filter
    # --------------------------------------------------------

    if (
        worksheet.max_row
        >=
        1
        and
        worksheet.max_column
        >=
        1
    ):

        worksheet.auto_filter.ref = (
            worksheet.dimensions
        )

    # --------------------------------------------------------
    # Header Fill
    # --------------------------------------------------------

    header_fill = (
        PatternFill(
            fill_type="solid",
            fgColor="D9EAF7",
        )
    )

    # --------------------------------------------------------
    # Border
    # --------------------------------------------------------

    thin_side = (
        Side(
            style="thin",
            color="D9D9D9",
        )
    )

    border = (
        Border(
            left=thin_side,
            right=thin_side,
            top=thin_side,
            bottom=thin_side,
        )
    )

    # --------------------------------------------------------
    # Header Style
    # --------------------------------------------------------

    for cell in worksheet[1]:

        cell.font = (
            Font(
                bold=True
            )
        )

        cell.fill = (
            header_fill
        )

        cell.alignment = (
            Alignment(
                horizontal="center",
                vertical="center",
                wrap_text=True,
            )
        )

        cell.border = (
            border
        )

    # --------------------------------------------------------
    # Body Style
    # --------------------------------------------------------

    for row in worksheet.iter_rows(
        min_row=2
    ):

        for cell in row:

            cell.alignment = (
                Alignment(
                    vertical="top",
                    wrap_text=True,
                )
            )

            cell.border = (
                border
            )

    # --------------------------------------------------------
    # 欄寬
    # --------------------------------------------------------

    if column_widths:

        for column, width in (
            column_widths.items()
        ):

            worksheet.column_dimensions[
                column
            ].width = width


# ============================================================
# 取得五大核心維度
# ============================================================

def get_core_dimensions(
    evaluation,
):

    evaluation = (
        to_dict(
            evaluation
        )
    )

    dimensions = (
        evaluation.get(
            "core_dimensions",
            {}
        )
        or
        {}
    )

    # --------------------------------------------------------
    # 如果 core_dimensions 本身是 Pydantic
    # --------------------------------------------------------

    if not isinstance(
        dimensions,
        dict,
    ):

        dimensions = (
            to_dict(
                dimensions
            )
        )

    result = {}

    for key in (
        CORE_DIMENSION_ORDER
    ):

        value = (
            dimensions.get(
                key,
                0,
            )
        )

        # ----------------------------------------------------
        # 如果格式是：
        #
        # {
        #   "score": 82
        # }
        # ----------------------------------------------------

        if isinstance(
            value,
            dict,
        ):

            value = (
                value.get(
                    "score",
                    0,
                )
            )

        try:

            value = float(
                value
            )

        except Exception:

            value = 0.0

        result[
            key
        ] = value

    return result


# ============================================================
# Summary DataFrame
# ============================================================

def build_summary_dataframe(
    *,
    candidate_name,
    job_name,
    job_code,
    interview_time,
    records,
    evaluation,
):

    evaluation = (
        to_dict(
            evaluation
        )
    )

    dimensions = (
        get_core_dimensions(
            evaluation
        )
    )

    red_flags = (
        evaluation.get(
            "red_flags",
            [],
        )
        or
        []
    )

    rows = [

        {
            "欄位":
                "候選人姓名",

            "內容":
                candidate_name,
        },

        {
            "欄位":
                "應徵職缺",

            "內容":
                job_name,
        },

        {
            "欄位":
                "職缺代碼",

            "內容":
                job_code,
        },

        {
            "欄位":
                "面試時間",

            "內容":
                interview_time,
        },

        {
            "欄位":
                "完成主問題數",

            "內容":
                len(
                    records
                    or
                    []
                ),
        },

        {
            "欄位":
                "整體分數",

            "內容":
                evaluation.get(
                    "overall_score",
                    "",
                ),
        },

        {
            "欄位":
                "初篩結果",

            "內容":
                evaluation.get(
                    "screening_result",
                    "",
                ),
        },

        {
            "欄位":
                "Red Flag 數量",

            "內容":
                len(
                    red_flags
                ),
        },
    ]

    # --------------------------------------------------------
    # 加入五大維度
    # --------------------------------------------------------

    for key in (
        CORE_DIMENSION_ORDER
    ):

        rows.append(
            {
                "欄位":
                    CORE_DIMENSION_ZH[
                        key
                    ],

                "內容":
                    dimensions[
                        key
                    ],
            }
        )

    return (
        pd.DataFrame(
            rows,
            columns=[
                "欄位",
                "內容",
            ],
        )
    )


# ============================================================
# Question Scores DataFrame
# ============================================================

def build_question_scores_dataframe(
    evaluation,
):

    evaluation = (
        to_dict(
            evaluation
        )
    )

    scores = (
        evaluation.get(
            "question_scores",
            [],
        )
        or
        []
    )

    rows = []

    for index, item in enumerate(
        scores,
        start=1,
    ):

        item = (
            to_dict(
                item
            )
        )

        dimension = str(
            item.get(
                "core_dimension",
                "",
            )
            or
            ""
        )

        rows.append(
            {

                "題號":
                    item.get(
                        "question_number",
                        index,
                    ),

                "題目":
                    normalize_cell_value(
                        item.get(
                            "question",
                            "",
                        )
                    ),

                "題型":
                    normalize_cell_value(
                        item.get(
                            "question_type",
                            "",
                        )
                    ),

                "核心維度":
                    CORE_DIMENSION_ZH.get(
                        dimension,
                        dimension,
                    ),

                "Target Skill":
                    normalize_cell_value(
                        item.get(
                            "target_skill",
                            "",
                        )
                    ),

                "Expected Keywords 分數":
                    item.get(
                        "keyword_score",
                        "",
                    ),

                "Expected Keywords 理由":
                    normalize_cell_value(
                        item.get(
                            "keyword_reason",
                            "",
                        )
                    ),

                "Question Type 分數":
                    item.get(
                        "question_type_score",
                        "",
                    ),

                "Question Type 理由":
                    normalize_cell_value(
                        item.get(
                            "question_type_reason",
                            "",
                        )
                    ),

                "Target Skill 分數":
                    item.get(
                        "target_skill_score",
                        "",
                    ),

                "Target Skill 理由":
                    normalize_cell_value(
                        item.get(
                            "target_skill_reason",
                            "",
                        )
                    ),

                "原始分數":
                    item.get(
                        "raw_score",
                        "",
                    ),

                "Red Flag":
                    normalize_cell_value(
                        item.get(
                            "red_flag_level",
                            "None",
                        )
                    ),

                "Penalty":
                    item.get(
                        "penalty",
                        0,
                    ),

                "Red Flag 理由":
                    normalize_cell_value(
                        item.get(
                            "reason",
                            "",
                        )
                    ),

                "最終分數":
                    item.get(
                        "final_score",
                        "",
                    ),

                "AI 證據摘要":
                    normalize_cell_value(
                        item.get(
                            "evidence_summary",
                            "",
                        )
                    ),

                "本題優勢":
                    normalize_cell_value(
                        item.get(
                            "strengths",
                            [],
                        )
                    ),

                "改善建議":
                    normalize_cell_value(
                        item.get(
                            "improvements",
                            [],
                        )
                    ),
            }
        )

    return (
        pd.DataFrame(
            rows,
            columns=[

                "題號",

                "題目",

                "題型",

                "核心維度",

                "Target Skill",

                "Expected Keywords 分數",

                "Expected Keywords 理由",

                "Question Type 分數",

                "Question Type 理由",

                "Target Skill 分數",

                "Target Skill 理由",

                "原始分數",

                "Red Flag",

                "Penalty",

                "Red Flag 理由",

                "最終分數",

                "AI 證據摘要",

                "本題優勢",

                "改善建議",
            ],
        )
    )


# ============================================================
# Interview Record DataFrame
# ============================================================

def build_interview_record_dataframe(
    records,
):

    rows = []

    for question_number, record in enumerate(
        records
        or
        [],
        start=1,
    ):

        record = (
            record
            or
            {}
        )

        dimension = str(
            record.get(
                "core_dimension",
                "",
            )
            or
            ""
        )

        dimension_zh = (
            CORE_DIMENSION_ZH.get(
                dimension,
                dimension,
            )
        )

        # ====================================================
        # 主問題
        # ====================================================

        rows.append(
            {

                "題號":
                    question_number,

                "類型":
                    "主問題",

                "題型":
                    record.get(
                        "question_type",
                        "",
                    ),

                "核心維度":
                    dimension_zh,

                "Target Skill":
                    record.get(
                        "target_skill",
                        "",
                    ),

                "問題":
                    record.get(
                        "question",
                        "",
                    ),

                "回答":
                    record.get(
                        "main_answer",
                        "",
                    ),

                "錄音路徑":
                    record.get(
                        "main_audio_path",
                        "",
                    ),

                "AI追問原因":
                    "",
            }
        )

        # ====================================================
        # Followups
        # ====================================================

        followups = (
            record.get(
                "followups",
                [],
            )
            or
            []
        )

        for followup_number, followup in enumerate(
            followups,
            start=1,
        ):

            followup = (
                followup
                or
                {}
            )

            rows.append(
                {

                    "題號":
                        question_number,

                    "類型":
                        (
                            f"AI追問 "
                            f"{followup_number}"
                        ),

                    "題型":
                        record.get(
                            "question_type",
                            "",
                        ),

                    "核心維度":
                        dimension_zh,

                    "Target Skill":
                        record.get(
                            "target_skill",
                            "",
                        ),

                    "問題":
                        followup.get(
                            "question",
                            "",
                        ),

                    "回答":
                        followup.get(
                            "answer",
                            "",
                        ),

                    "錄音路徑":
                        followup.get(
                            "audio_path",
                            "",
                        ),

                    "AI追問原因":
                        followup.get(
                            "reason",
                            "",
                        ),
                }
            )

    return (
        pd.DataFrame(
            rows,
            columns=[

                "題號",

                "類型",

                "題型",

                "核心維度",

                "Target Skill",

                "問題",

                "回答",

                "錄音路徑",

                "AI追問原因",
            ],
        )
    )


# ============================================================
# HR Report DataFrame
# ============================================================

def build_hr_report_dataframe(
    evaluation,
):

    evaluation = (
        to_dict(
            evaluation
        )
    )

    rows = []

    # ========================================================
    # 基本結果
    # ========================================================

    rows.append(
        {

            "類別":
                "整體分數",

            "內容":
                evaluation.get(
                    "overall_score",
                    "",
                ),
        }
    )

    rows.append(
        {

            "類別":
                "初篩結果",

            "內容":
                evaluation.get(
                    "screening_result",
                    "",
                ),
        }
    )

    # ========================================================
    # Overall Strengths
    # ========================================================

    strengths = (
        evaluation.get(
            "overall_strengths",
            [],
        )
        or
        []
    )

    if strengths:

        for item in strengths:

            rows.append(
                {

                    "類別":
                        "整體優勢",

                    "內容":
                        normalize_cell_value(
                            item
                        ),
                }
            )

    else:

        rows.append(
            {

                "類別":
                    "整體優勢",

                "內容":
                    "",
            }
        )

    # ========================================================
    # Improvements
    # ========================================================

    improvements = (
        evaluation.get(
            "overall_improvements",
            [],
        )
        or
        []
    )

    if improvements:

        for item in improvements:

            rows.append(
                {

                    "類別":
                        "建議改善方向",

                    "內容":
                        normalize_cell_value(
                            item
                        ),
                }
            )

    else:

        rows.append(
            {

                "類別":
                    "建議改善方向",

                "內容":
                    "",
            }
        )

    # ========================================================
    # Red Flags
    # ========================================================

    red_flags = (
        evaluation.get(
            "red_flags",
            [],
        )
        or
        []
    )

    if not red_flags:

        rows.append(
            {

                "類別":
                    "Red Flag",

                "內容":
                    "本次面試未偵測到明顯 Red Flag。",
            }
        )

    else:

        for flag in red_flags:

            if isinstance(
                flag,
                dict,
            ):

                level = (
                    flag.get(
                        "level",
                        ""
                    )
                )

                reason = (
                    flag.get(
                        "reason",
                        ""
                    )
                )

                content = (
                    f"{level}：{reason}"
                )

            else:

                content = str(
                    flag
                )

            rows.append(
                {

                    "類別":
                        "Red Flag",

                    "內容":
                        content,
                }
            )

    # ========================================================
    # HR Summary
    # ========================================================

    rows.append(
        {

            "類別":
                "HR 初篩摘要",

            "內容":
                normalize_cell_value(
                    evaluation.get(
                        "hr_summary",
                        "",
                    )
                ),
        }
    )

    return (
        pd.DataFrame(
            rows,
            columns=[
                "類別",
                "內容",
            ],
        )
    )


# ============================================================
# 建立 Excel
#
# 回傳 BytesIO
# ============================================================

def create_evaluation_excel(
    *,
    candidate_name,
    job_name,
    job_code="",
    interview_time="",
    records=None,
    evaluation=None,
):

    records = (
        records
        or
        []
    )

    evaluation = (
        to_dict(
            evaluation
        )
    )

    output = (
        BytesIO()
    )

    # ========================================================
    # 建立 DataFrame
    # ========================================================

    summary_df = (
        build_summary_dataframe(

            candidate_name=(
                candidate_name
            ),

            job_name=(
                job_name
            ),

            job_code=(
                job_code
            ),

            interview_time=(
                interview_time
            ),

            records=(
                records
            ),

            evaluation=(
                evaluation
            ),
        )
    )

    question_scores_df = (
        build_question_scores_dataframe(
            evaluation
        )
    )

    interview_record_df = (
        build_interview_record_dataframe(
            records
        )
    )

    hr_report_df = (
        build_hr_report_dataframe(
            evaluation
        )
    )

    # ========================================================
    # 寫入 Excel
    # ========================================================

    with pd.ExcelWriter(

        output,

        engine="openpyxl",

    ) as writer:

        # ----------------------------------------------------
        # Summary
        # ----------------------------------------------------

        summary_df.to_excel(
            writer,
            sheet_name="Summary",
            index=False,
        )

        # ----------------------------------------------------
        # Question Scores
        # ----------------------------------------------------

        question_scores_df.to_excel(
            writer,
            sheet_name="Question_Scores",
            index=False,
        )

        # ----------------------------------------------------
        # Interview Record
        # ----------------------------------------------------

        interview_record_df.to_excel(
            writer,
            sheet_name="Interview_Record",
            index=False,
        )

        # ----------------------------------------------------
        # HR Report
        # ----------------------------------------------------

        hr_report_df.to_excel(
            writer,
            sheet_name="HR_Report",
            index=False,
        )

        workbook = (
            writer.book
        )

        # ====================================================
        # Summary 格式
        # ====================================================

        format_worksheet(
            workbook[
                "Summary"
            ],
            {
                "A": 28,
                "B": 55,
            },
        )

        # ====================================================
        # Question Scores 格式
        # ====================================================

        format_worksheet(
            workbook[
                "Question_Scores"
            ],
            {

                "A": 8,

                "B": 70,

                "C": 15,

                "D": 25,

                "E": 35,

                "F": 20,

                "G": 75,

                "H": 20,

                "I": 75,

                "J": 20,

                "K": 75,

                "L": 15,

                "M": 15,

                "N": 12,

                "O": 70,

                "P": 15,

                "Q": 90,

                "R": 60,

                "S": 60,
            },
        )

        # ====================================================
        # Interview Record 格式
        # ====================================================

        format_worksheet(
            workbook[
                "Interview_Record"
            ],
            {

                "A": 8,

                "B": 18,

                "C": 15,

                "D": 25,

                "E": 35,

                "F": 80,

                "G": 100,

                "H": 75,

                "I": 90,
            },
        )

        # ====================================================
        # HR Report 格式
        # ====================================================

        format_worksheet(
            workbook[
                "HR_Report"
            ],
            {

                "A": 25,

                "B": 110,
            },
        )

    # ========================================================
    # 回到檔案開頭
    # ========================================================

    output.seek(
        0
    )

    return output


# ============================================================
# 給 Streamlit download_button 使用
#
# 回傳 bytes
# ============================================================

def get_evaluation_excel_bytes(
    *,
    candidate_name,
    job_name,
    job_code="",
    interview_time="",
    records=None,
    evaluation=None,
):

    excel_file = (
        create_evaluation_excel(

            candidate_name=(
                candidate_name
            ),

            job_name=(
                job_name
            ),

            job_code=(
                job_code
            ),

            interview_time=(
                interview_time
            ),

            records=(
                records
            ),

            evaluation=(
                evaluation
            ),
        )
    )

    return (
        excel_file.getvalue()
    )


# ============================================================
# 儲存 Excel 到磁碟
#
# reports/評分報告/
# ============================================================

def save_evaluation_excel_to_disk(
    *,
    candidate_name,
    job_name,
    job_code="",
    interview_time="",
    records=None,
    evaluation=None,
):

    # --------------------------------------------------------
    # 確保資料夾存在
    # --------------------------------------------------------

    REPORT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    # --------------------------------------------------------
    # 建立 Excel
    # --------------------------------------------------------

    excel_file = (
        create_evaluation_excel(

            candidate_name=(
                candidate_name
            ),

            job_name=(
                job_name
            ),

            job_code=(
                job_code
            ),

            interview_time=(
                interview_time
            ),

            records=(
                records
            ),

            evaluation=(
                evaluation
            ),
        )
    )

    # --------------------------------------------------------
    # Filename
    # --------------------------------------------------------

    filename = (

        f"{safe_filename(candidate_name)}_"

        f"{safe_filename(job_code or job_name)}_"

        f"AI初篩評估報告.xlsx"
    )

    file_path = (
        REPORT_DIR
        /
        filename
    )

    # --------------------------------------------------------
    # Write
    # --------------------------------------------------------

    with open(
        file_path,
        "wb",
    ) as file:

        file.write(
            excel_file.getvalue()
        )

    return (
        file_path
    )
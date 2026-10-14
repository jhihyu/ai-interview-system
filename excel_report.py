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


# ==================================================
# Excel 儲存位置
# ==================================================
#
# 本機：
#   /Users/apple/Documents/二技/二技專題/徵的就是你/面試者
#
# Streamlit Cloud：
#   /tmp/interview_reports
#
# 注意：
# Streamlit Cloud 的 /tmp 是暫存空間，
# 重新部署或重啟後檔案可能消失，
# 因此雲端版仍建議搭配「下載 Excel」按鈕或 Supabase 永久保存。
# ==================================================

LOCAL_REPORT_DIR = Path(
    "/Users/apple/Documents/二技/二技專題/徵的就是你/"
    "面試者"
)

if LOCAL_REPORT_DIR.parent.exists():
    EXCEL_REPORT_DIR = LOCAL_REPORT_DIR
else:
    EXCEL_REPORT_DIR = Path(
        "/tmp/interview_reports"
    )

EXCEL_REPORT_DIR.mkdir(
    parents=True,
    exist_ok=True,
)


# ==================================================
# 安全檔名
# ==================================================

def safe_filename(name):
    """
    將姓名轉成安全的 Excel 檔名。
    """

    name = str(
        name or ""
    ).strip()

    name = re.sub(
        r'[\\/:*?"<>|]',
        "_",
        name,
    )

    return (
        name
        or
        "未命名面試者"
    )


# ==================================================
# Excel 內容安全處理
# ==================================================

def normalize_cell_value(value):
    """
    將可能是 list / dict / None 的內容
    轉成 Excel 可以安全寫入的文字。
    """

    if value is None:
        return ""

    if isinstance(
        value,
        str,
    ):
        return value

    if isinstance(
        value,
        (int, float),
    ):
        return value

    if isinstance(
        value,
        list,
    ):
        return "\n".join(
            str(item)
            for item in value
        )

    if isinstance(
        value,
        dict,
    ):
        return "\n".join(
            f"{key}：{item}"
            for key, item
            in value.items()
        )

    return str(value)


# ==================================================
# Excel 工作表排版
# ==================================================

def format_worksheet(
    worksheet,
    column_widths=None,
):
    worksheet.freeze_panes = (
        "A2"
    )

    worksheet.auto_filter.ref = (
        worksheet.dimensions
    )

    header_fill = PatternFill(
        fill_type="solid",
        fgColor="D9EAF7",
    )

    thin_side = Side(
        style="thin",
        color="D9D9D9",
    )

    border = Border(
        left=thin_side,
        right=thin_side,
        top=thin_side,
        bottom=thin_side,
    )

    # 標題列
    for cell in worksheet[1]:
        cell.font = Font(
            bold=True
        )

        cell.fill = header_fill

        cell.alignment = Alignment(
            horizontal="center",
            vertical="center",
            wrap_text=True,
        )

        cell.border = border

    # 內容
    for row in worksheet.iter_rows(
        min_row=2
    ):
        for cell in row:
            cell.alignment = Alignment(
                vertical="top",
                wrap_text=True,
            )

            cell.border = border

    # 指定欄寬
    if column_widths:
        for column, width in (
            column_widths.items()
        ):
            worksheet.column_dimensions[
                column
            ].width = width


# ==================================================
# 建立 Excel 評分報告
# ==================================================

def create_evaluation_excel(
    manager_result,
    hr_result,
    manager_score,
    hr_score,
    manager_passing,
    hr_passing,
    final_score,
    manager_answers,
    hr_answers,
    candidate_name="",
    job_name="",
):
    """
    建立完整 Excel 評分報告，
    回傳 BytesIO。
    """

    output = BytesIO()

    # ==================================================
    # 1. 基本資料與總分
    # ==================================================

    basic_df = pd.DataFrame(
        [
            {
                "欄位":
                    "面試者姓名",

                "內容":
                    normalize_cell_value(
                        candidate_name
                    ),
            },

            {
                "欄位":
                    "應徵職缺",

                "內容":
                    normalize_cell_value(
                        job_name
                    ),
            },

            {
                "欄位":
                    "主管面試加權分數",

                "內容":
                    manager_score,
            },

            {
                "欄位":
                    "主管面試通過門檻",

                "內容":
                    manager_passing,
            },

            {
                "欄位":
                    "HR 面試加權分數",

                "內容":
                    hr_score,
            },

            {
                "欄位":
                    "HR 面試通過門檻",

                "內容":
                    hr_passing,
            },

            {
                "欄位":
                    "最終綜合分數",

                "內容":
                    final_score,
            },
        ]
    )

    # ==================================================
    # 2. 五大面向評分
    # ==================================================

    score_names = {
        "hard_skills":
            "Hard Skills",

        "soft_skills":
            "Soft Skills",

        "motivation":
            "Motivation",

        "culture_fit":
            "Culture Fit",

        "potential":
            "Potential",
    }

    score_rows = []

    for stage, result in [
        (
            "主管面試",
            manager_result,
        ),
        (
            "HR 面試",
            hr_result,
        ),
    ]:
        result = result or {}

        for key, display_name in (
            score_names.items()
        ):
            item = (
                result.get(
                    key,
                    {},
                )
                or
                {}
            )

            score_rows.append(
                {
                    "階段":
                        stage,

                    "評分面向":
                        display_name,

                    "分數":
                        item.get(
                            "score",
                            "",
                        ),

                    "AI判斷理由":
                        normalize_cell_value(
                            item.get(
                                "reason",
                                "",
                            )
                        ),
                }
            )

    score_df = pd.DataFrame(
        score_rows
    )

    # ==================================================
    # 3. 優勢與改善
    # ==================================================

    improvement_rows = []

    for stage, result in [
        (
            "主管面試",
            manager_result,
        ),
        (
            "HR 面試",
            hr_result,
        ),
    ]:
        result = result or {}

        strengths = (
            result.get(
                "strengths",
                [],
            )
            or
            []
        )

        for strength in strengths:
            improvement_rows.append(
                {
                    "階段":
                        stage,

                    "類型":
                        "優勢",

                    "項目":
                        normalize_cell_value(
                            strength
                        ),

                    "判斷依據":
                        "",

                    "為什麼重要":
                        "",

                    "改善方式":
                        "",
                }
            )

        improvements = (
            result.get(
                "improvements",
                [],
            )
            or
            []
        )

        for item in improvements:
            item = item or {}

            improvement_rows.append(
                {
                    "階段":
                        stage,

                    "類型":
                        "待改善",

                    "項目":
                        normalize_cell_value(
                            item.get(
                                "problem",
                                "",
                            )
                        ),

                    "判斷依據":
                        normalize_cell_value(
                            item.get(
                                "evidence",
                                "",
                            )
                        ),

                    "為什麼重要":
                        normalize_cell_value(
                            item.get(
                                "why_it_matters",
                                "",
                            )
                        ),

                    "改善方式":
                        normalize_cell_value(
                            item.get(
                                "how_to_improve",
                                "",
                            )
                        ),
                }
            )

    improvement_df = pd.DataFrame(
        improvement_rows,
        columns=[
            "階段",
            "類型",
            "項目",
            "判斷依據",
            "為什麼重要",
            "改善方式",
        ],
    )

    # ==================================================
    # 4. 逐題診斷
    # ==================================================

    diagnosis_rows = []

    for stage, result in [
        (
            "主管面試",
            manager_result,
        ),
        (
            "HR 面試",
            hr_result,
        ),
    ]:
        result = result or {}

        diagnosis_list = (
            result.get(
                "question_diagnosis",
                [],
            )
            or
            []
        )

        for item in diagnosis_list:
            item = item or {}

            missing_points = (
                item.get(
                    "missing_points",
                    [],
                )
                or
                []
            )

            diagnosis_rows.append(
                {
                    "階段":
                        stage,

                    "題號":
                        item.get(
                            "question_number",
                            "",
                        ),

                    "題目":
                        normalize_cell_value(
                            item.get(
                                "question",
                                "",
                            )
                        ),

                    "回答完整度":
                        item.get(
                            "completeness_score",
                            "",
                        ),

                    "缺少內容":
                        "、".join(
                            str(x)
                            for x
                            in missing_points
                        ),

                    "AI可能追問":
                        normalize_cell_value(
                            item.get(
                                "possible_followup",
                                "",
                            )
                        ),
                }
            )

    diagnosis_df = pd.DataFrame(
        diagnosis_rows,
        columns=[
            "階段",
            "題號",
            "題目",
            "回答完整度",
            "缺少內容",
            "AI可能追問",
        ],
    )

    # ==================================================
    # 5. 完整面試紀錄
    # ==================================================

    interview_rows = []

    for stage, records in [
        (
            "主管面試",
            manager_answers,
        ),
        (
            "HR 面試",
            hr_answers,
        ),
    ]:
        for question_number, record in enumerate(
            records or [],
            start=1,
        ):
            record = record or {}

            # 主問題
            interview_rows.append(
                {
                    "階段":
                        stage,

                    "題號":
                        question_number,

                    "類型":
                        "主問題",

                    "內容":
                        normalize_cell_value(
                            record.get(
                                "question",
                                "",
                            )
                        ),
                }
            )

            # 主回答
            interview_rows.append(
                {
                    "階段":
                        stage,

                    "題號":
                        question_number,

                    "類型":
                        "主回答",

                    "內容":
                        normalize_cell_value(
                            record.get(
                                "main_answer",
                                "",
                            )
                        ),
                }
            )

            # 追問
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

                # AI 追問
                interview_rows.append(
                    {
                        "階段":
                            stage,

                        "題號":
                            question_number,

                        "類型":
                            f"AI追問"
                            f"{followup_number}",

                        "內容":
                            normalize_cell_value(
                                followup.get(
                                    "question",
                                    "",
                                )
                            ),
                    }
                )

                # 追問回答
                interview_rows.append(
                    {
                        "階段":
                            stage,

                        "題號":
                            question_number,

                        "類型":
                            f"追問回答"
                            f"{followup_number}",

                        "內容":
                            normalize_cell_value(
                                followup.get(
                                    "answer",
                                    "",
                                )
                            ),
                    }
                )

                # AI 追問原因
                interview_rows.append(
                    {
                        "階段":
                            stage,

                        "題號":
                            question_number,

                        "類型":
                            f"AI追問原因"
                            f"{followup_number}",

                        "內容":
                            normalize_cell_value(
                                followup.get(
                                    "reason",
                                    "",
                                )
                            ),
                    }
                )

    interview_df = pd.DataFrame(
        interview_rows,
        columns=[
            "階段",
            "題號",
            "類型",
            "內容",
        ],
    )

    # ==================================================
    # 6. AI 整體評論
    # ==================================================

    overall_df = pd.DataFrame(
        [
            {
                "階段":
                    "主管面試",

                "AI整體評論":
                    normalize_cell_value(
                        (
                            manager_result
                            or
                            {}
                        ).get(
                            "overall_comment",
                            "",
                        )
                    ),
            },

            {
                "階段":
                    "HR 面試",

                "AI整體評論":
                    normalize_cell_value(
                        (
                            hr_result
                            or
                            {}
                        ).get(
                            "overall_comment",
                            "",
                        )
                    ),
            },
        ]
    )

    # ==================================================
    # 寫入 Excel
    # ==================================================

    with pd.ExcelWriter(
        output,
        engine="openpyxl",
    ) as writer:

        basic_df.to_excel(
            writer,
            sheet_name=(
                "基本資料與總分"
            ),
            index=False,
        )

        score_df.to_excel(
            writer,
            sheet_name=(
                "五大面向評分"
            ),
            index=False,
        )

        improvement_df.to_excel(
            writer,
            sheet_name=(
                "優勢與改善"
            ),
            index=False,
        )

        diagnosis_df.to_excel(
            writer,
            sheet_name=(
                "逐題診斷"
            ),
            index=False,
        )

        interview_df.to_excel(
            writer,
            sheet_name=(
                "完整面試紀錄"
            ),
            index=False,
        )

        overall_df.to_excel(
            writer,
            sheet_name=(
                "AI整體評論"
            ),
            index=False,
        )

        workbook = writer.book

        # ------------------------------
        # 基本資料與總分
        # ------------------------------

        format_worksheet(
            workbook[
                "基本資料與總分"
            ],
            {
                "A": 28,
                "B": 35,
            },
        )

        # ------------------------------
        # 五大面向評分
        # ------------------------------

        format_worksheet(
            workbook[
                "五大面向評分"
            ],
            {
                "A": 15,
                "B": 20,
                "C": 12,
                "D": 80,
            },
        )

        # ------------------------------
        # 優勢與改善
        # ------------------------------

        format_worksheet(
            workbook[
                "優勢與改善"
            ],
            {
                "A": 15,
                "B": 15,
                "C": 35,
                "D": 55,
                "E": 55,
                "F": 55,
            },
        )

        # ------------------------------
        # 逐題診斷
        # ------------------------------

        format_worksheet(
            workbook[
                "逐題診斷"
            ],
            {
                "A": 15,
                "B": 10,
                "C": 70,
                "D": 15,
                "E": 50,
                "F": 60,
            },
        )

        # ------------------------------
        # 完整面試紀錄
        # ------------------------------

        format_worksheet(
            workbook[
                "完整面試紀錄"
            ],
            {
                "A": 15,
                "B": 10,
                "C": 20,
                "D": 90,
            },
        )

        # ------------------------------
        # AI 整體評論
        # ------------------------------

        format_worksheet(
            workbook[
                "AI整體評論"
            ],
            {
                "A": 15,
                "B": 90,
            },
        )

    output.seek(0)

    return output


# ==================================================
# 儲存到磁碟
# ==================================================

def save_evaluation_excel_to_disk(
    manager_result,
    hr_result,
    manager_score,
    hr_score,
    manager_passing,
    hr_passing,
    final_score,
    manager_answers,
    hr_answers,
    candidate_name,
    job_name,
):
    """
    將 Excel 評分報告儲存到：

    本機：
    /Users/apple/.../面試者

    Streamlit Cloud：
    /tmp/interview_reports

    回傳實際儲存路徑。
    """

    EXCEL_REPORT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    excel_file = (
        create_evaluation_excel(
            manager_result=(
                manager_result
            ),

            hr_result=(
                hr_result
            ),

            manager_score=(
                manager_score
            ),

            hr_score=(
                hr_score
            ),

            manager_passing=(
                manager_passing
            ),

            hr_passing=(
                hr_passing
            ),

            final_score=(
                final_score
            ),

            manager_answers=(
                manager_answers
            ),

            hr_answers=(
                hr_answers
            ),

            candidate_name=(
                candidate_name
            ),

            job_name=(
                job_name
            ),
        )
    )

    filename = (
        f"{safe_filename(candidate_name)}.xlsx"
    )

    file_path = (
        EXCEL_REPORT_DIR
        /
        filename
    )

    with open(
        file_path,
        "wb",
    ) as file:
        file.write(
            excel_file.getvalue()
        )

    return file_path


# ==================================================
# 給 Streamlit 下載使用
# ==================================================

def get_evaluation_excel_bytes(
    manager_result,
    hr_result,
    manager_score,
    hr_score,
    manager_passing,
    hr_passing,
    final_score,
    manager_answers,
    hr_answers,
    candidate_name,
    job_name,
):
    """
    直接回傳 Excel bytes。

    這個函式是給 Streamlit 的
    st.download_button() 使用。

    之後在 ui.py / app.py 中可以直接呼叫。
    """

    excel_file = (
        create_evaluation_excel(
            manager_result=(
                manager_result
            ),

            hr_result=(
                hr_result
            ),

            manager_score=(
                manager_score
            ),

            hr_score=(
                hr_score
            ),

            manager_passing=(
                manager_passing
            ),

            hr_passing=(
                hr_passing
            ),

            final_score=(
                final_score
            ),

            manager_answers=(
                manager_answers
            ),

            hr_answers=(
                hr_answers
            ),

            candidate_name=(
                candidate_name
            ),

            job_name=(
                job_name
            ),
        )
    )

    return excel_file.getvalue()

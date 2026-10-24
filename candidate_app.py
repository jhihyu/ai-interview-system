# ============================================================
# candidate_app.py
#
# AI 輔助人才初篩系統
# 候選人端
#
# 功能：
# 1. 候選人輸入姓名、選擇職缺
# 2. Interview Blueprint 自動抽題
# 3. 固定 WebRTC 麥克風
# 4. AI 語音播題
# 5. ASR 語音辨識
# 6. AI 動態追問
# 7. 主問題 / 追問錄音
# 8. 完成 6 題後 AI 統一評分
# 9. 儲存 interview.json
# 10. 儲存 evaluation.json
# 11. 儲存 summary.json
# 12. 候選人看不到評分結果
# ============================================================


import re

import pandas as pd
import streamlit as st


# ============================================================
# AI
# ============================================================

from aiagent import (
    evaluate_interview,
    generate_followup_question,
)


# ============================================================
# Voice
# ============================================================

from voice_interview import (
    clear_voice_turn,
    microphone_receiver_ready,
    render_interview_microphone,
    reset_all_voice_state,
    run_voice_turn,
)


# ============================================================
# Database
# ============================================================

from database import (
    save_complete_interview,
)


# ============================================================
# Streamlit
# ============================================================

st.set_page_config(
    page_title="AI 輔助人才初篩系統",
    page_icon="💼",
    layout="wide",
)


# ============================================================
# 系統設定
# ============================================================

EXCEL_PATH = "data/題庫.xlsx"

MAX_FOLLOWUPS = 3


# ============================================================
# Excel
# ============================================================

@st.cache_data
def load_data():

    # --------------------------------------------------------
    # Question Bank
    # --------------------------------------------------------

    question_bank = pd.read_excel(
        EXCEL_PATH,
        sheet_name="Question_Bank",
        engine="openpyxl",
    )

    # --------------------------------------------------------
    # Blueprint
    # --------------------------------------------------------

    interview_blueprint = pd.read_excel(
        EXCEL_PATH,
        sheet_name="Interview_Blueprint",
        engine="openpyxl",
    )

    # --------------------------------------------------------
    # Scoring
    # --------------------------------------------------------

    scoring_rubric = pd.read_excel(
        EXCEL_PATH,
        sheet_name="Scoring_Rubric",
        engine="openpyxl",
        header=None,
    )

    # --------------------------------------------------------
    # Red Flag
    # --------------------------------------------------------

    red_flag_rules = pd.read_excel(
        EXCEL_PATH,
        sheet_name="Red_Flag_Rules",
        engine="openpyxl",
        header=None,
    )

    # ========================================================
    # 清理欄位名稱
    # ========================================================

    for df in [
        question_bank,
        interview_blueprint,
    ]:

        df.columns = (
            df.columns
            .astype(str)
            .str.strip()
        )

    # ========================================================
    # Question Bank 文字欄位
    # ========================================================

    question_columns = [

        "Question_ID",
        "Question_Type",
        "Target_Role",
        "Core_Dimension",
        "Secondary_Tag",
        "Target_Skill",
        "Question_Text",
        "Probing_Angles",
        "Expected_Keywords",
        "Red_Flags",
    ]

    for column in question_columns:

        if column in question_bank.columns:

            question_bank[column] = (
                question_bank[column]
                .fillna("")
                .astype(str)
                .str.strip()
            )

    # ========================================================
    # Blueprint 文字欄位
    # ========================================================

    blueprint_columns = [

        "Target_Role",
        "Role_Display_Name",
        "Core_Dimension",
        "Allowed_Types",
        "Source_Priority",
        "Avoid_Same_Secondary_Tag",
    ]

    for column in blueprint_columns:

        if column in interview_blueprint.columns:

            interview_blueprint[column] = (
                interview_blueprint[column]
                .fillna("")
                .astype(str)
                .str.strip()
            )

    # ========================================================
    # Blueprint 數字欄位
    # ========================================================

    for column in [
        "Question_Count",
        "Order",
    ]:

        if column in interview_blueprint.columns:

            interview_blueprint[column] = (
                pd.to_numeric(
                    interview_blueprint[column],
                    errors="coerce",
                )
                .fillna(0)
                .astype(int)
            )

    return (
        question_bank,
        interview_blueprint,
        scoring_rubric,
        red_flag_rules,
    )


# ============================================================
# Load Excel
# ============================================================

try:

    (
        questions,
        interview_blueprint,
        scoring_rubric,
        red_flag_rules,
    ) = load_data()

except Exception as e:

    st.error(
        "❌ Excel 題庫讀取失敗"
    )

    st.exception(e)

    st.stop()


# ============================================================
# 必要欄位檢查
# ============================================================

QUESTION_REQUIRED_COLUMNS = [

    "Question_Type",
    "Target_Role",
    "Core_Dimension",
    "Secondary_Tag",
    "Target_Skill",
    "Question_Text",
    "Probing_Angles",
    "Expected_Keywords",
    "Red_Flags",
]


BLUEPRINT_REQUIRED_COLUMNS = [

    "Target_Role",
    "Role_Display_Name",
    "Core_Dimension",
    "Question_Count",
    "Allowed_Types",
    "Source_Priority",
    "Avoid_Same_Secondary_Tag",
    "Order",
]


for column in QUESTION_REQUIRED_COLUMNS:

    if column not in questions.columns:

        st.error(
            f"❌ Question_Bank 缺少欄位：{column}"
        )

        st.stop()


for column in BLUEPRINT_REQUIRED_COLUMNS:

    if column not in interview_blueprint.columns:

        st.error(
            f"❌ Interview_Blueprint 缺少欄位：{column}"
        )

        st.stop()


# ============================================================
# Helper
# ============================================================

def safe_value(
    row,
    column,
):

    try:

        value = row[
            column
        ]

        if pd.isna(
            value
        ):

            return ""

        return str(
            value
        ).strip()

    except Exception:

        return ""


# ============================================================
# Allowed Types
# ============================================================

def parse_allowed_types(
    value,
):

    if value is None:

        return []

    text = str(
        value
    ).strip()

    if not text:

        return []

    parts = re.split(
        r"[,，;/、|]+",
        text,
    )

    result = []

    for item in parts:

        item = item.strip()

        if (
            item
            and
            item not in result
        ):

            result.append(
                item
            )

    return result


# ============================================================
# Yes / No
# ============================================================

def is_yes(
    value,
):

    return (
        str(
            value or ""
        )
        .strip()
        .lower()
        in {
            "是",
            "yes",
            "y",
            "true",
            "1",
        }
    )


# ============================================================
# Job Options
#
# Target_Role
# → 系統代碼
#
# Role_Display_Name
# → 候選人看到的中文職缺
# ============================================================

def get_job_options():

    options = {}

    rows = (
        interview_blueprint[
            [
                "Target_Role",
                "Role_Display_Name",
            ]
        ]
        .drop_duplicates(
            subset=[
                "Target_Role"
            ]
        )
    )

    for _, row in rows.iterrows():

        code = str(
            row.get(
                "Target_Role",
                "",
            )
            or ""
        ).strip()

        display_name = str(
            row.get(
                "Role_Display_Name",
                "",
            )
            or ""
        ).strip()

        if not code:

            continue

        if (
            code.upper()
            ==
            "COMMON"
        ):

            continue

        if not display_name:

            display_name = code

        options[
            display_name
        ] = code

    return options


JOB_OPTIONS = (
    get_job_options()
)


# ============================================================
# Session State
# ============================================================

DEFAULT_STATE = {

    # --------------------------------------------------------
    # Page
    # --------------------------------------------------------

    "page":
        "home",

    # --------------------------------------------------------
    # Candidate
    # --------------------------------------------------------

    "candidate_name":
        "",

    "job":
        None,

    "job_code":
        None,

    # --------------------------------------------------------
    # Questions
    # --------------------------------------------------------

    "interview_questions":
        None,

    "question_index":
        0,

    # --------------------------------------------------------
    # Full interview records
    # --------------------------------------------------------

    "interview_records":
        [],

    # --------------------------------------------------------
    # main / followup
    # --------------------------------------------------------

    "phase":
        "main",

    # --------------------------------------------------------
    # Current Main
    # --------------------------------------------------------

    "current_main_answer":
        "",

    "current_main_audio_path":
        "",

    # --------------------------------------------------------
    # Current Followup
    # --------------------------------------------------------

    "followup_index":
        0,

    "current_followup_answers":
        [],

    "current_followup_question":
        "",

    "followup_reason":
        "",

    # --------------------------------------------------------
    # Evaluation
    # --------------------------------------------------------

    "evaluation_result":
        None,

    "evaluation_attempted":
        False,

    "evaluation_error":
        None,

    # --------------------------------------------------------
    # Database
    # --------------------------------------------------------

    "save_result":
        None,

    "data_saved":
        False,
}


for key, value in DEFAULT_STATE.items():

    if key not in st.session_state:

        if isinstance(
            value,
            list,
        ):

            st.session_state[
                key
            ] = value.copy()

        else:

            st.session_state[
                key
            ] = value


# ============================================================
# Reset Current Question
# ============================================================

def reset_current_question():

    st.session_state.phase = (
        "main"
    )

    st.session_state.current_main_answer = (
        ""
    )

    st.session_state.current_main_audio_path = (
        ""
    )

    st.session_state.followup_index = (
        0
    )

    st.session_state.current_followup_answers = (
        []
    )

    st.session_state.current_followup_question = (
        ""
    )

    st.session_state.followup_reason = (
        ""
    )


# ============================================================
# Reset Interview
# ============================================================

def reset_interview():

    st.session_state.interview_questions = (
        None
    )

    st.session_state.question_index = (
        0
    )

    st.session_state.interview_records = (
        []
    )

    st.session_state.evaluation_result = (
        None
    )

    st.session_state.evaluation_attempted = (
        False
    )

    st.session_state.evaluation_error = (
        None
    )

    st.session_state.save_result = (
        None
    )

    st.session_state.data_saved = (
        False
    )

    reset_current_question()

    reset_all_voice_state()


# ============================================================
# Blueprint 抽題
# ============================================================

def build_interview_questions(
    job_code,
):

    blueprint = (
        interview_blueprint[
            interview_blueprint[
                "Target_Role"
            ]
            ==
            str(
                job_code
            ).strip()
        ]
        .copy()
        .sort_values(
            by="Order",
            kind="stable",
        )
        .reset_index(
            drop=True
        )
    )

    if blueprint.empty:

        return pd.DataFrame(
            columns=questions.columns
        )

    selected_rows = []

    used_questions = set()

    used_tags = set()

    # ========================================================
    # Blueprint Rules
    # ========================================================

    for _, rule in blueprint.iterrows():

        dimension = str(
            rule[
                "Core_Dimension"
            ]
        ).strip()

        count = int(
            rule[
                "Question_Count"
            ]
        )

        allowed_types = (
            parse_allowed_types(
                rule[
                    "Allowed_Types"
                ]
            )
        )

        avoid_same_tag = (
            is_yes(
                rule[
                    "Avoid_Same_Secondary_Tag"
                ]
            )
        )

        order = int(
            rule[
                "Order"
            ]
        )

        if count <= 0:

            continue

        # ----------------------------------------------------
        # Dimension
        # ----------------------------------------------------

        pool = (
            questions[
                questions[
                    "Core_Dimension"
                ]
                ==
                dimension
            ]
            .copy()
        )

        # ----------------------------------------------------
        # Type
        # ----------------------------------------------------

        if allowed_types:

            pool = (
                pool[
                    pool[
                        "Question_Type"
                    ]
                    .isin(
                        allowed_types
                    )
                ]
            )

        # ----------------------------------------------------
        # Role + COMMON
        # ----------------------------------------------------

        pool = (
            pool[
                pool[
                    "Target_Role"
                ]
                .isin(
                    [
                        job_code,
                        "COMMON",
                    ]
                )
            ]
        )

        # ----------------------------------------------------
        # Avoid duplicate question
        # ----------------------------------------------------

        pool = (
            pool[
                ~pool[
                    "Question_Text"
                ]
                .isin(
                    used_questions
                )
            ]
        )

        picked = []

        # ====================================================
        # Role Priority
        # ====================================================

        for role in [
            job_code,
            "COMMON",
        ]:

            need = (
                count
                -
                len(
                    picked
                )
            )

            if need <= 0:

                break

            role_pool = (
                pool[
                    pool[
                        "Target_Role"
                    ]
                    ==
                    role
                ]
                .copy()
            )

            # ------------------------------------------------
            # Avoid same Secondary Tag
            # ------------------------------------------------

            if (
                avoid_same_tag
                and
                used_tags
            ):

                preferred = (
                    role_pool[
                        ~role_pool[
                            "Secondary_Tag"
                        ]
                        .isin(
                            used_tags
                        )
                    ]
                )

                if not preferred.empty:

                    role_pool = (
                        preferred
                    )

            if role_pool.empty:

                continue

            take = min(
                need,
                len(
                    role_pool
                ),
            )

            sampled = (
                role_pool.sample(
                    n=take
                )
            )

            for _, row in sampled.iterrows():

                item = (
                    row.to_dict()
                )

                item[
                    "_Blueprint_Order"
                ] = order

                picked.append(
                    item
                )

                question_text = str(
                    row[
                        "Question_Text"
                    ]
                ).strip()

                used_questions.add(
                    question_text
                )

                tag = str(
                    row[
                        "Secondary_Tag"
                    ]
                ).strip()

                if tag:

                    used_tags.add(
                        tag
                    )

        # ====================================================
        # Fallback
        # ====================================================

        need = (
            count
            -
            len(
                picked
            )
        )

        if need > 0:

            fallback = (
                pool[
                    ~pool[
                        "Question_Text"
                    ]
                    .isin(
                        used_questions
                    )
                ]
                .copy()
            )

            if not fallback.empty:

                take = min(
                    need,
                    len(
                        fallback
                    ),
                )

                sampled = (
                    fallback.sample(
                        n=take
                    )
                )

                for _, row in sampled.iterrows():

                    item = (
                        row.to_dict()
                    )

                    item[
                        "_Blueprint_Order"
                    ] = order

                    picked.append(
                        item
                    )

                    question_text = str(
                        row[
                            "Question_Text"
                        ]
                    ).strip()

                    used_questions.add(
                        question_text
                    )

                    tag = str(
                        row[
                            "Secondary_Tag"
                        ]
                    ).strip()

                    if tag:

                        used_tags.add(
                            tag
                        )

        selected_rows.extend(
            picked
        )

    # ========================================================
    # Result
    # ========================================================

    if not selected_rows:

        return pd.DataFrame(
            columns=questions.columns
        )

    result = pd.DataFrame(
        selected_rows
    )

    result = (
        result
        .sort_values(
            by="_Blueprint_Order",
            kind="stable",
        )
        .drop(
            columns=[
                "_Blueprint_Order"
            ],
            errors="ignore",
        )
        .reset_index(
            drop=True
        )
    )

    return result


# ============================================================
# Save Current Question
# ============================================================

def save_current_question(
    current_question,
):

    record = {

        # ----------------------------------------------------
        # Question metadata
        # ----------------------------------------------------

        "question_id":
            safe_value(
                current_question,
                "Question_ID",
            ),

        "question_type":
            safe_value(
                current_question,
                "Question_Type",
            ),

        "target_role":
            safe_value(
                current_question,
                "Target_Role",
            ),

        "core_dimension":
            safe_value(
                current_question,
                "Core_Dimension",
            ),

        "secondary_tag":
            safe_value(
                current_question,
                "Secondary_Tag",
            ),

        "target_skill":
            safe_value(
                current_question,
                "Target_Skill",
            ),

        "question":
            safe_value(
                current_question,
                "Question_Text",
            ),

        # ----------------------------------------------------
        # Main answer
        # ----------------------------------------------------

        "main_answer":
            st.session_state
            .current_main_answer,

        "main_audio_path":
            st.session_state
            .current_main_audio_path,

        # ----------------------------------------------------
        # Followups
        # ----------------------------------------------------

        "followups":
            st.session_state
            .current_followup_answers
            .copy(),

        # ----------------------------------------------------
        # Scoring metadata
        # ----------------------------------------------------

        "probing_angles":
            safe_value(
                current_question,
                "Probing_Angles",
            ),

        "expected_keywords":
            safe_value(
                current_question,
                "Expected_Keywords",
            ),

        "red_flags":
            safe_value(
                current_question,
                "Red_Flags",
            ),
    }

    st.session_state[
        "interview_records"
    ].append(
        record
    )

    st.session_state.question_index += 1

    reset_current_question()


# ============================================================
# Home
# ============================================================

def home_page():

    st.title(
        "💼 AI 輔助人才初篩系統"
    )

    st.write(
        "歡迎參加本次線上 AI 初篩面試。"
    )

    st.write(
        "請選擇安靜且網路穩定的環境，"
        "並確認裝置具有可正常使用的麥克風。"
    )

    st.caption(
        "建議使用 Google Chrome、Microsoft Edge 或 Safari。"
    )

    st.divider()

    # ========================================================
    # Candidate Name
    # ========================================================

    candidate_name = (
        st.text_input(
            "候選人姓名",
            value=(
                st.session_state.get(
                    "candidate_name",
                    "",
                )
            ),
            placeholder="例如：王小明",
        )
    )

    # ========================================================
    # Jobs
    # ========================================================

    job_names = list(
        JOB_OPTIONS.keys()
    )

    if not job_names:

        st.error(
            "目前沒有可使用的職缺。"
        )

        return

    selected_job = (
        st.selectbox(
            "應徵職缺",
            options=job_names,
        )
    )

    job_code = (
        JOB_OPTIONS[
            selected_job
        ]
    )

    # ========================================================
    # Question Count
    # ========================================================

    blueprint_rows = (
        interview_blueprint[
            interview_blueprint[
                "Target_Role"
            ]
            ==
            job_code
        ]
    )

    expected_count = int(
        blueprint_rows[
            "Question_Count"
        ].sum()
    )

    st.info(
        f"""
**應徵職缺：{selected_job}**

本次面試共有 **{expected_count} 題主問題**。

系統可能依照你的回答內容進行 AI 動態追問。
"""
    )

    # ========================================================
    # Instructions
    # ========================================================

    st.markdown(
        """
### 📋 面試說明

1. 點選「開始 AI 初篩面試」
2. 瀏覽器詢問麥克風權限時請按「允許」
3. AI 會自動播放面試問題
4. 聽到「請開始回答」後開始作答
5. 回答完成時請清楚說出「回答完畢」
6. AI 可能依回答內容進行動態追問
7. 完成所有問題後，系統會自動提交面試資料
"""
    )

    st.warning(
        "面試進行期間請勿重新整理頁面或關閉瀏覽器。"
    )

    st.divider()

    # ========================================================
    # Start
    # ========================================================

    if st.button(
        "🚀 開始 AI 初篩面試",
        type="primary",
        use_container_width=True,
    ):

        if not candidate_name.strip():

            st.warning(
                "請先輸入候選人姓名。"
            )

            return

        reset_interview()

        picked = (
            build_interview_questions(
                job_code
            )
        )

        if (
            len(
                picked
            )
            <
            expected_count
        ):

            st.error(
                f"目前只能抽到 {len(picked)} 題，"
                f"但 Blueprint 需要 {expected_count} 題。"
            )

            return

        # ----------------------------------------------------
        # Candidate
        # ----------------------------------------------------

        st.session_state.candidate_name = (
            candidate_name.strip()
        )

        # ----------------------------------------------------
        # Job
        # ----------------------------------------------------

        st.session_state.job = (
            selected_job
        )

        st.session_state.job_code = (
            job_code
        )

        # ----------------------------------------------------
        # Questions
        # ----------------------------------------------------

        st.session_state.interview_questions = (
            picked
        )

        st.session_state.question_index = (
            0
        )

        # ----------------------------------------------------
        # Go Interview
        # ----------------------------------------------------

        st.session_state.page = (
            "interview"
        )

        st.rerun()


# ============================================================
# Complete Interview
#
# 1. AI Evaluation
# 2. Save JSON
# 3. Finish Page
# ============================================================

def complete_interview():

    # ========================================================
    # 防止 Streamlit rerun 重複評分
    # ========================================================

    if not (
        st.session_state
        .evaluation_attempted
    ):

        st.session_state.evaluation_attempted = (
            True
        )

        try:

            # =================================================
            # AI 統一評分
            # =================================================

            result = (
                evaluate_interview(

                    records=(
                        st.session_state
                        .interview_records
                    ),

                    job_name=(
                        st.session_state
                        .job
                    ),

                    stage_name=(
                        "AI 初篩面試"
                    ),
                )
            )

            st.session_state.evaluation_result = (
                result
            )

            st.session_state.evaluation_error = (
                None
            )

            # =================================================
            # 儲存整場面試
            #
            # 使用 voice_interview.py 已建立的
            # interview_recording_session_id
            #
            # 所以 WAV + JSON 會在同一個資料夾
            # =================================================

            if not (
                st.session_state
                .data_saved
            ):

                save_result = (
                    save_complete_interview(

                        candidate_name=(
                            st.session_state
                            .candidate_name
                        ),

                        job_name=(
                            st.session_state
                            .job
                        ),

                        job_code=(
                            st.session_state
                            .job_code
                        ),

                        interview_records=(
                            st.session_state
                            .interview_records
                        ),

                        evaluation_result=(
                            result
                        ),

                        session_id=(
                            st.session_state.get(
                                "interview_recording_session_id"
                            )
                        ),
                    )
                )

                st.session_state.save_result = (
                    save_result
                )

                st.session_state.data_saved = (
                    True
                )

        # ====================================================
        # 評分或儲存錯誤
        #
        # 候選人端不直接顯示技術錯誤
        # ====================================================

        except Exception as e:

            st.session_state.evaluation_error = (
                str(e)
            )

            print(
                "[完整面試提交失敗]",
                e,
            )

    # ========================================================
    # Finish
    # ========================================================

    st.session_state.page = (
        "finish"
    )

    st.rerun()


# ============================================================
# Interview
# ============================================================

def interview_page():

    current_questions = (
        st.session_state
        .interview_questions
    )

    # ========================================================
    # No Questions
    # ========================================================

    if (
        current_questions is None
        or
        len(
            current_questions
        )
        ==
        0
    ):

        st.error(
            "目前沒有可使用的面試題目。"
        )

        return

    index = (
        st.session_state
        .question_index
    )

    # ========================================================
    # 全部題目完成
    # ========================================================

    if (
        index
        >=
        len(
            current_questions
        )
    ):

        st.title(
            "⏳ 面試資料提交中"
        )

        st.info(
            "你已完成所有面試問題。"
        )

        with st.spinner(
            "系統正在整理與提交面試資料，請勿關閉頁面..."
        ):

            complete_interview()

        return

    # ========================================================
    # Current Question
    # ========================================================

    current_question = (
        current_questions.iloc[
            index
        ]
    )

    question_text = (
        safe_value(
            current_question,
            "Question_Text",
        )
    )

    core_dimension = (
        safe_value(
            current_question,
            "Core_Dimension",
        )
    )

    target_skill = (
        safe_value(
            current_question,
            "Target_Skill",
        )
    )

    if not question_text:

        st.warning(
            "題目載入中..."
        )

        st.rerun()

        return

    # ========================================================
    # Header
    # ========================================================

    st.title(
        "🎙️ AI 初篩面試"
    )

    st.caption(
        f"候選人："
        f"{st.session_state.candidate_name}"
        f" ｜ "
        f"職缺："
        f"{st.session_state.job}"
    )

    progress = (
        (index + 1)
        /
        len(
            current_questions
        )
    )

    st.progress(
        min(
            max(
                progress,
                0.0,
            ),
            1.0,
        )
    )

    st.caption(
        f"第 {index + 1} / "
        f"{len(current_questions)} 題"
    )

    st.divider()

    # ========================================================
    # 固定 WebRTC
    #
    # 整場面試永遠使用同一個：
    #
    # interview_microphone
    # ========================================================

    st.markdown(
        "### 🎙️ 麥克風"
    )

    webrtc_ctx = (
        render_interview_microphone()
    )

    # ========================================================
    # 麥克風還沒 Ready
    # ========================================================

    if not (
        microphone_receiver_ready(
            webrtc_ctx
        )
    ):

        st.info(
            "🎙️ 請允許瀏覽器使用麥克風。"
        )

        st.caption(
            "完成允許後，系統會自動開始面試。"
        )

        return

    st.success(
        "✅ 麥克風已連線"
    )

    st.divider()

    # ========================================================
    # MAIN
    # ========================================================

    if (
        st.session_state.phase
        ==
        "main"
    ):

        # ----------------------------------------------------
        # Question
        # ----------------------------------------------------

        st.markdown(
            "### 📌 面試問題"
        )

        st.subheader(
            question_text
        )

        # ----------------------------------------------------
        # Turn
        # ----------------------------------------------------

        turn_key = (
            f"main__{index}"
        )

        result = (
            run_voice_turn(

                prompt_text=(
                    question_text
                ),

                turn_key=(
                    turn_key
                ),

                webrtc_ctx=(
                    webrtc_ctx
                ),

                prompt_label=(
                    "AI 面試官"
                ),
            )
        )

        # ----------------------------------------------------
        # Still Running
        # ----------------------------------------------------

        if (
            result[
                "status"
            ]
            not in [
                "finished",
                "timeout",
            ]
        ):

            return

        # ====================================================
        # Main Answer
        # ====================================================

        main_answer = str(
            result.get(
                "answer",
                "",
            )
            or ""
        ).strip()

        main_audio_path = str(
            result.get(
                "audio_path",
                "",
            )
            or ""
        ).strip()

        # ====================================================
        # Empty
        # ====================================================

        if not main_answer:

            st.warning(
                "沒有辨識到有效回答，請重新回答一次。"
            )

            clear_voice_turn(
                turn_key
            )

            st.rerun()

            return

        # ====================================================
        # Save Main
        # ====================================================

        st.session_state.current_main_answer = (
            main_answer
        )

        st.session_state.current_main_audio_path = (
            main_audio_path
        )

        clear_voice_turn(
            turn_key
        )

        # ====================================================
        # AI Follow-up Decision
        # ====================================================

        try:

            with st.spinner(
                "🧠 AI 正在分析回答..."
            ):

                decision = (
                    generate_followup_question(

                        job_name=(
                            st.session_state
                            .job
                        ),

                        stage_name=(
                            "AI 初篩面試"
                        ),

                        question=(
                            question_text
                        ),

                        main_answer=(
                            main_answer
                        ),

                        category=(
                            core_dimension
                        ),

                        skill=(
                            target_skill
                        ),

                        probing_angles=(
                            safe_value(
                                current_question,
                                "Probing_Angles",
                            )
                        ),

                        expected_keywords=(
                            safe_value(
                                current_question,
                                "Expected_Keywords",
                            )
                        ),

                        red_flags=(
                            safe_value(
                                current_question,
                                "Red_Flags",
                            )
                        ),

                        previous_followups=[],
                    )
                )

            followup_question = str(
                decision.get(
                    "followup_question",
                    "",
                )
                or ""
            ).strip()

            # =================================================
            # Need Followup
            # =================================================

            if (
                decision.get(
                    "need_followup",
                    False,
                )
                and
                followup_question
            ):

                st.session_state.current_followup_question = (
                    followup_question
                )

                st.session_state.followup_reason = str(
                    decision.get(
                        "reason",
                        "",
                    )
                    or ""
                )

                st.session_state.followup_index = (
                    0
                )

                st.session_state.phase = (
                    "followup"
                )

                st.rerun()

                return

        except Exception as e:

            print(
                "[第一次追問判斷失敗]",
                e,
            )

        # ====================================================
        # No Followup
        # ====================================================

        save_current_question(
            current_question
        )

        st.rerun()

        return

    # ========================================================
    # FOLLOWUP
    # ========================================================

    current_followup = str(
        st.session_state
        .current_followup_question
        or ""
    ).strip()

    followup_index = (
        st.session_state
        .followup_index
    )

    # ========================================================
    # Safety
    # ========================================================

    if not current_followup:

        save_current_question(
            current_question
        )

        st.rerun()

        return

    # ========================================================
    # Display Main Question
    # ========================================================

    st.markdown(
        "### 📌 原始面試問題"
    )

    st.write(
        question_text
    )

    st.divider()

    # ========================================================
    # Followup
    # ========================================================

    st.markdown(
        "### 🔎 AI 追問"
    )

    st.subheader(
        current_followup
    )

    # ========================================================
    # Voice Turn
    #
    # 注意：
    # 仍然使用同一個 webrtc_ctx
    # ========================================================

    turn_key = (
        f"followup__"
        f"{index}__"
        f"{followup_index}"
    )

    result = (
        run_voice_turn(

            prompt_text=(
                current_followup
            ),

            turn_key=(
                turn_key
            ),

            webrtc_ctx=(
                webrtc_ctx
            ),

            prompt_label=(
                "AI 面試官"
            ),
        )
    )

    # ========================================================
    # Still Running
    # ========================================================

    if (
        result[
            "status"
        ]
        not in [
            "finished",
            "timeout",
        ]
    ):

        return

    # ========================================================
    # Followup Answer
    # ========================================================

    followup_answer = str(
        result.get(
            "answer",
            "",
        )
        or ""
    ).strip()

    followup_audio = str(
        result.get(
            "audio_path",
            "",
        )
        or ""
    ).strip()

    # ========================================================
    # Empty
    # ========================================================

    if not followup_answer:

        st.warning(
            "沒有辨識到有效回答，請重新回答一次。"
        )

        clear_voice_turn(
            turn_key
        )

        st.rerun()

        return

    # ========================================================
    # Save Followup
    # ========================================================

    st.session_state.current_followup_answers.append(

        {

            "question":
                current_followup,

            "answer":
                followup_answer,

            "audio_path":
                followup_audio,

            "reason":
                st.session_state
                .followup_reason,
        }
    )

    clear_voice_turn(
        turn_key
    )

    st.session_state.followup_index += 1

    # ========================================================
    # Max Followups
    # ========================================================

    if (
        st.session_state
        .followup_index
        >=
        MAX_FOLLOWUPS
    ):

        save_current_question(
            current_question
        )

        st.rerun()

        return

    # ========================================================
    # Continue Followup?
    # ========================================================

    try:

        with st.spinner(
            "🧠 AI 正在分析回答..."
        ):

            decision = (
                generate_followup_question(

                    job_name=(
                        st.session_state
                        .job
                    ),

                    stage_name=(
                        "AI 初篩面試"
                    ),

                    question=(
                        question_text
                    ),

                    main_answer=(
                        st.session_state
                        .current_main_answer
                    ),

                    category=(
                        core_dimension
                    ),

                    skill=(
                        target_skill
                    ),

                    probing_angles=(
                        safe_value(
                            current_question,
                            "Probing_Angles",
                        )
                    ),

                    expected_keywords=(
                        safe_value(
                            current_question,
                            "Expected_Keywords",
                        )
                    ),

                    red_flags=(
                        safe_value(
                            current_question,
                            "Red_Flags",
                        )
                    ),

                    previous_followups=(
                        st.session_state
                        .current_followup_answers
                    ),
                )
            )

        next_followup = str(
            decision.get(
                "followup_question",
                "",
            )
            or ""
        ).strip()

        # ====================================================
        # Continue
        # ====================================================

        if (
            decision.get(
                "need_followup",
                False,
            )
            and
            next_followup
        ):

            st.session_state.current_followup_question = (
                next_followup
            )

            st.session_state.followup_reason = str(
                decision.get(
                    "reason",
                    "",
                )
                or ""
            )

            st.rerun()

            return

    except Exception as e:

        print(
            "[追問判斷失敗]",
            e,
        )

    # ========================================================
    # Stop Followup
    # ========================================================

    save_current_question(
        current_question
    )

    st.rerun()


# ============================================================
# Finish Page
#
# 候選人完全看不到：
#
# - 分數
# - 雷達圖
# - Red Flag
# - HR Summary
# - 初篩結果
# ============================================================

def finish_page():

    st.title(
        "✅ 面試完成"
    )

    st.success(
        "感謝你完成本次 AI 初篩面試。"
    )

    st.markdown(
        f"""
### 📋 面試資料

**候選人：** {st.session_state.candidate_name}

**應徵職缺：** {st.session_state.job}

**已完成主問題：** {len(st.session_state.interview_records)} 題
"""
    )

    st.divider()

    # ========================================================
    # Save Success
    # ========================================================

    if (
        st.session_state
        .data_saved
    ):

        st.info(
            "你的面試資料已成功提交，"
            "後續將由公司依招募流程進行審核。"
        )

    else:

        # 候選人不顯示 Python 錯誤
        st.info(
            "你的面試已完成，"
            "系統已接收本次面試資料。"
        )

    st.markdown(
        """
### 📩 後續流程

面試完成

↓

公司進行面試資料審核

↓

依招募流程進行後續通知
"""
    )

    st.divider()

    st.caption(
        "你現在可以關閉此頁面。"
    )


# ============================================================
# Router
# ============================================================

page = (
    st.session_state
    .page
)


if page == "home":

    home_page()


elif page == "interview":

    interview_page()


elif page == "finish":

    finish_page()


else:

    st.session_state.page = (
        "home"
    )

    st.rerun()
# ============================================================
# candidate_app.py
#
# AI 輔助人才初篩系統
# 候選人端
#
# 完整流程：
#
# 1. 候選人輸入姓名
# 2. 選擇應徵職缺
# 3. 第 0 題：自我介紹
# 4. Qwen ASR 轉成 self_intro_text
# 5. multilingual-e5-large 個人化選出 6 題
# 6. 正式 AI 語音面試
# 7. Gemma 動態追問
# 8. 每題最多 3 次追問
# 9. 完成 6 題後 AI 統一評分
# 10. 儲存面試紀錄與評分
# 11. 候選人不顯示評分結果
#
# ============================================================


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
# E5 個人化選題
# ============================================================

from e5_selector import (
    build_personalized_interview_questions,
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
# 五大能力中文名稱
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
    # Interview Blueprint
    # --------------------------------------------------------

    interview_blueprint = pd.read_excel(
        EXCEL_PATH,
        sheet_name="Interview_Blueprint",
        engine="openpyxl",
    )

    # --------------------------------------------------------
    # Scoring Rubric
    # --------------------------------------------------------

    scoring_rubric = pd.read_excel(
        EXCEL_PATH,
        sheet_name="Scoring_Rubric",
        engine="openpyxl",
        header=None,
    )

    # --------------------------------------------------------
    # Red Flag Rules
    # --------------------------------------------------------

    red_flag_rules = pd.read_excel(
        EXCEL_PATH,
        sheet_name="Red_Flag_Rules",
        engine="openpyxl",
        header=None,
    )

    # --------------------------------------------------------
    # 清理欄位名稱
    # --------------------------------------------------------

    question_bank.columns = (
        question_bank.columns
        .astype(str)
        .str.strip()
    )

    interview_blueprint.columns = (
        interview_blueprint.columns
        .astype(str)
        .str.strip()
    )

    # --------------------------------------------------------
    # Question Bank
    # --------------------------------------------------------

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

    # --------------------------------------------------------
    # Blueprint
    # --------------------------------------------------------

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

    # --------------------------------------------------------
    # Blueprint Number
    # --------------------------------------------------------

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

    st.exception(
        e
    )

    st.stop()


# ============================================================
# 必要欄位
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
# Safe Value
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
# Job Options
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

            display_name = (
                code
            )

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
    # 第 0 題：自我介紹
    # --------------------------------------------------------

    "self_intro_text":
        "",

    "self_intro_audio_path":
        "",

    "self_intro_completed":
        False,

    "self_intro_processing":
        False,

    # --------------------------------------------------------
    # Questions
    # --------------------------------------------------------

    "interview_questions":
        None,

    "question_index":
        0,

    # --------------------------------------------------------
    # Interview Records
    # --------------------------------------------------------

    "interview_records":
        [],

    # --------------------------------------------------------
    # Phase
    # --------------------------------------------------------

    "phase":
        "main",

    # --------------------------------------------------------
    # Main Answer
    # --------------------------------------------------------

    "current_main_answer":
        "",

    "current_main_audio_path":
        "",

    "main_processing":
        False,

    # --------------------------------------------------------
    # Followup
    # --------------------------------------------------------

    "followup_index":
        0,

    "current_followup_answers":
        [],

    "current_followup_question":
        "",

    "followup_reason":
        "",

    "followup_processing":
        False,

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

    st.session_state.main_processing = (
        False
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

    st.session_state.followup_processing = (
        False
    )


# ============================================================
# Reset Interview
# ============================================================

def reset_interview():

    # --------------------------------------------------------
    # Self Intro
    # --------------------------------------------------------

    st.session_state.self_intro_text = (
        ""
    )

    st.session_state.self_intro_audio_path = (
        ""
    )

    st.session_state.self_intro_completed = (
        False
    )

    st.session_state.self_intro_processing = (
        False
    )

    # --------------------------------------------------------
    # Questions
    # --------------------------------------------------------

    st.session_state.interview_questions = (
        None
    )

    st.session_state.question_index = (
        0
    )

    # --------------------------------------------------------
    # Records
    # --------------------------------------------------------

    st.session_state.interview_records = (
        []
    )

    # --------------------------------------------------------
    # Evaluation
    # --------------------------------------------------------

    st.session_state.evaluation_result = (
        None
    )

    st.session_state.evaluation_attempted = (
        False
    )

    st.session_state.evaluation_error = (
        None
    )

    # --------------------------------------------------------
    # Database
    # --------------------------------------------------------

    st.session_state.save_result = (
        None
    )

    st.session_state.data_saved = (
        False
    )

    reset_current_question()

    reset_all_voice_state()


# ============================================================
# 儲存目前主問題
# ============================================================

def save_current_question(
    current_question,
):

    record = {

        # ----------------------------------------------------
        # Question Metadata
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
        # Main Answer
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
        # Scoring Metadata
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
# Home Page
# ============================================================

def home_page():

    st.title(
        "💼 AI 輔助人才初篩系統"
    )

    st.write(
        "歡迎參加本次 AI 初篩面試。"
    )

    st.write(
        "請選擇安靜且網路穩定的環境，"
        "並確認麥克風可以正常使用。"
    )

    st.divider()

    # ========================================================
    # Name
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
    # Job
    # ========================================================

    job_names = list(
        JOB_OPTIONS.keys()
    )

    if not job_names:

        st.error(
            "目前沒有可以使用的職缺。"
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
    # Blueprint Question Count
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

正式面試共有 **{expected_count} 題主問題**。

正式面試前會先進行一段 **不計分的自我介紹**。

系統會根據自我介紹內容進行個人化選題，
正式題目仍會依照 Interview Blueprint
維持固定的能力面向與題數。
"""
    )

    st.markdown(
        """
### 📋 面試流程

1. 輸入姓名並選擇職缺  
2. 進行第 0 題自我介紹  
3. 系統使用語音辨識取得自我介紹內容  
4. E5 依自我介紹、能力面向與職缺進行個人化選題  
5. 開始正式 6 題面試  
6. AI 可能依回答內容進行動態追問  
7. 回答完成時請說「回答完畢」  
8. 所有題目完成後系統會自動進行評估  
"""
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

        # ----------------------------------------------------
        # Reset
        # ----------------------------------------------------

        reset_interview()

        # ----------------------------------------------------
        # Candidate
        # ----------------------------------------------------

        st.session_state.candidate_name = (
            candidate_name.strip()
        )

        st.session_state.job = (
            selected_job
        )

        st.session_state.job_code = (
            job_code
        )

        # ----------------------------------------------------
        # 第 0 題
        # ----------------------------------------------------

        st.session_state.page = (
            "self_intro"
        )

        st.rerun()


# ============================================================
# 第 0 題：自我介紹
# ============================================================

def self_intro_page():

    st.title(
        "🎤 第 0 題｜自我介紹"
    )

    st.caption(
        f"候選人：{st.session_state.candidate_name}"
        f" ｜ "
        f"職缺：{st.session_state.job}"
    )

    st.info(
        "這一題不列入正式評分。"
        "系統會使用自我介紹內容進行個人化選題。"
    )

    st.divider()

    # ========================================================
    # Prompt
    # ========================================================

    prompt = (
        "請進行一段自我介紹，"
        "可以說明你的學習背景、專業技能、"
        "專題或實習經驗，"
        "以及你應徵這個職位的原因。"
    )

    st.markdown(
        "### 📌 自我介紹題目"
    )

    st.subheader(
        prompt
    )

    st.caption(
        "回答完成後請說「回答完畢」。"
    )

    # ========================================================
    # Microphone
    # ========================================================

    webrtc_ctx = (
        render_interview_microphone()
    )

    if not (
        microphone_receiver_ready(
            webrtc_ctx
        )
    ):

        st.info(
            "🎙️ 請允許瀏覽器使用麥克風。"
        )

        return

    st.success(
        "✅ 麥克風已連線"
    )

    # ========================================================
    # Voice Turn
    # ========================================================

    turn_key = (
        "self_intro"
    )

    result = (
        run_voice_turn(

            prompt_text=(
                prompt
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
    # 尚未完成
    # ========================================================

    if (
        result.get(
            "status"
        )
        not in [
            "finished",
            "timeout",
        ]
    ):

        return

    # ========================================================
    # ASR
    # ========================================================

    self_intro_text = str(
        result.get(
            "answer",
            "",
        )
        or ""
    ).strip()

    self_intro_audio_path = str(
        result.get(
            "audio_path",
            "",
        )
        or ""
    ).strip()

    # ========================================================
    # Empty
    # ========================================================

    if not self_intro_text:

        st.warning(
            "沒有辨識到有效的自我介紹，"
            "請重新回答一次。"
        )

        clear_voice_turn(
            turn_key
        )

        st.rerun()

        return

    # ========================================================
    # 如果已經開始處理
    # ========================================================

    if (
        st.session_state
        .self_intro_processing
    ):

        st.info(
            "🧠 系統正在進行個人化選題..."
        )

        return

    # ========================================================
    # Processing
    # ========================================================

    st.session_state.self_intro_processing = (
        True
    )

    st.session_state.self_intro_text = (
        self_intro_text
    )

    st.session_state.self_intro_audio_path = (
        self_intro_audio_path
    )

    # ========================================================
    # E5 選題
    # ========================================================

    try:

        with st.spinner(
            "🧠 正在分析自我介紹並產生個人化面試題目..."
        ):

            picked = (
                build_personalized_interview_questions(

                    job_code=(
                        st.session_state
                        .job_code
                    ),

                    self_intro_text=(
                        st.session_state
                        .self_intro_text
                    ),

                )
            )

        # ----------------------------------------------------
        # Blueprint Count
        # ----------------------------------------------------

        blueprint_rows = (
            interview_blueprint[
                interview_blueprint[
                    "Target_Role"
                ]
                ==
                st.session_state
                .job_code
            ]
        )

        expected_count = int(
            blueprint_rows[
                "Question_Count"
            ].sum()
        )

        # ----------------------------------------------------
        # Check
        # ----------------------------------------------------

        if (
            picked is None
            or
            len(
                picked
            )
            <
            expected_count
        ):

            st.session_state.self_intro_processing = (
                False
            )

            actual_count = (
                0
                if picked is None
                else len(
                    picked
                )
            )

            st.error(
                f"❌ 個人化選題失敗。"
                f"目前選出 {actual_count} 題，"
                f"Blueprint 需要 {expected_count} 題。"
            )

            return

        # ----------------------------------------------------
        # 正式題目
        # ----------------------------------------------------

        st.session_state.interview_questions = (
            picked
            .reset_index(
                drop=True
            )
        )

        st.session_state.question_index = (
            0
        )

        st.session_state.self_intro_completed = (
            True
        )

        st.session_state.self_intro_processing = (
            False
        )

        # ----------------------------------------------------
        # 清除 Self Intro Voice State
        # ----------------------------------------------------

        clear_voice_turn(
            turn_key
        )

        # ----------------------------------------------------
        # 正式面試
        # ----------------------------------------------------

        st.session_state.page = (
            "interview"
        )

        st.rerun()

    except Exception as e:

        st.session_state.self_intro_processing = (
            False
        )

        st.error(
            "❌ E5 個人化選題失敗"
        )

        st.exception(
            e
        )

        return


# ============================================================
# 正式面試頁
# ============================================================

def interview_page():

    current_questions = (
        st.session_state
        .interview_questions
    )

    # ========================================================
    # Questions Check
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
            "目前沒有可使用的正式面試題目。"
        )

        return

    index = (
        st.session_state
        .question_index
    )

    # ========================================================
    # 六題完成
    # ========================================================

    if (
        index
        >=
        len(
            current_questions
        )
    ):

        st.session_state.page = (
            "evaluation"
        )

        st.rerun()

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

    dimension_zh = (
        CORE_DIMENSION_ZH.get(
            core_dimension,
            core_dimension,
        )
    )

    # ========================================================
    # Header
    # ========================================================

    st.title(
        "💼 AI 初篩面試"
    )

    st.caption(
        f"候選人：{st.session_state.candidate_name}"
        f" ｜ "
        f"職缺：{st.session_state.job}"
    )

    # --------------------------------------------------------
    # 只顯示進度
    #
    # 候選人不用看到 E5 Score
    # --------------------------------------------------------

    st.progress(
        index
        /
        len(
            current_questions
        )
    )

    st.write(
        f"正式面試第 "
        f"**{index + 1} / {len(current_questions)} 題**"
    )

    st.caption(
        f"能力面向：{dimension_zh}"
    )

    st.divider()

    # ========================================================
    # Microphone
    # ========================================================

    webrtc_ctx = (
        render_interview_microphone()
    )

    if not (
        microphone_receiver_ready(
            webrtc_ctx
        )
    ):

        st.info(
            "🎙️ 請允許瀏覽器使用麥克風。"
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

        st.markdown(
            "### 📌 面試問題"
        )

        st.subheader(
            question_text
        )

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
            result.get(
                "status"
            )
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
                "沒有辨識到有效回答，"
                "請重新回答一次。"
            )

            clear_voice_turn(
                turn_key
            )

            st.rerun()

            return

        # ====================================================
        # 保存回答
        #
        # 先不要 clear voice turn
        # 等 AI 分析完成後才清掉
        # ====================================================

        st.session_state.current_main_answer = (
            main_answer
        )

        st.session_state.current_main_audio_path = (
            main_audio_path
        )

        # ====================================================
        # 避免重複 AI Processing
        # ====================================================

        if (
            st.session_state
            .main_processing
        ):

            st.info(
                "🧠 AI 正在分析回答..."
            )

            return

        st.session_state.main_processing = (
            True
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

            # ------------------------------------------------
            # AI 處理完成
            # ------------------------------------------------

            st.session_state.main_processing = (
                False
            )

            # ------------------------------------------------
            # 現在才清除 Voice Turn
            # ------------------------------------------------

            clear_voice_turn(
                turn_key
            )

            # =================================================
            # Need Followup
            # =================================================

            if decision.get(
                "need_followup",
                False,
            ):

                followup_question = str(
                    decision.get(
                        "followup_question",
                        "",
                    )
                    or ""
                ).strip()

                if followup_question:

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

            # =================================================
            # No Followup
            # =================================================

            save_current_question(
                current_question
            )

            st.rerun()

            return

        except Exception as e:

            st.session_state.main_processing = (
                False
            )

            clear_voice_turn(
                turn_key
            )

            st.error(
                "❌ AI 動態追問判斷失敗"
            )

            st.warning(
                "目前回答已保留，"
                "本題將直接完成並進入下一題。"
            )

            st.code(
                str(e)
            )

            save_current_question(
                current_question
            )

            st.rerun()

            return

    # ========================================================
    # FOLLOWUP
    # ========================================================

    followup_index = (
        st.session_state
        .followup_index
    )

    current_followup = str(
        st.session_state
        .current_followup_question
        or ""
    ).strip()

    # ========================================================
    # Empty Followup
    # ========================================================

    if not current_followup:

        save_current_question(
            current_question
        )

        st.rerun()

        return

    # ========================================================
    # Main Question
    # ========================================================

    st.markdown(
        "### 📌 原始面試問題"
    )

    st.write(
        question_text
    )

    st.divider()

    # ========================================================
    # Followup Question
    # ========================================================

    st.markdown(
        f"### 🔎 AI 動態追問 "
        f"{followup_index + 1} / "
        f"{MAX_FOLLOWUPS}"
    )

    st.subheader(
        current_followup
    )

    # --------------------------------------------------------
    # 候選人不需要看到 AI 為何追問
    # --------------------------------------------------------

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
        result.get(
            "status"
        )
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
            "沒有辨識到有效回答，"
            "請重新回答一次。"
        )

        clear_voice_turn(
            turn_key
        )

        st.rerun()

        return

    # ========================================================
    # 還沒寫入 followup list 時才加入
    # ========================================================

    if not (
        st.session_state
        .followup_processing
    ):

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

        st.session_state.followup_processing = (
            True
        )

    # ========================================================
    # Max Followups
    # ========================================================

    if (
        followup_index + 1
        >=
        MAX_FOLLOWUPS
    ):

        st.session_state.followup_processing = (
            False
        )

        clear_voice_turn(
            turn_key
        )

        st.session_state.followup_index += 1

        save_current_question(
            current_question
        )

        st.rerun()

        return

    # ========================================================
    # AI 判斷是否繼續追問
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

        # ----------------------------------------------------
        # Processing Done
        # ----------------------------------------------------

        st.session_state.followup_processing = (
            False
        )

        clear_voice_turn(
            turn_key
        )

        st.session_state.followup_index += 1

        # ====================================================
        # Continue Followup
        # ====================================================

        if decision.get(
            "need_followup",
            False,
        ):

            new_followup = str(
                decision.get(
                    "followup_question",
                    "",
                )
                or ""
            ).strip()

            if new_followup:

                st.session_state.current_followup_question = (
                    new_followup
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

        # ====================================================
        # No More Followup
        # ====================================================

        save_current_question(
            current_question
        )

        st.rerun()

        return

    except Exception as e:

        st.session_state.followup_processing = (
            False
        )

        clear_voice_turn(
            turn_key
        )

        st.session_state.followup_index += 1

        st.error(
            "❌ AI 動態追問判斷失敗"
        )

        st.warning(
            "目前已完成的回答會保留，"
            "本題將結束並進入下一題。"
        )

        st.code(
            str(e)
        )

        save_current_question(
            current_question
        )

        st.rerun()

        return


# ============================================================
# 完成面試
#
# 候選人端：
# 不顯示 AI 分數
# 不顯示 Red Flag
# 不顯示詳細評分
# ============================================================

def complete_interview():

    # ========================================================
    # AI Evaluation
    # ========================================================

    if not (
        st.session_state
        .evaluation_attempted
    ):

        st.session_state.evaluation_attempted = (
            True
        )

        try:

            with st.spinner(
                "🤖 系統正在整理本次面試結果..."
            ):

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

        except Exception as e:

            st.session_state.evaluation_result = (
                None
            )

            st.session_state.evaluation_error = (
                str(e)
            )

    # ========================================================
    # 評分失敗
    # ========================================================

    if (
        st.session_state
        .evaluation_result
        is None
    ):

        st.error(
            "系統暫時無法完成面試結果處理。"
        )

        # ----------------------------------------------------
        # 開發階段保留錯誤方便除錯
        # 正式展示時可以把這一段刪掉
        # ----------------------------------------------------

        if (
            st.session_state
            .evaluation_error
        ):

            with st.expander(
                "開發除錯資訊"
            ):

                st.code(
                    st.session_state
                    .evaluation_error
                )

        if st.button(
            "重新嘗試處理",
            type="primary",
        ):

            st.session_state.evaluation_attempted = (
                False
            )

            st.session_state.evaluation_error = (
                None
            )

            st.rerun()

        return

    # ========================================================
    # Save
    # ========================================================

    if not (
        st.session_state
        .data_saved
    ):

        try:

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
                        st.session_state
                        .evaluation_result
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

        except Exception as e:

            st.error(
                "❌ 面試紀錄儲存失敗"
            )

            with st.expander(
                "開發除錯資訊"
            ):

                st.code(
                    str(e)
                )

            return

    # ========================================================
    # Candidate Finish Page
    # ========================================================

    st.title(
        "✅ 面試完成"
    )

    st.success(
        "感謝你完成本次 AI 初篩面試。"
    )

    st.write(
        "本次面試資料已完成送出。"
    )

    st.write(
        "後續結果將由相關人員進行確認。"
    )

    st.info(
        "此頁不提供 AI 評分、分數、"
        "Red Flag 或錄取結果。"
    )

    st.divider()

    # ========================================================
    # Restart
    # ========================================================

    if st.button(
        "返回首頁",
        use_container_width=True,
    ):

        reset_interview()

        st.session_state.candidate_name = (
            ""
        )

        st.session_state.job = (
            None
        )

        st.session_state.job_code = (
            None
        )

        st.session_state.page = (
            "home"
        )

        st.rerun()


# ============================================================
# Evaluation Page
# ============================================================

def evaluation_page():

    st.title(
        "⏳ 面試資料處理中"
    )

    st.write(
        "正式面試已全部完成。"
    )

    st.write(
        "系統正在整理本次面試紀錄。"
    )

    st.divider()

    complete_interview()


# ============================================================
# Page Router
# ============================================================

page = (
    st.session_state
    .page
)


if (
    page
    ==
    "home"
):

    home_page()


elif (
    page
    ==
    "self_intro"
):

    self_intro_page()


elif (
    page
    ==
    "interview"
):

    interview_page()


elif (
    page
    ==
    "evaluation"
):

    evaluation_page()


else:

    st.session_state.page = (
        "home"
    )

    st.rerun()
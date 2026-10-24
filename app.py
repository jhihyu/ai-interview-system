import re

import pandas as pd
import streamlit as st

from aiagent import (
    evaluate_interview,
    generate_followup_question,
)

from voice_interview import (
    clear_voice_turn,
    render_interview_microphone,
    reset_all_voice_state,
    run_voice_turn,
)

from ui import (
    render_evaluation_dashboard,
)


# ==================================================
# Streamlit 基本設定
# ==================================================

st.set_page_config(
    page_title="AI 輔助人才初篩系統",
    page_icon="💼",
    layout="wide",
)


# ==================================================
# 系統設定
# ==================================================

EXCEL_PATH = "data/題庫.xlsx"

MAX_FOLLOWUPS = 3


# ==================================================
# 五大核心維度中文名稱
# ==================================================

CORE_DIMENSION_ZH = {
    "Communication": "溝通協作能力",
    "Problem_Solving": "問題解決能力",
    "Learning_Potential": "學習成長潛力",
    "Motivation_Stability": "工作動機與穩定性",
    "Integrity_Culture": "誠信當責與文化適配",
}


# ==================================================
# 讀取 Excel
# ==================================================

@st.cache_data
def load_data():

    question_bank = pd.read_excel(
        EXCEL_PATH,
        sheet_name="Question_Bank",
        engine="openpyxl",
    )

    interview_blueprint = pd.read_excel(
        EXCEL_PATH,
        sheet_name="Interview_Blueprint",
        engine="openpyxl",
    )

    scoring_rubric = pd.read_excel(
        EXCEL_PATH,
        sheet_name="Scoring_Rubric",
        engine="openpyxl",
        header=None,
    )

    red_flag_rules = pd.read_excel(
        EXCEL_PATH,
        sheet_name="Red_Flag_Rules",
        engine="openpyxl",
        header=None,
    )

    # ==================================================
    # 清理欄位名稱
    # ==================================================

    for df in [
        question_bank,
        interview_blueprint,
    ]:

        df.columns = (
            df.columns
            .astype(str)
            .str.strip()
        )

    # ==================================================
    # Question_Bank 文字欄位
    # ==================================================

    question_text_columns = [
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

    for column in question_text_columns:

        if column in question_bank.columns:

            question_bank[column] = (
                question_bank[column]
                .fillna("")
                .astype(str)
                .str.strip()
            )

    # ==================================================
    # Interview_Blueprint 文字欄位
    # ==================================================

    blueprint_text_columns = [
        "Target_Role",
        "Role_Display_Name",
        "Core_Dimension",
        "Allowed_Types",
        "Source_Priority",
        "Avoid_Same_Secondary_Tag",
    ]

    for column in blueprint_text_columns:

        if column in interview_blueprint.columns:

            interview_blueprint[column] = (
                interview_blueprint[column]
                .fillna("")
                .astype(str)
                .str.strip()
            )

    # ==================================================
    # Interview_Blueprint 數字欄位
    # ==================================================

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


# ==================================================
# 載入資料
# ==================================================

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


# ==================================================
# 必要欄位檢查
# ==================================================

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


missing_question_columns = [
    column
    for column in QUESTION_REQUIRED_COLUMNS
    if column not in questions.columns
]


missing_blueprint_columns = [
    column
    for column in BLUEPRINT_REQUIRED_COLUMNS
    if column not in interview_blueprint.columns
]


if missing_question_columns:

    st.error(
        "❌ Question_Bank 缺少必要欄位："
        +
        ", ".join(
            missing_question_columns
        )
    )

    st.stop()


if missing_blueprint_columns:

    st.error(
        "❌ Interview_Blueprint 缺少必要欄位："
        +
        ", ".join(
            missing_blueprint_columns
        )
    )

    st.stop()


# ==================================================
# 通用工具
# ==================================================

def safe_value(
    row,
    column_name,
):

    try:

        value = row[
            column_name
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

    result = []

    parts = re.split(
        r"[,，;/、|]+",
        text,
    )

    for item in parts:

        item = (
            item.strip()
        )

        if (
            item
            and
            item not in result
        ):

            result.append(
                item
            )

    return result


def is_yes(
    value,
):

    text = (
        str(
            value or ""
        )
        .strip()
        .lower()
    )

    return (
        text
        in {
            "是",
            "yes",
            "y",
            "true",
            "1",
        }
    )


# ==================================================
# 取得職缺
#
# Excel：
# Target_Role = 系統代碼
# Role_Display_Name = 畫面顯示名稱
#
# 例如：
# AMHS
# ↓
# AMHS 自動化物料搬運系統工程師
# ==================================================

def get_job_options():

    if (
        "Target_Role"
        not in interview_blueprint.columns
        or
        "Role_Display_Name"
        not in interview_blueprint.columns
    ):

        return {}

    options = {}

    unique_roles = (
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

    for _, row in (
        unique_roles.iterrows()
    ):

        code = str(
            row.get(
                "Target_Role",
                "",
            )
            or
            ""
        ).strip()

        display_name = str(
            row.get(
                "Role_Display_Name",
                "",
            )
            or
            ""
        ).strip()

        # ----------------------------------------------
        # 沒有職缺代碼
        # ----------------------------------------------

        if not code:

            continue

        # ----------------------------------------------
        # COMMON 不顯示在首頁
        # ----------------------------------------------

        if (
            code.upper()
            ==
            "COMMON"
        ):

            continue

        # ----------------------------------------------
        # 中文名稱沒填時
        # 退回顯示英文代碼
        # ----------------------------------------------

        if not display_name:

            display_name = code

        # ----------------------------------------------
        # key = 畫面顯示
        # value = 程式代碼
        # ----------------------------------------------

        options[
            display_name
        ] = code

    return options


JOB_OPTIONS = (
    get_job_options()
)


# ==================================================
# Session State
# ==================================================

DEFAULT_STATE = {

    "page":
        "home",

    "candidate_name":
        "",

    # 中文職缺名稱
    "job":
        None,

    # 英文職缺代碼
    "job_code":
        None,

    "interview_questions":
        None,

    "question_index":
        0,

    "interview_records":
        [],

    "phase":
        "main",

    "current_main_answer":
        "",

    "followup_index":
        0,

    "current_followup_answers":
        [],

    "current_followup_question":
        "",

    "followup_reason":
        "",

    "evaluation_result":
        None,
}


for key, value in (
    DEFAULT_STATE.items()
):

    if (
        key
        not in
        st.session_state
    ):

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


# ==================================================
# 重設目前題目
# ==================================================

def reset_current_question():

    st.session_state.phase = (
        "main"
    )

    st.session_state.current_main_answer = (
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


# ==================================================
# 重設整場面試
# ==================================================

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

    reset_current_question()

    reset_all_voice_state()


# ==================================================
# Blueprint 抽題
# ==================================================

def build_interview_questions(
    job_code,
):
    """
    抽題規則：

    1. 依 Core_Dimension 配額
    2. 依 Allowed_Types 篩選
    3. 優先職缺專屬題
    4. 不足使用 COMMON
    5. 避免 Secondary_Tag 重複
    6. 依 Order 排序
    """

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

    used_question_texts = (
        set()
    )

    used_secondary_tags = (
        set()
    )

    # ==================================================
    # 每條 Blueprint 規則
    # ==================================================

    for _, rule in (
        blueprint.iterrows()
    ):

        core_dimension = str(
            rule[
                "Core_Dimension"
            ]
        ).strip()

        question_count = int(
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

        if question_count <= 0:

            continue

        # ----------------------------------------------
        # Core Dimension
        # ----------------------------------------------

        pool = (
            questions[
                questions[
                    "Core_Dimension"
                ]
                ==
                core_dimension
            ]
            .copy()
        )

        # ----------------------------------------------
        # Question Type
        # ----------------------------------------------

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

        # ----------------------------------------------
        # 職缺專屬 + COMMON
        # ----------------------------------------------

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

        # ----------------------------------------------
        # 避免重複題目
        # ----------------------------------------------

        pool = (
            pool[
                ~pool[
                    "Question_Text"
                ]
                .isin(
                    used_question_texts
                )
            ]
        )

        picked_for_rule = []

        # ==================================================
        # 優先：
        # 1. 職缺題
        # 2. COMMON
        # ==================================================

        for role_priority in [
            job_code,
            "COMMON",
        ]:

            still_need = (
                question_count
                -
                len(
                    picked_for_rule
                )
            )

            if still_need <= 0:

                break

            role_pool = (
                pool[
                    pool[
                        "Target_Role"
                    ]
                    ==
                    role_priority
                ]
                .copy()
            )

            # ----------------------------------------------
            # 避免 Secondary_Tag 重複
            # ----------------------------------------------

            if (
                avoid_same_tag
                and
                used_secondary_tags
            ):

                preferred_pool = (
                    role_pool[
                        ~role_pool[
                            "Secondary_Tag"
                        ]
                        .isin(
                            used_secondary_tags
                        )
                    ]
                )

                if not preferred_pool.empty:

                    role_pool = (
                        preferred_pool
                    )

            if role_pool.empty:

                continue

            take = min(
                still_need,
                len(
                    role_pool
                ),
            )

            sampled = (
                role_pool.sample(
                    n=take
                )
            )

            for _, row in (
                sampled.iterrows()
            ):

                row_dict = (
                    row.to_dict()
                )

                row_dict[
                    "_Blueprint_Order"
                ] = order

                picked_for_rule.append(
                    row_dict
                )

                question_text = str(
                    row[
                        "Question_Text"
                    ]
                ).strip()

                used_question_texts.add(
                    question_text
                )

                secondary_tag = str(
                    row[
                        "Secondary_Tag"
                    ]
                ).strip()

                if secondary_tag:

                    used_secondary_tags.add(
                        secondary_tag
                    )

        # ==================================================
        # 如果還不夠
        # 放寬 Secondary_Tag 限制
        # ==================================================

        still_need = (
            question_count
            -
            len(
                picked_for_rule
            )
        )

        if still_need > 0:

            fallback_pool = (
                pool[
                    ~pool[
                        "Question_Text"
                    ]
                    .isin(
                        used_question_texts
                    )
                ]
                .copy()
            )

            if not fallback_pool.empty:

                take = min(
                    still_need,
                    len(
                        fallback_pool
                    ),
                )

                sampled = (
                    fallback_pool.sample(
                        n=take
                    )
                )

                for _, row in (
                    sampled.iterrows()
                ):

                    row_dict = (
                        row.to_dict()
                    )

                    row_dict[
                        "_Blueprint_Order"
                    ] = order

                    picked_for_rule.append(
                        row_dict
                    )

                    question_text = str(
                        row[
                            "Question_Text"
                        ]
                    ).strip()

                    used_question_texts.add(
                        question_text
                    )

                    secondary_tag = str(
                        row[
                            "Secondary_Tag"
                        ]
                    ).strip()

                    if secondary_tag:

                        used_secondary_tags.add(
                            secondary_tag
                        )

        selected_rows.extend(
            picked_for_rule
        )

    # ==================================================
    # 沒有題目
    # ==================================================

    if not selected_rows:

        return pd.DataFrame(
            columns=questions.columns
        )

    result = (
        pd.DataFrame(
            selected_rows
        )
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


# ==================================================
# 儲存一題完整內容
# ==================================================

def save_current_question(
    current_question,
):

    record = {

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

        "main_answer":
            st.session_state
            .current_main_answer,

        "followups":
            st.session_state
            .current_followup_answers
            .copy(),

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


# ==================================================
# 首頁
# ==================================================

def home_page():

    st.title(
        "💼 AI 輔助人才初篩系統"
    )

    st.write(
        "以半導體科技製造業為主要應用情境，"
        "透過標準化抽題、AI 動態追問與完整面試評估，"
        "協助 HR 進行人才初步篩選。"
    )

    st.caption(
        "本系統為 HR 決策輔助工具，"
        "最終錄取決策仍由人工進行綜合判斷。"
    )

    st.divider()

    # ==================================================
    # 候選人姓名
    # ==================================================

    candidate_name = (
        st.text_input(
            "候選人姓名或暱稱",
            value=(
                st.session_state.get(
                    "candidate_name",
                    "",
                )
            ),
            placeholder="例如：王小明",
        )
    )

    # ==================================================
    # 職缺選擇
    # ==================================================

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

    # 中文名稱 → 英文代碼
    job_code = (
        JOB_OPTIONS[
            selected_job
        ]
    )

    # ==================================================
    # Blueprint 題數
    # ==================================================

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

    # ==================================================
    # 顯示目前職缺
    # ==================================================

    st.info(
        f"""
**目前選擇職缺：{selected_job}**

本次 AI 初篩預計 **{expected_count} 題主問題**。

每一題最多可進行 **{MAX_FOLLOWUPS} 次 AI 動態追問**。
"""
    )

    # ==================================================
    # 面試流程
    # ==================================================

    st.markdown(
        """
### 📋 面試流程

選擇應徵職缺

↓

AI 主問題

↓

候選人語音回答

↓

AI 判斷是否需要動態追問

↓

完成所有主問題

↓

AI 統一評分

↓

五大核心維度雷達圖與 HR 初篩報告
"""
    )

    st.divider()

    # ==================================================
    # 開始面試
    # ==================================================

    if st.button(
        "🚀 開始 AI 初篩面試",
        type="primary",
        use_container_width=True,
    ):

        if not candidate_name.strip():

            st.warning(
                "請先輸入姓名或暱稱。"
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
                f"目前只能抽到 "
                f"{len(picked)} 題，"
                f"但 Blueprint 需要 "
                f"{expected_count} 題。"
            )

            return

        # ----------------------------------------------
        # 候選人
        # ----------------------------------------------

        st.session_state.candidate_name = (
            candidate_name.strip()
        )

        # ----------------------------------------------
        # 顯示中文名稱
        # ----------------------------------------------

        st.session_state.job = (
            selected_job
        )

        # ----------------------------------------------
        # 系統內部英文代碼
        # ----------------------------------------------

        st.session_state.job_code = (
            job_code
        )

        st.session_state.interview_questions = (
            picked
        )

        st.session_state.question_index = (
            0
        )

        st.session_state.page = (
            "interview"
        )

        st.rerun()


# ==================================================
# 麥克風是否準備完成
# ==================================================

def microphone_is_ready(
    webrtc_ctx,
):

    if webrtc_ctx is None:

        return False

    state = getattr(
        webrtc_ctx,
        "state",
        None,
    )

    if state is None:

        return False

    playing = getattr(
        state,
        "playing",
        False,
    )

    audio_receiver = getattr(
        webrtc_ctx,
        "audio_receiver",
        None,
    )

    return (
        playing
        and
        audio_receiver
        is not None
    )


# ==================================================
# 面試頁
# ==================================================

def interview_page():

    current_questions = (
        st.session_state
        .interview_questions
    )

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

    # ==================================================
    # 全部題目完成
    # ==================================================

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

    # ==================================================
    # 目前題目
    # ==================================================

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

    question_type = (
        safe_value(
            current_question,
            "Question_Type",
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

    # ==================================================
    # Header
    # ==================================================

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

    st.caption(
        f"核心維度："
        f"{dimension_zh}"
        f" ｜ "
        f"題型："
        f"{question_type}"
        f" ｜ "
        f"技能："
        f"{target_skill}"
    )

    st.divider()

    # ==================================================
    # 啟動麥克風
    # ==================================================

    webrtc_ctx = (
        render_interview_microphone()
    )

    # ==================================================
    # 麥克風尚未連線
    # 不開始播題
    # ==================================================

    if not microphone_is_ready(
        webrtc_ctx
    ):

        st.info(
            "🎙️ 請允許瀏覽器使用麥克風。"
        )

        st.warning(
            "完成允許後，"
            "系統確認麥克風連線成功，"
            "AI 才會開始播報題目。"
        )

        return

    st.success(
        "✅ 麥克風已連線"
    )

    # ==================================================
    # 主問題
    # ==================================================

    if (
        st.session_state.phase
        ==
        "main"
    ):

        st.markdown(
            "### ❓ 主問題"
        )

        st.subheader(
            question_text
        )

        turn_key = (
            f"main__{index}"
        )

        voice_result = (
            run_voice_turn(
                prompt_text=question_text,
                turn_key=turn_key,
                webrtc_ctx=webrtc_ctx,
                prompt_label="AI 面試官",
            )
        )

        if (
            voice_result[
                "status"
            ]
            not in [
                "finished",
                "timeout",
            ]
        ):

            return

        main_answer = str(
            voice_result.get(
                "answer",
                "",
            )
            or
            ""
        ).strip()

        # ----------------------------------------------
        # 沒辨識到回答
        # ----------------------------------------------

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

        # ----------------------------------------------
        # 儲存主回答
        # ----------------------------------------------

        st.session_state.current_main_answer = (
            main_answer
        )

        clear_voice_turn(
            turn_key
        )

        # ==================================================
        # 判斷是否追問
        # ==================================================

        try:

            with st.spinner(
                "🧠 AI 正在分析回答..."
            ):

                decision = (
                    generate_followup_question(

                        job_name=(
                            st.session_state.job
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
                or
                ""
            ).strip()

            # ------------------------------------------
            # 需要追問
            # ------------------------------------------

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

                st.session_state.followup_reason = (
                    str(
                        decision.get(
                            "reason",
                            "",
                        )
                        or
                        ""
                    )
                )

                st.session_state.followup_index = (
                    0
                )

                st.session_state.phase = (
                    "followup"
                )

                st.rerun()

                return

            # ------------------------------------------
            # 不需要追問
            # ------------------------------------------

            save_current_question(
                current_question
            )

            st.rerun()

            return

        except Exception as e:

            st.error(
                "❌ AI 動態追問判斷失敗"
            )

            st.warning(
                "本題回答會保留，"
                "並直接進入下一題。"
            )

            st.code(
                str(e)
            )

            save_current_question(
                current_question
            )

            st.rerun()

            return

    # ==================================================
    # AI 動態追問
    # ==================================================

    followup_index = (
        st.session_state
        .followup_index
    )

    current_followup = str(
        st.session_state
        .current_followup_question
        or
        ""
    ).strip()

    # ----------------------------------------------
    # 沒有追問題目
    # ----------------------------------------------

    if not current_followup:

        save_current_question(
            current_question
        )

        st.rerun()

        return

    # ==================================================
    # 顯示主問題與主回答
    # ==================================================

    st.markdown(
        "### 📌 主問題"
    )

    st.write(
        question_text
    )

    st.markdown(
        "**主回答：**"
    )

    st.info(
        st.session_state
        .current_main_answer
    )

    st.divider()

    # ==================================================
    # 顯示追問
    # ==================================================

    st.markdown(
        f"### 🔎 AI 動態追問 "
        f"{followup_index + 1} / "
        f"{MAX_FOLLOWUPS}"
    )

    if (
        st.session_state
        .followup_reason
    ):

        st.caption(
            "追問原因："
            f"{st.session_state.followup_reason}"
        )

    st.subheader(
        current_followup
    )

    followup_turn_key = (
        f"followup__"
        f"{index}__"
        f"{followup_index}"
    )

    # ==================================================
    # 語音追問
    # ==================================================

    voice_result = (
        run_voice_turn(
            prompt_text=current_followup,
            turn_key=followup_turn_key,
            webrtc_ctx=webrtc_ctx,
            prompt_label="AI 面試官",
        )
    )

    if (
        voice_result[
            "status"
        ]
        not in [
            "finished",
            "timeout",
        ]
    ):

        return

    followup_answer = str(
        voice_result.get(
            "answer",
            "",
        )
        or
        ""
    ).strip()

    # ==================================================
    # 沒辨識到追問回答
    # ==================================================

    if not followup_answer:

        st.warning(
            "沒有辨識到有效回答，"
            "請重新回答一次。"
        )

        clear_voice_turn(
            followup_turn_key
        )

        st.rerun()

        return

    # ==================================================
    # 儲存追問回答
    # ==================================================

    st.session_state.current_followup_answers.append(
        {
            "question":
                current_followup,

            "answer":
                followup_answer,

            "reason":
                st.session_state
                .followup_reason,
        }
    )

    clear_voice_turn(
        followup_turn_key
    )

    st.session_state.followup_index += 1

    # ==================================================
    # 達到最多 3 次追問
    # ==================================================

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

    # ==================================================
    # AI 判斷是否繼續追問
    # ==================================================

    try:

        with st.spinner(
            "🧠 AI 正在判斷是否需要繼續追問..."
        ):

            decision = (
                generate_followup_question(

                    job_name=(
                        st.session_state.job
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

        new_followup = str(
            decision.get(
                "followup_question",
                "",
            )
            or
            ""
        ).strip()

        # ------------------------------------------
        # 繼續追問
        # ------------------------------------------

        if (
            decision.get(
                "need_followup",
                False,
            )
            and
            new_followup
        ):

            st.session_state.current_followup_question = (
                new_followup
            )

            st.session_state.followup_reason = (
                str(
                    decision.get(
                        "reason",
                        "",
                    )
                    or
                    ""
                )
            )

            st.rerun()

            return

        # ------------------------------------------
        # 不再追問
        # ------------------------------------------

        save_current_question(
            current_question
        )

        st.rerun()

        return

    except Exception as e:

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


# ==================================================
# 評分前顯示完整面試紀錄
# ==================================================

def render_interview_records_preview():

    st.subheader(
        "📝 完整面試紀錄"
    )

    if not (
        st.session_state
        .interview_records
    ):

        st.info(
            "目前沒有面試紀錄。"
        )

        return

    for i, record in enumerate(
        st.session_state
        .interview_records,
        start=1,
    ):

        dimension = (
            record.get(
                "core_dimension",
                "",
            )
        )

        dimension_zh = (
            CORE_DIMENSION_ZH.get(
                dimension,
                dimension,
            )
        )

        with st.expander(
            f"第 {i} 題｜"
            f"{dimension_zh}｜"
            f"{record.get('question_type', '')}"
        ):

            st.caption(
                f"Target Skill："
                f"{record.get('target_skill', '')}"
            )

            st.markdown(
                "**主問題**"
            )

            st.write(
                record.get(
                    "question",
                    "",
                )
            )

            st.markdown(
                "**主回答**"
            )

            st.write(
                record.get(
                    "main_answer",
                    "",
                )
            )

            followups = (
                record.get(
                    "followups",
                    [],
                )
                or
                []
            )

            for j, item in enumerate(
                followups,
                start=1,
            ):

                st.markdown(
                    f"**追問 {j}**"
                )

                st.write(
                    item.get(
                        "question",
                        "",
                    )
                )

                st.markdown(
                    "**追問回答**"
                )

                st.write(
                    item.get(
                        "answer",
                        "",
                    )
                )

                reason = str(
                    item.get(
                        "reason",
                        "",
                    )
                    or
                    ""
                )

                if reason:

                    st.caption(
                        f"AI 追問原因："
                        f"{reason}"
                    )


# ==================================================
# 評分頁
# ==================================================

def evaluation_page():

    # ==================================================
    # 尚未評分
    # ==================================================

    if (
        st.session_state
        .evaluation_result
        is None
    ):

        st.title(
            "📊 AI 初篩評估"
        )

        st.caption(
            f"候選人："
            f"{st.session_state.candidate_name}"
            f" ｜ "
            f"職缺："
            f"{st.session_state.job}"
        )

        st.success(
            f"✅ 已完成 "
            f"{len(st.session_state.interview_records)} "
            f"題主問題。"
        )

        st.info(
            "所有主問題與 AI 動態追問皆已完成。"
            "系統現在才會進行整場面試的統一評分。"
        )

        st.markdown(
            """
### 📌 評分方式

每一道主問題會將：

**主回答 + 所有追問回答**

視為同一題的完整證據。

每題總分：

**Expected Keywords 25 分**

+

**Question Type 40 分**

+

**Target Skill 35 分**

若偵測到 Red Flag，
再依風險程度進行扣分。
"""
        )

        st.divider()

        # ==================================================
        # 開始統一評分
        # ==================================================

        if st.button(
            "🤖 開始 AI 統一評分",
            type="primary",
            use_container_width=True,
        ):

            try:

                with st.spinner(
                    "🤖 AI 正在分析完整面試紀錄..."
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

                st.rerun()

                return

            except Exception as e:

                st.error(
                    "❌ AI 統一評分失敗"
                )

                st.exception(
                    e
                )

        st.divider()

        render_interview_records_preview()

        return

    # ==================================================
    # 已完成 AI 評分
    # ==================================================

    evaluation = (
        st.session_state
        .evaluation_result
    )

    # ==================================================
    # 新版 UI Dashboard
    # ==================================================

    render_evaluation_dashboard(

        candidate_name=(
            st.session_state
            .candidate_name
        ),

        job_name=(
            st.session_state
            .job
        ),

        evaluation=(
            evaluation
        ),

        records=(
            st.session_state
            .interview_records
        ),
    )

    st.divider()

    # ==================================================
    # 重新開始
    # ==================================================

    if st.button(
        "🔄 重新開始面試",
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


# ==================================================
# 頁面控制
# ==================================================

page = (
    st.session_state
    .page
)


if page == "home":

    home_page()


elif page == "interview":

    interview_page()


elif page == "evaluation":

    evaluation_page()


else:

    st.session_state.page = (
        "home"
    )

    st.rerun()
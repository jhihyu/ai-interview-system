import pandas as pd
import streamlit as st

from aiagent import (
    evaluate_interview,
    generate_followup_question,
)

from database import (
    save_interview_record,
)

from excel_report import (
    EXCEL_REPORT_DIR,
    get_evaluation_excel_bytes,
    safe_filename,
    save_evaluation_excel_to_disk,
)

from ui import (
    render_ai_evaluation,
    render_ai_start_section,
    render_answer_records,
    render_evaluation_header,
    render_final_score,
    render_followup_question,
    render_home_page,
    render_interview_finished_page,
    render_interview_header,
    render_main_question,
    render_save_section,
    render_stage_transition_page,
    render_weight_summary,
)


# ==================================================
# Streamlit 基本設定
# ==================================================

st.set_page_config(
    page_title="台積電 AI 模擬面試系統",
    page_icon="💼",
    layout="wide",
)


# ==================================================
# 系統設定
# ==================================================

# 測試階段先各 1 題
# 正式版之後可以改成：
#
# MANAGER_QUESTIONS = 6
# HR_QUESTIONS = 4

MANAGER_QUESTIONS = 1

HR_QUESTIONS = 1


# 每個主問題最多追問幾次
#
# 注意：
# 不是一定會追問 3 次
# AI 會自己判斷是否需要繼續追問

MAX_FOLLOWUPS = 3


# 最終分數暫定權重
FINAL_MANAGER_WEIGHT = 0.5
FINAL_HR_WEIGHT = 0.5


# ==================================================
# 讀取 Excel 題庫
# ==================================================

@st.cache_data
def load_data():

    question_bank = pd.read_excel(
        "data/題庫.xlsx",
        sheet_name="Question_Bank",
        engine="openpyxl",
    )

    weight_config = pd.read_excel(
        "data/題庫.xlsx",
        sheet_name="Role_Weight_Config",
        engine="openpyxl",
    )

    # ------------------------------
    # 清理欄位名稱
    # ------------------------------

    question_bank.columns = (
        question_bank.columns
        .astype(str)
        .str.strip()
    )

    weight_config.columns = (
        weight_config.columns
        .astype(str)
        .str.strip()
    )

    # ------------------------------
    # 題庫常用文字欄位
    # ------------------------------

    for column in [
        "Target_Role",
        "Interview_Stage",
        "Question_Type",
        "Main_Category",
    ]:

        if column in question_bank.columns:

            question_bank[column] = (
                question_bank[column]
                .astype(str)
                .str.strip()
            )

    # ------------------------------
    # 權重設定文字欄位
    # ------------------------------

    for column in [
        "Target_Role",
        "Stage",
    ]:

        if column in weight_config.columns:

            weight_config[column] = (
                weight_config[column]
                .astype(str)
                .str.strip()
            )

    return (
        question_bank,
        weight_config,
    )


try:

    questions, weight_config = load_data()

except Exception as e:

    st.error(
        "❌ Excel 題庫讀取失敗"
    )

    st.exception(
        e
    )

    st.stop()


# ==================================================
# 職缺中文名稱
# ==================================================

ROLE_DISPLAY_NAMES = {

    "TSMC_Process":
        "製程整合工程師",

    "TSMC_Equipment":
        "設備工程師",

    "TSMC_Product":
        "產品工程師",

    "TSMC_Process_ME":
        "量測製程工程師",

    "TSMC_AP_ETC_EE":
        "先進封裝蝕刻設備工程師",

    "TSMC_RDPC_ETC_EE":
        "先進研發蝕刻設備工程師",

    "TSMC_Photo_EE":
        "黃光設備工程師",

    "TSMC_Facility_Water":
        "廠務水處理工程師",

    "TSMC_IT_Intern":
        "資訊／軟體實習生",

    "TSMC_HR_Admin":
        "招募／人資專員",
}


# ==================================================
# 自動取得所有職缺
# ==================================================

def get_job_options():

    role_codes = set()

    # ------------------------------
    # Question_Bank
    # ------------------------------

    if (
        "Target_Role"
        in questions.columns
    ):

        role_codes.update(

            questions[
                "Target_Role"
            ]
            .dropna()
            .astype(str)
            .str.strip()
            .tolist()

        )

    # ------------------------------
    # Role_Weight_Config
    # ------------------------------

    if (
        "Target_Role"
        in weight_config.columns
    ):

        role_codes.update(

            weight_config[
                "Target_Role"
            ]
            .dropna()
            .astype(str)
            .str.strip()
            .tolist()

        )

    # ------------------------------
    # 排除通用分類
    # ------------------------------

    for invalid in [

        "ALL",
        "TSMC_General",
        "",
        "nan",

    ]:

        role_codes.discard(
            invalid
        )

    # ------------------------------
    # Excel 中文名稱
    # ------------------------------

    excel_name_map = {}

    if (

        "Target_Role"
        in weight_config.columns

        and

        "Role_Name_ZH"
        in weight_config.columns

    ):

        for _, row in (
            weight_config.iterrows()
        ):

            code = str(
                row[
                    "Target_Role"
                ]
            ).strip()

            name = row[
                "Role_Name_ZH"
            ]

            if (

                code

                and

                code not in [
                    "ALL",
                    "TSMC_General",
                    "nan",
                ]

                and

                pd.notna(name)

            ):

                name = str(
                    name
                ).strip()

                if name:

                    excel_name_map[
                        code
                    ] = name

    # ------------------------------
    # 中文名稱 → Role Code
    # ------------------------------

    options = {}

    for code in sorted(
        role_codes
    ):

        display_name = (

            excel_name_map.get(
                code
            )

            or

            ROLE_DISPLAY_NAMES.get(
                code
            )

            or

            code

        )

        # 避免中文名稱完全一樣
        if (
            display_name
            in options
        ):

            display_name = (
                f"{display_name} "
                f"({code})"
            )

        options[
            display_name
        ] = code

    return options


JOB_OPTIONS = (
    get_job_options()
)


# ==================================================
# Session State 初始化
# ==================================================

DEFAULT_STATE = {

    "page":
        "home",

    "job":
        None,

    "job_code":
        None,

    "current_stage":
        "Manager",

    "question_index":
        0,

    "manager_questions":
        None,

    "hr_questions":
        None,

    "manager_answers":
        [],

    "hr_answers":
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

    "manager_evaluation":
        None,

    "hr_evaluation":
        None,

    "candidate_name":
        "",

    "interview_saved":
        False,

    "saved_record_id":
        None,

    "saved_excel_path":
        None,

    "saved_excel_bytes":
        None,

    "saved_excel_filename":
        None,
}


for key, value in (
    DEFAULT_STATE.items()
):

    if (
        key
        not in st.session_state
    ):

        st.session_state[
            key
        ] = value


# ==================================================
# 重設目前這題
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

    st.session_state.current_stage = (
        "Manager"
    )

    st.session_state.question_index = (
        0
    )

    st.session_state.manager_questions = (
        None
    )

    st.session_state.hr_questions = (
        None
    )

    st.session_state.manager_answers = (
        []
    )

    st.session_state.hr_answers = (
        []
    )

    st.session_state.manager_evaluation = (
        None
    )

    st.session_state.hr_evaluation = (
        None
    )

    st.session_state.interview_saved = (
        False
    )

    st.session_state.saved_record_id = (
        None
    )

    st.session_state.saved_excel_path = (
        None
    )

    st.session_state.saved_excel_bytes = (
        None
    )

    st.session_state.saved_excel_filename = (
        None
    )

    reset_current_question()


# ==================================================
# 安全取得 Excel 欄位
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
        )

    except Exception:

        return ""


# ==================================================
# 安全抽題
# ==================================================

def sample_pool(
    pool,
    number,
    used_questions,
):

    if pool.empty:

        return pd.DataFrame(
            columns=questions.columns
        )

    pool = pool[

        ~pool[
            "Question_Text"
        ].isin(
            used_questions
        )

    ]

    pool = (
        pool.drop_duplicates(
            subset=[
                "Question_Text"
            ]
        )
    )

    if pool.empty:

        return pd.DataFrame(
            columns=questions.columns
        )

    number = min(
        number,
        len(pool),
    )

    return pool.sample(
        n=number
    )


# ==================================================
# 建立單一階段題目
# ==================================================

def build_stage_questions(
    job_code,
    stage,
    total_questions,
    exclude_questions=None,
):

    if (
        exclude_questions
        is None
    ):

        exclude_questions = []

    # ------------------------------
    # 面試階段
    # ------------------------------

    pool = questions[

        questions[
            "Interview_Stage"
        ].isin(
            [
                stage,
                "ALL",
            ]
        )

    ].copy()

    # ------------------------------
    # 允許的職缺
    # ------------------------------

    pool = pool[

        pool[
            "Target_Role"
        ].isin(
            [
                job_code,
                "TSMC_General",
                "ALL",
            ]
        )

    ].copy()

    # ------------------------------
    # 排除前面已經問過的題目
    # ------------------------------

    if exclude_questions:

        pool = pool[

            ~pool[
                "Question_Text"
            ].isin(
                exclude_questions
            )

        ]

    pool = (
        pool.drop_duplicates(
            subset=[
                "Question_Text"
            ]
        )
    )

    # ------------------------------
    # 不同題庫
    # ------------------------------

    role_pool = pool[

        pool[
            "Target_Role"
        ]
        ==
        job_code

    ]

    general_pool = pool[

        pool[
            "Target_Role"
        ]
        ==
        "TSMC_General"

    ]

    all_pool = pool[

        pool[
            "Target_Role"
        ]
        ==
        "ALL"

    ]

    # ------------------------------
    # 正式題數比例
    # ------------------------------

    if stage == "Manager":

        target_counts = [

            (
                role_pool,
                3,
            ),

            (
                general_pool,
                2,
            ),

            (
                all_pool,
                1,
            ),

        ]

    else:

        target_counts = [

            (
                role_pool,
                1,
            ),

            (
                general_pool,
                1,
            ),

            (
                all_pool,
                2,
            ),

        ]

    selected = []

    used_questions = []

    # ------------------------------
    # 依比例抽題
    # ------------------------------

    for (
        question_pool,
        count,
    ) in target_counts:

        picked = sample_pool(
            question_pool,
            count,
            used_questions,
        )

        if not picked.empty:

            selected.append(
                picked
            )

            used_questions.extend(

                picked[
                    "Question_Text"
                ].tolist()

            )

    # ------------------------------
    # 合併
    # ------------------------------

    if selected:

        result = pd.concat(
            selected,
            ignore_index=True,
        )

    else:

        result = pd.DataFrame(
            columns=questions.columns
        )

    # ------------------------------
    # 不足時補滿
    # ------------------------------

    if (
        len(result)
        <
        total_questions
    ):

        need = (
            total_questions
            -
            len(result)
        )

        fallback = pool[

            ~pool[
                "Question_Text"
            ].isin(
                result[
                    "Question_Text"
                ]
            )

        ]

        fallback = (
            fallback.drop_duplicates(
                subset=[
                    "Question_Text"
                ]
            )
        )

        if not fallback.empty:

            extra_number = min(
                need,
                len(fallback),
            )

            extra = (
                fallback.sample(
                    n=extra_number
                )
            )

            result = pd.concat(
                [
                    result,
                    extra,
                ],
                ignore_index=True,
            )

    # ------------------------------
    # 打亂
    # ------------------------------

    if not result.empty:

        result = (

            result.sample(
                frac=1
            )

            .reset_index(
                drop=True
            )

        )

    return result.head(
        total_questions
    )


# ==================================================
# 儲存目前這題
# ==================================================

def save_current_question(
    current_question,
):

    record = {

        "stage":
            st.session_state
            .current_stage,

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

        "interview_stage":
            safe_value(
                current_question,
                "Interview_Stage",
            ),

        "category":
            safe_value(
                current_question,
                "Main_Category",
            ),

        "skill":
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

    # ------------------------------
    # 分階段保存
    # ------------------------------

    if (

        st.session_state
        .current_stage

        ==

        "Manager"

    ):

        st.session_state.manager_answers.append(
            record
        )

    else:

        st.session_state.hr_answers.append(
            record
        )

    st.session_state.question_index += (
        1
    )

    reset_current_question()


# ==================================================
# 找指定職缺 + 階段權重
# ==================================================

def get_stage_weight(
    job_code,
    stage,
):

    if (

        "Target_Role"
        not in weight_config.columns

        or

        "Stage"
        not in weight_config.columns

    ):

        return None

    result = weight_config[

        (
            weight_config[
                "Target_Role"
            ]
            .astype(str)
            .str.strip()

            ==

            str(
                job_code
            ).strip()
        )

        &

        (
            weight_config[
                "Stage"
            ]
            .astype(str)
            .str.strip()

            ==

            str(
                stage
            ).strip()
        )

    ]

    if result.empty:

        return None

    return result.iloc[
        0
    ]


# ==================================================
# 安全轉 float
# ==================================================

def safe_float(
    value,
    default=0.0,
):

    if pd.isna(
        value
    ):

        return default

    try:

        return float(
            value
        )

    except Exception:

        return default


# ==================================================
# 計算加權分數
# ==================================================

def calculate_weighted_score(
    evaluation,
    weight_row,
):

    hard = (
        evaluation[
            "hard_skills"
        ][
            "score"
        ]
    )

    soft = (
        evaluation[
            "soft_skills"
        ][
            "score"
        ]
    )

    motivation = (
        evaluation[
            "motivation"
        ][
            "score"
        ]
    )

    culture = (
        evaluation[
            "culture_fit"
        ][
            "score"
        ]
    )

    potential = (
        evaluation[
            "potential"
        ][
            "score"
        ]
    )

    score = (

        hard
        *
        safe_float(
            weight_row[
                "Weight_Hard_Skills"
            ]
        )

        +

        soft
        *
        safe_float(
            weight_row[
                "Weight_Soft_Skills"
            ]
        )

        +

        motivation
        *
        safe_float(
            weight_row[
                "Weight_Motivation"
            ]
        )

        +

        culture
        *
        safe_float(
            weight_row[
                "Weight_Culture_Fit"
            ]
        )

        +

        potential
        *
        safe_float(
            weight_row[
                "Weight_Potential"
            ]
        )

    )

    return round(
        score,
        2,
    )


# ==================================================
# 首頁
# ==================================================

def home_page():

    event = render_home_page(

        job_options=(
            JOB_OPTIONS
        ),

        candidate_name=(
            st.session_state.get(
                "candidate_name",
                "",
            )
        ),

        manager_questions=(
            MANAGER_QUESTIONS
        ),

        hr_questions=(
            HR_QUESTIONS
        ),

    )

    if not event[
        "start"
    ]:

        return

    candidate_name = (

        event[
            "candidate_name"
        ].strip()

    )

    selected_job = (
        event[
            "selected_job"
        ]
    )

    if not candidate_name:

        st.warning(
            "請先輸入姓名或暱稱。"
        )

        return

    job_code = JOB_OPTIONS[
        selected_job
    ]

    reset_interview()

    st.session_state.candidate_name = (
        candidate_name
    )

    st.session_state.job = (
        selected_job
    )

    st.session_state.job_code = (
        job_code
    )

    # ------------------------------
    # Manager 題目
    # ------------------------------

    manager_questions = (

        build_stage_questions(

            job_code=job_code,

            stage="Manager",

            total_questions=(
                MANAGER_QUESTIONS
            ),

        )

    )

    if (

        len(
            manager_questions
        )

        <

        MANAGER_QUESTIONS

    ):

        st.error(

            f"主管面試目前只有 "
            f"{len(manager_questions)} 題符合條件，"
            f"不足 {MANAGER_QUESTIONS} 題。"

        )

        return

    manager_texts = (

        manager_questions[
            "Question_Text"
        ].tolist()

    )

    # ------------------------------
    # HR 題目
    # ------------------------------

    hr_questions = (

        build_stage_questions(

            job_code=job_code,

            stage="HR",

            total_questions=(
                HR_QUESTIONS
            ),

            exclude_questions=(
                manager_texts
            ),

        )

    )

    if (

        len(
            hr_questions
        )

        <

        HR_QUESTIONS

    ):

        st.error(

            f"HR 面試目前只有 "
            f"{len(hr_questions)} 題符合條件，"
            f"不足 {HR_QUESTIONS} 題。"

        )

        return

    st.session_state.manager_questions = (
        manager_questions
    )

    st.session_state.hr_questions = (
        hr_questions
    )

    st.session_state.current_stage = (
        "Manager"
    )

    st.session_state.question_index = (
        0
    )

    st.session_state.page = (
        "interview"
    )

    st.rerun()


# ==================================================
# 面試頁
# ==================================================

def interview_page():

    # ------------------------------
    # 判斷階段
    # ------------------------------

    if (

        st.session_state
        .current_stage

        ==

        "Manager"

    ):

        stage_name = (
            "主管面試"
        )

        current_questions = (

            st.session_state
            .manager_questions

        )

    else:

        stage_name = (
            "HR 面試"
        )

        current_questions = (

            st.session_state
            .hr_questions

        )

    # ------------------------------
    # 顯示標頭
    # ------------------------------

    render_interview_header(

        candidate_name=(
            st.session_state
            .candidate_name
        ),

        job_name=(
            st.session_state
            .job
        ),

        stage_name=(
            stage_name
        ),

    )

    if (

        current_questions
        is None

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
    # 階段完成
    # ==================================================

    if (

        index

        >=

        len(
            current_questions
        )

    ):

        # ------------------------------
        # Manager → HR
        # ------------------------------

        if (

            st.session_state
            .current_stage

            ==

            "Manager"

        ):

            st.session_state.current_stage = (
                "HR"
            )

            st.session_state.question_index = (
                0
            )

            reset_current_question()

            st.session_state.page = (
                "stage_transition"
            )

            st.rerun()

            return

        # ------------------------------
        # HR → Evaluation
        # ------------------------------

        st.session_state.page = (
            "evaluation"
        )

        st.rerun()

        return

    current_question = (

        current_questions.iloc[
            index
        ]

    )

    # ==================================================
    # 主問題
    # ==================================================

    if (

        st.session_state.phase

        ==

        "main"

    ):

        event = render_main_question(

            stage_name=(
                stage_name
            ),

            question_index=(
                index
            ),

            total_questions=(
                len(
                    current_questions
                )
            ),

            question_type=(
                safe_value(
                    current_question,
                    "Question_Type",
                )
            ),

            category=(
                safe_value(
                    current_question,
                    "Main_Category",
                )
            ),

            skill=(
                safe_value(
                    current_question,
                    "Target_Skill",
                )
            ),

            question_text=(
                safe_value(
                    current_question,
                    "Question_Text",
                )
            ),

            key_prefix=(

                f"{st.session_state.current_stage}_"
                f"{index}"

            ),

        )

        # ------------------------------
        # 返回首頁
        # ------------------------------

        if event[
            "back_home"
        ]:

            reset_interview()

            st.session_state.page = (
                "home"
            )

            st.rerun()

            return

        # ------------------------------
        # 尚未送出
        # ------------------------------

        if not event[
            "submit"
        ]:

            return

        main_answer = (

            event[
                "answer"
            ].strip()

        )

        if not main_answer:

            st.warning(
                "請先輸入回答。"
            )

            return

        st.session_state.current_main_answer = (
            main_answer
        )

        # ------------------------------
        # AI 判斷是否追問
        # ------------------------------

        try:

            with st.spinner(

                "AI 正在分析你的回答，"
                "判斷是否需要追問..."

            ):

                decision = (

                    generate_followup_question(

                        job_name=(
                            st.session_state
                            .job
                        ),

                        stage_name=(
                            stage_name
                        ),

                        question=(
                            safe_value(
                                current_question,
                                "Question_Text",
                            )
                        ),

                        main_answer=(
                            st.session_state
                            .current_main_answer
                        ),

                        category=(
                            safe_value(
                                current_question,
                                "Main_Category",
                            )
                        ),

                        skill=(
                            safe_value(
                                current_question,
                                "Target_Skill",
                            )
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

            # ------------------------------
            # 需要追問
            # ------------------------------

            if decision.get(
                "need_followup",
                False,
            ):

                st.session_state.current_followup_question = (

                    decision.get(
                        "followup_question",
                        "",
                    )

                )

                st.session_state.followup_reason = (

                    decision.get(
                        "reason",
                        "",
                    )

                )

                st.session_state.followup_index = (
                    0
                )

                st.session_state.phase = (
                    "followup"
                )

                st.rerun()

            # ------------------------------
            # 不需要追問
            # ------------------------------

            else:

                save_current_question(
                    current_question
                )

                st.rerun()

        except Exception as e:

            st.error(
                "❌ AI 動態追問判斷失敗"
            )

            st.warning(

                "為避免整場面試中斷，"
                "本題會保留並直接進入下一題。"

            )

            with st.expander(
                "查看錯誤資訊"
            ):

                st.code(
                    str(e)
                )

            save_current_question(
                current_question
            )

            st.rerun()

    # ==================================================
    # AI 動態追問
    # ==================================================

    else:

        followup_index = (

            st.session_state
            .followup_index

        )

        current_followup = (

            st.session_state
            .current_followup_question

        )

        # ------------------------------
        # 沒有追問內容
        # ------------------------------

        if not current_followup:

            save_current_question(
                current_question
            )

            st.rerun()

            return

        # ------------------------------
        # 顯示追問
        # ------------------------------

        event = (

            render_followup_question(

                original_question=(
                    safe_value(
                        current_question,
                        "Question_Text",
                    )
                ),

                main_answer=(
                    st.session_state
                    .current_main_answer
                ),

                followup_question=(
                    current_followup
                ),

                followup_number=(
                    followup_index
                    +
                    1
                ),

                max_followups=(
                    MAX_FOLLOWUPS
                ),

                key_prefix=(

                    f"{st.session_state.current_stage}_"
                    f"{index}_"
                    f"{followup_index}"

                ),

            )

        )

        # ------------------------------
        # 返回首頁
        # ------------------------------

        if event[
            "back_home"
        ]:

            reset_interview()

            st.session_state.page = (
                "home"
            )

            st.rerun()

            return

        # ------------------------------
        # 尚未送出
        # ------------------------------

        if not event[
            "submit"
        ]:

            return

        followup_answer = (

            event[
                "answer"
            ].strip()

        )

        if not followup_answer:

            st.warning(
                "請先回答追問題目。"
            )

            return

        # ------------------------------
        # 儲存追問回答
        # ------------------------------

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

        st.session_state.followup_index += (
            1
        )

        # ------------------------------
        # 已達追問上限
        # ------------------------------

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

        # ------------------------------
        # 再判斷是否需要追問
        # ------------------------------

        try:

            with st.spinner(

                "AI 正在分析追問回答，"
                "判斷是否需要繼續追問..."

            ):

                decision = (

                    generate_followup_question(

                        job_name=(
                            st.session_state
                            .job
                        ),

                        stage_name=(
                            stage_name
                        ),

                        question=(
                            safe_value(
                                current_question,
                                "Question_Text",
                            )
                        ),

                        main_answer=(
                            st.session_state
                            .current_main_answer
                        ),

                        category=(
                            safe_value(
                                current_question,
                                "Main_Category",
                            )
                        ),

                        skill=(
                            safe_value(
                                current_question,
                                "Target_Skill",
                            )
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

            # ------------------------------
            # 繼續追問
            # ------------------------------

            if decision.get(
                "need_followup",
                False,
            ):

                st.session_state.current_followup_question = (

                    decision.get(
                        "followup_question",
                        "",
                    )

                )

                st.session_state.followup_reason = (

                    decision.get(
                        "reason",
                        "",
                    )

                )

                st.rerun()

            # ------------------------------
            # 結束本題
            # ------------------------------

            else:

                save_current_question(
                    current_question
                )

                st.rerun()

        except Exception as e:

            st.error(
                "❌ AI 動態追問判斷失敗"
            )

            st.warning(

                "目前已完成的回答會保留，"
                "本題將結束並進入下一題。"

            )

            with st.expander(
                "查看錯誤資訊"
            ):

                st.code(
                    str(e)
                )

            save_current_question(
                current_question
            )

            st.rerun()


# ==================================================
# Manager → HR 轉場
# ==================================================

def stage_transition_page():

    event = (

        render_stage_transition_page(

            job_name=(
                st.session_state
                .job
            ),

            manager_answer_count=(
                len(
                    st.session_state
                    .manager_answers
                )
            ),

            manager_question_count=(
                MANAGER_QUESTIONS
            ),

            hr_question_count=(
                HR_QUESTIONS
            ),

        )

    )

    if event[
        "continue"
    ]:

        st.session_state.page = (
            "interview"
        )

        st.rerun()


# ==================================================
# 評分頁
# ==================================================

def evaluation_page():

    # ------------------------------
    # 頁面標頭
    # ------------------------------

    render_evaluation_header(

        candidate_name=(
            st.session_state
            .candidate_name
        ),

        job_name=(
            st.session_state
            .job
        ),

        manager_count=(
            len(
                st.session_state
                .manager_answers
            )
        ),

        hr_count=(
            len(
                st.session_state
                .hr_answers
            )
        ),

    )

    # ------------------------------
    # 找權重
    # ------------------------------

    manager_weight = (

        get_stage_weight(

            st.session_state
            .job_code,

            "Manager",

        )

    )

    hr_weight = (

        get_stage_weight(

            st.session_state
            .job_code,

            "HR",

        )

    )

    # ------------------------------
    # 顯示權重
    # ------------------------------

    st.subheader(
        "⚖️ 評分權重"
    )

    render_weight_summary(

        "👨‍💼 主管面試",

        manager_weight,

        safe_float,

    )

    st.divider()

    render_weight_summary(

        "🧑‍💼 HR 面試",

        hr_weight,

        safe_float,

    )

    st.divider()

    # ------------------------------
    # 沒有權重
    # ------------------------------

    if manager_weight is None:

        st.error(

            "目前找不到此職缺的 "
            "Manager 權重設定。"

        )

        return

    if hr_weight is None:

        st.error(

            "目前找不到此職缺的 "
            "HR 權重設定。"

        )

        return

    # ==================================================
    # 還沒有 AI 評分
    # ==================================================

    if (

        st.session_state
        .manager_evaluation

        is None

        or

        st.session_state
        .hr_evaluation

        is None

    ):

        event = (
            render_ai_start_section()
        )

        if event[
            "start_ai"
        ]:

            try:

                # --------------------------
                # Manager 評分
                # --------------------------

                with st.spinner(
                    "AI 正在分析主管面試..."
                ):

                    manager_result = (

                        evaluate_interview(

                            records=(
                                st.session_state
                                .manager_answers
                            ),

                            job_name=(
                                st.session_state
                                .job
                            ),

                            stage_name=(
                                "主管面試"
                            ),

                        )

                    )

                # --------------------------
                # HR 評分
                # --------------------------

                with st.spinner(
                    "AI 正在分析 HR 面試..."
                ):

                    hr_result = (

                        evaluate_interview(

                            records=(
                                st.session_state
                                .hr_answers
                            ),

                            job_name=(
                                st.session_state
                                .job
                            ),

                            stage_name=(
                                "HR 面試"
                            ),

                        )

                    )

                st.session_state.manager_evaluation = (
                    manager_result
                )

                st.session_state.hr_evaluation = (
                    hr_result
                )

                st.rerun()

            except Exception as e:

                st.error(
                    "❌ AI 評分失敗"
                )

                st.exception(
                    e
                )

        # ------------------------------
        # 查看紀錄
        # ------------------------------

        st.divider()

        render_answer_records(

            "主管面試",

            st.session_state
            .manager_answers,

        )

        render_answer_records(

            "HR 面試",

            st.session_state
            .hr_answers,

        )

        return

    # ==================================================
    # AI 已完成評分
    # ==================================================

    manager_result = (

        st.session_state
        .manager_evaluation

    )

    hr_result = (

        st.session_state
        .hr_evaluation

    )

    # ------------------------------
    # Manager 分數
    # ------------------------------

    manager_score = (

        calculate_weighted_score(

            manager_result,

            manager_weight,

        )

    )

    manager_passing = (

        safe_float(

            manager_weight[
                "Passing_Score"
            ]

        )

    )

    # ------------------------------
    # HR 分數
    # ------------------------------

    hr_score = (

        calculate_weighted_score(

            hr_result,

            hr_weight,

        )

    )

    hr_passing = (

        safe_float(

            hr_weight[
                "Passing_Score"
            ]

        )

    )

    # ------------------------------
    # 顯示 Manager 評分
    # ------------------------------

    render_ai_evaluation(

        "👨‍💼 主管面試評分",

        manager_result,

        manager_score,

        manager_passing,

    )

    # ------------------------------
    # 顯示 HR 評分
    # ------------------------------

    render_ai_evaluation(

        "🧑‍💼 HR 面試評分",

        hr_result,

        hr_score,

        hr_passing,

    )

    # ==================================================
    # 最終分數
    # ==================================================

    final_score = round(

        manager_score
        *
        FINAL_MANAGER_WEIGHT

        +

        hr_score
        *
        FINAL_HR_WEIGHT,

        2,

    )

    render_final_score(

        manager_score=(
            manager_score
        ),

        hr_score=(
            hr_score
        ),

        final_score=(
            final_score
        ),

        manager_passing=(
            manager_passing
        ),

        hr_passing=(
            hr_passing
        ),

        manager_weight=(
            FINAL_MANAGER_WEIGHT
        ),

        hr_weight=(
            FINAL_HR_WEIGHT
        ),

    )

    # ==================================================
    # 面試紀錄
    # ==================================================

    render_answer_records(

        "主管面試",

        st.session_state
        .manager_answers,

    )

    render_answer_records(

        "HR 面試",

        st.session_state
        .hr_answers,

    )

    st.divider()

    # ==================================================
    # 儲存
    # ==================================================

    save_event = (

        render_save_section(

            excel_dir=(
                EXCEL_REPORT_DIR
            ),

            already_saved=(
                st.session_state
                .interview_saved
            ),

            saved_excel_path=(
                st.session_state
                .saved_excel_path
            ),

        )

    )

    if not save_event[
        "save"
    ]:

        return

    try:

        candidate_name = (

            st.session_state.get(
                "candidate_name",
                "未填寫",
            )

        )

        # ==================================================
        # 1. 建立下載用 Excel bytes
        # ==================================================

        excel_bytes = (

            get_evaluation_excel_bytes(

                manager_result=(
                    manager_result
                ),

                hr_result=(
                    hr_result
                ),

                manager_score=(
                    float(
                        manager_score
                    )
                ),

                hr_score=(
                    float(
                        hr_score
                    )
                ),

                manager_passing=(
                    float(
                        manager_passing
                    )
                ),

                hr_passing=(
                    float(
                        hr_passing
                    )
                ),

                final_score=(
                    float(
                        final_score
                    )
                ),

                manager_answers=(
                    st.session_state
                    .manager_answers
                ),

                hr_answers=(
                    st.session_state
                    .hr_answers
                ),

                candidate_name=(
                    candidate_name
                ),

                job_name=(
                    st.session_state
                    .job
                ),

            )

        )

        excel_filename = (

            f"{safe_filename(candidate_name)}.xlsx"

        )

        # ==================================================
        # 2. 儲存 Excel 到執行環境
        # ==================================================

        excel_path = (

            save_evaluation_excel_to_disk(

                manager_result=(
                    manager_result
                ),

                hr_result=(
                    hr_result
                ),

                manager_score=(
                    float(
                        manager_score
                    )
                ),

                hr_score=(
                    float(
                        hr_score
                    )
                ),

                manager_passing=(
                    float(
                        manager_passing
                    )
                ),

                hr_passing=(
                    float(
                        hr_passing
                    )
                ),

                final_score=(
                    float(
                        final_score
                    )
                ),

                manager_answers=(
                    st.session_state
                    .manager_answers
                ),

                hr_answers=(
                    st.session_state
                    .hr_answers
                ),

                candidate_name=(
                    candidate_name
                ),

                job_name=(
                    st.session_state
                    .job
                ),

            )

        )

        st.session_state.saved_excel_path = (
            str(
                excel_path
            )
        )

        st.session_state.saved_excel_bytes = (
            excel_bytes
        )

        st.session_state.saved_excel_filename = (
            excel_filename
        )

        print(
            "✅ Excel 評分報告已儲存：",
            excel_path,
        )

        # ==================================================
        # 3. 儲存 Supabase
        # ==================================================

        result = (

            save_interview_record(

                candidate_name=(
                    candidate_name
                ),

                job_name=(
                    st.session_state
                    .job
                ),

                job_code=(
                    st.session_state
                    .job_code
                ),

                manager_score=(
                    float(
                        manager_score
                    )
                ),

                hr_score=(
                    float(
                        hr_score
                    )
                ),

                final_score=(
                    float(
                        final_score
                    )
                ),

                manager_answers=(
                    st.session_state
                    .manager_answers
                ),

                hr_answers=(
                    st.session_state
                    .hr_answers
                ),

                manager_evaluation=(
                    st.session_state
                    .manager_evaluation
                ),

                hr_evaluation=(
                    st.session_state
                    .hr_evaluation
                ),

            )

        )

        # ------------------------------
        # 取得 Supabase ID
        # ------------------------------

        try:

            if (

                getattr(
                    result,
                    "data",
                    None,
                )

                and

                len(
                    result.data
                )
                >
                0

            ):

                st.session_state.saved_record_id = (

                    result.data[
                        0
                    ].get(
                        "id"
                    )

                )

        except Exception:

            pass

        print(
            "✅ Supabase 面試紀錄儲存成功"
        )

        # ------------------------------
        # 標記成功
        # ------------------------------

        st.session_state.interview_saved = (
            True
        )

        st.session_state.page = (
            "interview_finished"
        )

        st.rerun()

    except Exception as e:

        st.error(

            "❌ 面試紀錄或 Excel 評分報告儲存失敗。"

        )

        st.warning(

            "目前回答與 AI 評分仍保留，"
            "不會被清除。"

        )

        with st.expander(
            "查看錯誤資訊"
        ):

            st.code(
                str(e)
            )


# ==================================================
# 完成頁
# ==================================================

def interview_finished_page():

    event = (

        render_interview_finished_page(

            candidate_name=(
                st.session_state.get(
                    "candidate_name",
                    "",
                )
            ),

            job_name=(
                st.session_state.get(
                    "job",
                    "",
                )
            ),

            saved_record_id=(
                st.session_state.get(
                    "saved_record_id"
                )
            ),

            saved_excel_path=(
                st.session_state.get(
                    "saved_excel_path"
                )
            ),

            excel_bytes=(
                st.session_state.get(
                    "saved_excel_bytes"
                )
            ),

            excel_filename=(
                st.session_state.get(
                    "saved_excel_filename"
                )
            ),

        )

    )

    if event[
        "home"
    ]:

        reset_interview()

        st.session_state.page = (
            "home"
        )

        st.rerun()


# ==================================================
# 頁面控制
# ==================================================

page = (
    st.session_state.page
)


if page == "home":

    home_page()


elif page == "interview":

    interview_page()


elif page == "stage_transition":

    stage_transition_page()


elif page == "evaluation":

    evaluation_page()


elif page == "interview_finished":

    interview_finished_page()


else:

    st.session_state.page = (
        "home"
    )

    st.rerun()
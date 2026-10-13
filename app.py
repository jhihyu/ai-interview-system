import re
import pandas as pd
import streamlit as st
from aiagent import evaluate_interview
from database import save_interview_record
# ==================================================
# 網頁基本設定
# ==================================================
st.set_page_config(
    page_title="台積電 AI 模擬面試系統",
    page_icon="💼",
    layout="wide"
)
# ==================================================
# 系統設定
# ==================================================
# 主管面試題數
MANAGER_QUESTIONS = 1
# HR 面試題數
HR_QUESTIONS = 1
# 每個主問題最多追問幾次
MAX_FOLLOWUPS = 3
# 最終總分暫定權重
FINAL_MANAGER_WEIGHT = 0.5
FINAL_HR_WEIGHT = 0.5
# ==================================================
# 讀取 Excel
# ==================================================
def load_data():
    question_bank = pd.read_excel(
        "data/題庫.xlsx",
        sheet_name="Question_Bank",
        engine="openpyxl"
    )
    weight_config = pd.read_excel(
        "data/題庫.xlsx",
        sheet_name="Role_Weight_Config",
        engine="openpyxl"
    )
    # 清除欄位名稱前後空白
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
    # 清理常用文字欄位
    for column in [
        "Target_Role",
        "Interview_Stage",
        "Question_Type",
        "Main_Category"
    ]:
        if column in question_bank.columns:
            question_bank[column] = (
                question_bank[column]
                .astype(str)
                .str.strip()
            )
    for column in [
        "Target_Role",
        "Stage"
    ]:
        if column in weight_config.columns:
            weight_config[column] = (
                weight_config[column]
                .astype(str)
                .str.strip()
            )
    return question_bank, weight_config
try:
    questions, weight_config = load_data()
except Exception as e:
    st.error("❌ Excel 題庫讀取失敗")
    st.exception(e)
    st.stop()
# ==================================================
# 部分職缺代碼的中文備用名稱
#
# 如果 Role_Weight_Config 有 Role_Name_ZH，
# 會優先使用 Excel 裡的中文名稱。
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
        "招募／人資專員"
}
# ==================================================
# 自動取得所有職缺
#
# 同時從：
# 1. Question_Bank
# 2. Role_Weight_Config
#
# 收集職缺，避免有資料卻沒有出現在首頁。
# ==================================================
def get_job_options():
    role_codes = set()
    # ------------------------------
    # Question_Bank 內的職缺
    # ------------------------------
    if "Target_Role" in questions.columns:
        question_roles = (
            questions["Target_Role"]
            .dropna()
            .astype(str)
            .str.strip()
            .tolist()
        )
        role_codes.update(
            question_roles
        )
    # ------------------------------
    # Role_Weight_Config 內的職缺
    # ------------------------------
    if "Target_Role" in weight_config.columns:
        weight_roles = (
            weight_config["Target_Role"]
            .dropna()
            .astype(str)
            .str.strip()
            .tolist()
        )
        role_codes.update(
            weight_roles
        )
    # 排除通用分類
    role_codes.discard("ALL")
    role_codes.discard("TSMC_General")
    role_codes.discard("")
    role_codes.discard("nan")
    # ------------------------------
    # 建立 Excel 中文名稱對照
    # ------------------------------
    excel_name_map = {}
    if (
        "Target_Role" in weight_config.columns
        and
        "Role_Name_ZH" in weight_config.columns
    ):
        for _, row in weight_config.iterrows():
            code = str(
                row["Target_Role"]
            ).strip()
            name = row["Role_Name_ZH"]
            if (
                code
                and
                code not in [
                    "ALL",
                    "TSMC_General",
                    "nan"
                ]
                and
                pd.notna(name)
            ):
                name = str(name).strip()
                if name:
                    excel_name_map[code] = name
    # ------------------------------
    # 中文名稱 → 職缺代碼
    # ------------------------------
    options = {}
    for code in sorted(role_codes):
        display_name = (
            excel_name_map.get(code)
            or
            ROLE_DISPLAY_NAMES.get(code)
            or
            code
        )
        # 避免中文名稱完全重複
        if display_name in options:
            display_name = (
                f"{display_name} ({code})"
            )
        options[display_name] = code
    return options
JOB_OPTIONS = get_job_options()
# ==================================================
# Session State 初始化
# ==================================================
if "page" not in st.session_state:
    st.session_state.page = "home"
if "job" not in st.session_state:
    st.session_state.job = None
if "job_code" not in st.session_state:
    st.session_state.job_code = None
if "current_stage" not in st.session_state:
    st.session_state.current_stage = "Manager"
if "question_index" not in st.session_state:
    st.session_state.question_index = 0
if "manager_questions" not in st.session_state:
    st.session_state.manager_questions = None
if "hr_questions" not in st.session_state:
    st.session_state.hr_questions = None
if "manager_answers" not in st.session_state:
    st.session_state.manager_answers = []
if "hr_answers" not in st.session_state:
    st.session_state.hr_answers = []
if "phase" not in st.session_state:
    st.session_state.phase = "main"
if "current_main_answer" not in st.session_state:
    st.session_state.current_main_answer = ""
if "followup_index" not in st.session_state:
    st.session_state.followup_index = 0
if "current_followup_answers" not in st.session_state:
    st.session_state.current_followup_answers = []
# Gemini AI 評分結果
if "manager_evaluation" not in st.session_state:
    st.session_state.manager_evaluation = None
if "hr_evaluation" not in st.session_state:
    st.session_state.hr_evaluation = None
if "candidate_name" not in st.session_state:
    st.session_state.candidate_name = ""
if "interview_saved" not in st.session_state:
    st.session_state.interview_saved = False
if "saved_record_id" not in st.session_state:
    st.session_state.saved_record_id = None
# ==================================================
# 重設目前主問題
# ==================================================
def reset_current_question():
    st.session_state.phase = "main"
    st.session_state.current_main_answer = ""
    st.session_state.followup_index = 0
    st.session_state.current_followup_answers = []
# ==================================================
# 重設整場面試
# ==================================================
def reset_interview():
    st.session_state.current_stage = "Manager"
    st.session_state.question_index = 0
    st.session_state.manager_questions = None
    st.session_state.hr_questions = None
    st.session_state.manager_answers = []
    st.session_state.hr_answers = []
    st.session_state.manager_evaluation = None
    st.session_state.hr_evaluation = None
    st.session_state.interview_saved = False
    st.session_state.saved_record_id = None
    reset_current_question()
# ==================================================
# 解析 Excel 的 Probing_Angles
# ==================================================
def get_followup_questions(
    probing_angles
):
    if pd.isna(probing_angles):
        return []
    text = str(
        probing_angles
    ).strip()
    if not text:
        return []
    # 支援 <br>、<br/>、換行
    parts = re.split(
        r"<br\s*/?>|\n+",
        text,
        flags=re.IGNORECASE
    )
    followups = []
    for part in parts:
        part = part.strip()
        if not part:
            continue
        # 移除開頭：
        # 1.
        # 1、
        # 1)
        # 1:
        part = re.sub(
            r"^\s*\d+\s*[\\.\、\\)\-：:]\s*",
            "",
            part
        )
        if part:
            followups.append(part)
    return followups[
        :MAX_FOLLOWUPS
    ]
# ==================================================
# 安全抽題
# ==================================================
def sample_pool(
    pool,
    number,
    used_questions
):
    if pool.empty:
        return pd.DataFrame(
            columns=questions.columns
        )
    pool = pool[
        ~pool["Question_Text"].isin(
            used_questions
        )
    ]
    pool = pool.drop_duplicates(
        subset=["Question_Text"]
    )
    if pool.empty:
        return pd.DataFrame(
            columns=questions.columns
        )
    number = min(
        number,
        len(pool)
    )
    return pool.sample(
        n=number
    )
# ==================================================
# 建立單一階段題目
#
# Manager 6題：
# 職缺專屬 3
# TSMC_General 2
# ALL 1
#
# HR 4題：
# 職缺專屬 1
# TSMC_General 1
# ALL 2
#
# 不足時會從合法題目自動補。
# ==================================================
def build_stage_questions(
    job_code,
    stage,
    total_questions,
    exclude_questions=None
):
    if exclude_questions is None:
        exclude_questions = []
    # ------------------------------
    # 面試階段
    # ------------------------------
    pool = questions[
        questions["Interview_Stage"].isin(
            [
                stage,
                "ALL"
            ]
        )
    ].copy()
    # ------------------------------
    # 只允許：
    # 該職缺
    # TSMC_General
    # ALL
    # ------------------------------
    pool = pool[
        pool["Target_Role"].isin(
            [
                job_code,
                "TSMC_General",
                "ALL"
            ]
        )
    ].copy()
    # 排除主管階段已問過的題
    if exclude_questions:
        pool = pool[
            ~pool["Question_Text"].isin(
                exclude_questions
            )
        ]
    pool = pool.drop_duplicates(
        subset=["Question_Text"]
    )
    role_pool = pool[
        pool["Target_Role"]
        == job_code
    ]
    general_pool = pool[
        pool["Target_Role"]
        == "TSMC_General"
    ]
    all_pool = pool[
        pool["Target_Role"]
        == "ALL"
    ]
    # ------------------------------
    # 各階段抽題比例
    # ------------------------------
    if stage == "Manager":
        target_counts = [
            (role_pool, 3),
            (general_pool, 2),
            (all_pool, 1)
        ]
    else:
        target_counts = [
            (role_pool, 1),
            (general_pool, 1),
            (all_pool, 2)
        ]
    selected = []
    used_questions = []
    # ------------------------------
    # 依比例抽
    # ------------------------------
    for question_pool, count in target_counts:
        picked = sample_pool(
            question_pool,
            count,
            used_questions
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
            ignore_index=True
        )
    else:
        result = pd.DataFrame(
            columns=questions.columns
        )
    # ------------------------------
    # 不足就從合法題目補滿
    # ------------------------------
    if len(result) < total_questions:
        need = (
            total_questions
            - len(result)
        )
        fallback = pool[
            ~pool["Question_Text"].isin(
                result["Question_Text"]
            )
        ]
        fallback = fallback.drop_duplicates(
            subset=["Question_Text"]
        )
        if not fallback.empty:
            extra_number = min(
                need,
                len(fallback)
            )
            extra = fallback.sample(
                n=extra_number
            )
            result = pd.concat(
                [
                    result,
                    extra
                ],
                ignore_index=True
            )
    # 打亂順序
    if not result.empty:
        result = result.sample(
            frac=1
        ).reset_index(
            drop=True
        )
    return result.head(
        total_questions
    )
# ==================================================
# 安全取得 Excel 欄位
# ==================================================
def safe_value(
    row,
    column_name
):
    try:
        value = row[column_name]
        if pd.isna(value):
            return ""
        return str(value)
    except Exception:
        return ""
# ==================================================
# 保存一題完整紀錄
# ==================================================
def save_current_question(
    current_question
):
    record = {
        "stage":
            st.session_state.current_stage,
        "question_id":
            safe_value(
                current_question,
                "Question_ID"
            ),
        "question_type":
            safe_value(
                current_question,
                "Question_Type"
            ),
        "target_role":
            safe_value(
                current_question,
                "Target_Role"
            ),
        "interview_stage":
            safe_value(
                current_question,
                "Interview_Stage"
            ),
        "category":
            safe_value(
                current_question,
                "Main_Category"
            ),
        "skill":
            safe_value(
                current_question,
                "Target_Skill"
            ),
        "question":
            safe_value(
                current_question,
                "Question_Text"
            ),
        "main_answer":
            st.session_state.current_main_answer,
        "followups":
            st.session_state
            .current_followup_answers
            .copy(),
        # AI 評分會使用
        "probing_angles":
            safe_value(
                current_question,
                "Probing_Angles"
            ),
        "expected_keywords":
            safe_value(
                current_question,
                "Expected_Keywords"
            ),
        "red_flags":
            safe_value(
                current_question,
                "Red_Flags"
            )
    }
    # 分階段儲存
    if (
        st.session_state.current_stage
        == "Manager"
    ):
        st.session_state.manager_answers.append(
            record
        )
    else:
        st.session_state.hr_answers.append(
            record
        )
    st.session_state.question_index += 1
    reset_current_question()
# ==================================================
# 找出指定職缺 + 階段的評分權重
# ==================================================
def get_stage_weight(
    job_code,
    stage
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
            ].astype(str).str.strip()
            ==
            str(job_code).strip()
        )
        &
        (
            weight_config[
                "Stage"
            ].astype(str).str.strip()
            ==
            str(stage).strip()
        )
    ]
    if result.empty:
        return None
    return result.iloc[0]
# ==================================================
# 將權重轉成 float
# 避免 Excel 空白 / None 出錯
# ==================================================
def safe_float(
    value,
    default=0.0
):
    if pd.isna(value):
        return default
    try:
        return float(value)
    except Exception:
        return default
# ==================================================
# 計算五大面向加權分數
# ==================================================
def calculate_weighted_score(
    evaluation,
    weight_row
):
    hard = evaluation[
        "hard_skills"
    ]["score"]
    soft = evaluation[
        "soft_skills"
    ]["score"]
    motivation = evaluation[
        "motivation"
    ]["score"]
    culture = evaluation[
        "culture_fit"
    ]["score"]
    potential = evaluation[
        "potential"
    ]["score"]
    hard_weight = safe_float(
        weight_row[
            "Weight_Hard_Skills"
        ]
    )
    soft_weight = safe_float(
        weight_row[
            "Weight_Soft_Skills"
        ]
    )
    motivation_weight = safe_float(
        weight_row[
            "Weight_Motivation"
        ]
    )
    culture_weight = safe_float(
        weight_row[
            "Weight_Culture_Fit"
        ]
    )
    potential_weight = safe_float(
        weight_row[
            "Weight_Potential"
        ]
    )
    score = (
        hard * hard_weight
        +
        soft * soft_weight
        +
        motivation * motivation_weight
        +
        culture * culture_weight
        +
        potential * potential_weight
    )
    return round(
        score,
        2
    )
# ==================================================
# 首頁
# ==================================================
def home_page():
    st.title(
        "💼 台積電 AI 模擬面試系統"
    )
    st.write(
        "請選擇你想應徵的台積電職缺。"
    )
    st.write(
        "面試將依序進行主管面試與 HR 面試，"
        "完成兩個階段後再進行 AI 綜合評分。"
    )
    st.divider()
    # ------------------------------
    # 基本資料
    # ------------------------------
    st.subheader(
        "基本資料"
    )
    candidate_name = st.text_input(
        "姓名或暱稱",
        value=st.session_state.get(
            "candidate_name",
            ""
        ),
        placeholder="例如：***",
        help="此名稱會一起儲存在面試歷史紀錄中。"
    )
    # ------------------------------
    # 職缺選擇
    # ------------------------------
    st.subheader(
        "選擇應徵職缺"
    )
    if not JOB_OPTIONS:
        st.error(
            "目前找不到任何可選擇的職缺。"
        )
        return
    selected_job = st.selectbox(
        "職缺",
        list(
            JOB_OPTIONS.keys()
        )
    )
    job_code = JOB_OPTIONS[
        selected_job
    ]
    st.info(
        f"""
目前選擇：{selected_job}
面試流程：
👨‍💼 主管面試：{MANAGER_QUESTIONS} 題
↓
🧑‍💼 HR 面試：{HR_QUESTIONS} 題
↓
📊 AI 綜合評分
"""
    )
    # ------------------------------
    # 開始
    # ------------------------------
    if st.button(
        "開始模擬面試",
        type="primary"
    ):
        if candidate_name.strip() == "":
            st.warning(
                "請先輸入姓名或暱稱。"
            )
            st.stop()
        reset_interview()
        st.session_state.candidate_name = (
            candidate_name.strip()
        )
        st.session_state.job = (
            selected_job
        )
        st.session_state.job_code = (
            job_code
        )
        # --------------------------
        # Manager 6 題
        # --------------------------
        manager_questions = (
            build_stage_questions(
                job_code=job_code,
                stage="Manager",
                total_questions=(
                    MANAGER_QUESTIONS
                )
            )
        )
        if (
            len(manager_questions)
            <
            MANAGER_QUESTIONS
        ):
            st.error(
                f"主管面試目前只有 "
                f"{len(manager_questions)} 題符合條件，"
                f"不足 {MANAGER_QUESTIONS} 題。"
            )
            st.stop()
        # HR 不與 Manager 重複
        manager_texts = (
            manager_questions[
                "Question_Text"
            ].tolist()
        )
        # --------------------------
        # HR 4 題
        # --------------------------
        hr_questions = (
            build_stage_questions(
                job_code=job_code,
                stage="HR",
                total_questions=(
                    HR_QUESTIONS
                ),
                exclude_questions=(
                    manager_texts
                )
            )
        )
        if (
            len(hr_questions)
            <
            HR_QUESTIONS
        ):
            st.error(
                f"HR 面試目前只有 "
                f"{len(hr_questions)} 題符合條件，"
                f"不足 {HR_QUESTIONS} 題。"
            )
            st.stop()
        st.session_state.manager_questions = (
            manager_questions
        )
        st.session_state.hr_questions = (
            hr_questions
        )
        st.session_state.current_stage = (
            "Manager"
        )
        st.session_state.question_index = 0
        st.session_state.page = (
            "interview"
        )
        st.rerun()
# ==================================================
# 面試頁面
# ==================================================
def interview_page():
    st.title(
        "🎤 台積電模擬面試"
    )
    st.write(
        f"應徵職缺："
        f"**{st.session_state.job}**"
    )
    # ------------------------------
    # 判斷目前階段
    # ------------------------------
    if (
        st.session_state.current_stage
        == "Manager"
    ):
        stage_name = "主管面試"
        current_questions = (
            st.session_state
            .manager_questions
        )
    else:
        stage_name = "HR 面試"
        current_questions = (
            st.session_state
            .hr_questions
        )
    st.write(
        f"目前階段："
        f"**{stage_name}**"
    )
    st.divider()
    if (
        current_questions is None
        or
        len(current_questions) == 0
    ):
        st.error(
            "目前沒有可使用的面試題目。"
        )
        return
    index = (
        st.session_state
        .question_index
    )
    # ------------------------------
    # 階段完成
    # ------------------------------
    if (
        index
        >=
        len(current_questions)
    ):
        # Manager → HR
        if (
            st.session_state.current_stage
            == "Manager"
        ):
            st.session_state.current_stage = (
                "HR"
            )
            st.session_state.question_index = 0
            reset_current_question()
            st.session_state.page = (
                "stage_transition"
            )
            st.rerun()
            return
        # HR → 評分
        else:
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
    # ------------------------------
    # 解析追問
    # ------------------------------
    followup_questions = (
        get_followup_questions(
            current_question[
                "Probing_Angles"
            ]
        )
    )
    # ------------------------------
    # 進度
    # ------------------------------
    progress = (
        (index + 1)
        /
        len(current_questions)
    )
    st.progress(
        progress
    )
    st.caption(
        f"{stage_name}｜"
        f"第 {index + 1} / "
        f"{len(current_questions)} 題"
    )
    st.caption(
        f"題型："
        f"{safe_value(current_question, 'Question_Type')} ｜ "
        f"面向："
        f"{safe_value(current_question, 'Main_Category')} ｜ "
        f"技能："
        f"{safe_value(current_question, 'Target_Skill')}"
    )
    # ==================================================
    # 主問題
    # ==================================================
    if (
        st.session_state.phase
        == "main"
    ):
        st.markdown(
            "### 主問題"
        )
        st.subheader(
            current_question[
                "Question_Text"
            ]
        )
        main_answer = st.text_area(
            "請輸入你的回答",
            height=220,
            key=(
                f"main_"
                f"{st.session_state.current_stage}_"
                f"{index}"
            ),
            placeholder=(
                "請盡量使用具體經驗回答，"
                "包含情境、行動、結果與反思。"
            )
        )
        if st.button(
            "送出主問題回答",
            type="primary"
        ):
            if (
                main_answer.strip()
                == ""
            ):
                st.warning(
                    "請先輸入回答。"
                )
            else:
                st.session_state.current_main_answer = (
                    main_answer.strip()
                )
                if (
                    len(followup_questions)
                    > 0
                ):
                    st.session_state.phase = (
                        "followup"
                    )
                    st.session_state.followup_index = 0
                    st.rerun()
                else:
                    save_current_question(
                        current_question
                    )
                    st.rerun()
    # ==================================================
    # 追問
    # ==================================================
    elif (
        st.session_state.phase
        == "followup"
    ):
        st.markdown(
            "### 原始主問題"
        )
        st.write(
            current_question[
                "Question_Text"
            ]
        )
        st.markdown(
            "**你的回答：**"
        )
        st.info(
            st.session_state
            .current_main_answer
        )
        st.divider()
        followup_index = (
            st.session_state
            .followup_index
        )
        # 全部追問完成
        if (
            followup_index
            >=
            len(followup_questions)
        ):
            save_current_question(
                current_question
            )
            st.rerun()
            return
        current_followup = (
            followup_questions[
                followup_index
            ]
        )
        st.markdown(
            f"### 🔎 追問 "
            f"{followup_index + 1} / "
            f"{len(followup_questions)}"
        )
        st.subheader(
            current_followup
        )
        followup_answer = (
            st.text_area(
                "請回答追問題目",
                height=180,
                key=(
                    f"followup_"
                    f"{st.session_state.current_stage}_"
                    f"{index}_"
                    f"{followup_index}"
                ),
                placeholder=(
                    "請補充更具體的細節。"
                )
            )
        )
        if st.button(
            "送出追問回答",
            type="primary"
        ):
            if (
                followup_answer.strip()
                == ""
            ):
                st.warning(
                    "請先回答追問題目。"
                )
            else:
                st.session_state.current_followup_answers.append(
                    {
                        "question":
                            current_followup,
                        "answer":
                            followup_answer.strip()
                    }
                )
                st.session_state.followup_index += 1
                if (
                    st.session_state.followup_index
                    >=
                    len(followup_questions)
                ):
                    save_current_question(
                        current_question
                    )
                st.rerun()
    # ------------------------------
    # 結束
    # ------------------------------
    st.divider()
    if st.button(
        "結束面試並返回首頁"
    ):
        reset_interview()
        st.session_state.page = (
            "home"
        )
        st.rerun()
# ==================================================
# Manager → HR 轉場
# ==================================================
def stage_transition_page():
    st.title(
        "✅ 主管面試完成"
    )
    st.success(
        "你已完成主管面試階段。"
    )
    st.write(
        f"應徵職缺："
        f"**{st.session_state.job}**"
    )
    st.write(
        f"主管面試完成："
        f"**{len(st.session_state.manager_answers)} / "
        f"{MANAGER_QUESTIONS} 題**"
    )
    st.divider()
    st.subheader(
        "下一階段：HR 面試"
    )
    st.write(
        f"接下來將進行 "
        f"**{HR_QUESTIONS} 題 HR 面試**。"
    )
    st.info(
        "HR 面試將較著重工作動機、"
        "溝通合作、文化契合與發展潛力。"
    )
    if st.button(
        "進入 HR 面試",
        type="primary"
    ):
        st.session_state.page = (
            "interview"
        )
        st.rerun()
# ==================================================
# 顯示面試紀錄
# ==================================================
def show_answer_records(
    title,
    records
):
    st.subheader(
        title
    )
    if not records:
        st.warning(
            "目前沒有面試紀錄。"
        )
        return
    for i, item in enumerate(
        records,
        start=1
    ):
        with st.expander(
            f"第 {i} 題｜"
            f"{item['skill']}"
        ):
            st.caption(
                f"面向："
                f"{item['category']} ｜ "
                f"題型："
                f"{item['question_type']}"
            )
            st.markdown(
                "#### 主問題"
            )
            st.write(
                item["question"]
            )
            st.markdown(
                "#### 主回答"
            )
            st.write(
                item["main_answer"]
            )
            if item["followups"]:
                st.markdown(
                    "#### 追問紀錄"
                )
                for j, followup in enumerate(
                    item["followups"],
                    start=1
                ):
                    st.markdown(
                        f"**追問 {j}**"
                    )
                    st.write(
                        followup[
                            "question"
                        ]
                    )
                    st.markdown(
                        "**回答：**"
                    )
                    st.write(
                        followup[
                            "answer"
                        ]
                    )
# ==================================================
# 顯示權重
# ==================================================
def show_weight_summary(
    title,
    weight_row
):
    st.markdown(
        f"### {title}"
    )
    if weight_row is None:
        st.warning(
            "沒有找到此階段的權重資料。"
        )
        return
    col1, col2, col3, col4, col5 = (
        st.columns(5)
    )
    with col1:
        st.metric(
            "Hard Skills",
            f"{safe_float(weight_row['Weight_Hard_Skills']) * 100:.0f}%"
        )
    with col2:
        st.metric(
            "Soft Skills",
            f"{safe_float(weight_row['Weight_Soft_Skills']) * 100:.0f}%"
        )
    with col3:
        st.metric(
            "Motivation",
            f"{safe_float(weight_row['Weight_Motivation']) * 100:.0f}%"
        )
    with col4:
        st.metric(
            "Culture Fit",
            f"{safe_float(weight_row['Weight_Culture_Fit']) * 100:.0f}%"
        )
    with col5:
        st.metric(
            "Potential",
            f"{safe_float(weight_row['Weight_Potential']) * 100:.0f}%"
        )
    st.caption(
        f"通過門檻："
        f"{safe_float(weight_row['Passing_Score']):.0f} 分"
    )
# ==================================================
# 顯示 AI 單階段評分
# ==================================================
def show_ai_evaluation(
    title,
    evaluation,
    weighted_score,
    passing_score
):
    st.subheader(title)
    # ==================================================
    # 五大面向分數
    # ==================================================
    score_items = [
        ("🛠 Hard Skills", "hard_skills"),
        ("🤝 Soft Skills", "soft_skills"),
        ("🔥 Motivation", "motivation"),
        ("🏢 Culture Fit", "culture_fit"),
        ("🚀 Potential", "potential"),
    ]
    for display_name, key in score_items:
        item = evaluation.get(key, {})
        score = int(
            item.get(
                "score",
                0
            )
        )
        reason = item.get(
            "reason",
            ""
        )
        st.markdown(
            f"#### {display_name}："
            f"{score} / 100"
        )
        st.progress(
            max(
                0.0,
                min(
                    score / 100,
                    1.0
                )
            )
        )
        if reason:
            st.caption(reason)
    st.divider()
    # ==================================================
    # 階段總分
    # ==================================================
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric(
            "階段加權分數",
            f"{weighted_score:.1f}"
        )
    with col2:
        st.metric(
            "通過門檻",
            f"{passing_score:.0f}"
        )
    with col3:
        if weighted_score >= passing_score:
            st.metric(
                "模擬結果",
                "達到門檻"
            )
        else:
            st.metric(
                "模擬結果",
                "未達門檻"
            )
    # ==================================================
    # 優勢
    # ==================================================
    st.markdown(
        "### ✅ 優勢"
    )
    strengths = evaluation.get(
        "strengths",
        []
    )
    if strengths:
        for item in strengths:
            st.write(
                f"• {item}"
            )
    else:
        st.info(
            "AI 目前沒有產生明確的優勢項目。"
        )
    # ==================================================
    # 深度改善診斷
    # ==================================================
    st.markdown(
        "### ⚠️ 待改善與改善建議"
    )
    improvements = evaluation.get(
        "improvements",
        []
    )
    if improvements:
        for i, item in enumerate(
            improvements,
            start=1
        ):
            with st.container():
                st.markdown(
                    f"#### 改善重點 {i}"
                )
                problem = item.get("problem", "")
                evidence = item.get("evidence", "")
                why_it_matters = item.get("why_it_matters", "")
                how_to_improve = item.get("how_to_improve", "")
                better_answer_example = item.get(
                    "better_answer_example",
                    ""
                )
                st.markdown("**❌ 目前問題**")
                st.write(problem or "未提供。")
                st.markdown("**🔍 判斷依據**")
                st.write(evidence or "未提供。")
                st.markdown("**⚠️ 為什麼會影響面試**")
                st.write(why_it_matters or "未提供。")
                st.markdown("**💡 建議怎麼改善**")
                st.write(how_to_improve or "未提供。")
                st.markdown("**📝 更好的回答示範**")
                st.info(
                    better_answer_example
                    or
                    "AI 未提供回答示範。"
                )
                st.divider()
    else:
        st.info(
            "AI 目前沒有產生明確的改善項目。"
        )
    # ==================================================
    # 每題回答診斷
    # ==================================================
    st.markdown(
        "### 🔍 每題回答診斷"
    )
    question_diagnosis = evaluation.get(
        "question_diagnosis",
        []
    )
    if question_diagnosis:
        for item in question_diagnosis:
            question_number = item.get(
                "question_number",
                ""
            )
            question = item.get(
                "question",
                ""
            )
            completeness = int(
                item.get(
                    "completeness_score",
                    0
                )
            )
            missing_points = item.get(
                "missing_points",
                []
            )
            possible_followup = item.get(
                "possible_followup",
                ""
            )
            with st.expander(
                f"第 {question_number} 題｜"
                f"完整度 {completeness}%"
            ):
                st.markdown("**題目**")
                st.write(question)
                st.markdown("**回答完整度**")
                st.progress(
                    max(
                        0.0,
                        min(
                            completeness / 100,
                            1.0
                        )
                    )
                )
                st.markdown("**缺少內容**")
                if missing_points:
                    for point in missing_points:
                        st.write(
                            f"• {point}"
                        )
                else:
                    st.write(
                        "目前沒有明顯缺漏。"
                    )
                st.markdown(
                    "**面試官可能繼續追問**"
                )
                st.info(
                    possible_followup
                    or
                    "AI 目前沒有提出進一步追問。"
                )
    else:
        st.info(
            "AI 目前沒有產生逐題診斷。"
        )
    # ==================================================
    # AI 整體評論
    # ==================================================
    overall_comment = evaluation.get(
        "overall_comment",
        ""
    )
    if overall_comment:
        st.markdown(
            "### 🧠 AI 整體評論"
        )
        st.write(
            overall_comment
        )
# ==================================================
# 評分結果頁
# ==================================================
def evaluation_page():
    st.title(
        "📊 台積電模擬面試結果"
    )
    st.success(
        "主管面試與 HR 面試皆已完成。"
    )
    st.write(
        f"應徵職缺："
        f"**{st.session_state.job}**"
    )
    st.write(
        f"主管面試："
        f"**{len(st.session_state.manager_answers)} 題**"
    )
    st.write(
        f"HR 面試："
        f"**{len(st.session_state.hr_answers)} 題**"
    )
    st.divider()
    # ------------------------------
    # 找兩階段權重
    # ------------------------------
    manager_weight = (
        get_stage_weight(
            st.session_state.job_code,
            "Manager"
        )
    )
    hr_weight = (
        get_stage_weight(
            st.session_state.job_code,
            "HR"
        )
    )
    # ------------------------------
    # 顯示評分標準
    # ------------------------------
    st.subheader(
        "⚖️ 評分權重"
    )
    show_weight_summary(
        "👨‍💼 主管面試",
        manager_weight
    )
    st.divider()
    show_weight_summary(
        "🧑‍💼 HR 面試",
        hr_weight
    )
    st.divider()
    # 沒有權重就不能繼續
    if manager_weight is None:
        st.error(
            "目前找不到此職缺的 Manager 權重設定。"
        )
        return
    if hr_weight is None:
        st.error(
            "目前找不到此職缺的 HR 權重設定。"
        )
        return
    # ==================================================
    # 還沒呼叫 Gemini
    # ==================================================
    if (
        st.session_state.manager_evaluation
        is None
        or
        st.session_state.hr_evaluation
        is None
    ):
        st.subheader(
            "🤖 AI 綜合評分"
        )
        st.write(
            "系統將分析主管面試與 HR 面試的"
            "完整主問題、回答與追問紀錄。"
        )
        st.info(
            "AI 評分會參考 "
            "Main_Category、Target_Skill、"
            "Expected_Keywords、Red_Flags "
            "以及完整回答內容。"
        )
        if st.button(
            "開始 AI 評分",
            type="primary"
        ):
            try:
                # --------------------------
                # Manager
                # --------------------------
                with st.spinner(
                    "Gemini 正在分析主管面試..."
                ):
                    manager_result = (
                        evaluate_interview(
                            records=(
                                st.session_state
                                .manager_answers
                            ),
                            job_name=(
                                st.session_state.job
                            ),
                            stage_name=(
                                "主管面試"
                            )
                        )
                    )
                # --------------------------
                # HR
                # --------------------------
                with st.spinner(
                    "Gemini 正在分析 HR 面試..."
                ):
                    hr_result = (
                        evaluate_interview(
                            records=(
                                st.session_state
                                .hr_answers
                            ),
                            job_name=(
                                st.session_state.job
                            ),
                            stage_name=(
                                "HR 面試"
                            )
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
        # 可先查看回答
        with st.expander(
            "查看主管面試完整紀錄"
        ):
            show_answer_records(
                "主管面試",
                st.session_state
                .manager_answers
            )
        with st.expander(
            "查看 HR 面試完整紀錄"
        ):
            show_answer_records(
                "HR 面試",
                st.session_state
                .hr_answers
            )
        return
    # ==================================================
    # Gemini 已完成評分
    # ==================================================
    manager_result = (
        st.session_state
        .manager_evaluation
    )
    hr_result = (
        st.session_state
        .hr_evaluation
    )
    # Manager 加權
    manager_score = (
        calculate_weighted_score(
            manager_result,
            manager_weight
        )
    )
    manager_passing = (
        safe_float(
            manager_weight[
                "Passing_Score"
            ]
        )
    )
    # HR 加權
    hr_score = (
        calculate_weighted_score(
            hr_result,
            hr_weight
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
    # Manager 結果
    # ------------------------------
    show_ai_evaluation(
        "👨‍💼 主管面試評分",
        manager_result,
        manager_score,
        manager_passing
    )
    st.divider()
    # ------------------------------
    # HR 結果
    # ------------------------------
    show_ai_evaluation(
        "🧑‍💼 HR 面試評分",
        hr_result,
        hr_score,
        hr_passing
    )
    st.divider()
    # ==================================================
    # 最終綜合分數
    # ==================================================
    final_score = round(
        manager_score
        * FINAL_MANAGER_WEIGHT
        +
        hr_score
        * FINAL_HR_WEIGHT,
        2
    )
    st.subheader(
        "🎯 最終綜合結果"
    )
    col1, col2, col3 = (
        st.columns(3)
    )
    with col1:
        st.metric(
            "主管面試",
            f"{manager_score:.1f}"
        )
    with col2:
        st.metric(
            "HR 面試",
            f"{hr_score:.1f}"
        )
    with col3:
        st.metric(
            "綜合分數",
            f"{final_score:.1f}"
        )
    # 目前不自己創造一個不存在的綜合及格線
    if (
        manager_score
        >=
        manager_passing
        and
        hr_score
        >=
        hr_passing
    ):
        st.success(
            "✅ 主管與 HR 兩階段皆達到各自設定的模擬門檻。"
        )
    else:
        st.warning(
            "⚠️ 至少有一個面試階段尚未達到該階段設定的模擬門檻。"
        )
    st.caption(
        "目前綜合分數暫採："
        f"主管 {FINAL_MANAGER_WEIGHT * 100:.0f}% "
        f"+ HR {FINAL_HR_WEIGHT * 100:.0f}%。"
    )
    st.divider()
    # ------------------------------
    # 完整紀錄
    # ------------------------------
    with st.expander(
        "查看主管面試完整紀錄"
    ):
        show_answer_records(
            "主管面試",
            st.session_state
            .manager_answers
        )
    with st.expander(
        "查看 HR 面試完整紀錄"
    ):
        show_answer_records(
            "HR 面試",
            st.session_state
            .hr_answers
        )
    st.divider()
    # ------------------------------
    # 結束並儲存本次面試
    # ------------------------------
    st.subheader(
        "💾 完成本次面試"
    )
    st.write(
        "按下「結束本次面試」後，系統會自動儲存完整回答、"
        "追問紀錄，以及主管與 HR 的完整 AI 評分結果。"
    )
    if st.session_state.get(
        "interview_saved",
        False
    ):
        st.success(
            "✅ 本次面試紀錄已成功儲存。"
        )
    if st.button(
        "✅ 結束本次面試",
        type="primary",
        use_container_width=True,
        disabled=st.session_state.get(
            "interview_saved",
            False
        )
    ):
        try:
            if not st.session_state.interview_saved:
                result = save_interview_record(
                    candidate_name=st.session_state.get(
                        "candidate_name",
                        "未填寫"
                    ),
                    job_name=st.session_state.job,
                    job_code=st.session_state.job_code,
                    manager_score=float(manager_score),
                    hr_score=float(hr_score),
                    final_score=float(final_score),
                    manager_answers=st.session_state.manager_answers,
                    hr_answers=st.session_state.hr_answers,
                    manager_evaluation=st.session_state.manager_evaluation,
                    hr_evaluation=st.session_state.hr_evaluation
                )
                try:
                    if (
                        getattr(result, "data", None)
                        and len(result.data) > 0
                    ):
                        st.session_state.saved_record_id = (
                            result.data[0].get("id")
                        )
                except Exception:
                    pass
                st.session_state.interview_saved = True
            st.session_state.page = "interview_finished"
            st.rerun()
        except Exception as e:
            st.error(
                "❌ 面試紀錄儲存失敗。"
            )
            st.warning(
                "目前的回答與 AI 評分仍保留，不會被清除。"
                "請稍後再按一次「結束本次面試」。"
            )
            with st.expander(
                "查看錯誤資訊"
            ):
                st.code(str(e))
# ==================================================
# 面試儲存完成頁
# ==================================================
def interview_finished_page():
    st.title(
        "✅ 本次模擬面試完成"
    )
    st.success(
        "完整面試回答、追問紀錄與 AI 評分"
        "已成功儲存到 Supabase。"
    )
    st.write(
        f"使用者："
        f"**{st.session_state.get('candidate_name', '')}**"
    )
    st.write(
        f"應徵職缺："
        f"**{st.session_state.get('job', '')}**"
    )
    if st.session_state.get("saved_record_id"):
        st.caption(
            "紀錄 ID："
            f"{st.session_state.saved_record_id}"
        )
    st.divider()
    if st.button(
        "🏠 返回首頁",
        type="primary",
        use_container_width=True
    ):
        reset_interview()
        st.session_state.page = "home"
        st.rerun()
# ==================================================
# 頁面控制
# ==================================================
if (
    st.session_state.page
    == "home"
):
    home_page()
elif (
    st.session_state.page
    == "interview"
):
    interview_page()
elif (
    st.session_state.page
    == "stage_transition"
):
    stage_transition_page()
elif (
    st.session_state.page
    == "evaluation"
):
    evaluation_page()
elif (
    st.session_state.page
    == "interview_finished"
):
    interview_finished_page()
else:
    st.session_state.page = (
        "home"
    )
    st.rerun()

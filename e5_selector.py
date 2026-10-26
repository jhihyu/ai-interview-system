# ============================================================
# e5_selector.py
#
# AI 輔助人才初篩系統
# E5 個人化選題模組
#
# 選題流程：
#
# 1. Interview Blueprint
#    決定能力面向、題數、順序
#
# 2. Target_Role
#    只使用：
#    - 該職缺
#    - COMMON
#
# 3. 適用性過濾
#    排除：
#    - 承接上一題
#    - 明顯假設候選人背景
#    - 明顯其他職缺題
#
# 4. multilingual-e5-large
#
#    Personal Score   50%
#    Dimension Score  30%
#    Job Score        20%
#
# 5. Dimension Score >= 0.86
#
# 6. 強核心能力關鍵字檢查
#    只檢查 Question_Text
#
# 7. Final Score 排序
#
# 8. Blueprint Order
#    組成正式 6 題
#
# ============================================================


import os
import re

import httpx
import numpy as np
import pandas as pd

from dotenv import load_dotenv
from openai import OpenAI


# ============================================================
# 環境變數
# ============================================================

load_dotenv()

SCHOOL_API_BASE = os.getenv(
    "SCHOOL_API_BASE"
)

SCHOOL_API_KEY = os.getenv(
    "SCHOOL_API_KEY"
)


# ============================================================
# 基本設定
# ============================================================

EXCEL_PATH = "data/題庫.xlsx"

E5_MODEL = "multilingual-e5-large"


# ============================================================
# E5 權重
# ============================================================

PERSONAL_WEIGHT = 0.50

DIMENSION_WEIGHT = 0.30

JOB_WEIGHT = 0.20


# ============================================================
# Dimension 最低門檻
# ============================================================

DIMENSION_MIN_SCORE = 0.86


# ============================================================
# API 檢查
# ============================================================

if not SCHOOL_API_BASE:

    raise RuntimeError(
        "❌ 找不到 SCHOOL_API_BASE，請確認 .env"
    )


if not SCHOOL_API_KEY:

    raise RuntimeError(
        "❌ 找不到 SCHOOL_API_KEY，請確認 .env"
    )


# ============================================================
# OpenAI-compatible Client
# ============================================================

client = OpenAI(

    base_url=SCHOOL_API_BASE,

    api_key=SCHOOL_API_KEY,

    http_client=httpx.Client(

        verify=False,

        timeout=120.0,

    ),

)


# ============================================================
# 五大能力面向描述
# ============================================================

DIMENSION_DESCRIPTIONS = {

    "Communication": (
        "溝通協作能力。"
        "評估候選人是否能清楚表達想法、"
        "與團隊成員合作、"
        "跨部門溝通、"
        "處理意見分歧、"
        "主動尋求協助、"
        "協調工作並共同完成目標。"
    ),

    "Problem_Solving": (
        "問題解決能力。"
        "評估候選人在遇到技術問題、"
        "系統異常、"
        "突發狀況、"
        "專案卡關或資訊不足時，"
        "是否能分析問題、"
        "找出原因、"
        "判斷優先順序、"
        "提出解決方案、"
        "驗證結果並改善問題。"
    ),

    "Learning_Potential": (
        "學習成長潛力。"
        "評估候選人是否能主動學習新知識與新技術、"
        "面對陌生領域、"
        "接受回饋、"
        "從失敗與經驗中學習、"
        "跳出舒適圈、"
        "反思自己的不足、"
        "並持續提升能力。"
    ),

    "Motivation_Stability": (
        "工作動機與穩定性。"
        "評估候選人為什麼想應徵這份工作、"
        "對職務內容的理解、"
        "工作意願、"
        "職涯規劃、"
        "長期發展意願、"
        "輪班與工作環境接受程度。"
    ),

    "Integrity_Culture": (
        "誠信當責與文化適配。"
        "評估候選人的誠信、"
        "責任感、"
        "工安與安全意識、"
        "SOP 遵守程度、"
        "面對違規行為時的判斷、"
        "以及在工作壓力下是否仍遵守制度與規範。"
    ),

}


# ============================================================
# 強核心能力關鍵字
#
# 注意：
# 這裡刻意只放「比較明確」的核心詞。
#
# Learning_Potential：
# 不使用「適應」這種過度寬泛的字。
#
# Integrity_Culture：
# 不使用「責任」「流程」這種容易誤判的字。
# ============================================================

DIMENSION_KEYWORDS = {

    "Communication": [

        "溝通",

        "協作",

        "合作",

        "團隊",

        "跨部門",

        "協調",

        "共識",

        "意見分歧",

        "尋求支援",

        "尋求協助",

        "回報",

        "說服",

    ],

    "Problem_Solving": [

        "問題",

        "異常",

        "排查",

        "排除",

        "故障",

        "卡關",

        "原因",

        "分析",

        "解決",

        "突發狀況",

        "優先順序",

        "應對",

        "定位問題",

        "根因",

    ],

    "Learning_Potential": [

        "學習",

        "學到",

        "學會",

        "新技術",

        "新知識",

        "陌生領域",

        "陌生技術",

        "舒適圈",

        "接受回饋",

        "回饋",

        "成長",

        "自我提升",

        "自我改善",

        "反思",

        "學習能力",

        "學習方式",

    ],

    "Motivation_Stability": [

        "應徵",

        "動機",

        "職涯",

        "意願",

        "輪班",

        "on-call",

        "值班",

        "工作環境",

        "報到",

        "外派",

        "派駐",

        "工作地點",

        "長期發展",

        "離職",

        "離開公司",

        "工作穩定",

        "錄取",

    ],

    "Integrity_Culture": [

        "sop",

        "標準作業程序",

        "規範",

        "規定",

        "違規",

        "違反規定",

        "誠信",

        "工安",

        "安全規範",

        "安全規定",

        "抄捷徑",

        "未符合 sop",

        "違反 sop",

        "紀律",

        "合規",

    ],

}


# ============================================================
# 職缺描述
# ============================================================

JOB_DESCRIPTIONS = {

    "AMHS": (
        "AMHS 自動化物料搬運系統工程師。"
        "負責半導體晶圓廠自動化物料搬運系統，"
        "包含 OHT 天車、Stocker 立體倉儲、"
        "自動化設備、系統監控、異常排查、"
        "設備維護、資料分析、問題排除、"
        "跨部門合作、製造現場整合、"
        "工安、SOP、輪班、On-call "
        "以及緊急異常處理。"
    ),

}


# ============================================================
# 讀取 Excel
# ============================================================

def load_question_data():

    question_bank = pd.read_excel(
        EXCEL_PATH,
        sheet_name="Question_Bank",
        engine="openpyxl",
    )

    blueprint = pd.read_excel(
        EXCEL_PATH,
        sheet_name="Interview_Blueprint",
        engine="openpyxl",
    )

    question_bank.columns = (
        question_bank.columns
        .astype(str)
        .str.strip()
    )

    blueprint.columns = (
        blueprint.columns
        .astype(str)
        .str.strip()
    )

    # --------------------------------------------------------
    # Question Bank 文字欄位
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
    # Blueprint 文字欄位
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

        if column in blueprint.columns:

            blueprint[column] = (

                blueprint[column]

                .fillna("")

                .astype(str)

                .str.strip()

            )

    # --------------------------------------------------------
    # Blueprint 數字欄位
    # --------------------------------------------------------

    for column in [

        "Question_Count",

        "Order",

    ]:

        if column in blueprint.columns:

            blueprint[column] = (

                pd.to_numeric(

                    blueprint[column],

                    errors="coerce",

                )

                .fillna(0)

                .astype(int)

            )

    return (
        question_bank,
        blueprint,
    )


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
# Embedding
# ============================================================

def get_embedding(
    text,
):

    response = (

        client

        .embeddings

        .create(

            model=E5_MODEL,

            input=text,

        )

    )

    return (
        response
        .data[0]
        .embedding
    )


# ============================================================
# Cosine Similarity
# ============================================================

def cosine_similarity(
    vector_a,
    vector_b,
):

    a = np.array(
        vector_a,
        dtype=float,
    )

    b = np.array(
        vector_b,
        dtype=float,
    )

    denominator = (

        np.linalg.norm(a)

        *

        np.linalg.norm(b)

    )

    if denominator == 0:

        return 0.0

    return float(

        np.dot(
            a,
            b,
        )

        /

        denominator

    )


# ============================================================
# 題目適用性過濾
#
# 核心原則：
#
# 沒提到 != 沒有
#
# 只排除：
# 1. 承接題
# 2. 明確假設背景題
# 3. 明顯其他職缺題
# ============================================================

def is_question_applicable(
    question_text,
    job_code,
):

    question_text = str(
        question_text or ""
    ).strip()

    job_code = str(
        job_code or ""
    ).strip()

    if not question_text:

        return False

    lower_question = (
        question_text.lower()
    )

    # ========================================================
    # 1. 承接題
    # ========================================================

    continuation_patterns = [

        "following the previous question",

        "based on the previous question",

        "依照上一題",

        "承接上一題",

        "延續上一題",

        "接續上一題",

        "根據上一題",

        "針對上一題",

        "針對前一題",

        "根據你剛才的回答",

        "針對你剛才的回答",

        "針對你剛才提到",

        "你剛才提到",

    ]

    for pattern in continuation_patterns:

        if (
            pattern.lower()
            in
            lower_question
        ):

            return False

    # ========================================================
    # 2. 明確假設候選人背景
    # ========================================================

    assumed_fact_patterns = [

        "你在履歷中提及",

        "你在履歷中提到",

        "你的履歷中提到",

        "從你的履歷",

        "根據你的履歷",

        "從你的成績單",

        "根據你的成績單",

        "檢視你的成績單",

        "特定專業科目有不及格",

        "有一門科目選擇了停修",

        "有一門科目選擇了「停修",

        "你曾擔任交換學生",

        "你曾是交換學生",

        "大學期間你曾擔任交換學生",

        "你在大學期間曾擔任交換學生",

        "你曾擔任社長",

        "你研究所修業了 4 年",

        "你研究所修業了4年",

        "碩士研究所修業了 4 年",

        "碩士研究所修業了4年",

        "你的研究涉及動物實驗",

        "你在研究所期間曾有協助指導專題生",

        "你過去曾有撰寫 sop",

        "你目前研究所的畢業進度",

        "考量到你目前的戶籍與生活圈",

        "考量到你的居住地",

        "考量到你的求學地、家鄉生活圈與目前伴侶",

        "你身為非電資背景",

        "你過去曾在特定企業或實驗室實習",

        "檢視你的工作歷程，在上份工作",

        "促使你想離開前一份工作",

        "你從畢業/退伍至今這段待業期間",

        "你目前除了本公司之外，還有正在面試",

    ]

    for pattern in assumed_fact_patterns:

        if (
            pattern.lower()
            in
            lower_question
        ):

            return False

    # ========================================================
    # 3. AMHS 排除其他職缺
    # ========================================================

    if (
        job_code.upper()
        ==
        "AMHS"
    ):

        other_role_patterns = [

            "Photo_EE",

            "Facility_Water",

            "黃光設備",

            "廠務水課",

            "產品工程師",

            "設備原廠工程師",

            "製程整合工程師",

            "產品 PDE",

        ]

        for pattern in other_role_patterns:

            if pattern in question_text:

                return False

    return True


# ============================================================
# 強核心能力判斷
#
# 最重要修正：
#
# 只檢查 Question_Text
#
# 不看：
# Target_Skill
# Secondary_Tag
#
# 避免 Excel 原本分類錯誤
# 反過來影響 Signal。
# ============================================================

def has_dimension_signal(
    row,
    dimension,
):

    keywords = (
        DIMENSION_KEYWORDS.get(
            dimension,
            [],
        )
    )

    question_text = str(
        row.get(
            "Question_Text",
            "",
        )
        or ""
    ).lower()

    # --------------------------------------------------------
    # 至少命中一個強核心詞
    # --------------------------------------------------------

    for keyword in keywords:

        if (
            keyword.lower()
            in
            question_text
        ):

            return True

    return False


# ============================================================
# Question Passage
#
# E5 計分仍然可以使用：
#
# Question_Text
# Target_Skill
# Secondary_Tag
#
# 注意：
# 這裡是 E5 語意計分，
# 和上面的硬性 Signal 不同。
# ============================================================

def build_question_passage(
    row,
):

    question_text = str(
        row.get(
            "Question_Text",
            "",
        )
        or ""
    ).strip()

    target_skill = str(
        row.get(
            "Target_Skill",
            "",
        )
        or ""
    ).strip()

    secondary_tag = str(
        row.get(
            "Secondary_Tag",
            "",
        )
        or ""
    ).strip()

    return (

        f"面試題目：{question_text}。"

        f"目標能力：{target_skill}。"

        f"題目標籤：{secondary_tag}。"

    )


# ============================================================
# Job Description
# ============================================================

def get_job_description(
    job_code,
):

    job_code = str(
        job_code or ""
    ).strip()

    if job_code in JOB_DESCRIPTIONS:

        return (
            JOB_DESCRIPTIONS[
                job_code
            ]
        )

    return (

        f"{job_code} 職缺。"

        "評估候選人是否具備此職缺所需的"

        "專業能力、"

        "問題解決能力、"

        "團隊合作能力、"

        "學習能力、"

        "工作動機與職場適應能力。"

    )


# ============================================================
# E5 分數
# ============================================================

def calculate_e5_scores(
    row,
    intro_embedding,
    dimension_embedding,
    job_embedding,
):

    passage = (
        build_question_passage(
            row
        )
    )

    question_embedding = (
        get_embedding(

            "passage: "
            +
            passage

        )
    )

    # --------------------------------------------------------
    # Personal
    # --------------------------------------------------------

    personal_score = (
        cosine_similarity(
            intro_embedding,
            question_embedding,
        )
    )

    # --------------------------------------------------------
    # Dimension
    # --------------------------------------------------------

    dimension_score = (
        cosine_similarity(
            dimension_embedding,
            question_embedding,
        )
    )

    # --------------------------------------------------------
    # Job
    # --------------------------------------------------------

    job_score = (
        cosine_similarity(
            job_embedding,
            question_embedding,
        )
    )

    # --------------------------------------------------------
    # Final
    # --------------------------------------------------------

    final_score = (

        personal_score
        *
        PERSONAL_WEIGHT

        +

        dimension_score
        *
        DIMENSION_WEIGHT

        +

        job_score
        *
        JOB_WEIGHT

    )

    return {

        "Personal_Score":
            personal_score,

        "Dimension_Score":
            dimension_score,

        "Job_Score":
            job_score,

        "Final_Score":
            final_score,

    }


# ============================================================
# 個人化選題
# ============================================================

def build_personalized_interview_questions(
    job_code,
    self_intro_text,
):

    question_bank, blueprint = (
        load_question_data()
    )

    job_code = str(
        job_code or ""
    ).strip()

    self_intro_text = str(
        self_intro_text or ""
    ).strip()

    if not job_code:

        raise ValueError(
            "職缺代碼不可為空"
        )

    if not self_intro_text:

        raise ValueError(
            "自我介紹不可為空"
        )

    # ========================================================
    # Blueprint
    # ========================================================

    role_blueprint = (

        blueprint[

            blueprint[
                "Target_Role"
            ]

            ==

            job_code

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

    if role_blueprint.empty:

        raise ValueError(
            f"❌ 找不到 Blueprint：{job_code}"
        )

    # ========================================================
    # Debug
    # ========================================================

    print()

    print(
        "========================================"
    )

    print(
        "===== E5 強核心個人化抽題開始 ====="
    )

    print(
        "========================================"
    )

    print(
        "職缺：",
        job_code,
    )

    print(
        "自我介紹：",
        self_intro_text,
    )

    print()

    print(
        "Personal：",
        PERSONAL_WEIGHT,
    )

    print(
        "Dimension：",
        DIMENSION_WEIGHT,
    )

    print(
        "Job：",
        JOB_WEIGHT,
    )

    print(
        "Dimension Minimum：",
        DIMENSION_MIN_SCORE,
    )

    # ========================================================
    # Personal Embedding
    # ========================================================

    intro_embedding = (
        get_embedding(

            "query: "
            +
            self_intro_text

        )
    )

    # ========================================================
    # Job Embedding
    # ========================================================

    job_description = (
        get_job_description(
            job_code
        )
    )

    job_embedding = (
        get_embedding(

            "query: "
            +
            job_description

        )
    )

    # ========================================================
    # 選題紀錄
    # ========================================================

    selected_rows = []

    used_questions = set()

    used_tags = set()

    # ========================================================
    # Blueprint Loop
    # ========================================================

    for _, rule in role_blueprint.iterrows():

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

        order = int(
            rule[
                "Order"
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

        if count <= 0:

            continue

        print()

        print(
            "----------------------------------------"
        )

        print(
            "面向：",
            dimension,
        )

        print(
            "需要題數：",
            count,
        )

        # ====================================================
        # Dimension Embedding
        # ====================================================

        dimension_description = (

            DIMENSION_DESCRIPTIONS.get(
                dimension,
                dimension,
            )

        )

        dimension_embedding = (
            get_embedding(

                "query: "
                +
                dimension_description

            )
        )

        # ====================================================
        # 1. Core Dimension
        # ====================================================

        pool = (

            question_bank[

                question_bank[
                    "Core_Dimension"
                ]

                ==

                dimension

            ]

            .copy()

        )

        # ====================================================
        # 2. 適用性
        # ====================================================

        pool = (

            pool[

                pool.apply(

                    lambda row:

                        is_question_applicable(

                            question_text=(
                                row.get(
                                    "Question_Text",
                                    "",
                                )
                            ),

                            job_code=(
                                job_code
                            ),

                        ),

                    axis=1,

                )

            ]

            .copy()

        )

        # ====================================================
        # 3. Allowed Types
        # ====================================================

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

                .copy()

            )

        # ====================================================
        # 4. Job + COMMON
        # ====================================================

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

            .copy()

        )

        # ====================================================
        # 5. Duplicate
        # ====================================================

        pool = (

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

        if pool.empty:

            print(
                "⚠️ 沒有候選題"
            )

            continue

        # ====================================================
        # 6. E5
        # ====================================================

        personal_scores = []

        dimension_scores = []

        job_scores = []

        final_scores = []

        dimension_signals = []

        for _, row in pool.iterrows():

            try:

                scores = (
                    calculate_e5_scores(

                        row=row,

                        intro_embedding=(
                            intro_embedding
                        ),

                        dimension_embedding=(
                            dimension_embedding
                        ),

                        job_embedding=(
                            job_embedding
                        ),

                    )
                )

                personal_scores.append(
                    scores[
                        "Personal_Score"
                    ]
                )

                dimension_scores.append(
                    scores[
                        "Dimension_Score"
                    ]
                )

                job_scores.append(
                    scores[
                        "Job_Score"
                    ]
                )

                final_scores.append(
                    scores[
                        "Final_Score"
                    ]
                )

            except Exception as e:

                print()

                print(
                    "⚠️ E5 計算失敗"
                )

                print(
                    row.get(
                        "Question_Text",
                        "",
                    )
                )

                print(
                    e
                )

                personal_scores.append(
                    0.0
                )

                dimension_scores.append(
                    0.0
                )

                job_scores.append(
                    0.0
                )

                final_scores.append(
                    0.0
                )

            # ------------------------------------------------
            # 強核心能力判斷
            #
            # 注意：
            # 只看 Question_Text
            # ------------------------------------------------

            dimension_signals.append(

                has_dimension_signal(
                    row,
                    dimension,
                )

            )

        # ====================================================
        # Save
        # ====================================================

        pool[
            "Personal_Score"
        ] = personal_scores

        pool[
            "Dimension_Score"
        ] = dimension_scores

        pool[
            "Job_Score"
        ] = job_scores

        pool[
            "Final_Score"
        ] = final_scores

        pool[
            "Dimension_Signal"
        ] = dimension_signals

        # ====================================================
        # 7. Dimension Score
        # ====================================================

        score_pool = (

            pool[

                pool[
                    "Dimension_Score"
                ]

                >=

                DIMENSION_MIN_SCORE

            ]

            .copy()

        )

        # ====================================================
        # 8. 強核心 Signal
        # ====================================================

        signal_pool = (

            score_pool[

                score_pool[
                    "Dimension_Signal"
                ]

                ==

                True

            ]

            .copy()

        )

        print(
            "原候選題：",
            len(
                pool
            ),
        )

        print(
            "通過 Dimension Score：",
            len(
                score_pool
            ),
        )

        print(
            "通過強核心規則：",
            len(
                signal_pool
            ),
        )

        # ====================================================
        # 安全機制
        # ====================================================

        if (
            len(
                signal_pool
            )
            >=
            count
        ):

            pool = (
                signal_pool
            )

            print(
                "✅ 使用：強核心題池"
            )

        elif (
            len(
                score_pool
            )
            >=
            count
        ):

            pool = (
                score_pool
            )

            print(
                "⚠️ 強核心題不足，使用 Dimension 合格題池"
            )

        else:

            pool = (

                pool

                .sort_values(

                    by=[
                        "Dimension_Score"
                    ],

                    ascending=[
                        False
                    ],

                    kind="stable",

                )

                .head(
                    count
                )

                .copy()

            )

            print(
                "⚠️ Dimension 題不足，使用最高 Dimension Score"
            )

        # ====================================================
        # 9. Final Score 排序
        # ====================================================

        pool = (

            pool

            .sort_values(

                by=[
                    "Final_Score"
                ],

                ascending=[
                    False
                ],

                kind="stable",

            )

        )

        # ====================================================
        # Debug
        # ====================================================

        print()

        print(
            "最終候選排名："
        )

        for rank, (_, row) in enumerate(
            pool.iterrows(),
            start=1,
        ):

            print()

            print(
                f"{rank}. Final={row['Final_Score']:.4f}"
            )

            print(
                f"   Personal={row['Personal_Score']:.4f}"
            )

            print(
                f"   Dimension={row['Dimension_Score']:.4f}"
            )

            print(
                f"   Job={row['Job_Score']:.4f}"
            )

            print(
                f"   Signal={row['Dimension_Signal']}"
            )

            print(
                f"   題目={row['Question_Text']}"
            )

        # ====================================================
        # 正式選題
        # ====================================================

        picked_count = 0

        # ----------------------------------------------------
        # 優先避免 Secondary Tag 重複
        # ----------------------------------------------------

        if (
            avoid_same_tag
            and
            used_tags
        ):

            preferred_pool = (

                pool[

                    ~pool[
                        "Secondary_Tag"
                    ]

                    .isin(
                        used_tags
                    )

                ]

            )

        else:

            preferred_pool = (
                pool
            )

        # ====================================================
        # 第一輪
        # ====================================================

        for _, row in preferred_pool.iterrows():

            if (
                picked_count
                >=
                count
            ):

                break

            question_text = str(
                row.get(
                    "Question_Text",
                    "",
                )
                or ""
            ).strip()

            if not question_text:

                continue

            if question_text in used_questions:

                continue

            item = (
                row.to_dict()
            )

            item[
                "_Blueprint_Order"
            ] = order

            selected_rows.append(
                item
            )

            used_questions.add(
                question_text
            )

            secondary_tag = str(
                row.get(
                    "Secondary_Tag",
                    "",
                )
                or ""
            ).strip()

            if secondary_tag:

                used_tags.add(
                    secondary_tag
                )

            picked_count += 1

        # ====================================================
        # 第二輪補題
        # ====================================================

        if (
            picked_count
            <
            count
        ):

            for _, row in pool.iterrows():

                if (
                    picked_count
                    >=
                    count
                ):

                    break

                question_text = str(
                    row.get(
                        "Question_Text",
                        "",
                    )
                    or ""
                ).strip()

                if not question_text:

                    continue

                if question_text in used_questions:

                    continue

                item = (
                    row.to_dict()
                )

                item[
                    "_Blueprint_Order"
                ] = order

                selected_rows.append(
                    item
                )

                used_questions.add(
                    question_text
                )

                secondary_tag = str(
                    row.get(
                        "Secondary_Tag",
                        "",
                    )
                    or ""
                ).strip()

                if secondary_tag:

                    used_tags.add(
                        secondary_tag
                    )

                picked_count += 1

        print()

        print(
            f"✅ 已選 {picked_count} 題"
        )

    # ========================================================
    # Final
    # ========================================================

    if not selected_rows:

        return pd.DataFrame(
            columns=question_bank.columns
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

    # ========================================================
    # 最終輸出
    # ========================================================

    print()

    print(
        "========================================"
    )

    print(
        "===== 最終個人化正式題目 ====="
    )

    print(
        "========================================"
    )

    for index, row in result.iterrows():

        print()

        print(
            f"第 {index + 1} 題"
        )

        print(
            "面向：",
            row.get(
                "Core_Dimension",
                "",
            ),
        )

        print(
            "Personal：",
            f"{float(row.get('Personal_Score', 0)):.4f}",
        )

        print(
            "Dimension：",
            f"{float(row.get('Dimension_Score', 0)):.4f}",
        )

        print(
            "Job：",
            f"{float(row.get('Job_Score', 0)):.4f}",
        )

        print(
            "Final：",
            f"{float(row.get('Final_Score', 0)):.4f}",
        )

        print(
            "核心訊號：",
            row.get(
                "Dimension_Signal",
                False,
            ),
        )

        print(
            "來源：",
            row.get(
                "Target_Role",
                "",
            ),
        )

        print(
            "題目：",
            row.get(
                "Question_Text",
                "",
            ),
        )

    print()

    print(
        "===== E5 個人化抽題完成 ====="
    )

    return result


# ============================================================
# 單獨測試
# ============================================================

if __name__ == "__main__":

    TEST_JOB_CODE = (
        "AMHS"
    )

    TEST_SELF_INTRO = (

        "我目前就讀資訊工程相關科系，"

        "熟悉 Python、SQL 與網頁開發，"

        "曾做過 AI 影像辨識專題，"

        "主要負責資料前處理與模型訓練，"

        "也有團隊合作及問題排查經驗，"

        "希望應徵 AMHS 自動化物料搬運系統工程師，"

        "進一步學習自動化系統與製造現場整合。"

    )

    result = (
        build_personalized_interview_questions(

            job_code=(
                TEST_JOB_CODE
            ),

            self_intro_text=(
                TEST_SELF_INTRO
            ),

        )
    )

    print()

    print(
        "總共選出：",
        len(
            result
        ),
        "題"
    )
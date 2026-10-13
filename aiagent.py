import os
from pathlib import Path
from typing import List

from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel, Field


# =========================
# 讀取環境變數
# =========================
BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR / ".env"

load_dotenv(ENV_PATH, override=True)

api_key = os.getenv("GEMINI_API_KEY")
model_name = os.getenv(
    "GEMINI_MODEL",
    "gemini-3.5-flash-lite"
)

if not api_key:
    raise ValueError(
        "沒有讀到 GEMINI_API_KEY"
    )

client = genai.Client(
    api_key=api_key
)


# =========================
# 評分資料結構
# =========================
class ScoreItem(BaseModel):

    score: int = Field(
        ge=0,
        le=100,
        description="0到100分"
    )

    reason: str = Field(
        description="必須根據候選人的實際回答內容，以繁體中文說明評分理由"
    )


class ImprovementItem(BaseModel):

    problem: str = Field(
        description="指出候選人回答中的具體問題，不可只寫空泛建議"
    )

    evidence: str = Field(
        description="指出是哪一段回答或哪種回答內容造成這個判斷"
    )

    why_it_matters: str = Field(
        description="說明這個問題為什麼會影響面試表現，以及面試官可能如何解讀"
    )

    how_to_improve: str = Field(
        description="提供具體、可執行的改善方法"
    )

    better_answer_example: str = Field(
        description="提供一段更好的繁體中文回答示範，不得虛構候選人不存在的經驗"
    )


class QuestionDiagnosis(BaseModel):

    question_number: int

    question: str

    completeness_score: int = Field(
        ge=0,
        le=100,
        description="此題回答完整度"
    )

    missing_points: List[str] = Field(
        description="缺少的內容，例如具體案例、個人角色、行動、結果、數據、技術細節、反思"
    )

    possible_followup: str = Field(
        description="面試官下一步最可能追問的問題"
    )


class InterviewEvaluation(BaseModel):

    hard_skills: ScoreItem

    soft_skills: ScoreItem

    motivation: ScoreItem

    culture_fit: ScoreItem

    potential: ScoreItem

    strengths: List[str]

    improvements: List[ImprovementItem]

    question_diagnosis: List[QuestionDiagnosis]

    overall_comment: str = Field(
        description="總結整體面試表現，需指出最重要的優勢與風險"
    )


# =========================
# 整理面試紀錄
# =========================
def build_interview_text(records):

    sections = []

    for i, item in enumerate(
        records,
        start=1
    ):

        text = f"""
【第 {i} 題】

主問題：
{item["question"]}

主回答：
{item["main_answer"]}

主要考核面向：
{item["category"]}

考核技能：
{item["skill"]}

Expected Keywords：
{item.get("expected_keywords", "")}

Red Flags：
{item.get("red_flags", "")}
"""

        followups = item.get(
            "followups",
            []
        )

        for j, followup in enumerate(
            followups,
            start=1
        ):

            text += f"""

追問 {j}：
{followup["question"]}

追問回答 {j}：
{followup["answer"]}
"""

        sections.append(text)

    return "\n".join(sections)


# =========================
# Gemini 評分
# =========================
def evaluate_interview(
    records,
    job_name,
    stage_name
):

    interview_text = build_interview_text(
        records
    )

    prompt = f"""
你是台積電模擬面試系統中的「嚴格面試評分官＋面試教練」。

你的任務不是摘要候選人的回答，
而是分析回答品質、找出能力證據、缺口、風險與可改善之處。

應徵職缺：
{job_name}

面試階段：
{stage_name}

以下為完整面試紀錄：

{interview_text}


＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
一、五大面向評分
＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝

請分別評估：

1. Hard Skills
專業知識、技術深度、數據分析、問題排查、工具應用、技術判斷能力。

2. Soft Skills
溝通、合作、表達、責任感、衝突處理、問題解決能力。

3. Motivation
應徵動機、對職缺理解、投入程度、職涯方向、準備程度。

4. Culture Fit
誠信、合規、SOP、品質、安全、責任感、團隊合作與組織文化契合度。

5. Potential
學習能力、跨領域能力、反思能力、成長速度、面對陌生問題的適應能力。


＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
二、評分標準
＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝

請嚴格使用以下尺度：

95～100：
極少數非常優秀回答。
必須具備具體案例、清楚行動、量化結果、深入反思，且與職缺高度相關。

85～94：
明顯優秀。
具備具體案例與能力證據，但仍存在少量改善空間。

75～84：
合格。
回答合理且具基本能力證據，但深度、細節或量化結果不足。

65～74：
普通。
有基本概念，但內容偏籠統、缺乏具體案例或技術深度。

50～64：
偏弱。
回答不完整、缺乏結構、與職缺關聯不足，或只有概念沒有實際證據。

0～49：
明顯不足。
答非所問、出現重大 Red Flag、缺乏必要能力或有明顯風險。

重要規則：

- 90分以上應該非常少見。
- 沒有具體案例、數據、成果或深入證據時，原則上不得給90分以上。
- 回答很長不代表高分。
- 使用很多專業名詞不代表高分。
- Expected_Keywords 只能作為參考。
- 不可以因為有出現關鍵字就直接加分。
- Red_Flags 若出現，必須合理扣分並說明原因。
- 不得虛構候選人沒有提到的經驗。
- 如果某個面向在這個階段幾乎沒有證據，分數應保守，不得憑空給高分。


＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
三、回答診斷
＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝

你不是摘要工具。

請逐題判斷候選人的回答是否缺少以下內容：

- 具體情境
- 個人角色
- 採取的行動
- 最終結果
- 量化數據
- 技術細節
- 問題分析過程
- 反思
- 與職缺的連結
- STAR 結構

每題請提供：

1. completeness_score：0～100
2. missing_points：真正缺少的內容
3. possible_followup：面試官最可能追問的一題


＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
四、改善建議
＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝

請找出 2～4 個「最重要的改善問題」。

每個改善問題必須包含：

1. problem
指出候選人回答中的具體問題。

2. evidence
說明是哪段回答造成這個判斷。
不要只寫抽象結論。

3. why_it_matters
說明為什麼這會影響面試結果，
以及面試官可能產生什麼疑慮。

4. how_to_improve
提供明確、具體、可執行的改善方式。

5. better_answer_example
提供更好的回答示範。

重要限制：

- 禁止只把候選人的回答換句話說。
- 禁止只寫「持續學習」、「加強能力」、「提升經驗」。
- 改善建議必須指出「到底哪裡不好」。
- 必須告訴候選人「下一次應該怎麼回答」。
- better_answer_example 不可以虛構候選人未曾提到的工作經驗。
- 如果缺乏實際經驗，可以示範如何誠實回答，而不是幫候選人捏造經歷。


＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝
五、輸出原則
＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝＝

- 所有文字使用繁體中文。
- 評分理由必須具體。
- 優勢必須有回答內容支撐。
- 不要因為語氣自信就高分。
- 不要因為候選人提到知名工具或術語就高分。
- 不要產生過度正面的鼓勵式評語。
- 請以真實企業面試標準評估。
"""

    response = client.models.generate_content(
        model=model_name,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=InterviewEvaluation,
            temperature=0.1
        )
    )

    if response.parsed:
        return response.parsed.model_dump()

    return InterviewEvaluation.model_validate_json(
        response.text
    ).model_dump()

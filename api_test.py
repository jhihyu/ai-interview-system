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
        description="使用繁體中文說明評分原因"
    )


class InterviewEvaluation(BaseModel):

    hard_skills: ScoreItem

    soft_skills: ScoreItem

    motivation: ScoreItem

    culture_fit: ScoreItem

    potential: ScoreItem

    strengths: List[str]

    weaknesses: List[str]

    suggestions: List[str]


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

    interview_text = (
        build_interview_text(
            records
        )
    )

    prompt = f"""
你是台積電模擬面試分析系統的評分官。

應徵職缺：
{job_name}

面試階段：
{stage_name}

以下為完整面試紀錄：

{interview_text}

請根據整體面試表現，分別評估以下五個面向：

1. Hard Skills
專業知識、技術深度、數據分析、問題排查能力。

2. Soft Skills
溝通、合作、表達、責任感、問題解決方式。

3. Motivation
應徵動機、對職缺理解、投入程度、職涯方向。

4. Culture Fit
誠信、合規、SOP、品質、安全、團隊文化契合度。

5. Potential
學習能力、跨領域能力、反思能力、成長潛力。

評分規則：

- 每項 0～100 分。
- 必須根據回答內容評分，不得因回答完整就直接給高分。
- Expected_Keywords 只作為參考，不可單純用關鍵字數量決定分數。
- 如果回答觸及 Red_Flags，必須合理扣分並在 reason 中說明。
- 不得虛構應試者沒有提到的能力或經驗。
- 回答模糊、缺乏實例、缺乏數據或技術細節時，要反映在分數中。
- 主管面試較重視專業能力與實際問題解決。
- HR 面試較重視動機、溝通、文化契合與穩定性。
- 所有文字請使用繁體中文。

最後另外提供：
- strengths：2～4項主要優勢
- weaknesses：2～4項主要不足
- suggestions：2～4項具體改善建議
"""

    response = client.models.generate_content(
        model=model_name,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=InterviewEvaluation,
            temperature=0.2
        )
    )

    # SDK 能解析時直接使用 parsed
    if response.parsed:

        return response.parsed.model_dump()

    # 保底
    return InterviewEvaluation.model_validate_json(
        response.text
    ).model_dump()
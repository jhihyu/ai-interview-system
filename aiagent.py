import json
import os
import re
import time
from pathlib import Path
from typing import List

import httpx
from dotenv import load_dotenv
from google import genai
from openai import OpenAI
from pydantic import (
    BaseModel,
    Field,
    field_validator,
)


BASE_DIR = Path(
    __file__
).resolve().parent

load_dotenv(
    BASE_DIR / ".env",
    override=True,
)


# ==================================================
# API 設定
# ==================================================

SCHOOL_API_BASE = os.getenv(
    "SCHOOL_API_BASE"
)
SCHOOL_API_KEY = os.getenv(
    "SCHOOL_API_KEY"
)
SCHOOL_LLM_MODEL = os.getenv(
    "SCHOOL_LLM_MODEL",
    "Gemma-4-26B-A4B-NVFP4",
)

GEMINI_API_KEY = os.getenv(
    "GEMINI_API_KEY"
)
GEMINI_MODEL = os.getenv(
    "GEMINI_MODEL",
    "gemini-3.5-flash-lite",
)


# ==================================================
# Pydantic Schema
# ==================================================

class ScoreItem(BaseModel):
    score: int = Field(
        ge=0,
        le=100,
    )
    reason: str


class ImprovementItem(BaseModel):
    problem: str
    evidence: str
    why_it_matters: str
    how_to_improve: str


class QuestionDiagnosis(BaseModel):
    question_number: int
    question: str
    completeness_score: int = Field(
        ge=0,
        le=100,
    )
    missing_points: List[str] = Field(
        default_factory=list
    )
    possible_followup: str = ""


class InterviewEvaluation(BaseModel):
    hard_skills: ScoreItem
    soft_skills: ScoreItem
    motivation: ScoreItem
    culture_fit: ScoreItem
    potential: ScoreItem

    strengths: List[str] = Field(
        default_factory=list
    )

    improvements: List[
        ImprovementItem
    ] = Field(
        default_factory=list
    )

    question_diagnosis: List[
        QuestionDiagnosis
    ] = Field(
        default_factory=list
    )

    overall_comment: str = ""

    @field_validator(
        "overall_comment",
        mode="before",
    )
    @classmethod
    def normalize_overall_comment(
        cls,
        value,
    ):
        if value is None:
            return ""

        if isinstance(value, str):
            return value

        if isinstance(value, list):
            return "\n".join(
                str(item)
                for item
                in value
            )

        if isinstance(value, dict):
            label_map = {
                "main_strengths":
                    "主要優勢",
                "main_weaknesses":
                    "主要不足",
                "job_fit":
                    "職務適配程度",
                "job_fit_level":
                    "職務適配程度",
                "priority_improvement":
                    "優先改善方向",
                "improvement_priority":
                    "優先改善方向",
                "summary":
                    "整體評論",
                "overall":
                    "整體評論",
            }

            parts = []

            for key, item in (
                value.items()
            ):
                label = (
                    label_map.get(
                        key,
                        key,
                    )
                )

                if isinstance(
                    item,
                    list,
                ):
                    item = "、".join(
                        str(x)
                        for x
                        in item
                    )

                elif isinstance(
                    item,
                    dict,
                ):
                    item = "；".join(
                        f"{k}：{v}"
                        for k, v
                        in item.items()
                    )

                parts.append(
                    f"{label}：{item}"
                )

            return "\n".join(parts)

        return str(value)


class FollowupDecision(BaseModel):
    need_followup: bool
    reason: str
    followup_question: str


# ==================================================
# JSON 清理
# ==================================================

def clean_json_text(text):
    if not text:
        raise ValueError(
            "AI 回傳空內容"
        )

    text = str(text).strip()

    text = re.sub(
        r"^```json\s*",
        "",
        text,
        flags=re.IGNORECASE,
    )

    text = re.sub(
        r"^```\s*",
        "",
        text,
    )

    text = re.sub(
        r"\s*```$",
        "",
        text,
    )

    text = text.strip()

    first_brace = text.find("{")
    last_brace = text.rfind("}")

    if (
        first_brace != -1
        and last_brace != -1
        and last_brace > first_brace
    ):
        text = text[
            first_brace:
            last_brace + 1
        ]

    return text


# ==================================================
# 面試文字
# ==================================================

def build_interview_text(
    records,
):
    sections = []

    for i, item in enumerate(
        records,
        start=1,
    ):
        section = [
            f"【第 {i} 題】",
            f"題目：{item.get('question', '')}",
            f"題型：{item.get('question_type', '')}",
            f"面向：{item.get('category', '')}",
            f"目標技能：{item.get('skill', '')}",
            f"Expected Keywords：{item.get('expected_keywords', '')}",
            f"Red Flags：{item.get('red_flags', '')}",
            "應徵者主回答：",
            item.get(
                "main_answer",
                "",
            ),
        ]

        followups = item.get(
            "followups",
            [],
        )

        if followups:
            section.append(
                "追問與回答："
            )

            for j, followup in enumerate(
                followups,
                start=1,
            ):
                section.append(
                    f"追問 {j}："
                    f"{followup.get('question', '')}"
                )
                section.append(
                    f"回答 {j}："
                    f"{followup.get('answer', '')}"
                )

        sections.append(
            "\n".join(section)
        )

    return "\n\n".join(
        sections
    )


# ==================================================
# 評分 Prompt
# ==================================================

def build_evaluation_prompt(
    records,
    job_name,
    stage_name,
):
    interview_text = (
        build_interview_text(
            records
        )
    )

    return f"""
你是一名嚴格、專業且重視證據的台積電模擬面試官。

目前要評估的職缺：
{job_name}

面試階段：
{stage_name}

以下是完整面試紀錄：

====================================
{interview_text}
====================================

請根據上方實際面試內容，
進行五大面向評分與面試診斷。

【五大評分面向】

1. Hard Skills
2. Soft Skills
3. Motivation
4. Culture Fit
5. Potential

每一項分數皆為 0 到 100。

====================================

【分數標準】

95–100：
極為優秀，必須有具體案例、明確行動、
量化成果、深入反思，且與職缺高度相關。

85–94：
明顯優秀，多數回答具有具體證據、
完整案例、清楚成果。

75–84：
具備競爭力，但仍可能缺乏深度、
技術細節、量化結果或具體證據。

65–74：
普通，回答較偏概念與原則，
實際案例或證據不足。

50–64：
偏弱，回答缺乏證據、
與職缺連結不足或內容模糊。

0–49：
明顯不符合要求或存在嚴重 Red Flag。

90 分以上必須非常少見。

====================================

【證據充分性】

每個評分面向只能根據面試紀錄中
實際出現的證據評分。

沒有被問到 ≠ 能力不足。

如果整個階段仍缺乏足夠資訊，
reason 必須寫：

「目前面試紀錄中缺乏足夠證據判斷此面向。」

不得自行捏造候選人經歷。

====================================

【Hard Skills】

Hard Skills 僅根據實際技術證據判斷，
例如技術知識、問題分析、系統思考、
設備理解、程式能力、製程理解、
資料分析、工具使用與技術專案經驗。

如果題目沒有詢問技術內容，
不得因回答沒有技術名詞而扣分。

目前暫時保留現有 Hard Skills 規則，
後續再進一步調整技術關鍵字防灌分邏輯。

====================================

【Soft Skills】

可評估：
溝通、團隊合作、領導、問題解決、
跨部門協作、衝突處理、表達與組織能力。

====================================

【Motivation】

可評估：
求職動機、職涯方向、對職務理解、
長期投入意願、學習意願。

不得因沒有過度吹捧公司就扣分。

====================================

【Culture Fit】

僅評估：
團隊合作、當責、誠信、主動溝通、
持續學習、壓力下遵守流程、
對必要工作型態的接受程度。

不得因候選人重視健康、合理休息、
工作可持續性、長期職涯規劃而扣分。

只有候選人明確拒絕職務已知且必要的
輪班、值班、必要支援、跨部門合作等條件，
才可視為適配風險。

====================================

【Potential】

可評估：
學習能力、成長性、反思能力、
問題解決潛力、適應力、主動性、
面對陌生問題的處理方式。

====================================

【Expected Keywords】

Expected Keywords 只能作為參考，
不能因為講出關鍵字就直接給高分。

====================================

【Red Flags】

只有實際回答確實符合 Red Flags
才可反映在分數、原因與改善建議。

不得自行創造 Red Flag。

====================================

【禁止捏造】

不得捏造候選人沒提過的：
公司、實習、工作、設備、專案、
工具、數據、成果、角色、競賽等。

====================================

【優勢 strengths】

只列出真正有證據支持的優勢。

====================================

【改善建議 improvements】

每項包含：

problem
evidence
why_it_matters
how_to_improve

不要提供「更好的回答示範」。

====================================

【逐題診斷】

檢查每題是否缺少：

情境、個人角色、具體行動、結果、
量化數據、技術細節、問題分析、
反思、與職缺的關聯、STAR 結構。

每題輸出：

question_number
question
completeness_score
missing_points
possible_followup

====================================

【整體評論】

overall_comment 必須是一個純文字字串。

不得輸出 object、dictionary、array 或巢狀結構。

請說明：
主要優勢、主要不足、目前職務適配程度、
後續最值得改善的方向。

====================================

請只輸出合法 JSON。

最外層必須直接包含：

hard_skills
soft_skills
motivation
culture_fit
potential
strengths
improvements
question_diagnosis
overall_comment

不要把五大分數包在 scores 物件裡。
不要輸出 Markdown。
不要輸出 ```json。
不要輸出其他說明。
"""


# ==================================================
# 動態追問 Prompt
# ==================================================

def build_followup_prompt(
    job_name,
    stage_name,
    question,
    main_answer,
    category,
    skill,
    probing_angles="",
    expected_keywords="",
    red_flags="",
    previous_followups=None,
):
    if previous_followups is None:
        previous_followups = []

    if previous_followups:
        parts = []

        for i, item in enumerate(
            previous_followups,
            start=1,
        ):
            parts.append(
                f"追問 {i}："
                f"{item.get('question', '')}\n"
                f"回答 {i}："
                f"{item.get('answer', '')}"
            )

        previous_text = (
            "\n\n".join(parts)
        )

    else:
        previous_text = (
            "目前尚未進行任何追問。"
        )

    return f"""
你是一名正在進行真實面試的專業面試官。

目前應徵職缺：
{job_name}

面試階段：
{stage_name}

題目主要能力面向：
{category}

目標能力：
{skill}

====================================

【原始面試問題】

{question}

====================================

【應徵者主回答】

{main_answer}

====================================

【目前已進行的追問與回答】

{previous_text}

====================================

【核心任務】

判斷目前取得的資訊是否已足以讓面試官
判斷這一題主要想評估的能力。

如果已足夠，必須停止追問。

只有當缺少的資訊會實質影響能力判斷時，
才需要繼續追問。

====================================

【不要為了追問而追問】

如果目前已知道：
情境、候選人本人行動、判斷依據、
結果，而且已足以判斷核心能力，
即使還能想到延伸問題，也應停止追問。

新問題若只是延伸情境、增加假設、
或不會明顯改變能力判斷，
必須回傳 need_followup=false。

====================================

【應該追問的情況】

只有在回答：
過於模糊、
只有原則沒有實際行動、
只有結果沒有過程、
無法判斷本人做了什麼、
無法判斷決策邏輯、
缺少關鍵技術細節、
前後矛盾、
過度理想化、
或缺少會影響能力判斷的關鍵資訊時，
才考慮追問。

====================================

【避免重複】

必須查看前面已經問過的追問。

不能只是換句話說重問：
排查順序、決策理由、風險、
結果、求助時機等。

====================================

【追問只能根據實際回答】

不得使用 Probing_Angles、
Expected Keywords 或 Red Flags
當作追問題庫。

追問只能根據：
原始問題、
候選人主回答、
前面追問與回答、
職缺情境與能力面向。

====================================

【每次只能產生一題】

只問一個核心問題。
不要一次問三件事。

====================================

【輸出】

需要追問：

{{
  "need_followup": true,
  "reason": "缺少哪個會影響能力判斷的關鍵資訊",
  "followup_question": "一題自然且具體的追問"
}}

不需要追問：

{{
  "need_followup": false,
  "reason": "目前回答已足以判斷本題主要能力，不需要進一步追問",
  "followup_question": ""
}}

只輸出合法 JSON。
"""


# ==================================================
# 校內模型
# ==================================================

def get_school_client():
    if not SCHOOL_API_BASE:
        raise RuntimeError(
            "沒有設定 SCHOOL_API_BASE"
        )

    if not SCHOOL_API_KEY:
        raise RuntimeError(
            "沒有設定 SCHOOL_API_KEY"
        )

    return OpenAI(
        base_url=(
            SCHOOL_API_BASE
        ),
        api_key=(
            SCHOOL_API_KEY
        ),
        http_client=(
            httpx.Client(
                verify=False,
                timeout=120.0,
            )
        ),
    )


def call_school_model(
    prompt,
    system_message,
):
    client = get_school_client()

    last_error = None

    for attempt in range(3):
        try:
            response = (
                client
                .chat
                .completions
                .create(
                    model=(
                        SCHOOL_LLM_MODEL
                    ),
                    messages=[
                        {
                            "role":
                                "system",
                            "content":
                                system_message,
                        },
                        {
                            "role":
                                "user",
                            "content":
                                prompt,
                        },
                    ],
                    temperature=0.1,
                )
            )

            content = (
                response
                .choices[0]
                .message
                .content
            )

            if not content:
                raise ValueError(
                    "校內 Gemma 回傳空內容"
                )

            return clean_json_text(
                content
            )

        except Exception as e:
            last_error = e

            print(
                f"校內 Gemma 第 "
                f"{attempt + 1} 次失敗：",
                e,
            )

            if attempt < 2:
                time.sleep(2)

    raise RuntimeError(
        "校內 Gemma 呼叫失敗："
        f"{last_error}"
    )


def evaluate_with_school_api(
    prompt,
):
    text = call_school_model(
        prompt=prompt,
        system_message=(
            "你是一名專業、嚴格且重視證據的"
            "台積電模擬面試評分官。"
            "請只輸出合法 JSON。"
        ),
    )

    data = json.loads(text)

    validated = (
        InterviewEvaluation(
            **data
        )
    )

    print(
        "✅ 本次 AI 評分使用校內 Gemma：",
        SCHOOL_LLM_MODEL,
    )

    return validated.model_dump()


def evaluate_followup_with_school_api(
    prompt,
):
    text = call_school_model(
        prompt=prompt,
        system_message=(
            "你是一名正在進行真實面試的專業面試官。"
            "如果資訊已足夠，就必須停止追問。"
            "只有缺少的資訊會實質影響能力判斷時，"
            "才允許產生一題追問。"
            "請只輸出合法 JSON。"
        ),
    )

    data = json.loads(text)

    validated = (
        FollowupDecision(
            **data
        )
    )

    print(
        "✅ 動態追問使用校內 Gemma：",
        SCHOOL_LLM_MODEL,
    )

    print(
        "🔍 AI 追問判斷原因：",
        validated.reason,
    )

    if validated.need_followup:
        print(
            "❓ AI 生成追問：",
            validated.followup_question,
        )
    else:
        print(
            "➡️ AI 判斷：目前資訊已足夠，不需要繼續追問"
        )

    return validated.model_dump()


# ==================================================
# Gemini fallback
# ==================================================

def evaluate_with_gemini(
    prompt,
):
    if not GEMINI_API_KEY:
        raise RuntimeError(
            "沒有設定 GEMINI_API_KEY"
        )

    client = genai.Client(
        api_key=GEMINI_API_KEY
    )

    last_error = None

    for attempt in range(3):
        try:
            response = (
                client
                .models
                .generate_content(
                    model=(
                        GEMINI_MODEL
                    ),
                    contents=prompt,
                    config={
                        "temperature":
                            0.1,
                        "response_mime_type":
                            "application/json",
                        "response_schema":
                            InterviewEvaluation,
                    },
                )
            )

            if not response.text:
                raise ValueError(
                    "Gemini 回傳空內容"
                )

            data = json.loads(
                clean_json_text(
                    response.text
                )
            )

            validated = (
                InterviewEvaluation(
                    **data
                )
            )

            print(
                "⚠️ 本次 AI 評分使用 Gemini：",
                GEMINI_MODEL,
            )

            return validated.model_dump()

        except Exception as e:
            last_error = e

            print(
                f"Gemini 評分第 "
                f"{attempt + 1} 次失敗：",
                e,
            )

            if attempt < 2:
                time.sleep(2)

    raise RuntimeError(
        "Gemini 評分失敗："
        f"{last_error}"
    )


def evaluate_followup_with_gemini(
    prompt,
):
    if not GEMINI_API_KEY:
        raise RuntimeError(
            "沒有設定 GEMINI_API_KEY"
        )

    client = genai.Client(
        api_key=GEMINI_API_KEY
    )

    last_error = None

    for attempt in range(3):
        try:
            response = (
                client
                .models
                .generate_content(
                    model=(
                        GEMINI_MODEL
                    ),
                    contents=prompt,
                    config={
                        "temperature":
                            0.2,
                        "response_mime_type":
                            "application/json",
                        "response_schema":
                            FollowupDecision,
                    },
                )
            )

            if not response.text:
                raise ValueError(
                    "Gemini 動態追問回傳空內容"
                )

            data = json.loads(
                clean_json_text(
                    response.text
                )
            )

            validated = (
                FollowupDecision(
                    **data
                )
            )

            print(
                "⚠️ 動態追問使用 Gemini：",
                GEMINI_MODEL,
            )

            print(
                "🔍 AI 追問判斷原因：",
                validated.reason,
            )

            if validated.need_followup:
                print(
                    "❓ AI 生成追問：",
                    validated.followup_question,
                )
            else:
                print(
                    "➡️ AI 判斷：目前資訊已足夠，不需要繼續追問"
                )

            return validated.model_dump()

        except Exception as e:
            last_error = e

            print(
                f"Gemini 追問第 "
                f"{attempt + 1} 次失敗：",
                e,
            )

            if attempt < 2:
                time.sleep(2)

    raise RuntimeError(
        "Gemini 動態追問失敗："
        f"{last_error}"
    )


# ==================================================
# 公開函式
# ==================================================

def evaluate_interview(
    records,
    job_name,
    stage_name,
):
    prompt = (
        build_evaluation_prompt(
            records=records,
            job_name=job_name,
            stage_name=stage_name,
        )
    )

    school_error = None

    try:
        return (
            evaluate_with_school_api(
                prompt
            )
        )

    except Exception as e:
        school_error = e

        print(
            "❌ 校內 Gemma 評分失敗，準備切換 Gemini：",
            e,
        )

    try:
        return (
            evaluate_with_gemini(
                prompt
            )
        )

    except Exception as gemini_error:
        raise RuntimeError(
            "AI 評分失敗。\n\n"
            f"校內 Gemma：{school_error}\n\n"
            f"Gemini：{gemini_error}"
        )


def generate_followup_question(
    job_name,
    stage_name,
    question,
    main_answer,
    category,
    skill,
    probing_angles="",
    expected_keywords="",
    red_flags="",
    previous_followups=None,
):
    if previous_followups is None:
        previous_followups = []

    prompt = (
        build_followup_prompt(
            job_name=job_name,
            stage_name=stage_name,
            question=question,
            main_answer=main_answer,
            category=category,
            skill=skill,
            probing_angles=(
                probing_angles
            ),
            expected_keywords=(
                expected_keywords
            ),
            red_flags=(
                red_flags
            ),
            previous_followups=(
                previous_followups
            ),
        )
    )

    school_error = None

    try:
        return (
            evaluate_followup_with_school_api(
                prompt
            )
        )

    except Exception as e:
        school_error = e

        print(
            "❌ 校內 Gemma 動態追問失敗，準備切換 Gemini：",
            e,
        )

    try:
        return (
            evaluate_followup_with_gemini(
                prompt
            )
        )

    except Exception as gemini_error:
        raise RuntimeError(
            "AI 動態追問失敗。\n\n"
            f"校內 Gemma：{school_error}\n\n"
            f"Gemini：{gemini_error}"
        )

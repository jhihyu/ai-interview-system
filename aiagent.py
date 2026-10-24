import json

import re

import time

from pathlib import Path

from typing import List, Literal



import httpx

from google import genai

from openai import OpenAI

from pydantic import (

    BaseModel,

    Field,

    field_validator,

)

from config import get_config


# ==================================================

# 基本路徑與環境變數

# ==================================================



BASE_DIR = Path(

    __file__

).resolve().parent









# ==================================================

# API 設定

# ==================================================



SCHOOL_API_BASE = get_config(
    "SCHOOL_API_BASE"
)



SCHOOL_API_KEY = get_config(
    "SCHOOL_API_KEY"
)



SCHOOL_LLM_MODEL = get_config(
    "SCHOOL_LLM_MODEL",
    "Gemma-4-26B-A4B-NVFP4",
)





GEMINI_API_KEY = get_config(
    "GEMINI_API_KEY"
)



GEMINI_MODEL = get_config(
    "GEMINI_MODEL",
    "gemini-3.5-flash-lite",
)





# ==================================================

# 五大核心維度

# ==================================================



CORE_DIMENSIONS = [

    "Communication",

    "Problem_Solving",

    "Learning_Potential",

    "Motivation_Stability",

    "Integrity_Culture",

]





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





# ==================================================

# Pydantic Schema

# ==================================================



class QuestionScore(BaseModel):



    question_number: int



    question: str



    question_type: str



    core_dimension: str



    target_skill: str



    # ----------------------------------------------

    # 25 分

    # Expected Keywords

    # ----------------------------------------------



    keyword_score: int = Field(

        ge=0,

        le=25,

    )



    keyword_reason: str



    # ----------------------------------------------

    # 40 分

    # Question Type

    # ----------------------------------------------



    question_type_score: int = Field(

        ge=0,

        le=40,

    )



    question_type_reason: str



    # ----------------------------------------------

    # 35 分

    # Target Skill

    # ----------------------------------------------



    target_skill_score: int = Field(

        ge=0,

        le=35,

    )



    target_skill_reason: str



    # ----------------------------------------------

    # 原始總分

    # ----------------------------------------------



    raw_score: int = Field(

        ge=0,

        le=100,

    )



    # ----------------------------------------------

    # Red Flag

    # ----------------------------------------------



    red_flag_level: Literal[

        "None",

        "Minor",

        "Major",

        "Critical",

    ]



    red_flag_penalty: int = Field(

        ge=0,

        le=100,

    )



    red_flag_reason: str



    # ----------------------------------------------

    # 最終分數

    # ----------------------------------------------



    final_score: int = Field(

        ge=0,

        le=100,

    )



    # ----------------------------------------------

    # 題目診斷

    # ----------------------------------------------



    strengths: List[str] = Field(

        default_factory=list

    )



    improvements: List[str] = Field(

        default_factory=list

    )



    evidence_summary: str = ""





class CoreDimensionScores(BaseModel):



    Communication: float = Field(

        ge=0,

        le=100,

    )



    Problem_Solving: float = Field(

        ge=0,

        le=100,

    )



    Learning_Potential: float = Field(

        ge=0,

        le=100,

    )



    Motivation_Stability: float = Field(

        ge=0,

        le=100,

    )



    Integrity_Culture: float = Field(

        ge=0,

        le=100,

    )





class InterviewEvaluation(BaseModel):



    question_scores: List[

        QuestionScore

    ]



    core_dimensions: CoreDimensionScores



    overall_score: float = Field(

        ge=0,

        le=100,

    )



    overall_strengths: List[str] = Field(

        default_factory=list

    )



    overall_improvements: List[str] = Field(

        default_factory=list

    )



    red_flags: List[str] = Field(

        default_factory=list

    )



    hr_summary: str = ""



    screening_result: Literal[

        "高度符合",

        "符合",

        "建議人工複核",

        "適配度偏低",

    ]



    @field_validator(

        "hr_summary",

        mode="before",

    )

    @classmethod

    def normalize_hr_summary(

        cls,

        value,

    ):



        if value is None:

            return ""



        if isinstance(

            value,

            str,

        ):

            return value



        if isinstance(

            value,

            list,

        ):

            return "\n".join(

                str(item)

                for item

                in value

            )



        if isinstance(

            value,

            dict,

        ):



            parts = []



            for key, item in (

                value.items()

            ):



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

                    f"{key}：{item}"

                )



            return "\n".join(

                parts

            )



        return str(

            value

        )





class FollowupDecision(BaseModel):



    need_followup: bool



    reason: str



    followup_question: str





# ==================================================

# JSON 清理

# ==================================================



def clean_json_text(

    text,

):



    if not text:



        raise ValueError(

            "AI 回傳空內容"

        )



    text = str(

        text

    ).strip()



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



    first_brace = (

        text.find(

            "{"

        )

    )



    last_brace = (

        text.rfind(

            "}"

        )

    )



    if (

        first_brace != -1

        and

        last_brace != -1

        and

        last_brace

        >

        first_brace

    ):



        text = text[

            first_brace:

            last_brace + 1

        ]



    return text





# ==================================================

# 安全數字工具

# ==================================================



def safe_float(

    value,

    default=0.0,

):



    try:



        return float(

            value

        )



    except Exception:



        return default





# ==================================================

# 建立完整面試文字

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



            f"主問題："

            f"{item.get('question', '')}",



            f"Question Type："

            f"{item.get('question_type', '')}",



            f"Core Dimension："

            f"{item.get('core_dimension', '')}",



            f"Secondary Tag："

            f"{item.get('secondary_tag', '')}",



            f"Target Skill："

            f"{item.get('target_skill', '')}",



            f"Expected Keywords："

            f"{item.get('expected_keywords', '')}",



            f"Red Flags："

            f"{item.get('red_flags', '')}",



            "",

            "【候選人主回答】",



            item.get(

                "main_answer",

                "",

            ),

        ]



        followups = (

            item.get(

                "followups",

                [],

            )

            or

            []

        )



        if followups:



            section.append(

                ""

            )



            section.append(

                "【動態追問與回答】"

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

            "\n".join(

                section

            )

        )



    return "\n\n".join(

        sections

    )





# ==================================================

# 新版評分 Prompt

# ==================================================



def build_evaluation_prompt(

    records,

    job_name,

    stage_name="AI 初篩面試",

):



    interview_text = (

        build_interview_text(

            records

        )

    )



    question_count = len(

        records

    )



    return f"""

你是一名專業、嚴格、重視證據的半導體科技製造業人才初篩評分官。



你的任務不是替公司決定是否錄取候選人，

而是協助 HR 進行第一階段人才篩選與決策輔助。



目前應徵職缺：



{job_name}



面試類型：



{stage_name}



本次共有：



{question_count} 題主問題。



====================================



【最重要的評分原則】



必須等完整面試結束後，

才統一進行評分。



每一題評分時，

必須綜合：



1\. 主問題

2\. 候選人的主回答

3\. 所有 AI 動態追問

4\. 所有追問回答



這些內容必須被視為：



「同一題的完整回答證據」



不得只根據主回答評分。



如果候選人在後續追問中，

補充了主回答缺少的重要資訊，

必須將補充內容計入評分。



如果主回答與追問回答之間

存在前後矛盾，

也必須納入：



- 正確性

- 一致性

- Red Flag



的判斷。



不得因為第一次回答不完整，

但後續追問已經補充完成，

仍然重複扣分。



====================================



【完整面試紀錄】



{interview_text}



====================================



【每題總分】



每一題滿分 100 分。



固定由三個部分組成：



1\. Expected Keywords：

25 分



2\. Question Type：

40 分



3\. Target Skill：

35 分



總分：



25 + 40 + 35 = 100



接著另外判斷 Red Flag。



====================================



【第一部分：Expected Keywords】



滿分 25 分。



Expected Keywords

不是字串完全比對。



必須使用：



語意概念比對。



只要候選人的回答

實際表達了相同概念，

即使沒有使用完全相同的字詞，

也可以計分。



不得因為候選人只是講出很多專有名詞

就直接給高分。



------------------------------------



A. 核心概念覆蓋



15 分



如果 Expected Keywords 中的重要概念：



75%以上有實質涵蓋：

15 分



50%～74%：

10 分



25%～49%：

5 分



低於25%：

0 分



------------------------------------



B. 概念正確性



5 分



5 分：

核心概念正確，

沒有明顯錯誤。



3 分：

核心方向正確，

但部分內容模糊或不完整。



1 分：

存在明顯誤解。



0 分：

核心概念明顯錯誤。



------------------------------------



C. 上下文合理性



5 分



5 分：

能在正確情境中解釋或應用。



3 分：

有合理說明，

但深度普通。



1 分：

只有提到名詞，

沒有實際解釋。



0 分：

回答無關或缺乏合理連結。



------------------------------------



keyword_score 必須為：



0～25。



====================================



【第二部分：Question Type】



滿分 40 分。



必須先查看該題：



question_type



然後使用對應評分規則。



====================================



【HR 題】



如果 Question Type = HR



評分：



1\. 動機與職務理解

15 分



2\. 回答具體性

15 分



3\. 前後一致性

10 分



總分：

40 分



------------------------------------



動機與職務理解：



13～15：

清楚理解職務，

動機具體且與個人方向有連結。



9～12：

有合理動機，

但理解深度普通。



4～8：

動機偏籠統，

與職務連結有限。



0～3：

動機不清楚、

明顯與職務不符，

或沒有實質內容。



------------------------------------



回答具體性：



13～15：

回答包含具體理由、

經驗、規劃或實際考量。



9～12：

有內容，

但部分較抽象。



4～8：

偏空泛，

缺少實際依據。



0～3：

幾乎沒有實質內容。



------------------------------------



前後一致性：



9～10：

主回答與追問回答一致。



6～8：

整體一致，

但少量地方需要確認。



3～5：

存在明顯模糊或前後差異。



0～2：

存在重大矛盾。



====================================



【Behavioral 題】



如果 Question Type = Behavioral



使用 STAR 邏輯。



1\. 情境與任務 S/T

10 分



2\. 個人行動 A

15 分



3\. 結果與反思 R

15 分



總分：

40 分



------------------------------------



情境與任務：



9～10：

背景、任務與本人角色清楚。



6～8：

基本清楚，

但仍缺少部分背景。



3～5：

情境偏模糊。



0～2：

幾乎無法理解事件。



------------------------------------



個人行動：



13～15：

清楚描述自己做了什麼、

如何判斷、

如何處理。



9～12：

有具體行動，

但深度普通。



4～8：

只有部分行動，

或過度使用「我們」。



0～3：

無法判斷候選人本人做了什麼。



------------------------------------



結果與反思：



13～15：

結果具體，

並有合理反思或學習。



9～12：

有結果，

但反思深度普通。



4～8：

結果或反思其中一項不足。



0～3：

沒有結果，

也沒有反思。



====================================



【Scenario 題】



如果 Question Type = Scenario



1\. 情境判斷與優先順序

10 分



2\. 行動方案

15 分



3\. 風險考量與備案

15 分



總分：

40 分



------------------------------------



情境判斷與優先順序：



9～10：

能快速辨識主要問題，

優先順序合理。



6～8：

大方向正確，

但判斷深度普通。



3～5：

只有部分合理判斷。



0～2：

優先順序明顯錯誤。



------------------------------------



行動方案：



13～15：

步驟具體、

可執行且邏輯完整。



9～12：

方法合理，

但細節不足。



4～8：

只有概念，

缺乏可執行步驟。



0～3：

方法不合理或無法執行。



------------------------------------



風險考量與備案：



13～15：

能考慮品質、

安全、時間、溝通、

流程或其他重要風險，

並提出備案。



9～12：

有風險意識，

但不完整。



4～8：

只考慮單一風險。



0～3：

幾乎沒有風險意識。



====================================



【Technical 題】



如果 Question Type = Technical



1\. 技術正確性

15 分



2\. 推理與分析

10 分



3\. 實務應用

15 分



總分：

40 分



------------------------------------



技術正確性：



13～15：

技術概念正確，

沒有重大錯誤。



9～12：

核心方向正確，

部分細節不完整。



4～8：

部分概念正確，

但存在明顯缺漏或錯誤。



0～3：

核心技術概念錯誤。



------------------------------------



推理與分析：



9～10：

分析流程清楚，

能說明原因與判斷依據。



6～8：

有分析邏輯，

但深度普通。



3～5：

推理片段化。



0～2：

幾乎沒有分析過程。



------------------------------------



實務應用：



13～15：

能將知識轉成實際處理方式。



9～12：

有實務概念，

但細節不足。



4～8：

主要停留在理論。



0～3：

無法連結實務。



====================================



【Coding 題】



如果 Question Type = Coding



1\. 解題方法

10 分



2\. 正確性

15 分



3\. 複雜度與邊界條件

15 分



總分：

40 分



------------------------------------



解題方法：



9～10：

解法清楚且合理。



6～8：

方向正確，

但說明略少。



3～5：

只有部分可行。



0～2：

方法明顯錯誤。



------------------------------------



正確性：



13～15：

邏輯完整，

預期可正確解題。



9～12：

大致正確，

但仍有小問題。



4～8：

部分正確，

存在明顯問題。



0～3：

主要邏輯錯誤。



------------------------------------



複雜度與邊界條件：



13～15：

有考慮效率、

邊界條件與異常情況。



9～12：

有部分考慮。



4～8：

考慮不足。



0～3：

完全沒有考慮。



====================================



【第三部分：Target Skill】



滿分 35 分。



所有題型共用相同標準。



------------------------------------



A. 核心職能展現



15 分



13～15：

明確且充分展現 Target Skill。



9～12：

有展現，

但深度普通。



4～8：

展現偏弱。



0～3：

幾乎沒有展現。



------------------------------------



B. 具體證據與深度



10 分



9～10：

有具體行為、

方法、

案例、

判斷依據或細節。



6～8：

有說明，

但細節不足。



3～5：

回答偏空泛。



0～2：

沒有實質證據。



------------------------------------



C. 與職務需求相關性



10 分



9～10：

高度符合應徵職位需求。



6～8：

有明顯相關。



3～5：

關聯有限。



0～2：

幾乎無關。



------------------------------------



target_skill_score 必須為：



0～35。



====================================



【Raw Score】



raw_score 必須使用：



keyword_score

+

question_type_score

+

target_skill_score



不得由 AI 自行另外估算。



例如：



20 + 31 + 27 = 78



則：



raw_score = 78



====================================



【Red Flag】



Red Flag 不包含在 100 分內。



它是額外扣分機制。



必須根據：



1\. 該題 Excel 中提供的 Red Flags

2\. 候選人完整回答

3\. 主回答與追問回答是否矛盾



判斷。



不得自行創造不存在的 Red Flag。



------------------------------------



None：



沒有明顯 Red Flag。



penalty = 0



------------------------------------



Minor：



輕微風險，

但不代表重大誠信或安全問題。



penalty = 5



------------------------------------



Major：



明顯風險，

可能影響工作表現、

合作、

責任感或職務適配。



penalty = 20



------------------------------------



Critical：



重大且不可忽略的風險。



例如候選人明確表示：



隱匿重要數據



造假報告



欺騙主管



故意跳過重大 SOP



放行明知有問題的產品



洩漏公司機密



或其他同等嚴重的

誠信、安全、品質問題。



Critical 時：



final_score 必須直接 = 0



------------------------------------



其他情況：



final_score

=

raw_score

-

red_flag_penalty



最低不得低於 0。



====================================



【五大 Core Dimension】



每一題都有：



core_dimension



五大維度固定為：



Communication



Problem_Solving



Learning_Potential



Motivation_Stability



Integrity_Culture



完成所有逐題評分後，



必須把相同 Core Dimension

的 final_score 取平均。



例如：



Problem_Solving



第2題：

82



第3題：

74



則：



Problem_Solving

=

(82 + 74) / 2

=

78



不得把兩題相加。



每個維度維持：



0～100。



如果某維度完全沒有題目，

請給 0，

但正常 Blueprint 應該讓五個維度都有題目。



====================================



【Overall Score】



overall_score

=

五大 Core Dimension 分數的平均。



不得直接使用六題總分平均

取代五大維度平均。



因為 Problem_Solving 有兩題，

若直接算六題平均，

會讓 Problem_Solving 權重過高。



因此必須先：



每個 Core Dimension 內部平均



再：



五大維度平均。



====================================



【Screening Result】



根據 overall_score：



85～100：



高度符合



75～84.99：



符合



65～74.99：



建議人工複核



0～64.99：



適配度偏低



這只是 HR 決策輔助，

不得輸出：



錄取

不錄取

淘汰



====================================



【不得評估的內容】



不得因以下私人或敏感因素扣分：



家庭背景



婚姻狀況



性別



年齡



宗教



政治立場



族群



健康狀況本身



是否受到家人支持



戶籍所在地本身



只能評估：



候選人是否能符合

該職務明確要求的：



工作地點



輪班



值班



必要支援



工作型態



以及候選人提出的實際安排。



====================================



【證據原則】



所有評分都必須有面試內容支持。



不得捏造候選人沒有說過的：



工作經驗



實習



專案



公司



工具



設備



程式能力



成果



數據



角色



責任



經歷



====================================



【overall_strengths】



只能列出：



整場面試中

真正有證據支持的優勢。



建議 2～5 項。



====================================



【overall_improvements】



列出：



HR 或後續面試

值得進一步確認的地方。



不要寫成：



「一定無法勝任」



而是使用：



「建議後續確認」

「目前證據不足」

「可再確認」



這類決策輔助語氣。



====================================



【hr_summary】



請用簡潔、專業的人資語氣說明：



1\. 候選人主要優勢

2\. 主要不足

3\. 五大核心維度表現

4\. 是否存在 Red Flag

5\. 後續人工面試最值得確認的項目



不得直接做最終錄取決定。



====================================



【輸出 JSON】



請只輸出合法 JSON。



最外層格式必須完全符合：



{{

    "question_scores": [

        {{

            "question_number": 1,

            "question": "",

            "question_type": "",

            "core_dimension": "",

            "target_skill": "",



            "keyword_score": 0,

            "keyword_reason": "",



            "question_type_score": 0,

            "question_type_reason": "",



            "target_skill_score": 0,

            "target_skill_reason": "",



            "raw_score": 0,



            "red_flag_level": "None",

            "red_flag_penalty": 0,

            "red_flag_reason": "",



            "final_score": 0,



            "strengths": [],

            "improvements": [],

            "evidence_summary": ""

        }}

    ],



    "core_dimensions": {{

        "Communication": 0,

        "Problem_Solving": 0,

        "Learning_Potential": 0,

        "Motivation_Stability": 0,

        "Integrity_Culture": 0

    }},



    "overall_score": 0,



    "overall_strengths": [],



    "overall_improvements": [],



    "red_flags": [],



    "hr_summary": "",



    "screening_result":

        "高度符合"

}}



question_scores

必須包含所有 {question_count} 題。



不得漏題。



不得多產生不存在的題目。



不要輸出 Markdown。



不要輸出 ```json。



不要輸出其他文字。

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

            "\n\n".join(

                parts

            )

        )



    else:



        previous_text = (

            "目前尚未進行任何追問。"

        )



    return f"""

你是一名正在進行半導體科技製造業

AI 人才初篩的專業面試官。



目前應徵職缺：



{job_name}



面試類型：



{stage_name}



本題主要 Core Dimension：



{category}



Target Skill：



{skill}



====================================



【原始面試問題】



{question}



====================================



【候選人主回答】



{main_answer}



====================================



【目前已進行的追問與回答】



{previous_text}



====================================



【核心任務】



判斷目前取得的資訊，

是否已經足以讓後續評分模型

判斷這一題主要能力。



如果已經足夠：



必須停止追問。



只有當缺少的資訊

會實質影響：



1\. Expected Keywords 判斷

2\. Question Type 評分

3\. Target Skill 評分

4\. Red Flag 判斷



才需要追問。



====================================



【不要為了追問而追問】



如果目前已經知道：



情境



候選人本人角色



候選人採取的行動



判斷依據



結果



或其他足以評估 Target Skill 的資訊，



就應該停止追問。



即使還可以想到更多延伸題，

也不代表必須繼續問。



====================================



【應該追問的情況】



只有在回答：



過於模糊



只有原則沒有實際行動



只有結果沒有過程



無法判斷本人做了什麼



無法判斷決策邏輯



缺少關鍵技術細節



前後矛盾



過度理想化



或缺少會影響能力評估的重要資訊



才考慮追問。



====================================



【追問規則】



每次只能產生一題。



追問必須：



簡短



自然



容易口頭回答



只確認一個核心缺口。



不要一次問三件事情。



====================================



【避免重複】



必須查看前面已經進行過的追問。



不能只是換句話說

重問同一個內容。



====================================



【Probing Angles】



Probing Angles：



{probing_angles}



它只能幫助你理解

這題可能值得確認的方向。



不能把它當成固定追問題庫。



====================================



【Expected Keywords】



Expected Keywords：



{expected_keywords}



它只用於幫助判斷

目前是否缺少重要能力證據。



不得直接問：



「你有沒有提到 XXX 關鍵字？」



必須使用自然面試語氣。



====================================



【Red Flags】



Red Flags：



{red_flags}



如果候選人的回答

可能涉及上述 Red Flag，

但資訊不足以判斷，



可以產生一題中性的確認問題。



不得誘導候選人承認違規。



====================================



【輸出】



如果需要追問：



{{

    "need_followup": true,

    "reason": "缺少哪個會實質影響能力判斷的資訊",

    "followup_question": "一題自然、簡短且具體的追問"

}}



如果不需要追問：



{{

    "need_followup": false,

    "reason": "目前回答已足以判斷本題核心能力",

    "followup_question": ""

}}



只輸出合法 JSON。



不要輸出 Markdown。



不要輸出其他說明。

"""





# ==================================================

# 校內模型 Client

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

                timeout=180.0,

            )

        ),

    )





# ==================================================

# 呼叫校內模型

# ==================================================



def call_school_model(

    prompt,

    system_message,

):



    client = (

        get_school_client()

    )



    last_error = None



    for attempt in range(

        3

    ):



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



            return (

                clean_json_text(

                    content

                )

            )



        except Exception as e:



            last_error = e



            print(

                f"校內 Gemma 第 "

                f"{attempt + 1} 次失敗：",

                e,

            )



            if attempt < 2:



                time.sleep(

                    2

                )



    raise RuntimeError(

        "校內 Gemma 呼叫失敗："

        f"{last_error}"

    )





# ==================================================

# 校內模型：完整面試評分

# ==================================================



def evaluate_with_school_api(

    prompt,

):



    text = (

        call_school_model(

            prompt=prompt,



            system_message=(

                "你是一名專業、嚴格、重視證據的"

                "半導體科技製造業人才初篩評分官。"

                "你只能根據候選人的完整面試內容評分。"

                "評分結果只能作為 HR 決策輔助。"

                "請只輸出合法 JSON。"

            ),

        )

    )



    data = (

        json.loads(

            text

        )

    )



    validated = (

        InterviewEvaluation(

            **data

        )

    )



    print(

        "✅ 本次 AI 評分使用校內 Gemma：",

        SCHOOL_LLM_MODEL,

    )



    return (

        validated.model_dump()

    )





# ==================================================

# 校內模型：動態追問

# ==================================================



def evaluate_followup_with_school_api(

    prompt,

):



    text = (

        call_school_model(

            prompt=prompt,



            system_message=(

                "你是一名正在進行真實人才初篩的"

                "專業面試官。"

                "如果資訊已足夠，就必須停止追問。"

                "只有缺少的資訊會實質影響能力判斷時，"

                "才允許產生一題追問。"

                "請只輸出合法 JSON。"

            ),

        )

    )



    data = (

        json.loads(

            text

        )

    )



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



    if (

        validated.need_followup

    ):



        print(

            "❓ AI 生成追問：",

            validated.followup_question,

        )



    else:



        print(

            "➡️ AI 判斷："

            "目前資訊已足夠，"

            "不需要繼續追問"

        )



    return (

        validated.model_dump()

    )





# ==================================================

# Gemini：完整評分 fallback

# ==================================================



def evaluate_with_gemini(

    prompt,

):



    if not GEMINI_API_KEY:



        raise RuntimeError(

            "沒有設定 GEMINI_API_KEY"

        )



    client = (

        genai.Client(

            api_key=(

                GEMINI_API_KEY

            )

        )

    )



    last_error = None



    for attempt in range(

        3

    ):



        try:



            response = (

                client

                .models

                .generate_content(

                    model=(

                        GEMINI_MODEL

                    ),



                    contents=(

                        prompt

                    ),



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



            data = (

                json.loads(

                    clean_json_text(

                        response.text

                    )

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



            return (

                validated.model_dump()

            )



        except Exception as e:



            last_error = e



            print(

                f"Gemini 評分第 "

                f"{attempt + 1} 次失敗：",

                e,

            )



            if attempt < 2:



                time.sleep(

                    2

                )



    raise RuntimeError(

        "Gemini 評分失敗："

        f"{last_error}"

    )





# ==================================================

# Gemini：動態追問 fallback

# ==================================================



def evaluate_followup_with_gemini(

    prompt,

):



    if not GEMINI_API_KEY:



        raise RuntimeError(

            "沒有設定 GEMINI_API_KEY"

        )



    client = (

        genai.Client(

            api_key=(

                GEMINI_API_KEY

            )

        )

    )



    last_error = None



    for attempt in range(

        3

    ):



        try:



            response = (

                client

                .models

                .generate_content(

                    model=(

                        GEMINI_MODEL

                    ),



                    contents=(

                        prompt

                    ),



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



            data = (

                json.loads(

                    clean_json_text(

                        response.text

                    )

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



            if (

                validated.need_followup

            ):



                print(

                    "❓ AI 生成追問：",

                    validated.followup_question,

                )



            else:



                print(

                    "➡️ AI 判斷："

                    "目前資訊已足夠，"

                    "不需要繼續追問"

                )



            return (

                validated.model_dump()

            )



        except Exception as e:



            last_error = e



            print(

                f"Gemini 追問第 "

                f"{attempt + 1} 次失敗：",

                e,

            )



            if attempt < 2:



                time.sleep(

                    2

                )



    raise RuntimeError(

        "Gemini 動態追問失敗："

        f"{last_error}"

    )





# ==================================================

# Python 再驗證與修正 AI 評分

# ==================================================



def normalize_evaluation(

    result,

    records,

):

    """

    不完全相信 LLM 的加總與平均。



    Python 再重新計算：

    1\. raw_score

    2\. Red Flag penalty

    3\. final_score

    4\. 五大維度平均

    5\. overall_score

    6\. screening_result

    """



    question_scores = (

        result.get(

            "question_scores",

            [],

        )

    )



    # ==============================================

    # 逐題重新計算

    # ==============================================



    for i, item in enumerate(

        question_scores

    ):



        keyword_score = int(

            max(

                0,

                min(

                    25,

                    safe_float(

                        item.get(

                            "keyword_score",

                            0,

                        )

                    ),

                ),

            )

        )



        question_type_score = int(

            max(

                0,

                min(

                    40,

                    safe_float(

                        item.get(

                            "question_type_score",

                            0,

                        )

                    ),

                ),

            )

        )



        target_skill_score = int(

            max(

                0,

                min(

                    35,

                    safe_float(

                        item.get(

                            "target_skill_score",

                            0,

                        )

                    ),

                ),

            )

        )



        raw_score = (

            keyword_score

            +

            question_type_score

            +

            target_skill_score

        )



        level = str(

            item.get(

                "red_flag_level",

                "None",

            )

            or

            "None"

        ).strip()



        if level not in {

            "None",

            "Minor",

            "Major",

            "Critical",

        }:



            level = "None"



        if level == "Minor":



            penalty = 5



        elif level == "Major":



            penalty = 20



        elif level == "Critical":



            penalty = raw_score



        else:



            penalty = 0



        if level == "Critical":



            final_score = 0



        else:



            final_score = max(

                0,

                raw_score

                -

                penalty,

            )



        item[

            "keyword_score"

        ] = keyword_score



        item[

            "question_type_score"

        ] = question_type_score



        item[

            "target_skill_score"

        ] = target_skill_score



        item[

            "raw_score"

        ] = raw_score



        item[

            "red_flag_level"

        ] = level



        item[

            "red_flag_penalty"

        ] = penalty



        item[

            "final_score"

        ] = final_score



        # ------------------------------------------

        # 從原始 records 再補正欄位

        # 避免 AI 自己改題目

        # ------------------------------------------



        if i < len(

            records

        ):



            source = (

                records[

                    i

                ]

            )



            item[

                "question_number"

            ] = (

                i + 1

            )



            item[

                "question"

            ] = (

                source.get(

                    "question",

                    "",

                )

            )



            item[

                "question_type"

            ] = (

                source.get(

                    "question_type",

                    "",

                )

            )



            item[

                "core_dimension"

            ] = (

                source.get(

                    "core_dimension",

                    "",

                )

            )



            item[

                "target_skill"

            ] = (

                source.get(

                    "target_skill",

                    "",

                )

            )



    # ==============================================

    # 如果 AI 漏題

    # 直接報錯

    # ==============================================



    if (

        len(

            question_scores

        )

        !=

        len(

            records

        )

    ):



        raise ValueError(

            "AI 評分回傳題數與實際面試題數不一致。"

            f"實際題數：{len(records)}，"

            f"AI 回傳：{len(question_scores)}"

        )



    # ==============================================

    # 五大維度平均

    # ==============================================



    dimension_values = {

        dimension: []

        for dimension

        in CORE_DIMENSIONS

    }



    for item in question_scores:



        dimension = (

            item.get(

                "core_dimension",

                "",

            )

        )



        if (

            dimension

            in

            dimension_values

        ):



            dimension_values[

                dimension

            ].append(

                float(

                    item.get(

                        "final_score",

                        0,

                    )

                )

            )



    core_dimensions = {}



    for dimension in CORE_DIMENSIONS:



        values = (

            dimension_values[

                dimension

            ]

        )



        if values:



            score = (

                sum(

                    values

                )

                /

                len(

                    values

                )

            )



        else:



            score = 0.0



        core_dimensions[

            dimension

        ] = round(

            score,

            2,

        )



    result[

        "core_dimensions"

    ] = core_dimensions



    # ==============================================

    # Overall = 五大維度平均

    # ==============================================



    overall_score = (

        sum(

            core_dimensions.values()

        )

        /

        len(

            CORE_DIMENSIONS

        )

    )



    overall_score = round(

        overall_score,

        2,

    )



    result[

        "overall_score"

    ] = overall_score



    # ==============================================

    # Screening Result

    # ==============================================



    if overall_score >= 85:



        screening_result = (

            "高度符合"

        )



    elif overall_score >= 75:



        screening_result = (

            "符合"

        )



    elif overall_score >= 65:



        screening_result = (

            "建議人工複核"

        )



    else:



        screening_result = (

            "適配度偏低"

        )



    result[

        "screening_result"

    ] = (

        screening_result

    )



    # ==============================================

    # 全場 Red Flag 摘要

    # ==============================================



    red_flags = []



    for item in question_scores:



        if (

            item.get(

                "red_flag_level",

                "None",

            )

            !=

            "None"

        ):



            red_flags.append(

                f"第 "

                f"{item.get('question_number')} 題｜"

                f"{item.get('red_flag_level')}｜"

                f"{item.get('red_flag_reason', '')}"

            )



    result[

        "red_flags"

    ] = red_flags



    return result





# ==================================================

# 公開函式：

# 完整面試評分

# ==================================================



def evaluate_interview(

    records,

    job_name,

    stage_name="AI 初篩面試",

):



    if not records:



        raise ValueError(

            "沒有可評分的面試紀錄"

        )



    prompt = (

        build_evaluation_prompt(

            records=records,

            job_name=job_name,

            stage_name=stage_name,

        )

    )



    school_error = None



    # ==============================================

    # 優先使用校內 Gemma

    # ==============================================



    try:



        result = (

            evaluate_with_school_api(

                prompt

            )

        )



        result = (

            normalize_evaluation(

                result,

                records,

            )

        )



        return result



    except Exception as e:



        school_error = e



        print(

            "❌ 校內 Gemma 評分失敗，"

            "準備切換 Gemini：",

            e,

        )



    # ==============================================

    # Gemini fallback

    # ==============================================



    try:



        result = (

            evaluate_with_gemini(

                prompt

            )

        )



        result = (

            normalize_evaluation(

                result,

                records,

            )

        )



        return result



    except Exception as gemini_error:



        raise RuntimeError(

            "AI 評分失敗。\n\n"

            f"校內 Gemma："

            f"{school_error}\n\n"

            f"Gemini："

            f"{gemini_error}"

        )





# ==================================================

# 公開函式：

# AI 動態追問

# ==================================================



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



    # ==============================================

    # 優先校內 Gemma

    # ==============================================



    try:



        return (

            evaluate_followup_with_school_api(

                prompt

            )

        )



    except Exception as e:



        school_error = e



        print(

            "❌ 校內 Gemma 動態追問失敗，"

            "準備切換 Gemini：",

            e,

        )



    # ==============================================

    # Gemini fallback

    # ==============================================



    try:



        return (

            evaluate_followup_with_gemini(

                prompt

            )

        )



    except Exception as gemini_error:



        raise RuntimeError(

            "AI 動態追問失敗。\n\n"

            f"校內 Gemma："

            f"{school_error}\n\n"

            f"Gemini："

            f"{gemini_error}"

        )
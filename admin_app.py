# ============================================================
# admin_app.py
#
# AI 輔助人才初篩系統
# HR / 管理員端
#
# 功能：
# 1. 讀取 interviews/面試紀錄
# 2. 顯示所有已完成候選人
# 3. 搜尋候選人
# 4. 顯示整體分數與初篩結果
# 5. 五大核心維度
# 6. 雷達圖
# 7. 整體優勢 / 改善方向
# 8. Red Flag
# 9. HR 初篩摘要
# 10. 面試逐題紀錄
# 11. 主回答 / 追問錄音
# 12. AI 詳細評分
# 13. Excel 評估報告下載
# ============================================================


import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import streamlit as st


# ============================================================
# Excel Report
# ============================================================

from excel_report import (
    get_evaluation_excel_bytes,
    safe_filename,
)


# ============================================================
# Streamlit
# ============================================================

st.set_page_config(
    page_title="AI 人才初篩管理平台",
    page_icon="📊",
    layout="wide",
)


# ============================================================
# 專題根目錄
# ============================================================

BASE_DIR = (
    Path(__file__)
    .resolve()
    .parent
)


# ============================================================
# 面試資料根目錄
# ============================================================

INTERVIEW_ROOT = (
    BASE_DIR
    /
    "interviews"
    /
    "面試紀錄"
)


# ============================================================
# 五大核心維度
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


CORE_DIMENSION_ORDER = [

    "Communication",

    "Problem_Solving",

    "Learning_Potential",

    "Motivation_Stability",

    "Integrity_Culture",
]


# ============================================================
# JSON 讀取
# ============================================================

def load_json(
    path,
):

    path = Path(
        path
    )

    if not path.exists():

        return None

    try:

        with open(
            path,
            "r",
            encoding="utf-8",
        ) as file:

            return json.load(
                file
            )

    except Exception as e:

        print(
            "[JSON 讀取失敗]",
            path,
            e,
        )

        return None


# ============================================================
# Evaluation JSON 解包
#
# evaluation.json 目前格式可能是：
#
# {
#   "candidate_name": ...,
#   "evaluation": {
#       ...
#   }
# }
#
# 所以這裡直接拿 evaluation。
# ============================================================

def unwrap_evaluation(
    data,
):

    if not isinstance(
        data,
        dict,
    ):

        return {}

    evaluation = (
        data.get(
            "evaluation"
        )
    )

    if isinstance(
        evaluation,
        dict,
    ):

        return evaluation

    return data


# ============================================================
# 讀取所有候選人
# ============================================================

def load_all_interviews():

    results = []

    if not (
        INTERVIEW_ROOT.exists()
    ):

        return results

    folders = [

        folder

        for folder
        in INTERVIEW_ROOT.iterdir()

        if folder.is_dir()
    ]

    # --------------------------------------------------------
    # 最新面試在前面
    # --------------------------------------------------------

    folders.sort(
        key=lambda path:
            path.stat().st_mtime,
        reverse=True,
    )

    for folder in folders:

        interview_path = (
            folder
            /
            "interview.json"
        )

        evaluation_path = (
            folder
            /
            "evaluation.json"
        )

        summary_path = (
            folder
            /
            "summary.json"
        )

        # ----------------------------------------------------
        # 沒有 interview.json
        # 可能只是之前測試留下的 WAV
        # ----------------------------------------------------

        if not interview_path.exists():

            continue

        interview_data = (
            load_json(
                interview_path
            )
            or
            {}
        )

        evaluation_json = (
            load_json(
                evaluation_path
            )
            or
            {}
        )

        summary_data = (
            load_json(
                summary_path
            )
            or
            {}
        )

        evaluation = (
            unwrap_evaluation(
                evaluation_json
            )
        )

        candidate_name = (

            summary_data.get(
                "candidate_name"
            )

            or

            interview_data.get(
                "candidate_name"
            )

            or

            "未知候選人"
        )

        job_name = (

            summary_data.get(
                "job_name"
            )

            or

            interview_data.get(
                "job_name"
            )

            or

            ""
        )

        job_code = (

            summary_data.get(
                "job_code"
            )

            or

            interview_data.get(
                "job_code"
            )

            or

            ""
        )

        saved_at = (

            summary_data.get(
                "saved_at"
            )

            or

            interview_data.get(
                "interview_time"
            )

            or

            ""
        )

        results.append(
            {

                "folder":
                    folder,

                "folder_name":
                    folder.name,

                "candidate_name":
                    candidate_name,

                "job_name":
                    job_name,

                "job_code":
                    job_code,

                "saved_at":
                    saved_at,

                "interview":
                    interview_data,

                "evaluation_json":
                    evaluation_json,

                "evaluation":
                    evaluation,

                "summary":
                    summary_data,
            }
        )

    return results


# ============================================================
# 分數格式
# ============================================================

def format_score(
    value,
):

    try:

        return (
            f"{float(value):.1f}"
        )

    except Exception:

        return "-"


# ============================================================
# 取得五大核心維度
# ============================================================

def get_core_dimensions(
    evaluation,
):

    if not isinstance(
        evaluation,
        dict,
    ):

        evaluation = {}

    dimensions = (
        evaluation.get(
            "core_dimensions",
            {}
        )
        or
        {}
    )

    result = {}

    for key in (
        CORE_DIMENSION_ORDER
    ):

        value = (
            dimensions.get(
                key,
                0,
            )
        )

        # ----------------------------------------------------
        # 如果格式是：
        #
        # "Communication": {
        #     "score": 82
        # }
        # ----------------------------------------------------

        if isinstance(
            value,
            dict,
        ):

            value = (
                value.get(
                    "score",
                    0,
                )
            )

        try:

            value = float(
                value
            )

        except Exception:

            value = 0.0

        result[
            key
        ] = value

    return result


# ============================================================
# 雷達圖
# ============================================================

def render_radar_chart(
    dimensions,
):

    labels = [

        CORE_DIMENSION_ZH[
            key
        ]

        for key
        in CORE_DIMENSION_ORDER
    ]

    values = [

        float(
            dimensions.get(
                key,
                0,
            )
        )

        for key
        in CORE_DIMENSION_ORDER
    ]

    values_closed = (
        values
        +
        [
            values[0]
        ]
    )

    angles = (
        np.linspace(
            0,
            2 * np.pi,
            len(labels),
            endpoint=False,
        )
        .tolist()
    )

    angles_closed = (
        angles
        +
        [
            angles[0]
        ]
    )

    # ========================================================
    # 中文字型
    # ========================================================

    plt.rcParams[
        "font.sans-serif"
    ] = [

        "PingFang TC",

        "PingFang HK",

        "Heiti TC",

        "Arial Unicode MS",

        "Noto Sans CJK TC",
    ]

    plt.rcParams[
        "axes.unicode_minus"
    ] = False

    fig = plt.figure(
        figsize=(
            7,
            7,
        )
    )

    ax = fig.add_subplot(
        111,
        polar=True,
    )

    ax.plot(
        angles_closed,
        values_closed,
        linewidth=2,
    )

    ax.fill(
        angles_closed,
        values_closed,
        alpha=0.15,
    )

    ax.set_xticks(
        angles
    )

    ax.set_xticklabels(
        labels,
        fontsize=11,
    )

    ax.set_ylim(
        0,
        100,
    )

    ax.set_yticks(
        [
            20,
            40,
            60,
            80,
            100,
        ]
    )

    ax.set_title(
        "求職者五大核心維度模型雷達圖",
        pad=25,
        fontsize=16,
        fontweight="bold",
    )

    st.pyplot(
        fig,
        use_container_width=True,
    )

    plt.close(
        fig
    )


# ============================================================
# 找錄音
# ============================================================

def find_audio_file(
    folder,
    audio_path,
    fallback_name=None,
):

    folder = Path(
        folder
    )

    # ========================================================
    # JSON 有路徑
    # ========================================================

    if audio_path:

        original = Path(
            str(
                audio_path
            )
        )

        # ----------------------------------------------------
        # 完整路徑還存在
        # ----------------------------------------------------

        if original.exists():

            return original

        # ----------------------------------------------------
        # 部署或搬資料後
        # 原始完整路徑可能失效
        #
        # 改用檔名去目前 folder 找
        # ----------------------------------------------------

        local_file = (
            folder
            /
            original.name
        )

        if local_file.exists():

            return local_file

    # ========================================================
    # Fallback Name
    # ========================================================

    if fallback_name:

        fallback = (
            folder
            /
            fallback_name
        )

        if fallback.exists():

            return fallback

    return None


# ============================================================
# 播放錄音
# ============================================================

def render_audio(
    audio_path,
):

    if audio_path is None:

        st.caption(
            "目前沒有找到錄音檔。"
        )

        return

    try:

        with open(
            audio_path,
            "rb",
        ) as file:

            audio_bytes = (
                file.read()
            )

        st.audio(
            audio_bytes,
            format="audio/wav",
        )

    except Exception as e:

        st.caption(
            f"錄音讀取失敗：{e}"
        )


# ============================================================
# Sidebar
# ============================================================

def render_sidebar(
    interviews,
):

    st.sidebar.title(
        "📊 人才初篩管理平台"
    )

    st.sidebar.caption(
        "HR / 管理員端"
    )

    st.sidebar.divider()

    if not interviews:

        st.sidebar.warning(
            "目前沒有已完成的面試紀錄。"
        )

        return None

    # ========================================================
    # Search
    # ========================================================

    search_text = (
        st.sidebar.text_input(
            "🔍 搜尋候選人",
            placeholder="輸入姓名或職缺",
        )
        .strip()
        .lower()
    )

    filtered = []

    for item in interviews:

        searchable = (
            f"{item['candidate_name']} "
            f"{item['job_name']} "
            f"{item['job_code']}"
        ).lower()

        if (
            not search_text
            or
            search_text in searchable
        ):

            filtered.append(
                item
            )

    if not filtered:

        st.sidebar.info(
            "找不到符合條件的候選人。"
        )

        return None

    # ========================================================
    # Candidate Options
    # ========================================================

    options = {}

    for index, item in enumerate(
        filtered
    ):

        label = (
            f"{item['candidate_name']}"
            f"｜"
            f"{item['job_name']}"
        )

        # ----------------------------------------------------
        # 同名同職缺
        # ----------------------------------------------------

        if label in options:

            label = (
                f"{label}"
                f"｜"
                f"{index + 1}"
            )

        options[
            label
        ] = item

    selected_label = (
        st.sidebar.selectbox(
            "選擇候選人",
            options=list(
                options.keys()
            ),
        )
    )

    st.sidebar.divider()

    st.sidebar.metric(
        "目前面試紀錄",
        len(
            interviews
        ),
    )

    return (
        options[
            selected_label
        ]
    )


# ============================================================
# Candidate Header
# ============================================================

def render_candidate_header(
    selected,
):

    interview_data = (
        selected[
            "interview"
        ]
    )

    st.title(
        "📊 AI 人才初篩評估"
    )

    st.caption(
        "本系統提供 HR 決策輔助，"
        "最終錄取結果仍應由人工進行綜合判斷。"
    )

    st.divider()

    col1, col2, col3, col4 = (
        st.columns(4)
    )

    with col1:

        st.metric(
            "候選人",
            selected[
                "candidate_name"
            ],
        )

    with col2:

        st.metric(
            "應徵職缺",
            (
                selected[
                    "job_name"
                ]
                or
                selected[
                    "job_code"
                ]
            ),
        )

    with col3:

        st.metric(
            "完成主問題",
            interview_data.get(
                "question_count",
                len(
                    interview_data.get(
                        "records",
                        [],
                    )
                    or
                    []
                ),
            ),
        )

    with col4:

        saved_at = (
            selected.get(
                "saved_at",
                "",
            )
        )

        display_time = (
            str(
                saved_at
            )
            .replace(
                "T",
                " ",
            )
        )

        st.metric(
            "面試時間",
            (
                display_time
                if display_time
                else "-"
            ),
        )


# ============================================================
# Excel Download
# ============================================================

def render_excel_download(
    selected,
    evaluation,
):

    interview_data = (
        selected[
            "interview"
        ]
    )

    records = (
        interview_data.get(
            "records",
            [],
        )
        or
        []
    )

    # ========================================================
    # 建立 Excel Bytes
    # ========================================================

    try:

        excel_bytes = (
            get_evaluation_excel_bytes(

                candidate_name=(
                    selected[
                        "candidate_name"
                    ]
                ),

                job_name=(
                    selected[
                        "job_name"
                    ]
                ),

                job_code=(
                    selected[
                        "job_code"
                    ]
                ),

                interview_time=(
                    selected.get(
                        "saved_at",
                        "",
                    )
                ),

                records=(
                    records
                ),

                evaluation=(
                    evaluation
                ),
            )
        )

    except Exception as e:

        st.error(
            "Excel 評估報告建立失敗。"
        )

        st.exception(
            e
        )

        return

    # ========================================================
    # Filename
    # ========================================================

    filename = (

        f"{safe_filename(selected['candidate_name'])}_"

        f"{safe_filename(selected['job_code'] or selected['job_name'])}_"

        f"AI初篩評估報告.xlsx"
    )

    # ========================================================
    # Button
    # ========================================================

    st.download_button(

        label=(
            "📥 下載 Excel 評估報告"
        ),

        data=(
            excel_bytes
        ),

        file_name=(
            filename
        ),

        mime=(
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        ),

        use_container_width=True,
    )


# ============================================================
# Overall Evaluation
# ============================================================

def render_overall_evaluation(
    evaluation,
):

    st.subheader(
        "🎯 AI 初篩結果"
    )

    overall_score = (
        evaluation.get(
            "overall_score",
            0,
        )
    )

    screening_result = (
        evaluation.get(
            "screening_result",
            "-"
        )
    )

    red_flags = (
        evaluation.get(
            "red_flags",
            [],
        )
        or
        []
    )

    col1, col2, col3 = (
        st.columns(3)
    )

    with col1:

        st.metric(
            "整體分數",
            format_score(
                overall_score
            ),
        )

    with col2:

        st.metric(
            "初篩結果",
            screening_result,
        )

    with col3:

        st.metric(
            "Red Flag",
            len(
                red_flags
            ),
        )

    st.divider()


# ============================================================
# 五大核心維度
# ============================================================

def render_dimensions(
    evaluation,
):

    st.subheader(
        "🕸️ 求職者五大核心維度模型"
    )

    st.caption(
        "用於綜合評估候選人之軟實力、"
        "核心特質與職務適配性"
    )

    dimensions = (
        get_core_dimensions(
            evaluation
        )
    )

    cols = (
        st.columns(5)
    )

    for index, key in enumerate(
        CORE_DIMENSION_ORDER
    ):

        with cols[index]:

            st.metric(
                CORE_DIMENSION_ZH[
                    key
                ],
                format_score(
                    dimensions[
                        key
                    ]
                ),
            )

    render_radar_chart(
        dimensions
    )

    st.divider()


# ============================================================
# 優勢 / 改善
# ============================================================

def render_strengths_and_improvements(
    evaluation,
):

    strengths = (
        evaluation.get(
            "overall_strengths",
            [],
        )
        or
        []
    )

    improvements = (
        evaluation.get(
            "overall_improvements",
            [],
        )
        or
        []
    )

    col1, col2 = (
        st.columns(2)
    )

    with col1:

        st.subheader(
            "✅ 整體優勢"
        )

        if strengths:

            for item in strengths:

                st.write(
                    f"• {item}"
                )

        else:

            st.caption(
                "目前沒有資料。"
            )

    with col2:

        st.subheader(
            "📌 建議改善方向"
        )

        if improvements:

            for item in improvements:

                st.write(
                    f"• {item}"
                )

        else:

            st.caption(
                "目前沒有資料。"
            )

    st.divider()


# ============================================================
# Red Flag
# ============================================================

def render_red_flags(
    evaluation,
):

    st.subheader(
        "🚩 Red Flag 檢查"
    )

    red_flags = (
        evaluation.get(
            "red_flags",
            [],
        )
        or
        []
    )

    if not red_flags:

        st.success(
            "本次面試未偵測到明顯 Red Flag。"
        )

    else:

        for flag in red_flags:

            if isinstance(
                flag,
                dict,
            ):

                level = (
                    flag.get(
                        "level",
                        ""
                    )
                )

                reason = (
                    flag.get(
                        "reason",
                        ""
                    )
                )

                st.error(
                    f"{level}：{reason}"
                )

            else:

                st.error(
                    str(
                        flag
                    )
                )

    st.divider()


# ============================================================
# HR Summary
# ============================================================

def render_hr_summary(
    evaluation,
):

    st.subheader(
        "🧑‍💼 HR 初篩摘要"
    )

    hr_summary = str(
        evaluation.get(
            "hr_summary",
            "",
        )
        or
        ""
    ).strip()

    if hr_summary:

        st.info(
            hr_summary
        )

    else:

        st.caption(
            "目前沒有 HR 初篩摘要。"
        )

    st.divider()


# ============================================================
# 找 Question Score
# ============================================================

def find_question_score(
    evaluation,
    question_number,
):

    scores = (
        evaluation.get(
            "question_scores",
            [],
        )
        or
        []
    )

    # ========================================================
    # 先找 question_number
    # ========================================================

    for item in scores:

        if not isinstance(
            item,
            dict,
        ):

            continue

        try:

            number = int(
                item.get(
                    "question_number",
                    0,
                )
            )

        except Exception:

            number = 0

        if (
            number
            ==
            question_number
        ):

            return item

    # ========================================================
    # fallback：直接按照 index
    # ========================================================

    index = (
        question_number
        -
        1
    )

    if (
        0
        <=
        index
        <
        len(
            scores
        )
    ):

        item = (
            scores[
                index
            ]
        )

        if isinstance(
            item,
            dict,
        ):

            return item

    return {}


# ============================================================
# Question Details
# ============================================================

def render_question_details(
    selected,
    evaluation,
):

    st.subheader(
        "📝 面試逐題紀錄與評分"
    )

    interview_data = (
        selected[
            "interview"
        ]
    )

    records = (
        interview_data.get(
            "records",
            [],
        )
        or
        []
    )

    folder = (
        selected[
            "folder"
        ]
    )

    if not records:

        st.info(
            "沒有找到面試回答紀錄。"
        )

        return

    # ========================================================
    # 每一題
    # ========================================================

    for index, record in enumerate(
        records,
        start=1,
    ):

        record = (
            record
            or
            {}
        )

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

        score_data = (
            find_question_score(
                evaluation,
                index,
            )
        )

        final_score = (
            score_data.get(
                "final_score",
                "-"
            )
        )

        title = (
            f"第 {index} 題"
            f"｜"
            f"{dimension_zh}"
            f"｜"
            f"{format_score(final_score)} 分"
        )

        with st.expander(
            title
        ):

            # =================================================
            # Meta
            # =================================================

            meta1, meta2, meta3 = (
                st.columns(3)
            )

            with meta1:

                st.caption(
                    "題型"
                )

                st.write(
                    record.get(
                        "question_type",
                        "-"
                    )
                )

            with meta2:

                st.caption(
                    "Target Skill"
                )

                st.write(
                    record.get(
                        "target_skill",
                        "-"
                    )
                )

            with meta3:

                st.caption(
                    "核心維度"
                )

                st.write(
                    dimension_zh
                )

            st.divider()

            # =================================================
            # Main Question
            # =================================================

            st.markdown(
                "## ❓ 主問題"
            )

            st.write(
                record.get(
                    "question",
                    ""
                )
            )

            # =================================================
            # Main Answer
            # =================================================

            st.markdown(
                "## 🗣️ 候選人主回答"
            )

            main_answer = str(
                record.get(
                    "main_answer",
                    "",
                )
                or
                ""
            ).strip()

            if main_answer:

                st.info(
                    main_answer
                )

            else:

                st.caption(
                    "沒有逐字稿。"
                )

            # =================================================
            # Main Audio
            # =================================================

            st.markdown(
                "## 🔊 主回答錄音"
            )

            main_audio = (
                find_audio_file(

                    folder=(
                        folder
                    ),

                    audio_path=(
                        record.get(
                            "main_audio_path",
                            "",
                        )
                    ),

                    fallback_name=(
                        f"main__{index - 1}.wav"
                    ),
                )
            )

            render_audio(
                main_audio
            )

            # =================================================
            # Followups
            # =================================================

            followups = (
                record.get(
                    "followups",
                    [],
                )
                or
                []
            )

            if followups:

                st.divider()

                st.markdown(
                    "## 🔎 AI 動態追問"
                )

                for followup_index, followup in enumerate(
                    followups,
                    start=1,
                ):

                    followup = (
                        followup
                        or
                        {}
                    )

                    # -----------------------------------------
                    # Followup Question
                    # -----------------------------------------

                    st.markdown(
                        f"### 追問 {followup_index}"
                    )

                    st.write(
                        followup.get(
                            "question",
                            "",
                        )
                    )

                    # -----------------------------------------
                    # Followup Answer
                    # -----------------------------------------

                    st.markdown(
                        "**候選人回答**"
                    )

                    answer = str(
                        followup.get(
                            "answer",
                            "",
                        )
                        or
                        ""
                    ).strip()

                    if answer:

                        st.success(
                            answer
                        )

                    else:

                        st.caption(
                            "沒有逐字稿。"
                        )

                    # -----------------------------------------
                    # Reason
                    # -----------------------------------------

                    reason = str(
                        followup.get(
                            "reason",
                            "",
                        )
                        or
                        ""
                    ).strip()

                    if reason:

                        st.caption(
                            f"AI 追問原因：{reason}"
                        )

                    # -----------------------------------------
                    # Audio
                    # -----------------------------------------

                    st.markdown(
                        "**追問回答錄音**"
                    )

                    followup_audio = (
                        find_audio_file(

                            folder=(
                                folder
                            ),

                            audio_path=(
                                followup.get(
                                    "audio_path",
                                    "",
                                )
                            ),

                            fallback_name=(
                                f"followup__"
                                f"{index - 1}__"
                                f"{followup_index - 1}"
                                f".wav"
                            ),
                        )
                    )

                    render_audio(
                        followup_audio
                    )

                    st.divider()

            # =================================================
            # AI Score
            # =================================================

            st.markdown(
                "## 🤖 AI 評分"
            )

            if not score_data:

                st.caption(
                    "目前沒有找到本題 AI 評分。"
                )

                continue

            score1, score2, score3, score4 = (
                st.columns(4)
            )

            with score1:

                st.metric(
                    "Expected Keywords",
                    format_score(
                        score_data.get(
                            "keyword_score",
                            0,
                        )
                    ),
                )

            with score2:

                st.metric(
                    "Question Type",
                    format_score(
                        score_data.get(
                            "question_type_score",
                            0,
                        )
                    ),
                )

            with score3:

                st.metric(
                    "Target Skill",
                    format_score(
                        score_data.get(
                            "target_skill_score",
                            0,
                        )
                    ),
                )

            with score4:

                st.metric(
                    "最終分數",
                    format_score(
                        score_data.get(
                            "final_score",
                            0,
                        )
                    ),
                )

            # =================================================
            # Red Flag
            # =================================================

            red_flag_level = (
                score_data.get(
                    "red_flag_level",
                    "None",
                )
            )

            penalty = (
                score_data.get(
                    "penalty",
                    0,
                )
            )

            st.caption(
                f"Red Flag：{red_flag_level}"
                f" ｜ "
                f"Penalty：{penalty}"
            )

            # =================================================
            # Keyword Reason
            # =================================================

            keyword_reason = (
                score_data.get(
                    "keyword_reason",
                    ""
                )
            )

            if keyword_reason:

                st.markdown(
                    "**Expected Keywords 評分理由**"
                )

                st.write(
                    keyword_reason
                )

            # =================================================
            # Question Type Reason
            # =================================================

            question_type_reason = (
                score_data.get(
                    "question_type_reason",
                    ""
                )
            )

            if question_type_reason:

                st.markdown(
                    "**Question Type 評分理由**"
                )

                st.write(
                    question_type_reason
                )

            # =================================================
            # Target Skill Reason
            # =================================================

            target_skill_reason = (
                score_data.get(
                    "target_skill_reason",
                    ""
                )
            )

            if target_skill_reason:

                st.markdown(
                    "**Target Skill 評分理由**"
                )

                st.write(
                    target_skill_reason
                )

            # =================================================
            # Evidence
            # =================================================

            evidence = (
                score_data.get(
                    "evidence_summary",
                    ""
                )
            )

            if evidence:

                st.markdown(
                    "**AI 證據摘要**"
                )

                st.info(
                    evidence
                )

            # =================================================
            # Strengths
            # =================================================

            strengths = (
                score_data.get(
                    "strengths",
                    [],
                )
                or
                []
            )

            if strengths:

                st.markdown(
                    "**本題優勢**"
                )

                for item in strengths:

                    st.write(
                        f"• {item}"
                    )

            # =================================================
            # Improvements
            # =================================================

            improvements = (
                score_data.get(
                    "improvements",
                    [],
                )
                or
                []
            )

            if improvements:

                st.markdown(
                    "**改善建議**"
                )

                for item in improvements:

                    st.write(
                        f"• {item}"
                    )


# ============================================================
# Main
# ============================================================

def main():

    # ========================================================
    # Load
    # ========================================================

    interviews = (
        load_all_interviews()
    )

    # ========================================================
    # Sidebar
    # ========================================================

    selected = (
        render_sidebar(
            interviews
        )
    )

    # ========================================================
    # No Data
    # ========================================================

    if selected is None:

        st.title(
            "📊 AI 人才初篩管理平台"
        )

        st.info(
            "目前沒有可顯示的候選人面試紀錄。"
        )

        st.caption(
            "候選人完成面試後，"
            "資料會自動出現在這裡。"
        )

        return

    # ========================================================
    # Candidate Header
    # ========================================================

    render_candidate_header(
        selected
    )

    evaluation = (
        selected[
            "evaluation"
        ]
    )

    # ========================================================
    # Excel Download
    # ========================================================

    st.markdown(
        "### 📄 評估報告"
    )

    render_excel_download(
        selected,
        evaluation,
    )

    st.divider()

    # ========================================================
    # No Evaluation
    # ========================================================

    if not evaluation:

        st.warning(
            "這位候選人的面試紀錄存在，"
            "但目前找不到 evaluation.json。"
        )

        render_question_details(
            selected,
            {},
        )

        return

    # ========================================================
    # Overall
    # ========================================================

    render_overall_evaluation(
        evaluation
    )

    # ========================================================
    # Dimensions
    # ========================================================

    render_dimensions(
        evaluation
    )

    # ========================================================
    # Strengths / Improvements
    # ========================================================

    render_strengths_and_improvements(
        evaluation
    )

    # ========================================================
    # Red Flag
    # ========================================================

    render_red_flags(
        evaluation
    )

    # ========================================================
    # HR Summary
    # ========================================================

    render_hr_summary(
        evaluation
    )

    # ========================================================
    # Question Details
    # ========================================================

    render_question_details(
        selected,
        evaluation,
    )


# ============================================================
# Run
# ============================================================

if __name__ == "__main__":

    main()
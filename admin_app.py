from datetime import datetime
from zoneinfo import ZoneInfo
import plotly.graph_objects as go
import streamlit as st


# ============================================================
# Database：讀取 Supabase 面試資料與錄音
# ============================================================

from database import (
    list_interviews,
    download_audio_bytes,
)


# ============================================================
# Excel Report：建立 HR 可下載的評估報表
# ============================================================

from excel_report import (
    get_evaluation_excel_bytes,
    safe_filename,
)


# ============================================================
# Streamlit 頁面設定
# ============================================================

st.set_page_config(
    page_title="AI 面試評估平台",
    layout="wide",
)


# ============================================================
# 基本設定：台灣時區與五大核心能力
# ============================================================

TAIPEI_TZ = ZoneInfo(
    "Asia/Taipei"
)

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
# 共用格式工具
# ============================================================

def format_score(value):

    try:
        return f"{float(value):.1f}"

    except Exception:
        return "-"


def format_datetime(value):

    if not value:
        return "-"

    try:

        text = str(
            value
        ).strip()

        # Supabase 常見 UTC 格式：
        # 2026-10-28T10:00:00Z
        if text.endswith("Z"):

            text = (
                text[:-1]
                +
                "+00:00"
            )

        dt = datetime.fromisoformat(
            text
        )

        if dt.tzinfo is None:

            dt = dt.replace(
                tzinfo=TAIPEI_TZ
            )

        else:

            dt = dt.astimezone(
                TAIPEI_TZ
            )

        return dt.strftime(
            "%Y-%m-%d %H:%M:%S"
        )

    except Exception:

        return str(
            value
        ).replace(
            "T",
            " ",
        )


# ============================================================
# Supabase：讀取所有已完成候選人面試
# ============================================================

def load_all_interviews():

    try:

        data = (
            list_interviews()
            or
            []
        )

    except Exception as e:

        st.error(
            "Supabase 面試資料讀取失敗。"
        )

        st.exception(
            e
        )

        return []

    results = []

    for item in data:

        if not isinstance(
            item,
            dict,
        ):
            continue

        status = str(
            item.get(
                "status",
                "",
            )
            or
            ""
        ).strip()

        # ----------------------------------------------------
        # 只顯示正式完成面試
        # ----------------------------------------------------

        if status != "completed":
            continue

        interview_data = (
            item.get(
                "interview",
                {},
            )
            or
            {}
        )

        evaluation = (
            item.get(
                "evaluation",
                {},
            )
            or
            {}
        )

        candidate_name = (
            item.get(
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
            item.get(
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
            item.get(
                "job_code"
            )
            or
            interview_data.get(
                "job_code"
            )
            or
            ""
        )

        interview_time = (
            item.get(
                "interview_time"
            )
            or
            interview_data.get(
                "interview_time"
            )
            or
            item.get(
                "saved_at",
                "",
            )
        )

        results.append(
            {
                "id":
                    item.get(
                        "id",
                        "",
                    ),

                "session_id":
                    item.get(
                        "session_id",
                        "",
                    ),

                "candidate_name":
                    candidate_name,

                "job_name":
                    job_name,

                "job_code":
                    job_code,

                "saved_at":
                    interview_time,

                "status":
                    status,

                "overall_score":
                    item.get(
                        "overall_score",
                        0,
                    ),

                "screening_result":
                    item.get(
                        "screening_result",
                        "",
                    ),

                "red_flags":
                    item.get(
                        "red_flags",
                        [],
                    ),

                "interview":
                    interview_data,

                "evaluation":
                    evaluation,
            }
        )

    return results


# ============================================================
# 五大核心能力資料整理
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
            {},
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
        # 支援兩種格式：
        #
        # "Communication": 85
        #
        # 或
        #
        # "Communication": {
        #     "score": 85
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
# 五大核心能力雷達圖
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

    # --------------------------------------------------------
    # 雷達圖首尾相接
    # --------------------------------------------------------

    labels_closed = (
        labels
        +
        [
            labels[0]
        ]
    )

    values_closed = (
        values
        +
        [
            values[0]
        ]
    )

    fig = go.Figure()

    fig.add_trace(

        go.Scatterpolar(

            r=values_closed,

            theta=labels_closed,

            fill="toself",

            name="求職者",

            line=dict(
                width=3,
            ),

            marker=dict(
                size=7,
            ),

            hovertemplate=(
                "%{theta}<br>"
                "分數：%{r:.1f}"
                "<extra></extra>"
            ),

        )
    )

    fig.update_layout(

        title=dict(

            text=(
                "求職者五大核心維度模型雷達圖"
            ),

            x=0.5,

            xanchor="center",

            font=dict(
                size=24,
            ),
        ),

        polar=dict(

            bgcolor=(
                "rgba(0,0,0,0)"
            ),

            radialaxis=dict(

                visible=True,

                range=[
                    0,
                    100,
                ],

                tickvals=[
                    20,
                    40,
                    60,
                    80,
                    100,
                ],

                tickfont=dict(
                    size=13,
                ),
            ),

            angularaxis=dict(
                tickfont=dict(
                    size=16,
                ),
            ),
        ),

        showlegend=False,

        margin=dict(
            l=120,
            r=120,
            t=110,
            b=110,
        ),

        height=650,

        font=dict(
            size=16,
        ),

        paper_bgcolor=(
            "rgba(0,0,0,0)"
        ),

        plot_bgcolor=(
            "rgba(0,0,0,0)"
        ),
    )

    st.plotly_chart(

        fig,

        use_container_width=True,

        config={
            "displayModeBar":
                False,
        },
    )


# ============================================================
# Supabase 雲端錄音播放器
# ============================================================

def render_cloud_audio(
    storage_path,
):

    storage_path = str(
        storage_path
        or
        ""
    ).strip()

    if not storage_path:

        st.caption(
            "目前沒有找到錄音檔。"
        )

        return

    try:

        audio_bytes = (
            download_audio_bytes(
                storage_path
            )
        )

    except Exception as e:

        st.caption(
            f"錄音下載失敗：{e}"
        )

        return

    if not audio_bytes:

        st.caption(
            "目前沒有找到雲端錄音檔。"
        )

        return

    st.audio(
        audio_bytes,
        format="audio/wav",
    )


# ============================================================
# Sidebar：搜尋與選擇候選人
# ============================================================

def render_sidebar(
    interviews,
):

    st.sidebar.title(
        "AI 面試評估平台"
    )


    st.sidebar.divider()

    if st.sidebar.button(
        "🔄 重新整理",
        use_container_width=True,
    ):

        st.rerun()

    st.sidebar.divider()

    if not interviews:

        st.sidebar.warning(
            "目前沒有已完成的面試紀錄。"
        )

        return None

    # --------------------------------------------------------
    # Search
    # --------------------------------------------------------

    search_text = (
        st.sidebar.text_input(

            "🔍 搜尋求職者",

            placeholder=(
                "輸入姓名或職缺"
            ),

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
            search_text
            in searchable
        ):

            filtered.append(
                item
            )

    if not filtered:

        st.sidebar.info(
            "找不到符合條件的求職者。"
        )

        return None

    # --------------------------------------------------------
    # Candidate Options
    # --------------------------------------------------------

    options = {}

    for index, item in enumerate(
        filtered
    ):

        display_time = (
            format_datetime(
                item.get(
                    "saved_at",
                    "",
                )
            )
        )

        label = (
            f"{item['candidate_name']}"
            f"｜"
            f"{item['job_name'] or item['job_code']}"
            f"｜"
            f"{display_time}"
        )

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

            "選擇求職者",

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
# 候選人基本資料區
# ============================================================

def render_candidate_header(
    selected,
):

    interview_data = (
        selected.get(
            "interview",
            {},
        )
        or
        {}
    )

    st.title(
        "📊 AI 面試評估"
    )

    st.divider()

    col1, col2, col3, col4 = (
        st.columns(4)
    )

    with col1:

        st.metric(
            "求職者",
            selected.get(
                "candidate_name",
                "-",
            ),
        )

    with col2:

        st.metric(

            "應徵職缺",

            (
                selected.get(
                    "job_name",
                    "",
                )
                or
                selected.get(
                    "job_code",
                    "",
                )
                or
                "-"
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

        st.metric(

            "面試時間",

            format_datetime(
                selected.get(
                    "saved_at",
                    "",
                )
            ),
        )


# ============================================================
# Excel 評估報告下載
# ============================================================

def render_excel_download(
    selected,
    evaluation,
):

    interview_data = (
        selected.get(
            "interview",
            {},
        )
        or
        {}
    )

    records = (
        interview_data.get(
            "records",
            [],
        )
        or
        []
    )

    try:

        excel_bytes = (
            get_evaluation_excel_bytes(

                candidate_name=(
                    selected.get(
                        "candidate_name",
                        "",
                    )
                ),

                job_name=(
                    selected.get(
                        "job_name",
                        "",
                    )
                ),

                job_code=(
                    selected.get(
                        "job_code",
                        "",
                    )
                ),

                interview_time=(
                    format_datetime(
                        selected.get(
                            "saved_at",
                            "",
                        )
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

    filename = (

        f"{safe_filename(selected.get('candidate_name', 'candidate'))}_"

        f"{safe_filename(selected.get('job_code') or selected.get('job_name') or 'job')}_"

        f"AI 面試評估報告.xlsx"

    )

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
# 整體 AI 初篩結果
# ============================================================

def render_overall_evaluation(
    selected,
    evaluation,
):

    st.subheader(
        "🎯 AI 面試結果"
    )

    overall_score = (
        evaluation.get(

            "overall_score",

            selected.get(
                "overall_score",
                0,
            ),
        )
    )

    screening_result = (
        evaluation.get(

            "screening_result",

            selected.get(
                "screening_result",
                "-",
            ),
        )
    )

    red_flags = (
        evaluation.get(

            "red_flags",

            selected.get(
                "red_flags",
                [],
            ),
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

            "初步結果",

            screening_result
            or
            "-",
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
# 五大核心能力顯示
# ============================================================

def render_dimensions(
    evaluation,
):

    st.subheader(
        "🕸️ 求職者五大核心維度模型"
    )

    st.caption(
        "用於綜合評估求職者之軟實力、"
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

        with cols[
            index
        ]:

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
# 整體優勢與改善建議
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
# Red Flag 檢查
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
# HR 初篩摘要
# ============================================================

def render_hr_summary(
    evaluation,
):

    st.subheader(
        "🧑‍💼AI HR摘要"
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
            "目前沒有 HR 摘要。"
        )

    st.divider()


# ============================================================
# 取得指定題目的 AI 評分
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

    # --------------------------------------------------------
    # 優先使用 question_number
    # --------------------------------------------------------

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

    # --------------------------------------------------------
    # 如果沒有 question_number，就使用 index fallback
    # --------------------------------------------------------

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
# 逐題面試紀錄、錄音與 AI 評分
# ============================================================

def render_question_details(
    selected,
    evaluation,
):

    st.subheader(
        "📝 面試逐題紀錄與評分"
    )

    interview_data = (
        selected.get(
            "interview",
            {},
        )
        or
        {}
    )

    records = (
        interview_data.get(
            "records",
            [],
        )
        or
        []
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

                dimension
                or
                "-",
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

            # ------------------------------------------------
            # Metadata
            # ------------------------------------------------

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

            # ------------------------------------------------
            # 主問題
            # ------------------------------------------------

            st.markdown(
                "### ❓ 主問題"
            )

            st.write(
                record.get(
                    "question",
                    ""
                )
            )

            # ------------------------------------------------
            # 主回答
            # ------------------------------------------------

            st.markdown(
                "### 🗣️ 求職者主回答"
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

            # ------------------------------------------------
            # 主回答錄音
            # ------------------------------------------------

            st.markdown(
                "### 🔊 主回答錄音"
            )

            main_storage_path = (
                record.get(
                    "main_audio_storage_path",
                    "",
                )
            )

            render_cloud_audio(
                main_storage_path
            )

            # ------------------------------------------------
            # AI 動態追問
            # ------------------------------------------------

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
                    "### 🔎 AI 動態追問"
                )

                for (
                    followup_index,
                    followup,
                ) in enumerate(
                    followups,
                    start=1,
                ):

                    followup = (
                        followup
                        or
                        {}
                    )

                    st.markdown(
                        f"#### 追問 {followup_index}"
                    )

                    st.write(
                        followup.get(
                            "question",
                            "",
                        )
                    )

                    st.markdown(
                        "**求職者回答**"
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

                    # ----------------------------------------
                    # AI 追問原因
                    # ----------------------------------------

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

                    # ----------------------------------------
                    # 追問錄音
                    # ----------------------------------------

                    st.markdown(
                        "**追問回答錄音**"
                    )

                    followup_storage_path = (
                        followup.get(
                            "audio_storage_path",
                            "",
                        )
                    )

                    render_cloud_audio(
                        followup_storage_path
                    )

                    st.divider()

            # ------------------------------------------------
            # AI 評分
            # ------------------------------------------------

            st.markdown(
                "### 🤖 AI 評分"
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

            # ------------------------------------------------
            # Red Flag / Penalty
            # ------------------------------------------------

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

            # ------------------------------------------------
            # Expected Keywords 評分理由
            # ------------------------------------------------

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

            # ------------------------------------------------
            # Question Type 評分理由
            # ------------------------------------------------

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

            # ------------------------------------------------
            # Target Skill 評分理由
            # ------------------------------------------------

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

            # ------------------------------------------------
            # AI 證據摘要
            # ------------------------------------------------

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

            # ------------------------------------------------
            # 本題優勢
            # ------------------------------------------------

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

            # ------------------------------------------------
            # 改善建議
            # ------------------------------------------------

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
# Main：HR 管理平台主流程
# ============================================================

def main():

    # --------------------------------------------------------
    # Load Supabase
    # --------------------------------------------------------

    interviews = (
        load_all_interviews()
    )

    # --------------------------------------------------------
    # Sidebar
    # --------------------------------------------------------

    selected = (
        render_sidebar(
            interviews
        )
    )

    # --------------------------------------------------------
    # No Data
    # --------------------------------------------------------

    if selected is None:

        st.title(
            "📊 AI 面試評估平台"
        )

        st.info(
            "目前沒有可顯示的求職者面試紀錄。"
        )

        st.caption(
            "求職者完成面試後，"
            "資料會自動出現在這裡。"
        )

        return

    # --------------------------------------------------------
    # Candidate Header
    # --------------------------------------------------------

    render_candidate_header(
        selected
    )

    evaluation = (
        selected.get(
            "evaluation",
            {},
        )
        or
        {}
    )

    # --------------------------------------------------------
    # Excel Download
    # --------------------------------------------------------

    st.markdown(
        "### 📄 評估報告"
    )

    render_excel_download(
        selected,
        evaluation,
    )

    st.divider()

    # --------------------------------------------------------
    # No Evaluation
    # --------------------------------------------------------

    if not evaluation:

        st.warning(
            "這位求職者的面試紀錄存在，"
            "但目前沒有找到 AI 評分資料。"
        )

        render_question_details(
            selected,
            {},
        )

        return

    # --------------------------------------------------------
    # Overall
    # --------------------------------------------------------

    render_overall_evaluation(
        selected,
        evaluation,
    )

    # --------------------------------------------------------
    # 五大核心能力
    # --------------------------------------------------------

    render_dimensions(
        evaluation
    )

    # --------------------------------------------------------
    # 優勢 / 改善
    # --------------------------------------------------------

    render_strengths_and_improvements(
        evaluation
    )

    # --------------------------------------------------------
    # Red Flag
    # --------------------------------------------------------

    render_red_flags(
        evaluation
    )

    # --------------------------------------------------------
    # HR Summary
    # --------------------------------------------------------

    render_hr_summary(
        evaluation
    )

    # --------------------------------------------------------
    # Question Details
    # --------------------------------------------------------

    render_question_details(
        selected,
        evaluation,
    )


# ============================================================
# Run
# ============================================================

if __name__ == "__main__":

    main()
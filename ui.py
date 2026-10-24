import math

import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
import numpy as np
import streamlit as st


# ==================================================
# Matplotlib 中文字型設定
# ==================================================

def setup_chinese_font():
    """
    自動尋找目前系統可用的中文字型。

    macOS 優先：
    PingFang TC
    PingFang HK
    Heiti TC

    Windows / Linux 也提供備用字型。
    """

    preferred_fonts = [
        "PingFang TC",
        "PingFang HK",
        "Heiti TC",
        "Arial Unicode MS",
        "Noto Sans CJK TC",
        "Noto Sans TC",
        "Microsoft JhengHei",
        "Microsoft YaHei",
    ]

    available_fonts = {
        font.name
        for font in fm.fontManager.ttflist
    }

    for font_name in preferred_fonts:

        if font_name in available_fonts:

            plt.rcParams[
                "font.sans-serif"
            ] = [
                font_name
            ]

            plt.rcParams[
                "axes.unicode_minus"
            ] = False

            return font_name

    # 找不到中文字型時，
    # 至少避免負號顯示錯誤
    plt.rcParams[
        "axes.unicode_minus"
    ] = False

    return None


CHINESE_FONT = setup_chinese_font()


# ==================================================
# 五大核心維度中文名稱
# ==================================================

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
# 雷達圖短名稱
# ==================================================

CORE_DIMENSION_SHORT_ZH = {
    "Communication":
        "溝通協作",

    "Problem_Solving":
        "問題解決",

    "Learning_Potential":
        "學習潛力",

    "Motivation_Stability":
        "動機穩定",

    "Integrity_Culture":
        "誠信文化",
}


# ==================================================
# 通用工具
# ==================================================

def safe_float(
    value,
    default=0.0,
):
    """
    安全將內容轉成 float。
    """

    try:

        value = float(
            value
        )

        if math.isnan(
            value
        ):

            return default

        return value

    except Exception:

        return default


def clamp_score(
    value,
    minimum=0,
    maximum=100,
):
    """
    將分數限制在指定範圍。
    """

    value = safe_float(
        value
    )

    return max(
        minimum,
        min(
            value,
            maximum,
        ),
    )


# ==================================================
# 結果頁標頭
# ==================================================

def render_result_header(
    candidate_name,
    job_name,
    evaluation,
):
    """
    顯示：
    候選人
    應徵職缺
    整體分數
    初篩結果
    """

    st.title(
        "📊 AI 輔助人才初篩結果"
    )

    st.caption(
        "本結果由完整主問題、候選人回答"
        "與 AI 動態追問內容綜合分析產生。"
    )

    st.divider()

    overall_score = clamp_score(
        evaluation.get(
            "overall_score",
            0,
        )
    )

    screening_result = str(
        evaluation.get(
            "screening_result",
            "尚未產生",
        )
        or
        "尚未產生"
    )

    col1, col2, col3, col4 = (
        st.columns(
            [
                1.2,
                1.6,
                1,
                1.2,
            ]
        )
    )

    # ----------------------------------------------
    # 候選人
    # ----------------------------------------------

    with col1:

        st.metric(
            "👤 候選人",
            candidate_name
            or
            "未填寫",
        )

    # ----------------------------------------------
    # 職缺
    # ----------------------------------------------

    with col2:

        st.metric(
            "💼 應徵職缺",
            job_name
            or
            "未選擇",
        )

    # ----------------------------------------------
    # 整體分數
    # ----------------------------------------------

    with col3:

        st.metric(
            "🎯 整體分數",
            f"{overall_score:.1f}",
        )

    # ----------------------------------------------
    # 初篩結果
    # ----------------------------------------------

    with col4:

        st.metric(
            "📋 初篩結果",
            screening_result,
        )

    # ----------------------------------------------
    # 初篩結果提示
    # ----------------------------------------------

    if (
        screening_result
        ==
        "高度符合"
    ):

        st.success(
            "✅ 綜合評估結果：高度符合"
        )

    elif (
        screening_result
        ==
        "符合"
    ):

        st.success(
            "✅ 綜合評估結果：符合"
        )

    elif (
        screening_result
        ==
        "建議人工複核"
    ):

        st.warning(
            "⚠️ 綜合評估結果："
            "建議由 HR 進一步人工複核"
        )

    elif (
        screening_result
        ==
        "適配度偏低"
    ):

        st.warning(
            "⚠️ 綜合評估結果："
            "目前職務適配度偏低"
        )

    else:

        st.info(
            f"目前評估結果："
            f"{screening_result}"
        )

    st.caption(
        "此結果僅作為 HR 初步篩選與決策輔助，"
        "不代表最終錄取或不錄取結果。"
    )

    st.divider()


# ==================================================
# 建立雷達圖
# ==================================================

def create_radar_chart(
    core_dimensions,
):
    """
    建立五大核心維度雷達圖。
    """

    dimension_order = [
        "Communication",
        "Problem_Solving",
        "Learning_Potential",
        "Motivation_Stability",
        "Integrity_Culture",
    ]

    # ----------------------------------------------
    # 雷達圖只顯示短名稱
    # 避免中文字太長擠在一起
    # ----------------------------------------------

    labels = [
        CORE_DIMENSION_SHORT_ZH[
            key
        ]
        for key
        in dimension_order
    ]

    # ----------------------------------------------
    # 取得分數
    # ----------------------------------------------

    values = [
        clamp_score(
            core_dimensions.get(
                key,
                0,
            )
        )
        for key
        in dimension_order
    ]

    # ----------------------------------------------
    # 封閉多邊形
    # ----------------------------------------------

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
            len(
                labels
            ),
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

    # ----------------------------------------------
    # 建立圖
    # ----------------------------------------------

    fig, ax = plt.subplots(
        figsize=(
            7,
            7,
        ),
        subplot_kw={
            "polar":
                True
        },
    )

    # 第一個維度從正上方開始
    ax.set_theta_offset(
        np.pi
        /
        2
    )

    # 順時針
    ax.set_theta_direction(
        -1
    )

    # ----------------------------------------------
    # 雷達線
    # ----------------------------------------------

    ax.plot(
        angles_closed,
        values_closed,
        linewidth=2.5,
    )

    # ----------------------------------------------
    # 填滿
    # ----------------------------------------------

    ax.fill(
        angles_closed,
        values_closed,
        alpha=0.18,
    )

    # ----------------------------------------------
    # 五個維度文字
    # ----------------------------------------------

    ax.set_xticks(
        angles
    )

    ax.set_xticklabels(
        labels,
        fontsize=12,
        fontfamily=(
            CHINESE_FONT
            if CHINESE_FONT
            else None
        ),
    )

    # ----------------------------------------------
    # 分數範圍
    # ----------------------------------------------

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

    ax.set_yticklabels(
        [
            "20",
            "40",
            "60",
            "80",
            "100",
        ],
        fontsize=9,
    )

    # ----------------------------------------------
    # 圖表標題
    # ----------------------------------------------

    ax.set_title(
        (
            "求職者五大核心維度模型雷達圖"
        ),
        fontsize=16,
        pad=35,
        fontfamily=(
            CHINESE_FONT
            if CHINESE_FONT
            else None
        ),
    )

    # ----------------------------------------------
    # 在節點旁標分數
    # ----------------------------------------------

    for angle, value in zip(
        angles,
        values,
    ):

        # 不要超過最外圈太多
        text_radius = min(
            value + 7,
            97,
        )

        ax.text(
            angle,
            text_radius,
            f"{value:.0f}",
            horizontalalignment=(
                "center"
            ),
            verticalalignment=(
                "center"
            ),
            fontsize=10,
        )

    fig.tight_layout()

    return fig


# ==================================================
# 五大核心維度
# ==================================================

def render_core_dimensions(
    evaluation,
):
    """
    顯示：
    雷達圖
    五大核心維度分數
    """

    st.subheader(
        "🕸️ 求職者五大核心維度模型"
    )

    st.caption(
        "用於綜合評估候選人之軟實力、"
        "核心特質與職務適配性"
    )

    core_dimensions = (
        evaluation.get(
            "core_dimensions",
            {},
        )
        or
        {}
    )

    # ==================================================
    # 雷達圖
    # ==================================================

    fig = (
        create_radar_chart(
            core_dimensions
        )
    )

    left, center, right = (
        st.columns(
            [
                1,
                2.3,
                1,
            ]
        )
    )

    with center:

        st.pyplot(
            fig,
            use_container_width=True,
        )

    plt.close(
        fig
    )

    st.divider()

    # ==================================================
    # 五大維度分數
    # ==================================================

    dimension_order = [
        "Communication",
        "Problem_Solving",
        "Learning_Potential",
        "Motivation_Stability",
        "Integrity_Culture",
    ]

    columns = (
        st.columns(
            5
        )
    )

    for column, dimension in zip(
        columns,
        dimension_order,
    ):

        score = (
            clamp_score(
                core_dimensions.get(
                    dimension,
                    0,
                )
            )
        )

        with column:

            st.metric(
                CORE_DIMENSION_ZH.get(
                    dimension,
                    dimension,
                ),
                f"{score:.0f}",
            )

    st.divider()


# ==================================================
# 整體優勢與改善
# ==================================================

def render_strengths_and_improvements(
    evaluation,
):
    """
    顯示：
    主要優勢
    建議後續確認
    """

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
        st.columns(
            2
        )
    )

    # ==================================================
    # 主要優勢
    # ==================================================

    with col1:

        st.subheader(
            "✅ 主要優勢"
        )

        if strengths:

            for item in strengths:

                st.success(
                    str(
                        item
                    )
                )

        else:

            st.info(
                "目前沒有產生明確的優勢項目。"
            )

    # ==================================================
    # 建議改善
    # ==================================================

    with col2:

        st.subheader(
            "💡 建議後續確認"
        )

        if improvements:

            for item in improvements:

                st.warning(
                    str(
                        item
                    )
                )

        else:

            st.info(
                "目前沒有需要特別確認的改善項目。"
            )

    st.divider()


# ==================================================
# Red Flag
# ==================================================

def render_red_flags(
    evaluation,
):
    """
    顯示整場面試 Red Flag。
    """

    st.subheader(
        "🚩 Red Flag 風險檢查"
    )

    red_flags = (
        evaluation.get(
            "red_flags",
            [],
        )
        or
        []
    )

    # ==================================================
    # 沒有 Red Flag
    # ==================================================

    if not red_flags:

        st.success(
            "✅ 本次面試未偵測到重大 Red Flag。"
        )

        st.caption(
            "Red Flag 主要檢查誠信、隱瞞資料、"
            "違反重大 SOP、刻意造假、"
            "資訊安全等高風險行為。"
        )

        st.divider()

        return

    # ==================================================
    # 有 Red Flag
    # ==================================================

    for index, item in enumerate(
        red_flags,
        start=1,
    ):

        # ----------------------------------------------
        # 如果 AI 回傳純文字
        # ----------------------------------------------

        if isinstance(
            item,
            str,
        ):

            st.error(
                f"{index}. {item}"
            )

            continue

        # ----------------------------------------------
        # 非 dict
        # ----------------------------------------------

        if not isinstance(
            item,
            dict,
        ):

            st.error(
                f"{index}. "
                f"{str(item)}"
            )

            continue

        level = str(
            item.get(
                "level",
                item.get(
                    "red_flag_level",
                    "",
                ),
            )
            or
            ""
        )

        reason = str(
            item.get(
                "reason",
                item.get(
                    "red_flag_reason",
                    "",
                ),
            )
            or
            ""
        )

        question = str(
            item.get(
                "question",
                "",
            )
            or
            ""
        )

        with st.container(
            border=True
        ):

            st.markdown(
                f"### 🚨 Red Flag {index}"
            )

            if level:

                st.write(
                    f"**等級：** "
                    f"{level}"
                )

            if question:

                st.write(
                    f"**相關題目：** "
                    f"{question}"
                )

            if reason:

                st.write(
                    f"**判斷原因：** "
                    f"{reason}"
                )

    st.divider()


# ==================================================
# HR 綜合摘要
# ==================================================

def render_hr_summary(
    evaluation,
):
    """
    顯示給 HR 的整體摘要。
    """

    st.subheader(
        "🧠 HR 綜合摘要"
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

        st.info(
            "目前沒有產生 HR 綜合摘要。"
        )

    st.divider()


# ==================================================
# 分數進度條
# ==================================================

def render_score_bar(
    label,
    score,
    maximum,
    reason="",
):
    """
    顯示某一評分項目的：
    分數
    進度條
    理由
    """

    score = (
        safe_float(
            score
        )
    )

    score = max(
        0,
        min(
            score,
            maximum,
        ),
    )

    st.markdown(
        f"**{label}："
        f"{score:.0f} / {maximum}**"
    )

    progress = (
        score
        /
        maximum
        if maximum
        else
        0
    )

    st.progress(
        max(
            0.0,
            min(
                progress,
                1.0,
            ),
        )
    )

    if reason:

        st.caption(
            reason
        )


# ==================================================
# 每題詳細評分
# ==================================================

def render_question_scores(
    evaluation,
):
    """
    顯示每題：
    Expected Keywords 25
    Question Type 40
    Target Skill 35
    Red Flag
    Final Score
    """

    st.subheader(
        "📋 每題詳細評分"
    )

    st.caption(
        "每題基礎分數為："
        "Expected Keywords 25 分 "
        "+ Question Type 40 分 "
        "+ Target Skill 35 分；"
        "若偵測到 Red Flag，"
        "再依規則進行扣分。"
    )

    question_scores = (
        evaluation.get(
            "question_scores",
            [],
        )
        or
        []
    )

    # ==================================================
    # 尚無逐題資料
    # ==================================================

    if not question_scores:

        st.warning(
            "目前沒有逐題評分資料。"
        )

        st.divider()

        return

    # ==================================================
    # 每一題
    # ==================================================

    for index, item in enumerate(
        question_scores,
        start=1,
    ):

        if not isinstance(
            item,
            dict,
        ):

            continue

        question_number = (
            item.get(
                "question_number",
                index,
            )
        )

        question = str(
            item.get(
                "question",
                "",
            )
            or
            ""
        )

        question_type = str(
            item.get(
                "question_type",
                "",
            )
            or
            ""
        )

        core_dimension = str(
            item.get(
                "core_dimension",
                "",
            )
            or
            ""
        )

        target_skill = str(
            item.get(
                "target_skill",
                "",
            )
            or
            ""
        )

        dimension_zh = (
            CORE_DIMENSION_ZH.get(
                core_dimension,
                core_dimension,
            )
        )

        raw_score = (
            clamp_score(
                item.get(
                    "raw_score",
                    0,
                )
            )
        )

        final_score = (
            clamp_score(
                item.get(
                    "final_score",
                    raw_score,
                )
            )
        )

        red_flag_level = str(
            item.get(
                "red_flag_level",
                "None",
            )
            or
            "None"
        )

        red_flag_penalty = (
            safe_float(
                item.get(
                    "red_flag_penalty",
                    0,
                )
            )
        )

        # ----------------------------------------------
        # Expander 標題
        # ----------------------------------------------

        expander_title = (
            f"第 {question_number} 題"
            f"｜{dimension_zh}"
            f"｜最終 {final_score:.0f} 分"
        )

        with st.expander(
            expander_title,
            expanded=False,
        ):

            # ==================================================
            # 題目
            # ==================================================

            st.markdown(
                "### ❓ 題目"
            )

            st.write(
                question
            )

            st.caption(
                f"題型："
                f"{question_type}"
                f" ｜ "
                f"核心維度："
                f"{dimension_zh}"
                f" ｜ "
                f"Target Skill："
                f"{target_skill}"
            )

            st.divider()

            # ==================================================
            # 三大分數
            # ==================================================

            col1, col2, col3 = (
                st.columns(
                    3
                )
            )

            with col1:

                st.metric(
                    "Expected Keywords",
                    (
                        f"{safe_float(item.get('keyword_score', 0)):.0f}"
                        " / 25"
                    ),
                )

            with col2:

                st.metric(
                    "Question Type",
                    (
                        f"{safe_float(item.get('question_type_score', 0)):.0f}"
                        " / 40"
                    ),
                )

            with col3:

                st.metric(
                    "Target Skill",
                    (
                        f"{safe_float(item.get('target_skill_score', 0)):.0f}"
                        " / 35"
                    ),
                )

            st.divider()

            # ==================================================
            # 詳細分數
            # ==================================================

            render_score_bar(
                label="Expected Keywords",
                score=item.get(
                    "keyword_score",
                    0,
                ),
                maximum=25,
                reason=str(
                    item.get(
                        "keyword_reason",
                        "",
                    )
                    or
                    ""
                ),
            )

            render_score_bar(
                label="Question Type",
                score=item.get(
                    "question_type_score",
                    0,
                ),
                maximum=40,
                reason=str(
                    item.get(
                        "question_type_reason",
                        "",
                    )
                    or
                    ""
                ),
            )

            render_score_bar(
                label="Target Skill",
                score=item.get(
                    "target_skill_score",
                    0,
                ),
                maximum=35,
                reason=str(
                    item.get(
                        "target_skill_reason",
                        "",
                    )
                    or
                    ""
                ),
            )

            st.divider()

            # ==================================================
            # Raw / Red Flag / Final
            # ==================================================

            score_col1, score_col2, score_col3 = (
                st.columns(
                    3
                )
            )

            with score_col1:

                st.metric(
                    "基礎分數",
                    f"{raw_score:.0f}",
                )

            with score_col2:

                if (
                    red_flag_level.lower()
                    ==
                    "none"
                ):

                    st.metric(
                        "Red Flag",
                        "無",
                    )

                else:

                    st.metric(
                        "Red Flag",
                        red_flag_level,
                        delta=(
                            f"{red_flag_penalty:.0f}"
                        ),
                    )

            with score_col3:

                st.metric(
                    "最終分數",
                    f"{final_score:.0f}",
                )

            # ==================================================
            # Red Flag 原因
            # ==================================================

            red_flag_reason = str(
                item.get(
                    "red_flag_reason",
                    "",
                )
                or
                ""
            )

            if (
                red_flag_level.lower()
                !=
                "none"
            ):

                st.error(
                    f"🚩 Red Flag："
                    f"{red_flag_level}"
                )

                if red_flag_reason:

                    st.write(
                        red_flag_reason
                    )

            # ==================================================
            # 評分證據
            # ==================================================

            evidence_summary = str(
                item.get(
                    "evidence_summary",
                    "",
                )
                or
                ""
            )

            if evidence_summary:

                st.markdown(
                    "### 🔍 評分依據摘要"
                )

                st.write(
                    evidence_summary
                )

            # ==================================================
            # 本題優勢 / 改善
            # ==================================================

            strengths = (
                item.get(
                    "strengths",
                    [],
                )
                or
                []
            )

            improvements = (
                item.get(
                    "improvements",
                    [],
                )
                or
                []
            )

            detail_col1, detail_col2 = (
                st.columns(
                    2
                )
            )

            with detail_col1:

                st.markdown(
                    "### ✅ 本題優勢"
                )

                if strengths:

                    for strength in strengths:

                        st.write(
                            f"• {strength}"
                        )

                else:

                    st.caption(
                        "沒有特別標示。"
                    )

            with detail_col2:

                st.markdown(
                    "### 💡 本題改善建議"
                )

                if improvements:

                    for improvement in improvements:

                        st.write(
                            f"• {improvement}"
                        )

                else:

                    st.caption(
                        "沒有特別標示。"
                    )

    st.divider()


# ==================================================
# 完整面試紀錄
# ==================================================

def render_interview_records(
    records,
):
    """
    顯示所有：
    主問題
    主回答
    AI 追問
    追問回答
    """

    st.subheader(
        "📝 完整面試紀錄"
    )

    if not records:

        st.info(
            "目前沒有面試紀錄。"
        )

        return

    # ==================================================
    # 每一題
    # ==================================================

    for index, record in enumerate(
        records,
        start=1,
    ):

        if not isinstance(
            record,
            dict,
        ):

            continue

        dimension = str(
            record.get(
                "core_dimension",
                "",
            )
            or
            ""
        )

        dimension_zh = (
            CORE_DIMENSION_ZH.get(
                dimension,
                dimension,
            )
        )

        question_type = str(
            record.get(
                "question_type",
                "",
            )
            or
            ""
        )

        question = str(
            record.get(
                "question",
                "",
            )
            or
            ""
        )

        main_answer = str(
            record.get(
                "main_answer",
                "",
            )
            or
            ""
        )

        target_skill = str(
            record.get(
                "target_skill",
                "",
            )
            or
            ""
        )

        followups = (
            record.get(
                "followups",
                [],
            )
            or
            []
        )

        # ----------------------------------------------
        # 每題摺疊
        # ----------------------------------------------

        with st.expander(
            (
                f"第 {index} 題"
                f"｜{dimension_zh}"
                f"｜{question_type}"
            ),
            expanded=False,
        ):

            st.caption(
                f"Target Skill："
                f"{target_skill}"
            )

            # ==================================================
            # 主問題
            # ==================================================

            st.markdown(
                "### ❓ 主問題"
            )

            st.write(
                question
            )

            # ==================================================
            # 主回答
            # ==================================================

            st.markdown(
                "### 💬 主回答"
            )

            if main_answer:

                st.info(
                    main_answer
                )

            else:

                st.warning(
                    "沒有主回答紀錄。"
                )

            # ==================================================
            # 追問
            # ==================================================

            if followups:

                st.markdown(
                    "### 🔎 AI 動態追問"
                )

                for followup_index, followup in enumerate(
                    followups,
                    start=1,
                ):

                    if not isinstance(
                        followup,
                        dict,
                    ):

                        continue

                    followup_question = str(
                        followup.get(
                            "question",
                            "",
                        )
                        or
                        ""
                    )

                    followup_answer = str(
                        followup.get(
                            "answer",
                            "",
                        )
                        or
                        ""
                    )

                    followup_reason = str(
                        followup.get(
                            "reason",
                            "",
                        )
                        or
                        ""
                    )

                    with st.container(
                        border=True
                    ):

                        st.markdown(
                            f"**追問 {followup_index}**"
                        )

                        st.write(
                            followup_question
                        )

                        st.markdown(
                            "**候選人回答**"
                        )

                        st.write(
                            followup_answer
                        )

                        if followup_reason:

                            st.caption(
                                "AI 追問原因："
                                f"{followup_reason}"
                            )

            else:

                st.caption(
                    "本題沒有進行 AI 動態追問。"
                )


# ==================================================
# 完整結果 Dashboard
# ==================================================

def render_evaluation_dashboard(
    candidate_name,
    job_name,
    evaluation,
    records=None,
):
    """
    app.py 最後呼叫的主 function。

    顯示順序：

    1. 結果總覽
    2. 五大核心維度雷達圖
    3. 優勢與改善
    4. Red Flag
    5. HR 摘要
    6. 每題詳細評分
    7. 完整面試紀錄
    """

    # ==================================================
    # 檢查 evaluation
    # ==================================================

    if not evaluation:

        st.warning(
            "目前沒有 AI 評分結果。"
        )

        return

    if not isinstance(
        evaluation,
        dict,
    ):

        st.error(
            "AI 評分結果格式錯誤。"
        )

        return

    records = (
        records
        or
        []
    )

    # ==================================================
    # 1. 結果總覽
    # ==================================================

    render_result_header(
        candidate_name=(
            candidate_name
        ),
        job_name=(
            job_name
        ),
        evaluation=(
            evaluation
        ),
    )

    # ==================================================
    # 2. 五大核心維度
    # ==================================================

    render_core_dimensions(
        evaluation=(
            evaluation
        ),
    )

    # ==================================================
    # 3. 優勢與改善
    # ==================================================

    render_strengths_and_improvements(
        evaluation=(
            evaluation
        ),
    )

    # ==================================================
    # 4. Red Flag
    # ==================================================

    render_red_flags(
        evaluation=(
            evaluation
        ),
    )

    # ==================================================
    # 5. HR 綜合摘要
    # ==================================================

    render_hr_summary(
        evaluation=(
            evaluation
        ),
    )

    # ==================================================
    # 6. 每題詳細評分
    # ==================================================

    render_question_scores(
        evaluation=(
            evaluation
        ),
    )

    # ==================================================
    # 7. 完整面試紀錄
    # ==================================================

    render_interview_records(
        records=(
            records
        ),
    )
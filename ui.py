import streamlit as st


# ==================================================
# 首頁
# ==================================================

def render_home_page(
    job_options,
    candidate_name,
    manager_questions,
    hr_questions,
):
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
        "👤 基本資料"
    )

    name = st.text_input(
        "姓名或暱稱",
        value=candidate_name,
        placeholder="例如：王小明",
        help=(
            "此名稱會儲存在面試紀錄中，"
            "也會作為 Excel 評分報告的檔名。"
        ),
    )

    # ------------------------------
    # 職缺
    # ------------------------------

    st.subheader(
        "💼 選擇應徵職缺"
    )

    if not job_options:
        st.error(
            "目前找不到任何可選擇的職缺。"
        )

        return {
            "start": False,
            "candidate_name": name,
            "selected_job": None,
        }

    selected_job = st.selectbox(
        "職缺",
        list(
            job_options.keys()
        ),
    )

    st.info(
        f"""
目前選擇：

**{selected_job}**

面試流程：

👨‍💼 主管面試：{manager_questions} 題

↓

🧑‍💼 HR 面試：{hr_questions} 題

↓

🤖 AI 綜合評分

↓

📊 Excel 評分報告
"""
    )

    st.divider()

    start = st.button(
        "🚀 開始模擬面試",
        type="primary",
        use_container_width=True,
    )

    return {
        "start": start,
        "candidate_name": name,
        "selected_job": selected_job,
    }


# ==================================================
# 面試頁標頭
# ==================================================

def render_interview_header(
    candidate_name,
    job_name,
    stage_name,
):
    st.title(
        "🎤 台積電 AI 模擬面試"
    )

    col1, col2, col3 = st.columns(3)

    with col1:
        st.info(
            f"👤 面試者\n\n"
            f"**{candidate_name}**"
        )

    with col2:
        st.info(
            f"💼 應徵職缺\n\n"
            f"**{job_name}**"
        )

    with col3:
        st.info(
            f"📋 面試階段\n\n"
            f"**{stage_name}**"
        )

    st.divider()


# ==================================================
# 主問題介面
# ==================================================

def render_main_question(
    stage_name,
    question_index,
    total_questions,
    question_type,
    category,
    skill,
    question_text,
    key_prefix,
):
    progress = (
        (question_index + 1)
        /
        total_questions
    )

    st.progress(
        progress
    )

    st.caption(
        f"{stage_name}｜"
        f"第 {question_index + 1} / "
        f"{total_questions} 題"
    )

    st.caption(
        f"題型：{question_type} ｜ "
        f"面向：{category} ｜ "
        f"技能：{skill}"
    )

    st.markdown(
        "### ❓ 主問題"
    )

    st.subheader(
        question_text
    )

    answer = st.text_area(
        "請輸入你的回答",
        height=220,
        key=(
            f"main_{key_prefix}"
        ),
        placeholder=(
            "請盡量使用具體經驗回答，"
            "包含情境、自己的行動、結果與反思。"
        ),
    )

    st.caption(
        "💡 建議：不要只寫結論，"
        "盡量說明你當時遇到什麼問題、"
        "你怎麼處理，以及最後結果。"
    )

    col1, col2 = st.columns(
        [4, 1]
    )

    with col1:
        submit = st.button(
            "送出主問題回答",
            type="primary",
            use_container_width=True,
            key=(
                f"submit_main_"
                f"{key_prefix}"
            ),
        )

    with col2:
        back_home = st.button(
            "返回首頁",
            use_container_width=True,
            key=(
                f"home_main_"
                f"{key_prefix}"
            ),
        )

    return {
        "submit": submit,
        "answer": answer,
        "back_home": back_home,
    }


# ==================================================
# AI 動態追問介面
# ==================================================

def render_followup_question(
    original_question,
    main_answer,
    followup_question,
    followup_number,
    max_followups,
    key_prefix,
):
    st.markdown(
        "### 📌 原始主問題"
    )

    st.write(
        original_question
    )

    st.markdown(
        "**你的主回答：**"
    )

    st.info(
        main_answer
    )

    st.divider()

    st.markdown(
        f"### 🔎 AI 動態追問 "
        f"{followup_number} / "
        f"{max_followups}"
    )

    st.caption(
        "AI 判斷目前還有影響能力判斷的資訊不足，"
        "因此進一步追問。"
    )

    st.subheader(
        followup_question
    )

    answer = st.text_area(
        "請回答追問題目",
        height=180,
        key=(
            f"followup_{key_prefix}"
        ),
        placeholder=(
            "請補充更具體的細節。"
        ),
    )

    col1, col2 = st.columns(
        [4, 1]
    )

    with col1:
        submit = st.button(
            "送出追問回答",
            type="primary",
            use_container_width=True,
            key=(
                f"submit_followup_"
                f"{key_prefix}"
            ),
        )

    with col2:
        back_home = st.button(
            "返回首頁",
            use_container_width=True,
            key=(
                f"home_followup_"
                f"{key_prefix}"
            ),
        )

    return {
        "submit": submit,
        "answer": answer,
        "back_home": back_home,
    }


# ==================================================
# Manager → HR 轉場頁
# ==================================================

def render_stage_transition_page(
    job_name,
    manager_answer_count,
    manager_question_count,
    hr_question_count,
):
    st.title(
        "✅ 主管面試完成"
    )

    st.success(
        "你已完成主管面試階段。"
    )

    st.write(
        f"應徵職缺："
        f"**{job_name}**"
    )

    st.write(
        f"主管面試完成："
        f"**{manager_answer_count} / "
        f"{manager_question_count} 題**"
    )

    st.divider()

    st.subheader(
        "🧑‍💼 下一階段：HR 面試"
    )

    st.write(
        f"接下來將進行 "
        f"**{hr_question_count} 題 HR 面試**。"
    )

    st.info(
        "HR 面試會較著重：工作動機、"
        "溝通合作、文化契合與發展潛力。"
    )

    continue_button = st.button(
        "進入 HR 面試",
        type="primary",
        use_container_width=True,
    )

    return {
        "continue": continue_button,
    }


# ==================================================
# 評分頁標頭
# ==================================================

def render_evaluation_header(
    candidate_name,
    job_name,
    manager_count,
    hr_count,
):
    st.title(
        "📊 台積電 AI 模擬面試結果"
    )

    st.success(
        "主管面試與 HR 面試皆已完成。"
    )

    col1, col2, col3, col4 = (
        st.columns(4)
    )

    with col1:
        st.metric(
            "面試者",
            candidate_name,
        )

    with col2:
        st.metric(
            "應徵職缺",
            job_name,
        )

    with col3:
        st.metric(
            "主管題數",
            manager_count,
        )

    with col4:
        st.metric(
            "HR 題數",
            hr_count,
        )

    st.divider()


# ==================================================
# 開始 AI 評分
# ==================================================

def render_ai_start_section():
    st.subheader(
        "🤖 AI 綜合評分"
    )

    st.write(
        "系統將分析主管面試與 HR 面試的"
        "完整主問題、主回答及 AI 動態追問紀錄。"
    )

    st.info(
        "AI 評分會參考題目能力面向、"
        "Target Skill、Expected Keywords、"
        "Red Flags 與應徵者實際回答。"
    )

    start_ai = st.button(
        "🤖 開始 AI 評分",
        type="primary",
        use_container_width=True,
    )

    return {
        "start_ai": start_ai,
    }


# ==================================================
# 面試完整紀錄
# ==================================================

def render_answer_records(
    title,
    records,
):
    with st.expander(
        f"📖 查看 {title}完整紀錄"
    ):
        if not records:
            st.warning(
                "目前沒有面試紀錄。"
            )
            return

        for i, item in enumerate(
            records,
            start=1,
        ):
            st.markdown(
                f"### 第 {i} 題"
            )

            st.caption(
                f"面向："
                f"{item.get('category', '')} ｜ "
                f"題型："
                f"{item.get('question_type', '')} ｜ "
                f"技能："
                f"{item.get('skill', '')}"
            )

            st.markdown(
                "#### ❓ 主問題"
            )

            st.write(
                item.get(
                    "question",
                    "",
                )
            )

            st.markdown(
                "#### 💬 主回答"
            )

            st.write(
                item.get(
                    "main_answer",
                    "",
                )
            )

            followups = (
                item.get(
                    "followups",
                    [],
                )
                or
                []
            )

            if followups:
                st.markdown(
                    "#### 🔎 AI 動態追問"
                )

                for j, followup in enumerate(
                    followups,
                    start=1,
                ):
                    st.markdown(
                        f"**追問 {j}**"
                    )

                    st.write(
                        followup.get(
                            "question",
                            "",
                        )
                    )

                    st.markdown(
                        "**回答：**"
                    )

                    st.write(
                        followup.get(
                            "answer",
                            "",
                        )
                    )

                    reason = (
                        followup.get(
                            "reason",
                            "",
                        )
                    )

                    if reason:
                        st.caption(
                            f"AI 追問原因："
                            f"{reason}"
                        )

            st.divider()


# ==================================================
# 權重
# ==================================================

def render_weight_summary(
    title,
    weight_row,
    safe_float,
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
            f"{safe_float(weight_row['Weight_Hard_Skills']) * 100:.0f}%",
        )

    with col2:
        st.metric(
            "Soft Skills",
            f"{safe_float(weight_row['Weight_Soft_Skills']) * 100:.0f}%",
        )

    with col3:
        st.metric(
            "Motivation",
            f"{safe_float(weight_row['Weight_Motivation']) * 100:.0f}%",
        )

    with col4:
        st.metric(
            "Culture Fit",
            f"{safe_float(weight_row['Weight_Culture_Fit']) * 100:.0f}%",
        )

    with col5:
        st.metric(
            "Potential",
            f"{safe_float(weight_row['Weight_Potential']) * 100:.0f}%",
        )

    st.caption(
        f"通過門檻："
        f"{safe_float(weight_row['Passing_Score']):.0f} 分"
    )


# ==================================================
# AI 單階段評分
# ==================================================

def render_ai_evaluation(
    title,
    evaluation,
    weighted_score,
    passing_score,
):
    st.subheader(
        title
    )

    score_items = [
        (
            "🛠 Hard Skills",
            "hard_skills",
        ),
        (
            "🤝 Soft Skills",
            "soft_skills",
        ),
        (
            "🔥 Motivation",
            "motivation",
        ),
        (
            "🏢 Culture Fit",
            "culture_fit",
        ),
        (
            "🚀 Potential",
            "potential",
        ),
    ]

    for display_name, key in score_items:
        item = (
            evaluation.get(
                key,
                {},
            )
            or
            {}
        )

        score = int(
            item.get(
                "score",
                0,
            )
        )

        reason = (
            item.get(
                "reason",
                "",
            )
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
                    1.0,
                ),
            )
        )

        if reason:
            st.caption(
                reason
            )

    st.divider()

    # ------------------------------
    # 階段總分
    # ------------------------------

    col1, col2, col3 = (
        st.columns(3)
    )

    with col1:
        st.metric(
            "階段加權分數",
            f"{weighted_score:.1f}",
        )

    with col2:
        st.metric(
            "通過門檻",
            f"{passing_score:.0f}",
        )

    with col3:
        st.metric(
            "模擬結果",
            (
                "✅ 達到門檻"
                if weighted_score
                >= passing_score
                else
                "⚠️ 未達門檻"
            ),
        )

    # ------------------------------
    # 優勢
    # ------------------------------

    st.markdown(
        "### ✅ 優勢"
    )

    strengths = (
        evaluation.get(
            "strengths",
            [],
        )
        or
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

    # ------------------------------
    # 改善
    # ------------------------------

    st.markdown(
        "### ⚠️ 待改善與改善建議"
    )

    improvements = (
        evaluation.get(
            "improvements",
            [],
        )
        or
        []
    )

    if improvements:
        for i, item in enumerate(
            improvements,
            start=1,
        ):
            item = item or {}

            with st.container(
                border=True
            ):
                st.markdown(
                    f"#### 改善重點 {i}"
                )

                st.markdown(
                    "**❌ 目前問題**"
                )

                st.write(
                    item.get(
                        "problem",
                        "",
                    )
                    or
                    "未提供。"
                )

                st.markdown(
                    "**🔍 判斷依據**"
                )

                st.write(
                    item.get(
                        "evidence",
                        "",
                    )
                    or
                    "未提供。"
                )

                st.markdown(
                    "**⚠️ 為什麼重要**"
                )

                st.write(
                    item.get(
                        "why_it_matters",
                        "",
                    )
                    or
                    "未提供。"
                )

                st.markdown(
                    "**💡 建議怎麼改善**"
                )

                st.write(
                    item.get(
                        "how_to_improve",
                        "",
                    )
                    or
                    "未提供。"
                )

    else:
        st.info(
            "AI 目前沒有產生明確的改善項目。"
        )

    # ------------------------------
    # 逐題診斷
    # ------------------------------

    st.markdown(
        "### 🔍 每題回答診斷"
    )

    question_diagnosis = (
        evaluation.get(
            "question_diagnosis",
            [],
        )
        or
        []
    )

    if question_diagnosis:
        for item in question_diagnosis:
            item = item or {}

            question_number = (
                item.get(
                    "question_number",
                    "",
                )
            )

            question = (
                item.get(
                    "question",
                    "",
                )
            )

            completeness = int(
                item.get(
                    "completeness_score",
                    0,
                )
            )

            missing_points = (
                item.get(
                    "missing_points",
                    [],
                )
                or
                []
            )

            possible_followup = (
                item.get(
                    "possible_followup",
                    "",
                )
            )

            with st.expander(
                f"第 {question_number} 題｜"
                f"完整度 {completeness}%"
            ):
                st.markdown(
                    "**題目**"
                )

                st.write(
                    question
                )

                st.markdown(
                    "**回答完整度**"
                )

                st.progress(
                    max(
                        0.0,
                        min(
                            completeness / 100,
                            1.0,
                        ),
                    )
                )

                st.markdown(
                    "**缺少內容**"
                )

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

    # ------------------------------
    # 整體評論
    # ------------------------------

    overall_comment = (
        evaluation.get(
            "overall_comment",
            "",
        )
    )

    if overall_comment:
        st.markdown(
            "### 🧠 AI 整體評論"
        )

        st.write(
            overall_comment
        )

    st.divider()


# ==================================================
# 最終總分
# ==================================================

def render_final_score(
    manager_score,
    hr_score,
    final_score,
    manager_passing,
    hr_passing,
    manager_weight,
    hr_weight,
):
    st.subheader(
        "🎯 最終綜合結果"
    )

    col1, col2, col3 = (
        st.columns(3)
    )

    with col1:
        st.metric(
            "主管面試",
            f"{manager_score:.1f}",
        )

    with col2:
        st.metric(
            "HR 面試",
            f"{hr_score:.1f}",
        )

    with col3:
        st.metric(
            "綜合分數",
            f"{final_score:.1f}",
        )

    if (
        manager_score
        >= manager_passing
        and
        hr_score
        >= hr_passing
    ):
        st.success(
            "✅ 主管與 HR 兩階段皆達到各自設定的模擬門檻。"
        )

    else:
        st.warning(
            "⚠️ 至少有一個面試階段尚未達到"
            "該階段設定的模擬門檻。"
        )

    st.caption(
        "目前綜合分數暫採："
        f"主管 {manager_weight * 100:.0f}% "
        f"+ HR {hr_weight * 100:.0f}%。"
    )

    st.divider()


# ==================================================
# 儲存區
# ==================================================

def render_save_section(
    excel_dir,
    already_saved,
    saved_excel_path,
):
    st.subheader(
        "💾 完成本次面試"
    )

    st.write(
        "按下「💾 完成本次面試」後，系統會："
    )

    st.write(
        "① 儲存完整面試與 AI 評分到 Supabase"
    )

    st.write(
        "② 產生 Excel 評分報告"
    )

    st.write(
        "③ 完成後提供 Excel 下載"
    )

    st.caption(
        f"目前執行環境的 Excel 儲存位置："
        f"{excel_dir}"
    )

    if already_saved:
        st.success(
            "✅ 本次面試已成功儲存。"
        )

        if saved_excel_path:
            st.caption(
                f"Excel：{saved_excel_path}"
            )

        return {
            "save": False,
        }

    save_button = st.button(
        "💾 完成本次面試",
        type="primary",
        use_container_width=True,
    )

    return {
        "save": save_button,
    }


# ==================================================
# 完成頁
# ==================================================

def render_interview_finished_page(
    candidate_name,
    job_name,
    saved_record_id,
    saved_excel_path,
    excel_bytes=None,
    excel_filename=None,
):
    st.title(
        "✅ 本次模擬面試完成"
    )

    st.success(
        "完整面試回答、AI 動態追問與 AI 評分已成功儲存。"
    )

    st.divider()

    col1, col2 = st.columns(2)

    with col1:
        st.write(
            "👤 **面試者**"
        )

        st.write(
            candidate_name
        )

    with col2:
        st.write(
            "💼 **應徵職缺**"
        )

        st.write(
            job_name
        )

    st.divider()

    st.subheader(
        "☁️ Supabase"
    )

    st.success(
        "完整面試資料已儲存至 Supabase。"
    )

    if saved_record_id:
        st.caption(
            f"紀錄 ID："
            f"{saved_record_id}"
        )

    st.divider()

    st.subheader(
        "📊 Excel 評分報告"
    )

    if saved_excel_path:
        st.success(
            "Excel 評分報告已成功產生。"
        )

        st.caption(
            f"系統暫存位置："
            f"{saved_excel_path}"
        )

    if (
        excel_bytes
        and
        excel_filename
    ):
        st.download_button(
            label="📥 下載 Excel 評分報告",
            data=excel_bytes,
            file_name=excel_filename,
            mime=(
                "application/vnd.openxmlformats-"
                "officedocument.spreadsheetml.sheet"
            ),
            type="primary",
            use_container_width=True,
        )

        st.info(
            "如果你目前是在 Streamlit Cloud 使用，"
            "請下載這份 Excel 保存到自己的電腦。"
        )

    else:
        st.warning(
            "目前沒有可以下載的 Excel 資料。"
        )

    st.divider()

    home = st.button(
        "🏠 返回首頁",
        use_container_width=True,
    )

    return {
        "home": home,
    }
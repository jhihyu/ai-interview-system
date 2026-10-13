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
    # 重新面試
    # ------------------------------
    if st.button(
        "重新進行面試"
    ):

        reset_interview()

        st.session_state.page = (
            "home"
        )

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


else:

    st.session_state.page = (
        "home"
    )

    st.rerun()

import os
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
import altair as alt
import pandas as pd
import streamlit as st

# Redirect if not logged in as teacher
if not st.session_state.get("logged_in") or st.session_state.get("role") != "teacher":
    st.rerun()

# Hide sidebar
st.markdown(
    """
    <style>
        [data-testid="stSidebar"],
        [data-testid="collapsedControl"],
        [data-testid="stSidebarCollapsedControl"] {
            display: none !important;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

DB_FILE = "database.xlsx"
QUIZ_SHEET = "Quizzes"
QUESTIONS_SHEET = "Questions"
RESULTS_SHEET = "Results"


def get_current_ist():
    try:
        return pd.Timestamp(datetime.now(ZoneInfo("Asia/Kolkata")).replace(tzinfo=None))
    except ZoneInfoNotFoundError:
        return pd.Timestamp(
            (datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)).replace(
                tzinfo=None
            )
        )


def load_quizzes():
    if not os.path.exists(DB_FILE):
        return pd.DataFrame(
            columns=["quiz_name", "avg_marks", "duration_mins", "scheduled_time"]
        )

    with pd.ExcelFile(DB_FILE) as xls:
        if QUIZ_SHEET not in xls.sheet_names:
            return pd.DataFrame(
                columns=["quiz_name", "avg_marks", "duration_mins", "scheduled_time"]
            )
        df = pd.read_excel(xls, sheet_name=QUIZ_SHEET)

    df["scheduled_time"] = pd.to_datetime(df["scheduled_time"], errors="coerce")
    return df


def load_results():
    if not os.path.exists(DB_FILE):
        return pd.DataFrame(columns=["quiz_name", "student_name", "marks"])

    with pd.ExcelFile(DB_FILE) as xls:
        if RESULTS_SHEET not in xls.sheet_names:
            return pd.DataFrame(columns=["quiz_name", "student_name", "marks"])
        df = pd.read_excel(xls, sheet_name=RESULTS_SHEET)

    if not df.empty and "marks" in df.columns:
        df["marks"] = pd.to_numeric(df["marks"], errors="coerce")
    return df


def delete_quiz_from_db(quiz_name):
    """Deletes the quiz and its associated questions and results from database.xlsx."""
    if not os.path.exists(DB_FILE):
        return

    with pd.ExcelFile(DB_FILE) as xls:
        sheets = {
            name: pd.read_excel(xls, sheet_name=name) for name in xls.sheet_names
        }

    for sheet_name in [QUIZ_SHEET, QUESTIONS_SHEET, RESULTS_SHEET]:
        if sheet_name in sheets and not sheets[sheet_name].empty:
            if "quiz_name" in sheets[sheet_name].columns:
                sheets[sheet_name] = sheets[sheet_name][
                    sheets[sheet_name]["quiz_name"].astype(str) != str(quiz_name)
                ]

    with pd.ExcelWriter(DB_FILE, engine="openpyxl") as writer:
        for name, sheet_df in sheets.items():
            sheet_df.to_excel(writer, sheet_name=name, index=False)


def render_quiz_analytics(quiz_name, results_df, total_marks=None):
    st.divider()
    quiz_results = results_df[results_df["quiz_name"] == quiz_name].dropna(
        subset=["marks"]
    )

    if quiz_results.empty:
        st.info(
            "No student submissions found for this quiz yet. "
            "Once students complete the quiz (saved in the `Results` sheet of `database.xlsx`), "
            "statistics and graphs will appear here."
        )
        return

    scores = quiz_results["marks"]
    count = len(scores)
    mean_val = scores.mean()
    median_val = scores.median()
    std_val = scores.std(ddof=1) if count > 1 else 0.0
    min_val = scores.min()
    max_val = scores.max()
    q1_val = scores.quantile(0.25)
    q3_val = scores.quantile(0.75)
    iqr_val = q3_val - q1_val

    # --- Key Statistics ---
    st.markdown("#### Class Statistics")
    s1, s2, s3, s4 = st.columns(4)
    s1.metric("Mean (Average)", f"{mean_val:.2f}")
    s2.metric("Median", f"{median_val:.2f}")
    s3.metric("Std. Deviation (SD)", f"{std_val:.2f}")
    s4.metric("Total Students", f"{count}")

    s5, s6, s7, s8 = st.columns(4)
    s5.metric("Highest Score", f"{max_val:.2f}")
    s6.metric("Lowest Score", f"{min_val:.2f}")
    s7.metric("IQR (Q3 - Q1)", f"{iqr_val:.2f}")
    if pd.notna(total_marks) and total_marks > 0:
        pass_rate = (scores >= (0.4 * total_marks)).mean() * 100
        s8.metric("Pass Rate (>=40%)", f"{pass_rate:.1f}%")
    else:
        s8.metric("Score Range", f"{max_val - min_val:.2f}")

    # --- Graphs ---
    st.markdown("#### Score Distribution & Spread")
    g1, g2 = st.columns([2, 1])

    with g1:
        hist = (
            alt.Chart(quiz_results)
            .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4, color="#4C78A8")
            .encode(
                x=alt.X("marks:Q", bin=alt.Bin(maxbins=12), title="Marks"),
                y=alt.Y("count():Q", title="Number of Students"),
                tooltip=[
                    alt.Tooltip("marks:Q", bin=alt.Bin(maxbins=12), title="Marks Range"),
                    alt.Tooltip("count():Q", title="Students"),
                ],
            )
        )

        ref_df = pd.DataFrame(
            [
                {"label": f"Mean ({mean_val:.1f})", "value": mean_val},
                {"label": f"Median ({median_val:.1f})", "value": median_val},
            ]
        )
        rules = (
            alt.Chart(ref_df)
            .mark_rule(strokeDash=[5, 5], size=2)
            .encode(
                x="value:Q",
                color=alt.Color(
                    "label:N",
                    scale=alt.Scale(range=["#E45756", "#54A24B"]),
                    legend=alt.Legend(title="Reference", orient="top"),
                ),
                tooltip=["label:N"],
            )
        )

        st.altair_chart(
            (hist + rules).properties(height=280, title="Score Distribution"),
            use_container_width=True,
        )

    with g2:
        box = (
            alt.Chart(quiz_results)
            .mark_boxplot(extent="min-max", size=45, color="#4C78A8")
            .encode(
                y=alt.Y("marks:Q", title="Marks"),
            )
            .properties(height=280, title="Score Spread (Box Plot)")
        )
        st.altair_chart(box, use_container_width=True)

    # --- Top 5 & Lowest 5 Performers ---
    st.markdown("#### Top 5 & Lowest 5 Performers")
    top5 = (
        quiz_results[["student_name", "marks"]]
        .sort_values(by=["marks", "student_name"], ascending=[False, True])
        .head(5)
        .reset_index(drop=True)
    )
    bottom5 = (
        quiz_results[["student_name", "marks"]]
        .sort_values(by=["marks", "student_name"], ascending=[True, True])
        .head(5)
        .reset_index(drop=True)
    )

    p1, p2 = st.columns(2)

    with p1:
        st.markdown("**Top 5 Performers**")
        top_chart = (
            alt.Chart(top5)
            .mark_bar(cornerRadiusEnd=4, color="#54A24B")
            .encode(
                x=alt.X("marks:Q", title="Marks"),
                y=alt.Y("student_name:N", sort="-x", title=None),
                tooltip=["student_name:N", "marks:Q"],
            )
            .properties(height=200)
        )
        st.altair_chart(top_chart, use_container_width=True)
        top5_display = top5.copy()
        top5_display.index = range(1, len(top5_display) + 1)
        top5_display.columns = ["Student", "Marks"]
        st.dataframe(top5_display, use_container_width=True)

    with p2:
        st.markdown("**Lowest 5 Performers**")
        bottom_chart = (
            alt.Chart(bottom5)
            .mark_bar(cornerRadiusEnd=4, color="#E45756")
            .encode(
                x=alt.X("marks:Q", title="Marks"),
                y=alt.Y("student_name:N", sort="x", title=None),
                tooltip=["student_name:N", "marks:Q"],
            )
            .properties(height=200)
        )
        st.altair_chart(bottom_chart, use_container_width=True)
        bottom5_display = bottom5.copy()
        bottom5_display.index = range(1, len(bottom5_display) + 1)
        bottom5_display.columns = ["Student", "Marks"]
        st.dataframe(bottom5_display, use_container_width=True)


# Session state tracking
if "selected_quiz" not in st.session_state:
    st.session_state.selected_quiz = None
if "confirm_delete_quiz" not in st.session_state:
    st.session_state.confirm_delete_quiz = None

# Header bar
col_title, col_create, col_logout = st.columns([5, 2, 1.5])

with col_title:
    st.title("Teacher Dashboard")

with col_create:
    st.write("")
    if st.button("+ Create Quiz", use_container_width=True, type="primary"):
        st.switch_page("create_quiz.py")

with col_logout:
    st.write("")
    if st.button("Logout", use_container_width=True):
        st.session_state.logged_in = False
        st.session_state.role = None
        st.session_state.selected_quiz = None
        st.session_state.confirm_delete_quiz = None
        st.rerun()

st.divider()

# Existing quizzes: Currently in Progress -> To Be Completed -> Completed
st.subheader("Quizzes")
st.caption("Click a quiz to view or hide class statistics, performers, and graphs.")

df = load_quizzes()
results_df = load_results()

if df.empty:
    st.info("No quizzes found in database.xlsx.")
else:
    now = get_current_ist()
    df = df.copy()
    df["duration_clean"] = pd.to_numeric(df["duration_mins"], errors="coerce").fillna(30)
    df["end_time"] = df["scheduled_time"] + pd.to_timedelta(
        df["duration_clean"], unit="m"
    )

    in_progress = df[
        (df["scheduled_time"] <= now) & (df["end_time"] > now)
    ].sort_values("scheduled_time", ascending=True)

    to_be_completed = df[df["scheduled_time"] > now].sort_values(
        "scheduled_time", ascending=True
    )

    completed = df[df["end_time"] <= now].sort_values(
        "scheduled_time", ascending=False
    )

    unscheduled = df[df["scheduled_time"].isna()]

    ordered_quizzes = pd.concat(
        [in_progress, to_be_completed, completed, unscheduled], ignore_index=True
    )

    for idx, row in ordered_quizzes.iterrows():
        quiz_name = str(row["quiz_name"])
        sched_time = row["scheduled_time"]
        end_time = row["end_time"]

        if pd.notna(sched_time) and sched_time <= now < end_time:
            status = "🟢 Currently in Progress"
        elif pd.notna(sched_time) and sched_time > now:
            status = "⏳ To Be Completed"
        elif pd.notna(sched_time):
            status = "✅ Completed"
        else:
            status = "⚪ Unscheduled"

        # Use avg_marks from Quizzes sheet, or compute live from Results sheet
        avg_val = row.get("avg_marks")
        if pd.isna(avg_val) and not results_df.empty:
            q_scores = results_df[results_df["quiz_name"] == quiz_name]["marks"].dropna()
            if not q_scores.empty:
                avg_val = q_scores.mean()

        avg_display = f"{avg_val:.1f}" if pd.notna(avg_val) else "N/A"
        duration_display = (
            f"{int(row['duration_mins'])} mins"
            if pd.notna(row["duration_mins"])
            else "N/A"
        )
        sched_display = (
            sched_time.strftime("%d %b %Y, %I:%M %p")
            if pd.notna(sched_time)
            else "Not scheduled"
        )

        is_open = st.session_state.selected_quiz == quiz_name
        arrow = "▲" if is_open else "▼"

        with st.container(border=True):
            top_left, top_status, top_del = st.columns([3.8, 1.7, 0.9])

            # Pressing the quiz button toggles analytics open/closed
            if top_left.button(
                f"{arrow}  {quiz_name}",
                key=f"quiz_btn_{idx}_{quiz_name}",
                use_container_width=True,
            ):
                st.session_state.selected_quiz = None if is_open else quiz_name
                st.rerun()

            top_status.markdown(f"**{status}**")

            if top_del.button(
                "🗑️ Delete",
                key=f"del_btn_{idx}_{quiz_name}",
                use_container_width=True,
            ):
                st.session_state.confirm_delete_quiz = quiz_name
                st.rerun()

            # Two-step delete confirmation
            if st.session_state.confirm_delete_quiz == quiz_name:
                st.warning(
                    f"Delete **{quiz_name}** along with all its questions and student results?"
                )
                c_yes, c_no = st.columns(2)
                if c_yes.button(
                    "Confirm Delete",
                    key=f"confirm_del_{idx}_{quiz_name}",
                    type="primary",
                    use_container_width=True,
                ):
                    delete_quiz_from_db(quiz_name)
                    if st.session_state.selected_quiz == quiz_name:
                        st.session_state.selected_quiz = None
                    st.session_state.confirm_delete_quiz = None
                    st.rerun()

                if c_no.button(
                    "Cancel",
                    key=f"cancel_del_{idx}_{quiz_name}",
                    use_container_width=True,
                ):
                    st.session_state.confirm_delete_quiz = None
                    st.rerun()

            m1, m2, m3 = st.columns(3)
            m1.metric("Class Average Marks", avg_display)
            m2.metric("Time Given", duration_display)
            m3.metric("Scheduled Time", sched_display)

            if is_open:
                total_marks = row["total_marks"] if "total_marks" in row else None
                render_quiz_analytics(quiz_name, results_df, total_marks=total_marks)

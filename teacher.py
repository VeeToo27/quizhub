import os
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


def load_quizzes():
    if not os.path.exists(DB_FILE):
        return pd.DataFrame(
            columns=["quiz_name", "avg_marks", "duration_mins", "scheduled_time"]
        )

    df = pd.read_excel(DB_FILE, sheet_name=QUIZ_SHEET)
    df["scheduled_time"] = pd.to_datetime(df["scheduled_time"], errors="coerce")
    return df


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
        st.rerun()

st.divider()

# Existing quizzes: Upcoming (soonest first) -> Past (latest to oldest)
st.subheader("Quizzes")

df = load_quizzes()

if df.empty:
    st.info("No quizzes found in database.xlsx.")
else:
    now = pd.Timestamp.now()

    upcoming = df[df["scheduled_time"] >= now].sort_values(
        "scheduled_time", ascending=True
    )
    past = df[df["scheduled_time"] < now].sort_values(
        "scheduled_time", ascending=False
    )
    unscheduled = df[df["scheduled_time"].isna()]
    ordered_quizzes = pd.concat([upcoming, past, unscheduled], ignore_index=True)

    for _, row in ordered_quizzes.iterrows():
        is_upcoming = pd.notna(row["scheduled_time"]) and row["scheduled_time"] >= now
        status = "Upcoming" if is_upcoming else "Completed"

        avg_display = (
            f"{row['avg_marks']:.1f}" if pd.notna(row["avg_marks"]) else "N/A"
        )
        duration_display = (
            f"{int(row['duration_mins'])} mins"
            if pd.notna(row["duration_mins"])
            else "N/A"
        )
        sched_display = (
            row["scheduled_time"].strftime("%d %b %Y, %I:%M %p")
            if pd.notna(row["scheduled_time"])
            else "Not scheduled"
        )

        with st.container(border=True):
            top_left, top_right = st.columns([4, 1])
            top_left.markdown(f"### {row['quiz_name']}")
            top_right.markdown(f"**{status}**")

            m1, m2, m3 = st.columns(3)
            m1.metric("Class Average Marks", avg_display)
            m2.metric("Time Given", duration_display)
            m3.metric("Scheduled Time", sched_display)

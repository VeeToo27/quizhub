import os
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
import pandas as pd
import streamlit as st

# Redirect if not logged in as student
if not st.session_state.get("logged_in") or st.session_state.get("role") != "student":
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


def load_completed_quizzes():
    """Returns a dict of {quiz_name: (marks, total_marks)} from Results sheet."""
    if not os.path.exists(DB_FILE):
        return {}

    with pd.ExcelFile(DB_FILE) as xls:
        if RESULTS_SHEET not in xls.sheet_names:
            return {}
        df = pd.read_excel(xls, sheet_name=RESULTS_SHEET)

    if df.empty or "quiz_name" not in df.columns:
        return {}

    completed = {}
    for _, row in df.iterrows():
        q_name = row.get("quiz_name")
        if pd.isna(q_name):
            continue
        marks = row.get("marks") if "marks" in df.columns else None
        total = row.get("total_marks") if "total_marks" in df.columns else None
        completed[str(q_name)] = (marks, total)
    return completed


def format_countdown(total_seconds):
    total_seconds = max(0, int(total_seconds))
    days, rem = divmod(total_seconds, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, seconds = divmod(rem, 60)
    if days > 0:
        return f"{days}d {hours:02d}h {minutes:02d}m {seconds:02d}s"
    return f"{hours:02d}h {minutes:02d}m {seconds:02d}s"


def format_score(earned, total):
    if pd.isna(earned):
        return None
    earned_str = f"{int(earned)}" if float(earned).is_integer() else f"{float(earned):.1f}"
    if pd.notna(total):
        total_str = f"{int(total)}" if float(total).is_integer() else f"{float(total):.1f}"
        return f"{earned_str} / {total_str}"
    return earned_str


# Header bar
col_title, col_logout = st.columns([6, 1.5])

with col_title:
    st.title("Student Dashboard")

with col_logout:
    st.write("")
    if st.button("Logout", use_container_width=True):
        st.session_state.logged_in = False
        st.session_state.role = None
        st.session_state.pop("active_quiz", None)
        st.rerun()

st.divider()
st.subheader("Quizzes")


# Updates every 1 second so the countdown ticks live and unlocks "Start Quiz" at 0
@st.fragment(run_every="1s")
def render_quiz_list():
    df = load_quizzes()
    completed_map = load_completed_quizzes()

    if df.empty:
        st.info("No quizzes available right now.")
        return

    now = get_current_ist()
    st.caption(f"Current Time (IST): {now.strftime('%d %b %Y, %I:%M:%S %p')}")

    df = df.copy()
    df["duration_clean"] = pd.to_numeric(df["duration_mins"], errors="coerce").fillna(30)
    df["end_time"] = df["scheduled_time"] + pd.to_timedelta(
        df["duration_clean"], unit="m"
    )

    # Order: Live now -> Upcoming (soonest first) -> Past (latest to oldest)
    live = df[
        (df["scheduled_time"] <= now) & (df["end_time"] > now)
    ].sort_values("scheduled_time", ascending=True)

    upcoming = df[df["scheduled_time"] > now].sort_values(
        "scheduled_time", ascending=True
    )

    past = df[df["end_time"] <= now].sort_values("scheduled_time", ascending=False)
    unscheduled = df[df["scheduled_time"].isna()]

    ordered_quizzes = pd.concat([live, upcoming, past, unscheduled], ignore_index=True)

    # Identify the next/soonest upcoming quiz for the live countdown
    next_upcoming_name = upcoming.iloc[0]["quiz_name"] if not upcoming.empty else None

    for idx, row in ordered_quizzes.iterrows():
        quiz_name = str(row["quiz_name"])
        sched_time = row["scheduled_time"]
        end_time = row["end_time"]
        duration_display = f"{int(row['duration_clean'])} mins"
        sched_display = (
            sched_time.strftime("%d %b %Y, %I:%M %p")
            if pd.notna(sched_time)
            else "Not scheduled"
        )

        is_completed = st.session_state.get(f"submitted_{quiz_name}", False) or (
            quiz_name in completed_map
        )
        is_live = pd.notna(sched_time) and sched_time <= now < end_time
        is_upcoming = pd.notna(sched_time) and sched_time > now
        is_next_upcoming = is_upcoming and (quiz_name == next_upcoming_name)

        if is_completed:
            status = "✅ Completed"
        elif is_live:
            status = "🟢 Live Now"
        elif is_upcoming:
            status = "⏳ Upcoming"
        else:
            status = "⚪ Ended"

        with st.container(border=True):
            top_left, top_right = st.columns([4.5, 1.3])
            top_left.markdown(f"### {quiz_name}")
            top_right.markdown(f"**{status}**")

            m1, m2 = st.columns(2)
            m1.metric("Time Given", duration_display)
            m2.metric("Scheduled Time", sched_display)

            if is_completed:
                session_score = st.session_state.get(f"score_{quiz_name}")
                if session_score:
                    score_text = format_score(session_score[0], session_score[1])
                else:
                    db_score = completed_map.get(quiz_name, (None, None))
                    score_text = format_score(db_score[0], db_score[1])

                if score_text:
                    st.success(f"Completed — Your Score: **{score_text}**")
                else:
                    st.success("Completed")

            elif is_live:
                remaining_secs = (end_time - now).total_seconds()
                st.success(
                    f"Quiz is live! Ends in **{format_countdown(remaining_secs)}**"
                )
                if st.button(
                    "Start Quiz",
                    key=f"start_{idx}_{quiz_name}",
                    type="primary",
                    use_container_width=True,
                ):
                    st.session_state.active_quiz = quiz_name
                    st.switch_page("giving_quiz.py")

            elif is_next_upcoming:
                secs_left = (sched_time - now).total_seconds()
                st.info(f"Starts in: **{format_countdown(secs_left)}**")
                st.button(
                    "Start Quiz (Starts when countdown hits 0)",
                    key=f"locked_{idx}_{quiz_name}",
                    disabled=True,
                    use_container_width=True,
                )


render_quiz_list()

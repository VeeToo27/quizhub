import json
import os
from datetime import datetime, timedelta
import pandas as pd
import streamlit as st
from google import genai
from google.genai import types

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


def get_api_key():
    if "GEMINI_API_KEY" in st.secrets:
        return st.secrets["GEMINI_API_KEY"]
    return os.getenv("GEMINI_API_KEY", "")


def generate_mcqs_with_ai(source_text, num_questions, api_key):
    client = genai.Client(api_key=api_key)

    prompt = f"""
    Generate exactly {num_questions} multiple-choice questions (MCQs) strictly based on the text below.
    Return a JSON array of objects, where each object has these exact keys:
    - "question": string
    - "option_a": string
    - "option_b": string
    - "option_c": string
    - "option_d": string
    - "correct_answer": string (must be one of "A", "B", "C", or "D")

    Source Text:
    {source_text}
    """

    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
        ),
    )

    return json.loads(response.text)


def save_quiz_to_excel(quiz_name, duration_mins, scheduled_dt, mcqs):
    new_quiz_row = pd.DataFrame(
        [
            {
                "quiz_name": quiz_name,
                "avg_marks": None,
                "duration_mins": duration_mins,
                "scheduled_time": scheduled_dt,
            }
        ]
    )

    new_questions_df = pd.DataFrame(
        [
            {
                "quiz_name": quiz_name,
                "question_no": i + 1,
                "question": q["question"],
                "option_a": q["option_a"],
                "option_b": q["option_b"],
                "option_c": q["option_c"],
                "option_d": q["option_d"],
                "correct_answer": q["correct_answer"],
            }
            for i, q in enumerate(mcqs)
        ]
    )

    if os.path.exists(DB_FILE):
        with pd.ExcelFile(DB_FILE) as xls:
            sheets = {
                name: pd.read_excel(xls, sheet_name=name) for name in xls.sheet_names
            }
        existing_quizzes = sheets.get(QUIZ_SHEET, pd.DataFrame())
        existing_questions = sheets.get(QUESTIONS_SHEET, pd.DataFrame())
        sheets[QUIZ_SHEET] = pd.concat([existing_quizzes, new_quiz_row], ignore_index=True)
        sheets[QUESTIONS_SHEET] = pd.concat(
            [existing_questions, new_questions_df], ignore_index=True
        )
    else:
        sheets = {
            QUIZ_SHEET: new_quiz_row,
            QUESTIONS_SHEET: new_questions_df,
        }

    with pd.ExcelWriter(DB_FILE, engine="openpyxl") as writer:
        for name, sheet_df in sheets.items():
            sheet_df.to_excel(writer, sheet_name=name, index=False)


# Header bar
col_back, col_title = st.columns([1.2, 6])
with col_back:
    st.write("")
    if st.button("← Back", use_container_width=True):
        st.session_state.pop("generated_mcqs", None)
        st.switch_page("teacher.py")
with col_title:
    st.title("Create Quiz")

st.divider()

# 1. Quiz Details & Schedule
st.subheader("1. Quiz Details")

now = datetime.now()
default_dt = now + timedelta(minutes=15)

quiz_name = st.text_input("Quiz Name", placeholder="e.g., Chapter 3 - Thermodynamics")
duration_mins = st.number_input("Time Given (minutes)", min_value=1, value=30)

c1, c2 = st.columns(2)
sched_date = c1.date_input(
    "Scheduled Date",
    value=default_dt.date(),
    min_value=now.date(),
)
sched_time = c2.time_input(
    "Scheduled Time",
    value=default_dt.time(),
)

st.divider()

# 2. Generate MCQs with AI
st.subheader("2. Generate MCQs Using AI")

uploaded_file = st.file_uploader("Upload a text file (.txt)", type=["txt"])
pasted_text = st.text_area(
    "Or paste study material / text here",
    height=150,
    placeholder="Paste notes, paragraphs, or syllabus content...",
)

source_text = ""
if uploaded_file is not None:
    source_text = uploaded_file.read().decode("utf-8", errors="ignore")
elif pasted_text.strip():
    source_text = pasted_text.strip()

num_mcqs = st.number_input("Number of MCQs to generate", min_value=1, max_value=50, value=5)

if st.button("Generate MCQs with AI", type="primary"):
    api_key = get_api_key()
    if not api_key:
        st.error("Missing GEMINI_API_KEY. Add it to Streamlit Secrets.")
    elif not source_text:
        st.error("Upload a .txt file or paste text first.")
    else:
        with st.spinner("Generating MCQs..."):
            try:
                st.session_state.generated_mcqs = generate_mcqs_with_ai(
                    source_text, int(num_mcqs), api_key
                )
                st.success(f"Generated {len(st.session_state.generated_mcqs)} MCQs.")
            except Exception as e:
                st.error(f"Failed to generate MCQs: {e}")

# 3. Preview & Save Quiz
if st.session_state.get("generated_mcqs"):
    st.divider()
    st.subheader("3. Review Generated Questions")

    mcqs = st.session_state.generated_mcqs
    for idx, q in enumerate(mcqs, start=1):
        with st.container(border=True):
            st.markdown(f"**Q{idx}. {q['question']}**")
            st.write(f"A. {q['option_a']}")
            st.write(f"B. {q['option_b']}")
            st.write(f"C. {q['option_c']}")
            st.write(f"D. {q['option_d']}")
            st.markdown(f"**Correct Answer:** `{q['correct_answer']}`")

    if st.button("Save Quiz to Database", type="primary", use_container_width=True):
        scheduled_dt = datetime.combine(sched_date, sched_time)
        if not quiz_name.strip():
            st.error("Please enter a quiz name.")
        elif scheduled_dt <= datetime.now():
            st.error("Scheduled date and time must be after the current date and time.")
        else:
            save_quiz_to_excel(quiz_name.strip(), int(duration_mins), scheduled_dt, mcqs)
            st.session_state.pop("generated_mcqs", None)
            st.success(f"Quiz '{quiz_name.strip()}' saved!")
            st.switch_page("teacher.py")

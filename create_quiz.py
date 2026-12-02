import io
import os
import random
import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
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

STOPWORDS = {
    "about", "above", "after", "again", "against", "almost", "along", "also",
    "although", "always", "among", "another", "around", "because", "become",
    "before", "being", "below", "between", "both", "cannot", "could", "during",
    "each", "either", "enough", "every", "first", "found", "from", "further",
    "given", "great", "have", "having", "hence", "here", "however", "into",
    "itself", "just", "known", "large", "later", "least", "less", "like",
    "likely", "made", "make", "many", "might", "more", "most", "much", "must",
    "near", "never", "next", "none", "often", "only", "other", "others",
    "over", "part", "perhaps", "place", "quite", "rather", "really", "same",
    "several", "shall", "should", "shown", "since", "small", "some", "sometimes",
    "still", "such", "than", "that", "their", "them", "then", "there", "these",
    "they", "thing", "things", "this", "those", "though", "through", "thus",
    "time", "today", "together", "under", "until", "upon", "used", "using",
    "very", "want", "well", "were", "what", "when", "where", "whether", "which",
    "while", "with", "within", "without", "would", "your",
}


def get_current_ist():
    try:
        return datetime.now(ZoneInfo("Asia/Kolkata")).replace(tzinfo=None)
    except ZoneInfoNotFoundError:
        return (datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)).replace(
            tzinfo=None
        )


def extract_text_from_file(uploaded_file):
    ext = os.path.splitext(uploaded_file.name)[1].lower()
    raw_bytes = uploaded_file.getvalue()

    if ext == ".txt":
        return raw_bytes.decode("utf-8", errors="ignore")

    if ext == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(raw_bytes))
        pages_text = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(pages_text).strip()

    if ext == ".pptx":
        from pptx import Presentation

        prs = Presentation(io.BytesIO(raw_bytes))
        slides_text = []
        for slide in prs.slides:
            for shape in slide.shapes:
                if shape.has_text_frame:
                    slides_text.append(shape.text_frame.text)
                if shape.has_table:
                    for row in shape.table.rows:
                        row_text = " ".join(
                            cell.text.strip() for cell in row.cells if cell.text.strip()
                        )
                        if row_text:
                            slides_text.append(row_text)
        return "\n".join(slides_text).strip()

    if ext in {".png", ".jpg", ".jpeg", ".webp", ".bmp"}:
        from PIL import Image
        import pytesseract

        image = Image.open(io.BytesIO(raw_bytes))
        return pytesseract.image_to_string(image).strip()

    return ""


def generate_mcqs_offline(source_text, num_questions):
    cleaned = re.sub(r"\s+", " ", source_text).strip()
    sentences = [
        s.strip()
        for s in re.split(r"(?<=[.!?])\s+", cleaned)
        if len(s.split()) >= 6
    ]

    if not sentences:
        return []

    all_words = re.findall(r"\b[A-Za-z][A-Za-z-]{3,}\b", cleaned)
    word_pool = []
    seen_lower = set()
    for w in all_words:
        wl = w.lower()
        if wl not in STOPWORDS and wl not in seen_lower:
            seen_lower.add(wl)
            word_pool.append(w)

    number_pool = list(dict.fromkeys(re.findall(r"\b\d+(?:\.\d+)?%?\b", cleaned)))

    random.shuffle(sentences)
    mcqs = []

    for sentence in sentences:
        if len(mcqs) >= num_questions:
            break

        sent_numbers = re.findall(r"\b\d+(?:\.\d+)?%?\b", sentence)
        sent_words = [
            w for w in re.findall(r"\b[A-Za-z][A-Za-z-]{3,}\b", sentence)
            if w.lower() not in STOPWORDS
        ]

        first_word = sentence.split()[0]
        proper_nouns = [w for w in sent_words if w[0].isupper() and w != first_word]
        long_words = sorted(sent_words, key=len, reverse=True)

        target = None
        is_number = False

        if proper_nouns:
            target = random.choice(proper_nouns)
        elif long_words:
            target = random.choice(long_words[:3])
        elif sent_numbers:
            target = random.choice(sent_numbers)
            is_number = True
        else:
            continue

        distractors = []
        if is_number:
            candidates = [n for n in number_pool if n != target]
            random.shuffle(candidates)
            distractors = candidates[:3]
            base_num = re.sub(r"[^\d.]", "", target)
            suffix = "%" if target.endswith("%") else ""
            if base_num:
                val = float(base_num)
                is_int = "." not in base_num
                offsets = [-2, -1, 1, 2, 5, 10]
                random.shuffle(offsets)
                for off in offsets:
                    if len(distractors) >= 3:
                        break
                    cand_val = max(0, val + off)
                    cand_str = (
                        f"{int(cand_val)}{suffix}"
                        if is_int
                        else f"{cand_val:.1f}{suffix}"
                    )
                    if cand_str != target and cand_str not in distractors:
                        distractors.append(cand_str)
        else:
            same_case = [
                w for w in word_pool
                if w.lower() != target.lower() and w[0].isupper() == target[0].isupper()
            ]
            other_case = [
                w for w in word_pool
                if w.lower() != target.lower() and w not in same_case
            ]
            random.shuffle(same_case)
            random.shuffle(other_case)
            distractors = (same_case + other_case)[:3]

        if len(distractors) < 3:
            continue

        question_text = re.sub(
            rf"\b{re.escape(target)}\b", "______", sentence, count=1
        )
        question_text = f"Fill in the blank: {question_text}"

        options = [target] + distractors
        random.shuffle(options)
        letters = ["A", "B", "C", "D"]
        correct_letter = letters[options.index(target)]

        mcqs.append(
            {
                "question": question_text,
                "option_a": options[0],
                "option_b": options[1],
                "option_c": options[2],
                "option_d": options[3],
                "correct_answer": correct_letter,
            }
        )

    return mcqs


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
        sheets[QUIZ_SHEET] = pd.concat(
            [existing_quizzes, new_quiz_row], ignore_index=True
        )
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
        st.session_state.pop("sched_date", None)
        st.session_state.pop("sched_time", None)
        st.switch_page("teacher.py")
with col_title:
    st.title("Create Quiz")

st.divider()

# 1. Quiz Details & Schedule (IST)
st.subheader("1. Quiz Details")

now = get_current_ist()
default_dt = (now + timedelta(minutes=15)).replace(second=0, microsecond=0)

if "sched_date" not in st.session_state or st.session_state.sched_date < now.date():
    st.session_state.sched_date = default_dt.date()
if "sched_time" not in st.session_state:
    st.session_state.sched_time = default_dt.time()

quiz_name = st.text_input("Quiz Name", placeholder="e.g., Chapter 3 - Thermodynamics")
duration_mins = st.number_input("Time Given (minutes)", min_value=1, value=30)

st.caption(f"Current Date & Time (IST): {now.strftime('%d %b %Y, %I:%M %p')}")

c1, c2 = st.columns(2)
sched_date = c1.date_input(
    "Scheduled Date",
    min_value=now.date(),
    key="sched_date",
)
sched_time = c2.time_input(
    "Scheduled Time",
    step=timedelta(minutes=1),
    key="sched_time",
)

scheduled_dt = datetime.combine(sched_date, sched_time)
is_valid_schedule = scheduled_dt > now

if not is_valid_schedule:
    st.error(
        f"Scheduled date and time must be after the current time ({now.strftime('%d %b %Y, %I:%M %p')} IST)."
    )

st.divider()

# 2. Upload File or Paste Text
st.subheader("2. Generate MCQs from File or Text")

uploaded_file = st.file_uploader(
    "Upload a file (PDF, PPTX, TXT, or Image)",
    type=["pdf", "pptx", "txt", "png", "jpg", "jpeg", "webp", "bmp"],
)
pasted_text = st.text_area(
    "Or paste study material / text here",
    height=150,
    placeholder="Paste notes, paragraphs, or syllabus content...",
)

source_text = ""
if uploaded_file is not None:
    try:
        with st.spinner(f"Extracting text from {uploaded_file.name}..."):
            source_text = extract_text_from_file(uploaded_file)
        if source_text:
            with st.expander("Preview Extracted Text"):
                st.text(source_text[:3000])
        else:
            st.warning("No readable text found in the uploaded file.")
    except Exception as e:
        st.error(f"Failed to extract text: {e}")
elif pasted_text.strip():
    source_text = pasted_text.strip()

num_mcqs = st.number_input(
    "Number of MCQs to generate", min_value=1, max_value=50, value=5
)

if st.button("Generate MCQs", type="primary"):
    if not source_text:
        st.error("Upload a supported file or paste text first.")
    else:
        mcqs = generate_mcqs_offline(source_text, int(num_mcqs))
        if not mcqs:
            st.error(
                "Not enough sentences or keywords in the extracted text. Provide more content."
            )
        else:
            st.session_state.generated_mcqs = mcqs
            if len(mcqs) < int(num_mcqs):
                st.warning(
                    f"Generated {len(mcqs)} MCQs (not enough unique sentences for {int(num_mcqs)})."
                )
            else:
                st.success(f"Generated {len(mcqs)} MCQs.")

# 3. Review, Edit & Save Quiz
if st.session_state.get("generated_mcqs"):
    st.divider()
    st.subheader("3. Review & Edit Questions")

    edited_mcqs = []
    for idx, q in enumerate(st.session_state.generated_mcqs):
        with st.container(border=True):
            q_text = st.text_input(
                f"Question {idx + 1}", value=q["question"], key=f"q_{idx}"
            )
            opt_col1, opt_col2 = st.columns(2)
            opt_a = opt_col1.text_input("Option A", value=q["option_a"], key=f"a_{idx}")
            opt_b = opt_col2.text_input("Option B", value=q["option_b"], key=f"b_{idx}")
            opt_c = opt_col1.text_input("Option C", value=q["option_c"], key=f"c_{idx}")
            opt_d = opt_col2.text_input("Option D", value=q["option_d"], key=f"d_{idx}")

            letters = ["A", "B", "C", "D"]
            correct = st.selectbox(
                "Correct Answer",
                letters,
                index=letters.index(q["correct_answer"]),
                key=f"ans_{idx}",
            )

            edited_mcqs.append(
                {
                    "question": q_text,
                    "option_a": opt_a,
                    "option_b": opt_b,
                    "option_c": opt_c,
                    "option_d": opt_d,
                    "correct_answer": correct,
                }
            )

    if st.button(
        "Save Quiz to Database",
        type="primary",
        use_container_width=True,
        disabled=not is_valid_schedule,
    ):
        current_ist = get_current_ist()
        if not quiz_name.strip():
            st.error("Please enter a quiz name.")
        elif scheduled_dt <= current_ist:
            st.error(
                f"Scheduled date and time must be after {current_ist.strftime('%d %b %Y, %I:%M %p')} IST."
            )
        else:
            save_quiz_to_excel(
                quiz_name.strip(), int(duration_mins), scheduled_dt, edited_mcqs
            )
            st.session_state.pop("generated_mcqs", None)
            st.session_state.pop("sched_date", None)
            st.session_state.pop("sched_time", None)
            st.success(f"Quiz '{quiz_name.strip()}' saved!")
            st.switch_page("teacher.py")

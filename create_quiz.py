import io
import json
import os
import random
import re
import uuid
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

QUESTION_TYPES = [
    "Multiple Choice (MCQ)",
    "Checkboxes (Multi-Select)",
    "Dropdown",
    "Fill in the Blank / Short Answer",
    "Paragraph",
    "Linear Scale",
    "Rating",
    "Date",
    "Time",
]

OPTION_BASED_TYPES = {
    "Multiple Choice (MCQ)",
    "Checkboxes (Multi-Select)",
    "Dropdown",
}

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


def make_empty_question(q_type="Multiple Choice (MCQ)"):
    return {
        "uid": uuid.uuid4().hex[:8],
        "type": q_type,
        "question": "",
        "options": ["Option 1", "Option 2", "Option 3", "Option 4"],
        "correct_answer": "",
        "correct_answers": [],
        "scale_min": 1,
        "scale_max": 5,
        "scale_min_label": "",
        "scale_max_label": "",
        "rating_max": 5,
        "rating_icon": "Star ⭐",
        "points": 1 if q_type in OPTION_BASED_TYPES | {"Fill in the Blank / Short Answer"} else 0,
        "required": True,
    }


def extract_text_from_file(uploaded_file):
    ext = os.path.splitext(uploaded_file.name)[1].lower()
    raw_bytes = uploaded_file.getvalue()

    if ext == ".txt":
        return raw_bytes.decode("utf-8", errors="ignore")

    if ext == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(raw_bytes))
        return "\n".join(page.extract_text() or "" for page in reader.pages).strip()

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
    word_pool, seen_lower = [], set()
    for w in all_words:
        wl = w.lower()
        if wl not in STOPWORDS and wl not in seen_lower:
            seen_lower.add(wl)
            word_pool.append(w)

    number_pool = list(dict.fromkeys(re.findall(r"\b\d+(?:\.\d+)?%?\b", cleaned)))
    random.shuffle(sentences)
    generated = []

    for sentence in sentences:
        if len(generated) >= num_questions:
            break

        sent_numbers = re.findall(r"\b\d+(?:\.\d+)?%?\b", sentence)
        sent_words = [
            w for w in re.findall(r"\b[A-Za-z][A-Za-z-]{3,}\b", sentence)
            if w.lower() not in STOPWORDS
        ]

        first_word = sentence.split()[0]
        proper_nouns = [w for w in sent_words if w[0].isupper() and w != first_word]
        long_words = sorted(sent_words, key=len, reverse=True)

        target, is_number = None, False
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
        options = [target] + distractors
        random.shuffle(options)

        q_obj = make_empty_question("Multiple Choice (MCQ)")
        q_obj["question"] = f"Fill in the blank: {question_text}"
        q_obj["options"] = options
        q_obj["correct_answer"] = target
        generated.append(q_obj)

    return generated


def save_quiz_to_excel(quiz_name, duration_mins, scheduled_dt, questions):
    total_marks = sum(int(q.get("points", 0)) for q in questions)

    new_quiz_row = pd.DataFrame(
        [
            {
                "quiz_name": quiz_name,
                "avg_marks": None,
                "total_marks": total_marks,
                "duration_mins": duration_mins,
                "scheduled_time": scheduled_dt,
            }
        ]
    )

    question_rows = []
    for idx, q in enumerate(questions, start=1):
        q_type = q["type"]
        if q_type in OPTION_BASED_TYPES:
            clean_opts = [o.strip() for o in q["options"] if o.strip()]
            options_payload = json.dumps(clean_opts)
            if q_type == "Checkboxes (Multi-Select)":
                correct_payload = json.dumps(q.get("correct_answers", []))
            else:
                correct_payload = q.get("correct_answer", "")
        elif q_type == "Linear Scale":
            options_payload = json.dumps(
                {
                    "min": q["scale_min"],
                    "max": q["scale_max"],
                    "min_label": q["scale_min_label"],
                    "max_label": q["scale_max_label"],
                }
            )
            correct_payload = ""
        elif q_type == "Rating":
            options_payload = json.dumps(
                {
                    "max": q["rating_max"],
                    "icon": q["rating_icon"],
                }
            )
            correct_payload = ""
        else:
            options_payload = ""
            correct_payload = q.get("correct_answer", "")

        question_rows.append(
            {
                "quiz_name": quiz_name,
                "question_no": idx,
                "question_type": q_type,
                "question": q["question"].strip(),
                "options": options_payload,
                "correct_answer": correct_payload,
                "points": int(q.get("points", 0)),
                "required": bool(q.get("required", True)),
            }
        )

    new_questions_df = pd.DataFrame(question_rows)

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


# Initialize session state
if "quiz_questions" not in st.session_state:
    st.session_state.quiz_questions = []

# Header bar
col_back, col_title = st.columns([1.2, 6])
with col_back:
    st.write("")
    if st.button("← Back", use_container_width=True):
        st.session_state.pop("quiz_questions", None)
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

# 2. Optional: Auto-Generate MCQs from File or Text
with st.expander("2. Auto-Generate MCQs from File or Text (Optional)", expanded=False):
    uploaded_file = st.file_uploader(
        "Upload a file (PDF, PPTX, TXT, or Image)",
        type=["pdf", "pptx", "txt", "png", "jpg", "jpeg", "webp", "bmp"],
    )
    pasted_text = st.text_area(
        "Or paste study material / text here",
        height=130,
        placeholder="Paste notes, paragraphs, or syllabus content...",
    )

    source_text = ""
    if uploaded_file is not None:
        try:
            with st.spinner(f"Extracting text from {uploaded_file.name}..."):
                source_text = extract_text_from_file(uploaded_file)
            if not source_text:
                st.warning("No readable text found in the uploaded file.")
        except Exception as e:
            st.error(f"Failed to extract text: {e}")
    elif pasted_text.strip():
        source_text = pasted_text.strip()

    num_mcqs = st.number_input(
        "Number of MCQs to generate", min_value=1, max_value=50, value=5
    )

    if st.button("Generate & Add MCQs", type="primary"):
        if not source_text:
            st.error("Upload a supported file or paste text first.")
        else:
            mcqs = generate_mcqs_offline(source_text, int(num_mcqs))
            if not mcqs:
                st.error("Not enough sentences or keywords in the text.")
            else:
                st.session_state.quiz_questions.extend(mcqs)
                st.success(f"Added {len(mcqs)} generated MCQs to your quiz.")
                st.rerun()

st.divider()

# 3. Google Forms-Style Question Builder
st.subheader(f"3. Questions ({len(st.session_state.quiz_questions)})")

add_col1, add_col2 = st.columns([3, 1.5])
new_q_type = add_col1.selectbox(
    "Question Type", QUESTION_TYPES, label_visibility="collapsed"
)
if add_col2.button("+ Add Question", use_container_width=True, type="primary"):
    st.session_state.quiz_questions.append(make_empty_question(new_q_type))
    st.rerun()

if not st.session_state.quiz_questions:
    st.info("No questions yet. Click '+ Add Question' or auto-generate MCQs above.")

for idx, q in enumerate(st.session_state.quiz_questions):
    uid = q["uid"]

    with st.container(border=True):
        # Card header: number, type selector, move up/down, duplicate, delete
        h1, h2, h3, h4, h5, h6 = st.columns([1.2, 3.2, 0.7, 0.7, 0.7, 0.7])
        h1.markdown(f"#### Q{idx + 1}")

        selected_type = h2.selectbox(
            "Type",
            QUESTION_TYPES,
            index=QUESTION_TYPES.index(q["type"]),
            key=f"type_{uid}",
            label_visibility="collapsed",
        )
        q["type"] = selected_type

        if h3.button("↑", key=f"up_{uid}", disabled=(idx == 0), help="Move Up"):
            qs = st.session_state.quiz_questions
            qs[idx - 1], qs[idx] = qs[idx], qs[idx - 1]
            st.rerun()

        if h4.button(
            "↓",
            key=f"down_{uid}",
            disabled=(idx == len(st.session_state.quiz_questions) - 1),
            help="Move Down",
        ):
            qs = st.session_state.quiz_questions
            qs[idx + 1], qs[idx] = qs[idx], qs[idx + 1]
            st.rerun()

        if h5.button("⧉", key=f"dup_{uid}", help="Duplicate"):
            dup = json.loads(json.dumps(q))
            dup["uid"] = uuid.uuid4().hex[:8]
            st.session_state.quiz_questions.insert(idx + 1, dup)
            st.rerun()

        if h6.button("✕", key=f"del_{uid}", help="Remove Question"):
            st.session_state.quiz_questions.pop(idx)
            st.rerun()

        # Question prompt
        q["question"] = st.text_input(
            "Question",
            value=q["question"],
            placeholder="Enter your question here...",
            key=f"qtext_{uid}",
        )

        # Type-specific controls
        if selected_type in OPTION_BASED_TYPES:
            st.caption("Options")
            updated_options = []
            for o_idx, opt_val in enumerate(q["options"]):
                oc1, oc2 = st.columns([6, 0.8])
                val = oc1.text_input(
                    f"Option {o_idx + 1}",
                    value=opt_val,
                    key=f"opt_{uid}_{o_idx}",
                    label_visibility="collapsed",
                    placeholder=f"Option {o_idx + 1}",
                )
                updated_options.append(val)
                if len(q["options"]) > 2 and oc2.button(
                    "✕", key=f"delopt_{uid}_{o_idx}", help="Remove option"
                ):
                    q["options"].pop(o_idx)
                    st.rerun()

            q["options"] = updated_options

            if st.button("+ Add Option", key=f"addopt_{uid}"):
                q["options"].append(f"Option {len(q['options']) + 1}")
                st.rerun()

            valid_opts = [o for o in q["options"] if o.strip()]
            if valid_opts:
                if selected_type == "Checkboxes (Multi-Select)":
                    default_multi = [
                        a for a in q.get("correct_answers", []) if a in valid_opts
                    ]
                    q["correct_answers"] = st.multiselect(
                        "Correct Answer(s)",
                        valid_opts,
                        default=default_multi,
                        key=f"ans_multi_{uid}",
                    )
                else:
                    ans_choices = ["(No answer key)"] + valid_opts
                    curr_ans = q.get("correct_answer", "")
                    ans_index = ans_choices.index(curr_ans) if curr_ans in ans_choices else 0
                    chosen = st.selectbox(
                        "Correct Answer",
                        ans_choices,
                        index=ans_index,
                        key=f"ans_single_{uid}",
                    )
                    q["correct_answer"] = "" if chosen == "(No answer key)" else chosen

        elif selected_type == "Fill in the Blank / Short Answer":
            q["correct_answer"] = st.text_input(
                "Correct Answer (for auto-grading, optional)",
                value=q.get("correct_answer", ""),
                placeholder="Exact expected answer...",
                key=f"short_ans_{uid}",
            )

        elif selected_type == "Paragraph":
            q["correct_answer"] = st.text_area(
                "Reference Answer / Grading Key (optional)",
                value=q.get("correct_answer", ""),
                height=80,
                placeholder="Optional model answer for teacher review...",
                key=f"para_ans_{uid}",
            )

        elif selected_type == "Linear Scale":
            sc1, sc2 = st.columns(2)
            q["scale_min"] = sc1.selectbox(
                "From",
                [0, 1],
                index=[0, 1].index(q.get("scale_min", 1)),
                key=f"smin_{uid}",
            )
            q["scale_max"] = sc2.selectbox(
                "To",
                list(range(2, 11)),
                index=list(range(2, 11)).index(q.get("scale_max", 5)),
                key=f"smax_{uid}",
            )
            sl1, sl2 = st.columns(2)
            q["scale_min_label"] = sl1.text_input(
                "Low label (optional)",
                value=q.get("scale_min_label", ""),
                placeholder="e.g., Strongly Disagree",
                key=f"sminl_{uid}",
            )
            q["scale_max_label"] = sl2.text_input(
                "High label (optional)",
                value=q.get("scale_max_label", ""),
                placeholder="e.g., Strongly Agree",
                key=f"smaxl_{uid}",
            )

        elif selected_type == "Rating":
            rc1, rc2 = st.columns(2)
            q["rating_max"] = rc1.selectbox(
                "Max Rating",
                list(range(3, 11)),
                index=list(range(3, 11)).index(q.get("rating_max", 5)),
                key=f"rmax_{uid}",
            )
            icons = ["Star ⭐", "Heart ❤️", "Thumbs Up 👍"]
            q["rating_icon"] = rc2.selectbox(
                "Icon Style",
                icons,
                index=icons.index(q.get("rating_icon", "Star ⭐")),
                key=f"ricon_{uid}",
            )

        elif selected_type == "Date":
            st.caption("Students will pick a calendar date.")
            q["correct_answer"] = st.text_input(
                "Expected Date (optional, YYYY-MM-DD)",
                value=q.get("correct_answer", ""),
                key=f"date_ans_{uid}",
            )

        elif selected_type == "Time":
            st.caption("Students will pick a time (HH:MM).")
            q["correct_answer"] = st.text_input(
                "Expected Time (optional, HH:MM)",
                value=q.get("correct_answer", ""),
                key=f"time_ans_{uid}",
            )

        # Card footer: points & required toggle
        f1, f2 = st.columns([1.5, 4])
        q["points"] = f1.number_input(
            "Points",
            min_value=0,
            max_value=100,
            value=int(q.get("points", 0)),
            key=f"pts_{uid}",
        )
        f2.write("")
        q["required"] = f2.toggle(
            "Required",
            value=bool(q.get("required", True)),
            key=f"req_{uid}",
        )

# 4. Save Quiz
st.divider()
total_marks = sum(int(q.get("points", 0)) for q in st.session_state.quiz_questions)
st.caption(
    f"Total Questions: {len(st.session_state.quiz_questions)}  |  Total Points: {total_marks}"
)

if st.button(
    "Save Quiz to Database",
    type="primary",
    use_container_width=True,
    disabled=(not is_valid_schedule or len(st.session_state.quiz_questions) == 0),
):
    current_ist = get_current_ist()
    empty_questions = [
        i + 1
        for i, q in enumerate(st.session_state.quiz_questions)
        if not q["question"].strip()
    ]

    if not quiz_name.strip():
        st.error("Please enter a quiz name.")
    elif scheduled_dt <= current_ist:
        st.error(
            f"Scheduled date and time must be after {current_ist.strftime('%d %b %Y, %I:%M %p')} IST."
        )
    elif empty_questions:
        st.error(f"Question(s) {empty_questions} have empty question text.")
    else:
        save_quiz_to_excel(
            quiz_name.strip(),
            int(duration_mins),
            scheduled_dt,
            st.session_state.quiz_questions,
        )
        st.session_state.pop("quiz_questions", None)
        st.session_state.pop("sched_date", None)
        st.session_state.pop("sched_time", None)
        st.success(f"Quiz '{quiz_name.strip()}' saved!")
        st.switch_page("teacher.py")

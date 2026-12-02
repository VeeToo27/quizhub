import json
import os
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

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


def format_countdown(total_seconds):
    total_seconds = max(0, int(total_seconds))
    hours, rem = divmod(total_seconds, 3600)
    minutes, seconds = divmod(rem, 60)
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    return f"{minutes:02d}:{seconds:02d}"


def load_quiz_data(quiz_name):
    if not os.path.exists(DB_FILE):
        return None, pd.DataFrame()

    with pd.ExcelFile(DB_FILE) as xls:
        if QUIZ_SHEET not in xls.sheet_names:
            return None, pd.DataFrame()
        quizzes_df = pd.read_excel(xls, sheet_name=QUIZ_SHEET)
        questions_df = (
            pd.read_excel(xls, sheet_name=QUESTIONS_SHEET)
            if QUESTIONS_SHEET in xls.sheet_names
            else pd.DataFrame()
        )

    quizzes_df["scheduled_time"] = pd.to_datetime(
        quizzes_df["scheduled_time"], errors="coerce"
    )
    quiz_match = quizzes_df[quizzes_df["quiz_name"] == quiz_name]
    if quiz_match.empty:
        return None, pd.DataFrame()

    quiz_row = quiz_match.iloc[0]

    if not questions_df.empty and "quiz_name" in questions_df.columns:
        q_df = questions_df[questions_df["quiz_name"] == quiz_name].copy()
        if "question_no" in q_df.columns:
            q_df = q_df.sort_values("question_no").reset_index(drop=True)
    else:
        q_df = pd.DataFrame()

    return quiz_row, q_df


def parse_question_row(row):
    """Supports both the Google Forms schema and legacy option_a..option_d schema."""
    if "question_type" in row and pd.notna(row["question_type"]):
        q_type = str(row["question_type"])
        raw_opts = row.get("options", "")
        opts = []
        if pd.notna(raw_opts) and str(raw_opts).strip():
            try:
                opts = json.loads(str(raw_opts))
            except Exception:
                opts = []
        return {
            "question_no": int(row.get("question_no", 1)),
            "type": q_type,
            "question": str(row.get("question", "")),
            "options": opts,
            "correct_answer": ""
            if pd.isna(row.get("correct_answer"))
            else str(row.get("correct_answer")),
            "points": int(row.get("points", 1))
            if pd.notna(row.get("points"))
            else 1,
            "required": bool(row.get("required", True))
            if pd.notna(row.get("required"))
            else True,
        }

    # Legacy MCQ schema fallback
    opts_map = {
        "A": str(row.get("option_a", "")),
        "B": str(row.get("option_b", "")),
        "C": str(row.get("option_c", "")),
        "D": str(row.get("option_d", "")),
    }
    raw_corr = str(row.get("correct_answer", "")).strip()
    correct_val = opts_map.get(raw_corr, raw_corr)
    return {
        "question_no": int(row.get("question_no", 1)),
        "type": "Multiple Choice (MCQ)",
        "question": str(row.get("question", "")),
        "options": [v for v in opts_map.values() if v],
        "correct_answer": correct_val,
        "points": 1,
        "required": True,
    }


def grade_and_save_submission(quiz_name, student_name, parsed_questions):
    earned_marks = 0
    total_marks = 0

    for q in parsed_questions:
        q_no = q["question_no"]
        q_type = q["type"]
        pts = q["points"]
        corr = q["correct_answer"]
        total_marks += pts
        ans = st.session_state.get(f"q_ans_{quiz_name}_{q_no}")

        if pts <= 0 or ans is None:
            continue

        if q_type in {"Multiple Choice (MCQ)", "Dropdown"}:
            if corr and str(ans).strip() == corr.strip():
                earned_marks += pts
        elif q_type == "Checkboxes (Multi-Select)":
            try:
                expected_set = set(json.loads(corr)) if corr else set()
            except Exception:
                expected_set = set()
            if expected_set and set(ans) == expected_set:
                earned_marks += pts
        elif q_type == "Fill in the Blank / Short Answer":
            if corr and str(ans).strip().lower() == corr.strip().lower():
                earned_marks += pts
        elif q_type == "Date":
            if corr and str(ans).strip() == corr.strip():
                earned_marks += pts
        elif q_type == "Time":
            if corr and ans.strftime("%H:%M") == corr.strip():
                earned_marks += pts

    clean_name = student_name.strip() if student_name and student_name.strip() else "Student"
    new_result = pd.DataFrame(
        [
            {
                "quiz_name": quiz_name,
                "student_name": clean_name,
                "marks": earned_marks,
                "total_marks": total_marks,
                "submitted_at": get_current_ist().to_pydatetime(),
            }
        ]
    )

    if os.path.exists(DB_FILE):
        with pd.ExcelFile(DB_FILE) as xls:
            sheets = {
                name: pd.read_excel(xls, sheet_name=name) for name in xls.sheet_names
            }
    else:
        sheets = {}

    existing_results = sheets.get(RESULTS_SHEET, pd.DataFrame())
    updated_results = pd.concat([existing_results, new_result], ignore_index=True)
    sheets[RESULTS_SHEET] = updated_results

    # Update class average marks in Quizzes sheet
    if QUIZ_SHEET in sheets and not sheets[QUIZ_SHEET].empty:
        q_scores = pd.to_numeric(
            updated_results[updated_results["quiz_name"] == quiz_name]["marks"],
            errors="coerce",
        ).dropna()
        if not q_scores.empty:
            sheets[QUIZ_SHEET].loc[
                sheets[QUIZ_SHEET]["quiz_name"] == quiz_name, "avg_marks"
            ] = round(float(q_scores.mean()), 2)

    with pd.ExcelWriter(DB_FILE, engine="openpyxl") as writer:
        for name, sheet_df in sheets.items():
            sheet_df.to_excel(writer, sheet_name=name, index=False)

    return earned_marks, total_marks


def render_proctoring_monitor():
    """Client-side AI proctor: COCO-SSD object detection + MediaPipe eye tracking."""
    proctor_html = """
    <!DOCTYPE html>
    <html>
    <head>
      <style>
        body {
          margin: 0;
          font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
          background: #0f172a;
          color: #f8fafc;
        }
        .wrap {
          display: flex;
          gap: 14px;
          padding: 12px;
          border-radius: 10px;
          border: 1px solid #334155;
          background: #0f172a;
        }
        .video-box {
          position: relative;
          width: 320px;
          height: 240px;
          flex-shrink: 0;
          border-radius: 8px;
          overflow: hidden;
          background: #000;
          border: 2px solid #334155;
        }
        .video-box.alert {
          border-color: #ef4444;
          box-shadow: 0 0 12px rgba(239, 68, 68, 0.7);
        }
        video, canvas {
          position: absolute;
          top: 0;
          left: 0;
          width: 320px;
          height: 240px;
          object-fit: cover;
        }
        .panel {
          flex: 1;
          display: flex;
          flex-direction: column;
          gap: 8px;
          min-width: 0;
        }
        .header {
          display: flex;
          justify-content: space-between;
          align-items: center;
          font-weight: 700;
          font-size: 14px;
        }
        .badges {
          display: flex;
          flex-wrap: wrap;
          gap: 6px;
        }
        .badge {
          font-size: 11px;
          padding: 3px 8px;
          border-radius: 999px;
          background: #1e293b;
          border: 1px solid #475569;
        }
        .badge.ok { border-color: #22c55e; color: #86efac; }
        .badge.warn { border-color: #ef4444; color: #fca5a5; background: #450a0a; }
        .banner {
          padding: 8px 10px;
          border-radius: 6px;
          font-size: 13px;
          font-weight: 600;
          background: #14532d;
          color: #bbf7d0;
          border: 1px solid #22c55e;
        }
        .banner.danger {
          background: #7f1d1d;
          color: #fecaca;
          border-color: #ef4444;
        }
        .log {
          flex: 1;
          max-height: 115px;
          overflow-y: auto;
          background: #020617;
          border: 1px solid #1e293b;
          border-radius: 6px;
          padding: 6px 8px;
          font-size: 11.5px;
          line-height: 1.5;
          color: #cbd5e1;
        }
        .log-item { color: #fca5a5; }
      </style>
    </head>
    <body>
      <div class="wrap">
        <div class="video-box" id="videoBox">
          <video id="webcam" autoplay playsinline muted></video>
          <canvas id="overlay" width="320" height="240"></canvas>
        </div>
        <div class="panel">
          <div class="header">
            <span>AI Exam Proctoring Active</span>
            <span id="warnCount" class="badge">Warnings: 0</span>
          </div>
          <div class="badges">
            <span id="camBadge" class="badge">Camera: Starting...</span>
            <span id="objBadge" class="badge">Object AI: Loading...</span>
            <span id="eyeBadge" class="badge">Eye Tracking: Loading...</span>
          </div>
          <div id="statusBanner" class="banner">Initializing proctoring models...</div>
          <div id="warningLog" class="log">Monitoring log will appear here...</div>
        </div>
      </div>

      <script src="https://cdn.jsdelivr.net/npm/@tensorflow/tfjs@4.20.0/dist/tf.min.js"></script>
      <script src="https://cdn.jsdelivr.net/npm/@tensorflow-models/coco-ssd@2.2.3/dist/coco-ssd.min.js"></script>
      <script type="module">
        import {
          FaceLandmarker,
          FilesetResolver
        } from "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.14";

        const video = document.getElementById("webcam");
        const canvas = document.getElementById("overlay");
        const ctx = canvas.getContext("2d");
        const videoBox = document.getElementById("videoBox");
        const camBadge = document.getElementById("camBadge");
        const objBadge = document.getElementById("objBadge");
        const eyeBadge = document.getElementById("eyeBadge");
        const warnCountEl = document.getElementById("warnCount");
        const statusBanner = document.getElementById("statusBanner");
        const warningLog = document.getElementById("warningLog");

        const PROHIBITED = new Set(["cell phone", "laptop", "tv", "remote", "keyboard"]);
        let cocoModel = null;
        let faceLandmarker = null;
        let warnings = 0;
        let lookAwayStreak = 0;
        let lastLogMap = {};

        function addWarning(code, message) {
          const now = Date.now();
          if (lastLogMap[code] && now - lastLogMap[code] < 4000) return;
          lastLogMap[code] = now;

          warnings += 1;
          warnCountEl.textContent = "Warnings: " + warnings;
          warnCountEl.className = "badge warn";

          const timeStr = new Date().toLocaleTimeString();
          if (warnings === 1) warningLog.innerHTML = "";
          const div = document.createElement("div");
          div.className = "log-item";
          div.textContent = "[" + timeStr + "] " + message;
          warningLog.prepend(div);
        }

        function setAlertState(alerts) {
          if (alerts.length > 0) {
            videoBox.classList.add("alert");
            statusBanner.className = "banner danger";
            statusBanner.textContent = "WARNING: " + alerts.join(" | ");
          } else {
            videoBox.classList.remove("alert");
            statusBanner.className = "banner";
            statusBanner.textContent = "Proctoring OK — Eyes on screen, no devices detected.";
          }
        }

        // Tab switch / window focus loss warning
        document.addEventListener("visibilitychange", () => {
          if (document.hidden) {
            addWarning("tab", "Tab switch detected! Stay on the exam tab.");
          }
        });

        async function initCamera() {
          try {
            const stream = await navigator.mediaDevices.getUserMedia({
              video: { width: 320, height: 240, facingMode: "user" },
              audio: false
            });
            video.srcObject = stream;
            await video.play();
            camBadge.textContent = "Camera: On";
            camBadge.className = "badge ok";
            return true;
          } catch (err) {
            camBadge.textContent = "Camera: Blocked";
            camBadge.className = "badge warn";
            setAlertState(["Camera permission denied. Enable camera for proctoring."]);
            return false;
          }
        }

        async function initModels() {
          try {
            cocoModel = await window.cocoSsd.load({ base: "lite_mobilenet_v2" });
            objBadge.textContent = "Object AI: Active";
            objBadge.className = "badge ok";
          } catch (e) {
            objBadge.textContent = "Object AI: Failed";
            objBadge.className = "badge warn";
          }

          try {
            const vision = await FilesetResolver.forVisionTasks(
              "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.14/wasm"
            );
            faceLandmarker = await FaceLandmarker.createFromOptions(vision, {
              baseOptions: {
                modelAssetPath:
                  "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task",
                delegate: "GPU"
              },
              outputFaceBlendshapes: true,
              runningMode: "VIDEO",
              numFaces: 2
            });
            eyeBadge.textContent = "Eye Tracking: Active";
            eyeBadge.className = "badge ok";
          } catch (e) {
            eyeBadge.textContent = "Eye Tracking: Failed";
            eyeBadge.className = "badge warn";
          }
        }

        async function monitorLoop() {
          if (video.readyState < 2) {
            setTimeout(monitorLoop, 400);
            return;
          }

          ctx.clearRect(0, 0, canvas.width, canvas.height);
          const activeAlerts = [];

          // 1. Object Detection (smartphones, electronic devices)
          if (cocoModel) {
            try {
              const preds = await cocoModel.detect(video);
              for (const p of preds) {
                if (PROHIBITED.has(p.class) && p.score >= 0.45) {
                  const [x, y, w, h] = p.bbox;
                  ctx.strokeStyle = "#ef4444";
                  ctx.lineWidth = 2.5;
                  ctx.strokeRect(x, y, w, h);
                  ctx.fillStyle = "#ef4444";
                  ctx.font = "bold 12px sans-serif";
                  ctx.fillText(p.class + " " + Math.round(p.score * 100) + "%", x + 4, Math.max(14, y - 4));

                  const msg = "Electronic device detected (" + p.class + ")!";
                  activeAlerts.push(msg);
                  addWarning("obj_" + p.class, msg);
                }
              }
            } catch (e) {}
          }

          // 2. Eye Tracking & Face Presence
          if (faceLandmarker) {
            try {
              const res = faceLandmarker.detectForVideo(video, performance.now());
              const faces = res.faceLandmarks || [];

              if (faces.length === 0) {
                activeAlerts.push("No face detected!");
                addWarning("no_face", "No face detected in camera frame.");
                lookAwayStreak = 0;
              } else if (faces.length > 1) {
                activeAlerts.push("Multiple faces detected!");
                addWarning("multi_face", "Multiple people detected in camera frame.");
                lookAwayStreak = 0;
              } else if (res.faceBlendshapes && res.faceBlendshapes.length > 0) {
                const cats = res.faceBlendshapes[0].categories;
                const scoreMap = {};
                for (const c of cats) scoreMap[c.categoryName] = c.score;

                const gazeDeviation = Math.max(
                  scoreMap["eyeLookOutLeft"] || 0,
                  scoreMap["eyeLookInLeft"] || 0,
                  scoreMap["eyeLookOutRight"] || 0,
                  scoreMap["eyeLookInRight"] || 0,
                  scoreMap["eyeLookUpLeft"] || 0,
                  scoreMap["eyeLookUpRight"] || 0,
                  scoreMap["eyeLookDownLeft"] || 0,
                  scoreMap["eyeLookDownRight"] || 0
                );

                if (gazeDeviation > 0.58) {
                  lookAwayStreak += 1;
                } else {
                  lookAwayStreak = 0;
                }

                if (lookAwayStreak >= 3) {
                  activeAlerts.push("Eyes looking away from screen!");
                  addWarning("eye_gaze", "Eye tracking alert: student looking away from screen.");
                }
              }
            } catch (e) {}
          }

          setAlertState(activeAlerts);
          setTimeout(monitorLoop, 450);
        }

        (async () => {
          const camOk = await initCamera();
          if (camOk) {
            await initModels();
            monitorLoop();
          }
        })();
      </script>
    </body>
    </html>
    """
    components.html(proctor_html, height=275)


# --- Page Entry & Guard Checks ---
active_quiz = st.session_state.get("active_quiz")
if not active_quiz:
    st.switch_page("student.py")

quiz_row, questions_df = load_quiz_data(active_quiz)
if quiz_row is None:
    st.error("Quiz not found in database.")
    if st.button("Back to Dashboard"):
        st.session_state.pop("active_quiz", None)
        st.switch_page("student.py")
    st.stop()

scheduled_time = quiz_row["scheduled_time"]
duration_mins = (
    int(quiz_row["duration_mins"]) if pd.notna(quiz_row["duration_mins"]) else 30
)
# Fixed quiz end time: scheduled_time + duration_mins (late joiners only get remaining time)
end_time = scheduled_time + pd.Timedelta(minutes=duration_mins)
now = get_current_ist()

# Show completion screen if already submitted
submitted_key = f"submitted_{active_quiz}"
if st.session_state.get(submitted_key):
    earned, total = st.session_state.get(f"score_{active_quiz}", (0, 0))
    st.title(f"Quiz Submitted: {active_quiz}")
    st.success(f"Your responses have been recorded. Auto-graded score: **{earned} / {total}**")
    if st.button("Return to Student Dashboard", type="primary"):
        st.session_state.pop("active_quiz", None)
        st.switch_page("student.py")
    st.stop()

# Block if quiz hasn't started yet or already ended
if now < scheduled_time:
    st.warning("This quiz has not started yet.")
    if st.button("Back to Dashboard"):
        st.session_state.pop("active_quiz", None)
        st.switch_page("student.py")
    st.stop()

if now >= end_time:
    st.error("Time is up! This quiz window has already ended.")
    if st.button("Back to Dashboard"):
        st.session_state.pop("active_quiz", None)
        st.switch_page("student.py")
    st.stop()

parsed_questions = [parse_question_row(r) for _, r in questions_df.iterrows()]

# --- Header ---
st.title(active_quiz)
st.caption(
    f"Scheduled: {scheduled_time.strftime('%d %b %Y, %I:%M %p')} IST  |  "
    f"Closes at: {end_time.strftime('%I:%M %p')} IST  |  "
    f"Total Window: {duration_mins} mins"
)

# --- Live Remaining Timer (Auto-submits at 0) ---
@st.fragment(run_every="1s")
def render_live_timer():
    current_now = get_current_ist()
    remaining_secs = (end_time - current_now).total_seconds()

    if remaining_secs <= 0:
        student_name = st.session_state.get(f"student_name_{active_quiz}", "Student")
        earned, total = grade_and_save_submission(
            active_quiz, student_name, parsed_questions
        )
        st.session_state[submitted_key] = True
        st.session_state[f"score_{active_quiz}"] = (earned, total)
        st.rerun(scope="app")

    timer_str = format_countdown(remaining_secs)
    if remaining_secs <= 120:
        st.error(f"Time Remaining: **{timer_str}** — Auto-submits at {end_time.strftime('%I:%M %p')} IST")
    else:
        st.info(f"Time Remaining: **{timer_str}** — Auto-submits at {end_time.strftime('%I:%M %p')} IST")


render_live_timer()

# --- AI Proctoring Panel ---
render_proctoring_monitor()

st.divider()

# --- Student Identifier ---
student_name = st.text_input(
    "Your Full Name / Roll Number",
    placeholder="Enter your name before submitting...",
    key=f"student_name_{active_quiz}",
)

st.divider()

# --- Quiz Questions ---
if not parsed_questions:
    st.warning("No questions found for this quiz.")
else:
    for q in parsed_questions:
        q_no = q["question_no"]
        q_type = q["type"]
        req_star = " *" if q["required"] else ""
        pts_label = f" ({q['points']} pt{'s' if q['points'] != 1 else ''})" if q["points"] > 0 else ""
        widget_key = f"q_ans_{active_quiz}_{q_no}"

        with st.container(border=True):
            st.markdown(f"**Q{q_no}. {q['question']}{req_star}**{pts_label}")

            if q_type == "Multiple Choice (MCQ)":
                st.radio(
                    "Choose one",
                    q["options"],
                    index=None,
                    key=widget_key,
                    label_visibility="collapsed",
                )

            elif q_type == "Checkboxes (Multi-Select)":
                st.multiselect(
                    "Select all that apply",
                    q["options"],
                    key=widget_key,
                    label_visibility="collapsed",
                )

            elif q_type == "Dropdown":
                st.selectbox(
                    "Select an option",
                    q["options"],
                    index=None,
                    placeholder="Choose an answer...",
                    key=widget_key,
                    label_visibility="collapsed",
                )

            elif q_type == "Fill in the Blank / Short Answer":
                st.text_input(
                    "Your answer",
                    placeholder="Type your answer...",
                    key=widget_key,
                    label_visibility="collapsed",
                )

            elif q_type == "Paragraph":
                st.text_area(
                    "Your answer",
                    height=110,
                    placeholder="Write your response...",
                    key=widget_key,
                    label_visibility="collapsed",
                )

            elif q_type == "Linear Scale":
                cfg = q["options"] if isinstance(q["options"], dict) else {}
                s_min = int(cfg.get("min", 1))
                s_max = int(cfg.get("max", 5))
                min_lbl = cfg.get("min_label", "")
                max_lbl = cfg.get("max_label", "")
                if min_lbl or max_lbl:
                    st.caption(f"{s_min}: {min_lbl}  —  {s_max}: {max_lbl}")
                st.select_slider(
                    "Scale",
                    options=list(range(s_min, s_max + 1)),
                    key=widget_key,
                    label_visibility="collapsed",
                )

            elif q_type == "Rating":
                cfg = q["options"] if isinstance(q["options"], dict) else {}
                r_max = int(cfg.get("max", 5))
                icon = str(cfg.get("icon", "Star ⭐")).split()[-1]
                st.radio(
                    "Rating",
                    options=[f"{i} {icon}" for i in range(1, r_max + 1)],
                    index=None,
                    horizontal=True,
                    key=widget_key,
                    label_visibility="collapsed",
                )

            elif q_type == "Date":
                st.date_input(
                    "Pick a date",
                    value=None,
                    key=widget_key,
                    label_visibility="collapsed",
                )

            elif q_type == "Time":
                st.time_input(
                    "Pick a time",
                    value=None,
                    key=widget_key,
                    label_visibility="collapsed",
                )

    st.divider()

    if st.button("Submit Quiz", type="primary", use_container_width=True):
        missing_required = []
        for q in parsed_questions:
            if not q["required"]:
                continue
            val = st.session_state.get(f"q_ans_{active_quiz}_{q['question_no']}")
            if val is None or val == "" or val == []:
                missing_required.append(q["question_no"])

        if not student_name.strip():
            st.error("Please enter your name / roll number before submitting.")
        elif missing_required:
            st.error(f"Please answer required question(s): {missing_required}")
        else:
            earned, total = grade_and_save_submission(
                active_quiz, student_name, parsed_questions
            )
            st.session_state[submitted_key] = True
            st.session_state[f"score_{active_quiz}"] = (earned, total)
            st.rerun()

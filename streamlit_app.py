import streamlit as st
from notebook_style import apply_notebook_theme

apply_notebook_theme("QuizHub — Login Portal", layout="centered")

USERS = {
    "teacher": "123",
    "student": "456",
}

if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
    st.session_state.role = None


def login_page():
    st.title("📓 QuizHub")
    st.caption("Notebook Exam & Analytics Portal")

    with st.form("login_form"):
        st.subheader("Sign In")
        username = st.text_input("Username", placeholder="teacher or student")
        password = st.text_input("Password", type="password", placeholder="Enter password")
        submit = st.form_submit_button("Login", type="primary", use_container_width=True)

        if submit:
            if username in USERS and USERS[username] == password:
                st.session_state.logged_in = True
                st.session_state.role = username
                st.rerun()
            else:
                st.error("Invalid username or password.")


if not st.session_state.logged_in:
    pg = st.navigation(
        [
            st.Page(login_page, title="Login"),
            st.Page("notebook_style.py", title="Style", visibility="hidden"),
        ],
        position="hidden",
    )
elif st.session_state.role == "teacher":
    pg = st.navigation(
        [
            st.Page("teacher.py", title="Teacher"),
            st.Page("create_quiz.py", title="Create Quiz"),
            st.Page("notebook_style.py", title="Style", visibility="hidden"),
        ],
        position="hidden",
    )
elif st.session_state.role == "student":
    pg = st.navigation(
        [
            st.Page("student.py", title="Student"),
            st.Page("giving_quiz.py", title="Giving Quiz"),
            st.Page("notebook_style.py", title="Style", visibility="hidden"),
        ],
        position="hidden",
    )

pg.run()

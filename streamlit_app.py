import streamlit as st

st.set_page_config(page_title="Login Portal", initial_sidebar_state="collapsed")

USERS = {
    "teacher": "123",
    "student": "456",
}

if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
    st.session_state.role = None


def login_page():
    st.title("Login")
    with st.form("login_form"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        submit = st.form_submit_button("Login")

        if submit:
            if username in USERS and USERS[username] == password:
                st.session_state.logged_in = True
                st.session_state.role = username
                st.rerun()
            else:
                st.error("Invalid username or password.")


if not st.session_state.logged_in:
    pg = st.navigation([st.Page(login_page, title="Login")], position="hidden")
elif st.session_state.role == "teacher":
    pg = st.navigation(
        [
            st.Page("teacher.py", title="Teacher"),
            st.Page("create_quiz.py", title="Create Quiz"),
        ],
        position="hidden",
    )
elif st.session_state.role == "student":
    pg = st.navigation(
        [
            st.Page("student.py", title="Student"),
            st.Page("giving_quiz.py", title="Giving Quiz"),
        ],
        position="hidden",
    )

pg.run()

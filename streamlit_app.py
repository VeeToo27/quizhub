import streamlit as st

# Collapse sidebar by default
st.set_page_config(page_title="Login Portal", initial_sidebar_state="collapsed")

# Hide the sidebar and its toggle button completely
hide_sidebar_css = """
    <style>
        [data-testid="stSidebar"] {display: none;}
        [data-testid="collapsedControl"] {display: none;}
        [data-testid="stSidebarCollapsedControl"] {display: none;}
    </style>
"""
st.markdown(hide_sidebar_css, unsafe_allow_html=True)

# Credentials
USERS = {
    "teacher": "123",
    "student": "456",
}

# Initialize session state
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
    st.session_state.role = None

# Redirect if already logged in
if st.session_state.logged_in:
    if st.session_state.role == "teacher":
        st.switch_page("pages/teacher.py")
    elif st.session_state.role == "student":
        st.switch_page("pages/student.py")

# Login form
st.title("Login")
with st.form("login_form"):
    username = st.text_input("Username")
    password = st.text_input("Password", type="password")
    submit = st.form_submit_button("Login")

    if submit:
        if username in USERS and USERS[username] == password:
            st.session_state.logged_in = True
            st.session_state.role = username
            if username == "teacher":
                st.switch_page("pages/teacher.py")
            elif username == "student":
                st.switch_page("pages/student.py")
        else:
            st.error("Invalid username or password.")

import streamlit as st

st.set_page_config(
    page_title="Login Portal",
    layout="centered",
    initial_sidebar_state="collapsed",
)

# Custom CSS for styling and hiding the sidebar
# Hide the sidebar and its toggle button completely
hide_sidebar_css = """
    <style>
        [data-testid="stSidebar"] {display: none;}
        [data-testid="collapsedControl"] {display: none;}
        [data-testid="stSidebarCollapsedControl"] {display: none;}
    </style>
"""
st.markdown(hide_sidebar_css, unsafe_allow_html=True)

USERS = {
    "teacher": "123",
    "student": "456",
}

if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
    st.session_state.role = None

with st.form("login_form"):
    st.markdown('<div class="login-title">Portal Login</div>', unsafe_allow_html=True)
    st.markdown('<div class="login-subtitle">Sign in as Teacher or Student</div>', unsafe_allow_html=True)

    username = st.text_input("Username", placeholder="Enter username")
    password = st.text_input("Password", type="password", placeholder="Enter password")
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

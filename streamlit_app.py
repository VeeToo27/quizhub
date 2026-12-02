import streamlit as st

st.set_page_config(
    page_title="Login Portal",
    layout="centered",
    initial_sidebar_state="collapsed",
)

# Custom CSS for styling and hiding the sidebar
st.markdown(
    """
    <style>
        /* Hide sidebar and toggle button */
        [data-testid="stSidebar"],
        [data-testid="collapsedControl"],
        [data-testid="stSidebarCollapsedControl"] {
            display: none !important;
        }

        /* Page background */
        .stApp {
            background: linear-gradient(135deg, #1e3c72 0%, #2a5298 100%);
        }

        /* Center and style the login card */
        [data-testid="stForm"] {
            background-color: #ffffff;
            padding: 2.5rem 2rem;
            border-radius: 16px;
            box-shadow: 0 10px 30px rgba(0, 0, 0, 0.25);
            max-width: 420px;
            margin: 4rem auto 0 auto;
        }

        /* Form title */
        .login-title {
            text-align: center;
            color: #1e3c72;
            font-size: 1.8rem;
            font-weight: 700;
            margin-bottom: 0.25rem;
        }

        .login-subtitle {
            text-align: center;
            color: #6b7280;
            font-size: 0.95rem;
            margin-bottom: 1.5rem;
        }

        /* Input labels */
        [data-testid="stForm"] label {
            color: #1f2937 !important;
            font-weight: 600;
        }

        /* Submit button */
        [data-testid="stFormSubmitButton"] button {
            width: 100%;
            background-color: #1e3c72;
            color: #ffffff;
            border: none;
            border-radius: 8px;
            padding: 0.6rem 1rem;
            font-weight: 600;
            margin-top: 0.5rem;
            transition: background-color 0.2s ease;
        }

        [data-testid="stFormSubmitButton"] button:hover {
            background-color: #2a5298;
            color: #ffffff;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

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

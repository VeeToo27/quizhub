import streamlit as st


def apply_notebook_theme(page_title: str, layout: str = "wide"):
    st.set_page_config(
        page_title=page_title,
        layout=layout,
        initial_sidebar_state="collapsed",
    )

    st.markdown(
        """
        <style>
            /* Hide sidebar and toggle controls */
            [data-testid="stSidebar"],
            [data-testid="collapsedControl"],
            [data-testid="stSidebarCollapsedControl"] {
                display: none !important;
            }

            /* Subtle page-turn animation on navigation */
            @keyframes pageTurnIn {
                0% {
                    opacity: 0;
                    transform: perspective(1400px) rotateY(-6deg) translateX(18px);
                    transform-origin: left center;
                }
                100% {
                    opacity: 1;
                    transform: perspective(1400px) rotateY(0deg) translateX(0);
                    transform-origin: left center;
                }
            }

            /* Ruled notebook paper background */
            .stApp {
                background-color: #fbf8f1;
                background-image:
                    linear-gradient(90deg, transparent 54px, rgba(225, 112, 112, 0.28) 54px, rgba(225, 112, 112, 0.28) 56px, transparent 56px),
                    repeating-linear-gradient(
                        to bottom,
                        transparent 0px,
                        transparent 27px,
                        rgba(120, 155, 205, 0.22) 27px,
                        rgba(120, 155, 205, 0.22) 28px
                    );
                color: #1e293b;
            }

            .main .block-container {
                animation: pageTurnIn 0.36s cubic-bezier(0.22, 1, 0.36, 1);
                padding-top: 2rem;
                padding-bottom: 3rem;
            }

            /* Notebook card styling for bordered containers & forms */
            [data-testid="stVerticalBlockBorderWrapper"],
            [data-testid="stForm"] {
                background-color: rgba(255, 253, 248, 0.94);
                border: 1px solid #dfd6c3 !important;
                border-left: 4px solid #3b6998 !important;
                border-radius: 4px 10px 10px 4px !important;
                box-shadow: 2px 4px 12px rgba(30, 41, 59, 0.06);
                transition: transform 0.18s ease, box-shadow 0.18s ease;
            }

            [data-testid="stVerticalBlockBorderWrapper"]:hover {
                box-shadow: 3px 6px 16px rgba(30, 41, 59, 0.1);
            }

            h1, h2, h3, h4 {
                font-family: "Georgia", "Times New Roman", serif;
                color: #172554;
                letter-spacing: -0.01em;
            }

            hr {
                border-color: rgba(59, 105, 152, 0.22);
            }
        </style>
        """,
        unsafe_allow_html=True,
    )

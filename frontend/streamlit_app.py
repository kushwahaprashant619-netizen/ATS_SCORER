
import streamlit as st
import sys
import html
import re
from pathlib import Path

# Put repo root on sys.path
sys.path.insert(0, str(Path(__file__).parent.parent))

st.set_page_config(
    page_title="ATS Resume Scorer",
    page_icon="🎯",
    layout="wide",
    initial_sidebar_state="expanded"
)


def clear_user_data():
    keys_to_clear = [
        "scorer_analysis",
        "scorer_pdf_bytes",
        "resume_upload",
        "jd_upload",
        "jd_text",
        "jd_input_method",
    ]

    for key in keys_to_clear:
        st.session_state.pop(key, None)


def validate_password(password):
    errors = []

    if len(password) < 8:
        errors.append("At least 8 characters")

    if not re.search(r"[A-Z]", password):
        errors.append("At least one uppercase letter (A-Z)")

    if not re.search(r"[a-z]", password):
        errors.append("At least one lowercase letter (a-z)")

    if not re.search(r"\d", password):
        errors.append("At least one number (0-9)")

    if not re.search(r"[^A-Za-z0-9]", password):
        errors.append("At least one special character")

    return errors


from frontend.services import supabase_client


defaults = [
    ("access_token", None),
    ("refresh_token", None),
    ("user_id", None),
    ("user_email", None),
    ("auth_error", None),
    ("auth_info", None),
    ("auth_success", None),
    ("show_forgot_password", False),
    ("password_reset_mode", False),
    ("current_view", "landing"),
    ("google_login_url", None),
]

for key, default in defaults:
    if key not in st.session_state:
        st.session_state[key] = default


# -----------------------------------------
# HANDLE SUPABASE CALLBACK
# -----------------------------------------

if "error" in st.query_params:

    error_code = st.query_params.get("error_code", "")
    error_description = st.query_params.get(
        "error_description",
        "Authentication failed."
    )

    if error_code == "otp_expired":
        st.session_state.auth_error = (
            "Your password reset link is invalid or expired. "
            "Please request a fresh reset link."
        )
    else:
        st.session_state.auth_error = (
            f"Authentication failed: {error_description}"
        )

    st.query_params.clear()
    st.rerun()


if "code" in st.query_params and not st.session_state.access_token:

    auth_code = st.query_params["code"]
    is_recovery = st.query_params.get("flow") == "recovery"

    result = supabase_client.exchange_code_for_session(auth_code)

    st.query_params.clear()

    if "error" in result:

        st.session_state.auth_error = (
            f"Authentication failed: {result['error']}"
        )

    else:

        clear_user_data()

        st.session_state.access_token = result["access_token"]
        st.session_state.refresh_token = result["refresh_token"]
        st.session_state.user_id = result["user_id"]
        st.session_state.user_email = result["email"]

        if is_recovery:
            st.session_state.password_reset_mode = True
            st.session_state.current_view = "landing"

        else:
            st.session_state.current_view = "scorer"
            st.session_state.auth_success = (
                "Your email has been confirmed successfully! "
                "You are now signed in to your ATS account."
            )

    st.rerun()


# -----------------------------------------
# LOAD CUSTOM CSS
# -----------------------------------------

def load_css():
    try:
        css_path = Path(__file__).parent / "assets" / "styles.css"

        with open(css_path, "r", encoding="utf-8") as f:
            return f'<style>{f.read()}</style>'

    except FileNotFoundError:
        return ""


st.markdown(load_css(), unsafe_allow_html=True)


# -----------------------------------------
# DISPLAY AUTH MESSAGES
# -----------------------------------------

if st.session_state.auth_success:
    st.success(st.session_state.auth_success)
    st.session_state.auth_success = None

if st.session_state.auth_error:
    st.error(st.session_state.auth_error)
    st.session_state.auth_error = None

if st.session_state.auth_info:
    st.info(st.session_state.auth_info)
    st.session_state.auth_info = None


# -----------------------------------------
# SIDEBAR NAVIGATION
# -----------------------------------------

with st.sidebar:

    st.markdown("## Navigation")

    if st.button("🏠 Home", use_container_width=True):
        st.session_state.current_view = "landing"
        st.rerun()

    if st.button("🎯 ATS Scorer", use_container_width=True):
        st.session_state.current_view = "scorer"
        st.rerun()

    if st.button("📊 History", use_container_width=True):
        st.session_state.current_view = "history"
        st.rerun()

    if st.button("📚 Resources", use_container_width=True):
        st.session_state.current_view = "resources"
        st.rerun()

    st.markdown("---")
    st.markdown("### 👤 Account")

    # -----------------------------------------
    # PASSWORD RESET SCREEN
    # -----------------------------------------

    if st.session_state.password_reset_mode:

        st.subheader("Reset Password")
        st.info("Enter your new password below.")

        with st.form("reset_password_form"):

            new_password = st.text_input(
                "New Password",
                type="password",
                key="new_password"
            )

            confirm_password = st.text_input(
                "Confirm New Password",
                type="password",
                key="confirm_new_password"
            )

            reset_submitted = st.form_submit_button(
                "Update Password",
                use_container_width=True
            )

        if reset_submitted:

            # First check whether both passwords match.
            if new_password != confirm_password:

                st.error(
                    "Password does not match. "
                    "Please enter the same password in both fields."
                )

            else:

                password_errors = validate_password(new_password)

                if password_errors:

                    st.error(
                        "Password does not meet the requirements:"
                    )

                    for error in password_errors:
                        st.write(f"• {error}")

                else:

                    result = supabase_client.update_password(
                        new_password
                    )

                    if "error" in result:

                        st.error(result["error"])

                    else:

                        supabase_client.sign_out()

                        st.session_state.password_reset_mode = False
                        st.session_state.show_forgot_password = False
                        st.session_state.auth_success = (
                            "Your password has been updated successfully. "
                            "Please sign in with your new password."
                        )

                        for key in (
                            "access_token",
                            "refresh_token",
                            "user_id",
                            "user_email"
                        ):
                            st.session_state[key] = None

                        st.session_state.google_login_url = None

                        st.rerun()

    # -----------------------------------------
    # SIGNED-IN ACCOUNT
    # -----------------------------------------

    elif st.session_state.access_token:

        st.caption(
            f"Signed in as **{st.session_state.user_email}**"
        )

        if st.button("Sign out", use_container_width=True):

            supabase_client.sign_out()
            clear_user_data()

            for key in (
                "access_token",
                "refresh_token",
                "user_id",
                "user_email"
            ):
                st.session_state[key] = None

            st.session_state.password_reset_mode = False
            st.session_state.google_login_url = None
            st.session_state.current_view = "landing"

            st.rerun()

    # -----------------------------------------
    # LOGIN AND SIGNUP
    # -----------------------------------------

    else:

        tab_in, tab_up = st.tabs(["Sign in", "Sign up"])

        with tab_in:

            if not st.session_state.show_forgot_password:

                with st.form("signin_form", clear_on_submit=False):

                    email = st.text_input(
                        "Email",
                        key="signin_email"
                    )

                    password = st.text_input(
                        "Password",
                        type="password",
                        key="signin_pw"
                    )

                    submitted = st.form_submit_button(
                        "Sign in",
                        use_container_width=True
                    )

                if submitted:

                    if not email.strip() or not password:

                        st.session_state.auth_error = (
                            "Please enter your email and password."
                        )

                        st.rerun()

                    result = supabase_client.sign_in_with_password(
                        email.strip(),
                        password
                    )

                    if "error" in result:

                        st.session_state.auth_error = result["error"]

                    else:

                        clear_user_data()

                        st.session_state.access_token = result["access_token"]
                        st.session_state.refresh_token = result["refresh_token"]
                        st.session_state.user_id = result["user_id"]
                        st.session_state.user_email = result["email"]
                        st.session_state.current_view = "scorer"

                    st.rerun()

                if st.button(
                    "Forgot Password?",
                    use_container_width=True
                ):

                    st.session_state.show_forgot_password = True
                    st.session_state.google_login_url = None

                    st.rerun()

            else:

                st.subheader("Forgot Password")

                st.write(
                    "Enter your registered email address. "
                    "We will send you a password reset link."
                )

                with st.form("forgot_password_form"):

                    recovery_email = st.text_input(
                        "Registered Email",
                        key="recovery_email"
                    )

                    recovery_submitted = st.form_submit_button(
                        "Send Reset Link",
                        use_container_width=True
                    )

                if recovery_submitted:

                    if not recovery_email.strip():

                        st.error(
                            "Please enter your registered email."
                        )

                    else:

                        st.session_state.google_login_url = None

                        result = supabase_client.reset_password_email(
                            recovery_email.strip()
                        )

                        if "error" in result:

                            st.error(result["error"])

                        else:

                            st.success(
                                "If an account exists for this email, "
                                "a password reset link has been sent. "
                                "Please check your inbox."
                            )

                if st.button(
                    "Back to Sign in",
                    use_container_width=True
                ):

                    st.session_state.show_forgot_password = False
                    st.rerun()

        # -------------------------------------
        # SIGN UP TAB
        # -------------------------------------

        with tab_up:

            with st.form("signup_form", clear_on_submit=False):

                email_up = st.text_input(
                    "Email",
                    key="signup_email"
                )

                password_up = st.text_input(
                    "Password",
                    type="password",
                    key="signup_pw"
                )

                st.caption(
                    "Password must contain at least 8 characters, "
                    "uppercase, lowercase, number and special character."
                )

                submitted_up = st.form_submit_button(
                    "Create account",
                    use_container_width=True
                )

            if submitted_up:

                if not email_up.strip() or not password_up:

                    st.session_state.auth_error = (
                        "Please enter your email and password."
                    )

                    st.rerun()

                password_errors = validate_password(password_up)

                if password_errors:

                    st.session_state.auth_error = (
                        "Password requirements not met: "
                        + ", ".join(password_errors)
                    )

                else:

                    result = supabase_client.sign_up_with_password(
                        email_up.strip(),
                        password_up
                    )

                    if "error" in result:

                        st.session_state.auth_error = result["error"]

                    elif result.get("pending_confirmation"):

                        st.session_state.auth_info = (
                            f"Check your inbox — confirmation email "
                            f"sent to {result['email']}."
                        )

                    else:

                        clear_user_data()

                        st.session_state.access_token = result["access_token"]
                        st.session_state.refresh_token = result["refresh_token"]
                        st.session_state.user_id = result["user_id"]
                        st.session_state.user_email = result["email"]
                        st.session_state.current_view = "scorer"

                st.rerun()

        # -------------------------------------
        # GOOGLE LOGIN
        # -------------------------------------

        st.markdown(
            "<div style='text-align:center; margin: 8px 0; "
            "color:#94a3b8;'>or</div>",
            unsafe_allow_html=True
        )

        if st.button(
            "Continue with Google",
            use_container_width=True
        ):

            oauth = supabase_client.google_oauth_url()

            if "error" in oauth:

                st.error(oauth["error"])
                st.session_state.google_login_url = None

            else:

                st.session_state.google_login_url = oauth["url"]

        if st.session_state.google_login_url:

            google_url = html.escape(
                st.session_state.google_login_url,
                quote=True
            )

            st.markdown(
                f"""
                <a href="{google_url}"
                   target="_self"
                   style="
                       display:block;
                       width:100%;
                       padding:10px;
                       text-align:center;
                       border:1px solid #888;
                       border-radius:8px;
                       text-decoration:none;
                       color:inherit;
                       font-weight:600;
                       box-sizing:border-box;
                   ">
                   Open Google Sign-in
                </a>
                """,
                unsafe_allow_html=True
            )


# -----------------------------------------
# MAIN CONTENT AREA
# -----------------------------------------

if st.session_state.current_view == "landing":

    from frontend.views import landing
    landing.render()

elif st.session_state.current_view == "scorer":

    from frontend.views import scorer
    scorer.render()

elif st.session_state.current_view == "history":

    from frontend.views import history
    history.render()

elif st.session_state.current_view == "resources":

    from frontend.views import resources
    resources.render()

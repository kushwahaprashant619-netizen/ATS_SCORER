
import os
import logging
from pathlib import Path
from typing import Any, Dict

import streamlit as st
from supabase import Client, create_client

logger = logging.getLogger("ats_resume_scorer")

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parents[2] / ".env")
except ImportError:
    pass


def _secret(key: str, section: str = "supabase") -> str:
    val = os.getenv(key, "")
    if val:
        return val

    try:
        return st.secrets[section][key]
    except (KeyError, FileNotFoundError, AttributeError):
        return ""


SUPABASE_URL = _secret("SUPABASE_URL")
SUPABASE_ANON_KEY = _secret("SUPABASE_ANON_KEY")

OAUTH_REDIRECT_URL = (
    os.getenv("AUTH_REDIRECT_URL")
    or _secret("redirect_uri", "google_oauth")
    or "http://localhost:8501"
)


def _missing_config():
    if not SUPABASE_URL or not SUPABASE_ANON_KEY:
        return (
            "Supabase is not configured. Set SUPABASE_URL and "
            "SUPABASE_ANON_KEY in .env or Streamlit secrets."
        )
    return None


@st.cache_resource
def get_client() -> Client | None:
    if _missing_config():
        return None

    return create_client(SUPABASE_URL, SUPABASE_ANON_KEY)


def _session_dict(session, user) -> Dict[str, Any]:
    return {
        "access_token": session.access_token,
        "refresh_token": session.refresh_token,
        "user_id": user.id,
        "email": user.email,
    }


def sign_in_with_password(email: str, password: str) -> Dict[str, Any]:
    err = _missing_config()
    if err:
        return {"error": err}

    try:
        resp = get_client().auth.sign_in_with_password({
            "email": email.strip(),
            "password": password
        })

        if not resp.session or not resp.user:
            return {"error": "Invalid credentials"}

        return _session_dict(resp.session, resp.user)

    except Exception as exc:
        logger.warning("Sign-in failed: %s", exc)
        return {"error": _humanize(exc)}


def sign_up_with_password(email: str, password: str) -> Dict[str, Any]:
    err = _missing_config()
    if err:
        return {"error": err}

    try:
        resp = get_client().auth.sign_up({
            "email": email.strip(),
            "password": password,
            "options": {
                "email_redirect_to": OAUTH_REDIRECT_URL
            },
        })

        if resp.session and resp.user:
            return _session_dict(resp.session, resp.user)

        if resp.user:
            return {
                "pending_confirmation": True,
                "email": email
            }

        return {"error": "Sign-up failed"}

    except Exception as exc:
        logger.warning("Sign-up failed: %s", exc)
        return {"error": _humanize(exc)}


def reset_password_email(email: str) -> Dict[str, Any]:
    err = _missing_config()
    if err:
        return {"error": err}

    try:
        recovery_redirect = (
            OAUTH_REDIRECT_URL
            + ("&" if "?" in OAUTH_REDIRECT_URL else "?")
            + "flow=recovery"
        )

        get_client().auth.reset_password_for_email(
            email.strip(),
            options={
                "redirect_to": recovery_redirect
            },
        )

        return {"success": True}

    except Exception as exc:
        logger.warning("Password reset email failed: %s", exc)
        return {"error": _humanize(exc)}


def update_password(new_password: str) -> Dict[str, Any]:
    err = _missing_config()
    if err:
        return {"error": err}

    try:
        resp = get_client().auth.update_user({
            "password": new_password
        })

        if not resp.user:
            return {"error": "Password update failed"}

        return {"success": True}

    except Exception as exc:
        logger.warning("Password update failed: %s", exc)
        return {"error": _humanize(exc)}


def google_oauth_url() -> Dict[str, Any]:
    err = _missing_config()
    if err:
        return {"error": err}

    try:
        resp = get_client().auth.sign_in_with_oauth({
            "provider": "google",
            "options": {
                "redirect_to": OAUTH_REDIRECT_URL
            },
        })

        return {"url": resp.url}

    except Exception as exc:
        logger.warning("OAuth URL generation failed: %s", exc)
        return {"error": _humanize(exc)}


def exchange_code_for_session(
    auth_code: str,
    redirect_to: str | None = None,
) -> Dict[str, Any]:

    err = _missing_config()
    if err:
        return {"error": err}

    try:
        # Supabase SDK retrieves its saved PKCE verifier.
        # Do not manually pass code_verifier.
        resp = get_client().auth.exchange_code_for_session({
            "auth_code": auth_code
        })

        if not resp.session or not resp.user:
            return {
                "error": "Authentication returned no session"
            }

        return _session_dict(resp.session, resp.user)

    except Exception as exc:
        logger.warning("Code exchange failed: %s", exc)
        return {"error": _humanize(exc)}


def sign_out() -> None:
    if _missing_config():
        return

    try:
        get_client().auth.sign_out()

    except Exception as exc:
        logger.warning("Sign-out failed: %s", exc)


def _humanize(exc: Exception) -> str:
    msg = str(exc)
    low = msg.lower()

    if "invalid_grant" in low or "invalid login" in low:
        return "Wrong email or password"

    if "user already registered" in low or "already been registered" in low:
        return (
            "An account with this email already exists. "
            "Try signing in."
        )

    if "password should be at least" in low:
        return "Password is too short."

    return msg

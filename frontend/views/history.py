
import requests
import streamlit as st

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from frontend.services import api_client


def _show_backend_error(exc: Exception) -> None:
    if isinstance(exc, requests.ConnectionError):
        st.error("Could not reach the backend. Is it running on port 8000?")
    elif isinstance(exc, requests.HTTPError) and exc.response is not None:
        st.error(
            f"Backend returned {exc.response.status_code}: "
            f"{exc.response.text}"
        )
    else:
        st.error(f"Unexpected error: {exc}")


def _format_ist(date_string: str) -> str:
    if not date_string:
        return "Date unavailable"

    try:
        dt = datetime.fromisoformat(date_string.replace("Z", "+00:00"))

        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)

        dt = dt.astimezone(ZoneInfo("Asia/Kolkata"))

        return dt.strftime("%d %B %Y, %I:%M %p IST")

    except (ValueError, TypeError):
        return date_string


def _show_list(title: str, items) -> None:
    st.markdown(f"**{title}**")

    if not items:
        st.caption("No data available.")
        return

    if isinstance(items, list):
        for item in items:
            if isinstance(item, dict):
                label = (
                    item.get("skill")
                    or item.get("keyword")
                    or item.get("name")
                    or item.get("title")
                    or str(item)
                )
                st.write(f"• {label}")
            else:
                st.write(f"• {item}")
    else:
        st.write(items)


def _show_feedback(feedback) -> None:
    st.markdown("### Detailed Feedback")

    if not feedback:
        st.info("No detailed feedback available.")
        return

    if isinstance(feedback, list):
        for idx, item in enumerate(feedback, 1):
            if isinstance(item, dict):
                title = (
                    item.get("issue_title")
                    or item.get("title")
                    or f"Issue {idx}"
                )

                with st.expander(f"🔍 {title}"):
                    for key, value in item.items():
                        if value not in (None, "", [], {}):
                            st.markdown(
                                f"**{key.replace('_', ' ').title()}**"
                            )
                            if isinstance(value, (list, dict)):
                                st.json(value)
                            else:
                                st.write(value)
            else:
                st.write(f"• {item}")

    elif isinstance(feedback, dict):
        st.json(feedback)

    else:
        st.write(feedback)


def _download_history_pdf(entry_id: str, access_token: str):
    try:
        url = (
            f"{api_client._backend_url()}"
            f"/api/v1/history/{entry_id}/pdf"
        )

        response = requests.get(
            url,
            headers=api_client._auth_headers(access_token),
            timeout=120,
        )

        response.raise_for_status()
        return response.content

    except requests.RequestException as exc:
        _show_backend_error(exc)
        return None


def _show_full_report(analysis: dict) -> None:
    st.markdown("## Complete Analysis Report")

    component_scores = analysis.get("component_scores", {}) or {}

    if component_scores:
        st.markdown("### Component Scores")

        columns = st.columns(3)

        score_items = [
            ("Formatting", "formatting", 20),
            ("Keywords", "keywords", 25),
            ("Content", "content", 25),
            ("Skill Validation", "skill_validation", 15),
            ("ATS Compatibility", "ats_compatibility", 15),
        ]

        for idx, (label, key, maximum) in enumerate(score_items):
            with columns[idx % 3]:
                st.metric(
                    label,
                    f"{component_scores.get(key, 0):.0f}/{maximum}"
                )

    st.markdown("---")

    # Job Description Comparison
    jd = (
        analysis.get("jd_comparison")
        or analysis.get("jd_match_analysis")
        or {}
    )

    if jd:
        st.markdown("### Job Description Comparison")

        st.metric(
            "JD Match",
            f"{jd.get('match_percentage', 0):.1f}%"
        )

        st.metric(
            "Semantic Similarity",
            jd.get("semantic_similarity", 0)
        )

        col1, col2 = st.columns(2)

        with col1:
            _show_list(
                "Matched Keywords",
                jd.get("matched_keywords", [])
            )

        with col2:
            _show_list(
                "Missing Keywords",
                jd.get("missing_keywords", [])
            )

        _show_list("Skills Gap", jd.get("skills_gap", []))

    # General keywords
    st.markdown("### Keyword Analysis")

    col1, col2 = st.columns(2)

    with col1:
        _show_list(
            "Matched Keywords",
            analysis.get("matched_keywords", [])
        )

    with col2:
        _show_list(
            "Missing Keywords",
            analysis.get("missing_keywords", [])
        )

    # Skills
    _show_list("Extracted Skills", analysis.get("skills", []))

    # Skill Validation
    skill_details = analysis.get("skill_validation_details", {}) or {}

    if skill_details:
        st.markdown("### Skill Validation Details")

        st.write(
            f"Total Skills: {skill_details.get('total', 0)}"
        )
        st.write(
            f"Validated: {skill_details.get('validated_count', 0)}"
        )
        st.write(
            f"Validation Percentage: "
            f"{skill_details.get('validation_pct', 0)}%"
        )

        col1, col2 = st.columns(2)

        with col1:
            _show_list(
                "Validated Skills",
                skill_details.get("validated", [])
            )

        with col2:
            _show_list(
                "Unvalidated Skills",
                skill_details.get("unvalidated", [])
            )

    # Issues
    issues = analysis.get("issues_summary")

    if issues:
        st.markdown("### Issues Summary")

        if isinstance(issues, (dict, list)):
            st.json(issues)
        else:
            st.write(issues)

    # Detailed feedback
    _show_feedback(analysis.get("detailed_feedback", []))

    # Interpretation
    interpretation = analysis.get("interpretation")

    if interpretation:
        st.markdown("### Score Interpretation")
        st.write(interpretation)


def render() -> None:
    st.title("📊 Analysis History")
    st.markdown("Past analyses saved against your account.")

    access_token = st.session_state.get("access_token")

    if not access_token:
        st.warning("⚠️ Sign in from the sidebar to view your history.")
        return

    try:
        history = api_client.get_history(access_token)

    except requests.RequestException as exc:
        _show_backend_error(exc)
        return

    if not history:
        st.info(
            "No analyses yet for this account. "
            "Run a scoring on the ATS Scorer page first."
        )

        if st.button("🎯 Go to ATS Scorer"):
            st.session_state.current_view = "scorer"
            st.rerun()

        return

    st.markdown(f"**Total analyses: {len(history)}**")
    st.markdown("---")

    for idx, entry in enumerate(history):
        filename = entry.get("filename", "resume")
        ats_score = float(entry.get("ats_score", 0))
        created_at = entry.get("created_at", "")
        formatted_date = _format_ist(created_at)

        analysis = entry.get("analysis_result", {}) or {}
        component_scores = analysis.get("component_scores", {}) or {}

        entry_id = entry.get("id")

        with st.expander(
            f"📄 {filename} — Score: {ats_score:.0f}/100"
            f" — {formatted_date}",
            expanded=False,
        ):

            st.caption(f"🕒 Analysed on: {formatted_date}")

            st.markdown("### Analysis Summary")

            c1, c2, c3 = st.columns(3)

            with c1:
                st.metric("Overall", f"{ats_score:.0f}/100")
                st.metric(
                    "Formatting",
                    f"{component_scores.get('formatting', 0):.0f}/20"
                )

            with c2:
                st.metric(
                    "Keywords",
                    f"{component_scores.get('keywords', 0):.0f}/25"
                )
                st.metric(
                    "Content",
                    f"{component_scores.get('content', 0):.0f}/25"
                )

            with c3:
                st.metric(
                    "Skill Validation",
                    f"{component_scores.get('skill_validation', 0):.0f}/15"
                )
                st.metric(
                    "ATS Compatibility",
                    f"{component_scores.get('ats_compatibility', 0):.0f}/15"
                )

            st.markdown("---")

            if analysis:
                _show_full_report(analysis)
            else:
                st.warning("Complete analysis data is unavailable.")

            st.markdown("---")

            col1, col2 = st.columns(2)

            with col1:
                if entry_id:
                    if st.button(
                        "📥 Download PDF",
                        key=f"pdf_{idx}"
                    ):
                        pdf_bytes = _download_history_pdf(
                            str(entry_id),
                            access_token
                        )

                        if pdf_bytes:
                            st.download_button(
                                "⬇️ Save PDF",
                                data=pdf_bytes,
                                file_name=f"ATS_Report_{filename.rsplit('.', 1)[0]}.pdf",
                                mime="application/pdf",
                                key=f"save_pdf_{idx}"
                            )

            with col2:
                if entry_id:
                    if st.button(
                        "🗑️ Delete",
                        key=f"delete_{idx}"
                    ):
                        try:
                            api_client.delete_history_entry(
                                str(entry_id),
                                access_token
                            )

                            st.success("Analysis deleted successfully.")
                            st.rerun()

                        except requests.RequestException as exc:
                            _show_backend_error(exc)

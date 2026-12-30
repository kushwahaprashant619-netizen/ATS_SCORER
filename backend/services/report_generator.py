
from pathlib import Path
from datetime import datetime
from jinja2 import Environment, FileSystemLoader
from typing import Dict

# Correct absolute path: backend/templates
TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "templates"

if not TEMPLATE_DIR.exists():
    raise FileNotFoundError(
        f"Template directory not found: {TEMPLATE_DIR}"
    )

env = Environment(
    loader=FileSystemLoader(str(TEMPLATE_DIR))
)


def format_date(value, fmt='%B %d, %Y at %I:%M %p'):
    """Convert ISO timestamp string to human-readable date."""
    if not value:
        return ''

    try:
        dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
        return dt.strftime(fmt)
    except Exception:
        return value


env.filters['format_date'] = format_date


def to_dict(item):
    """Convert Pydantic objects to dictionaries."""
    if isinstance(item, dict):
        return item

    if hasattr(item, 'model_dump'):
        return item.model_dump()

    return item.__dict__


def generate_html_reports(analysis_data: Dict) -> Dict[str, str]:

    now = datetime.now().isoformat()

    # Overall score
    overall_score = (
        analysis_data.get('ATS_score', 0)
        or analysis_data.get('ats_score', 0)
    )

    interpretation = analysis_data.get('interpretation') or ''

    cs = analysis_data.get('component_scores') or {}

    if hasattr(cs, 'model_dump'):
        cs = cs.model_dump()
    elif hasattr(cs, '__dict__'):
        cs = cs.__dict__

    component_scores = {
        'formatting': float(cs.get('formatting', 0)),
        'keywords': float(cs.get('keywords', 0)),
        'content': float(cs.get('content', 0)),
        'skill_validation': float(cs.get('skill_validation', 0)),
        'ats_compatibility': float(cs.get('ats_compatibility', 0)),
    }

    # Progress percentages
    def pct(score, max_score):
        return min(100, max(0, round(score / max_score * 100)))

    component_pct = {
        'formatting': pct(component_scores['formatting'], 20),
        'keywords': pct(component_scores['keywords'], 25),
        'content': pct(component_scores['content'], 25),
        'skill_validation': pct(component_scores['skill_validation'], 15),
        'ats_compatibility': pct(component_scores['ats_compatibility'], 15),
    }

    # Detailed feedback
    raw_feedback = analysis_data.get('detailed_feedback', [])
    detailed_feedback = [to_dict(fb) for fb in raw_feedback]

    high_priority = [
        fb for fb in detailed_feedback
        if fb.get('severity_level', '').lower() == 'high'
    ]

    medium_priority = [
        fb for fb in detailed_feedback
        if fb.get('severity_level', '').lower() in ('moderate', 'medium')
    ]

    low_priority = [
        fb for fb in detailed_feedback
        if fb.get('severity_level', '').lower() in ('low', 'info')
    ]

    strengths = analysis_data.get('strengths', [])

    # Skill validation
    svd_raw = analysis_data.get('skill_validation_details') or {}

    if hasattr(svd_raw, 'model_dump'):
        svd_raw = svd_raw.model_dump()
    elif hasattr(svd_raw, '__dict__'):
        svd_raw = svd_raw.__dict__

    validated_skills = svd_raw.get('validated', [])
    unvalidated_skills = svd_raw.get('unvalidated', [])
    total_skills = svd_raw.get(
        'total',
        len(validated_skills) + len(unvalidated_skills)
    )
    validated_count = svd_raw.get(
        'validated_count',
        len(validated_skills)
    )
    validation_pct = svd_raw.get('validation_pct', 0.0)

    # Job description comparison
    jd_raw = (
        analysis_data.get('jd_match_analysis')
        or analysis_data.get('jd_comparison')
    )

    if hasattr(jd_raw, 'model_dump'):
        jd_raw = jd_raw.model_dump()
    elif hasattr(jd_raw, '__dict__'):
        jd_raw = jd_raw.__dict__

    # Score color
    if overall_score >= 80:
        score_color = '#16a34a'
    elif overall_score >= 60:
        score_color = '#d97706'
    else:
        score_color = '#dc2626'

    # Shared template context
    context = {
        'timestamp': now,
        'overall_score': overall_score,
        'score_color': score_color,
        'interpretation': interpretation,
        'component_scores': component_scores,
        'component_pct': component_pct,
        'strengths': strengths,
        'high_priority': high_priority,
        'medium_priority': medium_priority,
        'low_priority': low_priority,
        'all_feedback': detailed_feedback,
        'validated_skills': validated_skills,
        'unvalidated_skills': unvalidated_skills,
        'total_skills': total_skills,
        'validated_count': validated_count,
        'validation_pct': validation_pct,
        'jd_analysis': jd_raw,
    }

    # Check template files before generating reports
    required_templates = [
        'summary.html',
        'action_items.html',
        'quick_action.html',
        'jd_comparison.html',
    ]

    for template_name in required_templates:
        template_path = TEMPLATE_DIR / template_name

        if not template_path.is_file():
            raise FileNotFoundError(
                f"Template file missing: {template_path}"
            )

    return {
        'summary': env.get_template('summary.html').render(**context),
        'skill_report': env.get_template('action_items.html').render(**context),
        'jd_report': env.get_template('quick_action.html').render(**context),
        'recommendations': env.get_template('jd_comparison.html').render(**context),
    }

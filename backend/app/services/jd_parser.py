from typing import Any

from app.prompts import JD_PARSE_SYSTEM, JD_PARSE_USER
from app.services.llm import LLMProvider


def normalize_jd_result(data: dict[str, Any]) -> dict[str, Any]:
    skills = []
    for item in data.get("skills") or []:
        if not isinstance(item, dict) or not item.get("name"):
            continue
        try:
            importance = int(item.get("importance", 3))
        except (TypeError, ValueError):
            importance = 3
        skills.append({"name": str(item["name"]), "importance": max(1, min(5, importance))})
    return {
        "position": str(data.get("position") or ""),
        "skills": skills,
        "experience": str(data.get("experience") or "不限"),
        "education": str(data.get("education") or "不限"),
        "keywords": [str(k) for k in (data.get("keywords") or [])],
    }


def normalize_job_profile(data: dict[str, Any]) -> dict[str, Any]:
    core_abilities = {}
    for key, value in (data.get("core_abilities") or {}).items():
        try:
            core_abilities[str(key)] = max(0, min(100, int(value)))
        except (TypeError, ValueError):
            continue
    return {
        "position_type": str(data.get("position_type") or ""),
        "core_abilities": core_abilities,
        "required_skills": [str(x) for x in (data.get("required_skills") or [])],
        "plus_skills": [str(x) for x in (data.get("plus_skills") or [])],
        "hidden_requirements": [str(x) for x in (data.get("hidden_requirements") or [])],
        "hiring_risks": [str(x) for x in (data.get("hiring_risks") or [])],
        "profile_summary": str(data.get("profile_summary") or ""),
    }


def parse_jd(title: str, jd_text: str, provider: LLMProvider | None = None) -> dict[str, Any]:
    provider = provider or LLMProvider()
    result = provider.chat_json(
        JD_PARSE_SYSTEM,
        JD_PARSE_USER.format(title=title, jd_text=jd_text),
    )
    merged = normalize_jd_result(result)
    merged.update(normalize_job_profile(result))
    return merged

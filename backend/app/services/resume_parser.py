from typing import Any

from app.prompts import RESUME_PARSE_SYSTEM, RESUME_PARSE_USER
from app.services.llm import LLMProvider


def normalize_resume_result(data: dict[str, Any]) -> dict[str, Any]:
    return {
        "name": str(data.get("name") or "未知"),
        "education": str(data.get("education") or "未知"),
        "major": str(data.get("major") or "未知"),
        "work_experience": [str(x) for x in (data.get("work_experience") or [])],
        "projects": [str(x) for x in (data.get("projects") or [])],
        "skills": [str(x) for x in (data.get("skills") or [])],
        "experience": str(data.get("experience") or "未知"),
    }


def normalize_candidate_profile(data: dict[str, Any]) -> dict[str, Any]:
    credibility_raw = data.get("credibility") or {}
    try:
        credibility_score = max(0, min(100, int(credibility_raw.get("score", 0))))
    except (TypeError, ValueError):
        credibility_score = 0
    return {
        "ai_tags": [str(x) for x in (data.get("ai_tags") or [])],
        "strengths": [str(x) for x in (data.get("strengths") or [])],
        "weaknesses": [str(x) for x in (data.get("weaknesses") or [])],
        "risks": [str(x) for x in (data.get("risks") or [])],
        "credibility": {
            "score": credibility_score,
            "strengths": [str(x) for x in (credibility_raw.get("strengths") or [])],
            "risks": [str(x) for x in (credibility_raw.get("risks") or [])],
            "verify_topics": [str(x) for x in (credibility_raw.get("verify_topics") or [])],
        },
        "recommendation_direction": str(data.get("recommendation_direction") or ""),
        "profile_summary": str(data.get("profile_summary") or ""),
    }


def parse_resume(resume_text: str, provider: LLMProvider | None = None) -> dict[str, Any]:
    provider = provider or LLMProvider()
    result = provider.chat_json(
        RESUME_PARSE_SYSTEM,
        RESUME_PARSE_USER.format(resume_text=resume_text),
    )
    merged = normalize_resume_result(result)
    merged.update(normalize_candidate_profile(result))
    return merged

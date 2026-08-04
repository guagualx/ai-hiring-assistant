import json
from typing import Any

from app.prompts import MATCH_SYSTEM, MATCH_USER
from app.services.llm import LLMProvider
from app.services.scoring import normalize_scores
from app.models import Candidate, CandidateProfile, JobProfile, Position


def job_profile_payload(position: Position, profile: JobProfile) -> dict[str, Any]:
    parsed = json.loads(position.parsed_json or "{}")
    return {
        "title": position.title,
        "position_type": profile.position_type,
        "core_abilities": json.loads(profile.core_abilities_json or "{}"),
        "required_skills": json.loads(profile.required_skills_json or "[]"),
        "plus_skills": json.loads(profile.plus_skills_json or "[]"),
        "hidden_requirements": json.loads(profile.hidden_requirements_json or "[]"),
        "hiring_risks": json.loads(profile.hiring_risks_json or "[]"),
        "summary": profile.summary,
        "skills": parsed.get("skills") or [],
        "experience": parsed.get("experience") or "",
        "education": parsed.get("education") or "",
    }


def candidate_profile_payload(candidate: Candidate, profile: CandidateProfile) -> dict[str, Any]:
    parsed = json.loads(candidate.parsed_json or "{}")
    return {
        "name": candidate.name,
        "skills": json.loads(profile.skills_json or "[]"),
        "work_experience": json.loads(profile.work_experience_json or "[]"),
        "projects": json.loads(profile.projects_json or "[]"),
        "ai_tags": json.loads(profile.ai_tags_json or "[]"),
        "strengths": json.loads(profile.strengths_json or "[]"),
        "weaknesses": json.loads(profile.weaknesses_json or "[]"),
        "risks": json.loads(profile.risks_json or "[]"),
        "credibility": json.loads(profile.credibility_json or "{}"),
        "recommendation_direction": profile.recommendation_direction,
        "summary": profile.summary,
        "education": parsed.get("education") or "",
        "experience": parsed.get("experience") or "",
    }


def normalize_match_result(data: dict[str, Any]) -> dict[str, Any]:
    def _strings(key: str) -> list[str]:
        items = data.get(key) or []
        return [str(x) for x in items if str(x).strip()]

    def _score(value) -> int:
        try:
            return max(0, min(100, int(value)))
        except (TypeError, ValueError):
            return 0

    stability_raw = data.get("stability") or {}
    credibility_raw = data.get("credibility") or {}
    stability = {
        "score": _score(stability_raw.get("score")),
        "analysis": str(stability_raw.get("analysis") or ""),
    }
    credibility = {
        "score": _score(credibility_raw.get("score")),
        "strengths": _strings_from(credibility_raw, "strengths"),
        "risks": _strings_from(credibility_raw, "risks"),
        "verify_topics": _strings_from(credibility_raw, "verify_topics"),
    }
    return {
        "scores": normalize_scores(data.get("scores")),
        "stability": stability,
        "credibility": credibility,
        "summary": str(data.get("summary") or ""),
        "strengths": _strings("strengths"),
        "weaknesses": _strings("weaknesses"),
        "risks": _strings("risks"),
        "interview_questions": _strings("interview_questions"),
    }


def _strings_from(mapping: dict[str, Any], key: str) -> list[str]:
    return [str(x) for x in (mapping.get(key) or []) if str(x).strip()]


def score_match(
    job_profile: dict[str, Any],
    candidate_profile: dict[str, Any],
    provider: LLMProvider | None = None,
) -> dict[str, Any]:
    provider = provider or LLMProvider()
    result = provider.chat_json(
        MATCH_SYSTEM,
        MATCH_USER.format(
            job_profile_json=json.dumps(job_profile, ensure_ascii=False),
            candidate_profile_json=json.dumps(candidate_profile, ensure_ascii=False),
        ),
    )
    return normalize_match_result(result)

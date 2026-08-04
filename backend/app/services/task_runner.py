"""后台任务执行器：JD 解析 / 简历解析 / 匹配评分。"""

import json

from app.config import settings
from app.database import SessionLocal
from app.models import (
    AnalysisHistory,
    Candidate,
    CandidateProfile,
    JobProfile,
    MatchResult,
    Position,
    PositionCandidate,
    _now,
)
from app.services.jd_parser import parse_jd
from app.services.llm import get_provider
from app.services.matcher import (
    candidate_profile_payload,
    job_profile_payload,
    score_match,
)
from app.services.pdf_extractor import extract_pdf_text
from app.services.resume_parser import parse_resume
from app.services.scoring import compute_total_score, recommendation_for


JD_BASIC_KEYS = ("position", "skills", "experience", "education", "keywords")
JOB_PROFILE_KEYS = (
    "position_type",
    "core_abilities",
    "required_skills",
    "plus_skills",
    "hidden_requirements",
    "hiring_risks",
    "profile_summary",
)
RESUME_BASIC_KEYS = ("name", "education", "major", "work_experience", "projects", "skills", "experience")
CANDIDATE_PROFILE_KEYS = (
    "ai_tags",
    "strengths",
    "weaknesses",
    "risks",
    "credibility",
    "recommendation_direction",
    "profile_summary",
)


def _finish(task: AnalysisHistory, *, success: bool, result=None, error: str | None = None) -> None:
    task.status = "success" if success else "failed"
    task.error = error
    if result is not None:
        task.result_json = json.dumps(result, ensure_ascii=False)
    task.finished_at = _now()


def run_jd_parse_task(task_id: int) -> None:
    with SessionLocal() as db:
        task = db.get(AnalysisHistory, task_id)
        if task is None:
            return
        task.status = "processing"
        db.commit()
        position = db.get(Position, task.position_id) if task.position_id else None
        try:
            if position is None:
                raise ValueError("岗位不存在")
            result = parse_jd(position.title, position.jd_text, get_provider())
            basic = {key: result[key] for key in JD_BASIC_KEYS}
            profile_data = {key: result[key] for key in JOB_PROFILE_KEYS}
            position.parsed_json = json.dumps(basic, ensure_ascii=False)
            position.status = "parsed"
            _save_job_profile(db, position, profile_data, result)
            _finish(task, success=True, result=basic)
        except Exception as exc:  # noqa: BLE001
            if position is not None:
                position.status = "failed"
            _finish(task, success=False, error=str(exc))
        db.commit()
        if task.status == "success" and position is not None:
            links = db.query(PositionCandidate).filter_by(position_id=position.id).all()
            for link in links:
                _auto_match_if_ready(db, position.id, link.candidate_id)


def run_resume_parse_task(task_id: int) -> None:
    with SessionLocal() as db:
        task = db.get(AnalysisHistory, task_id)
        if task is None:
            return
        task.status = "processing"
        db.commit()
        candidate = db.get(Candidate, task.candidate_id) if task.candidate_id else None
        try:
            if candidate is None:
                raise ValueError("候选人不存在")
            if not candidate.raw_text:
                candidate.raw_text = extract_pdf_text(candidate.resume_path)
            result = parse_resume(candidate.raw_text, get_provider())
            basic = {key: result[key] for key in RESUME_BASIC_KEYS}
            profile_data = {key: result[key] for key in CANDIDATE_PROFILE_KEYS}
            candidate.parsed_json = json.dumps(basic, ensure_ascii=False)
            if result.get("name") and result["name"] != "未知":
                candidate.name = result["name"]
            candidate.status = "parsed"
            _save_candidate_profile(db, candidate, profile_data, result)
            _finish(task, success=True, result=basic)
        except Exception as exc:  # noqa: BLE001
            if candidate is not None:
                candidate.status = "failed"
            _finish(task, success=False, error=str(exc))
        db.commit()
        if task.status == "success" and candidate is not None:
            links = db.query(PositionCandidate).filter_by(candidate_id=candidate.id).all()
            for link in links:
                _auto_match_if_ready(db, link.position_id, candidate.id)


def run_match_score_task(task_id: int) -> None:
    with SessionLocal() as db:
        task = db.get(AnalysisHistory, task_id)
        if task is None:
            return
        task.status = "processing"
        db.commit()
        position = db.get(Position, task.position_id) if task.position_id else None
        candidate = db.get(Candidate, task.candidate_id) if task.candidate_id else None
        try:
            job_profile = (
                db.query(JobProfile).filter_by(position_id=task.position_id).first()
                if task.position_id
                else None
            )
            candidate_profile = (
                db.query(CandidateProfile).filter_by(candidate_id=task.candidate_id).first()
                if task.candidate_id
                else None
            )
            if position is None or job_profile is None:
                raise ValueError("岗位尚未解析成功，请先完成 JD 解析")
            if candidate is None or candidate_profile is None:
                raise ValueError("候选人简历尚未解析成功")
            job_payload = job_profile_payload(position, job_profile)
            candidate_payload = candidate_profile_payload(candidate, candidate_profile)
            result = score_match(job_payload, candidate_payload, get_provider())

            scores = result["scores"]
            total = compute_total_score(scores)
            recommendation = recommendation_for(total)

            match_result = (
                db.query(MatchResult)
                .filter_by(position_id=position.id, candidate_id=candidate.id)
                .first()
            )
            if match_result is None:
                match_result = MatchResult(
                    position_id=position.id,
                    candidate_id=candidate.id,
                    scores_json="{}",
                    strengths_json="[]",
                    weaknesses_json="[]",
                    risks_json="[]",
                    interview_questions_json="[]",
                    stability_json="{}",
                    credibility_json="{}",
                    total_score=0,
                    recommendation="",
                )
                db.add(match_result)
            match_result.scores_json = json.dumps(scores, ensure_ascii=False)
            match_result.strengths_json = json.dumps(result["strengths"], ensure_ascii=False)
            match_result.weaknesses_json = json.dumps(result["weaknesses"], ensure_ascii=False)
            match_result.risks_json = json.dumps(result["risks"], ensure_ascii=False)
            match_result.interview_questions_json = json.dumps(
                result["interview_questions"], ensure_ascii=False
            )
            match_result.stability_json = json.dumps(result["stability"], ensure_ascii=False)
            match_result.credibility_json = json.dumps(result["credibility"], ensure_ascii=False)
            match_result.summary = result["summary"]
            match_result.total_score = total
            match_result.recommendation = recommendation
            match_result.profile_snapshot_json = json.dumps(
                {
                    "job_profile": job_payload,
                    "candidate_profile": candidate_payload,
                },
                ensure_ascii=False,
            )
            match_result.report_json = json.dumps(result, ensure_ascii=False)
            if not candidate.hr_decision:
                candidate.hr_decision = "待确认"

            _finish(
                task,
                success=True,
                result={
                    "total_score": total,
                    "recommendation": recommendation,
                    "scores": scores,
                    "stability": result["stability"],
                    "credibility": result["credibility"],
                    "summary": result["summary"],
                },
            )
        except Exception as exc:  # noqa: BLE001
            _finish(task, success=False, error=str(exc))
        db.commit()


def _save_job_profile(db, position: Position, profile_data: dict, raw: dict) -> None:
    profile = db.query(JobProfile).filter_by(position_id=position.id).first()
    if profile is None:
        profile = JobProfile(position_id=position.id)
        db.add(profile)
    profile.position_type = profile_data.get("position_type") or ""
    profile.core_abilities_json = json.dumps(
        profile_data.get("core_abilities") or {}, ensure_ascii=False
    )
    profile.required_skills_json = json.dumps(
        profile_data.get("required_skills") or [], ensure_ascii=False
    )
    profile.plus_skills_json = json.dumps(profile_data.get("plus_skills") or [], ensure_ascii=False)
    profile.hidden_requirements_json = json.dumps(
        profile_data.get("hidden_requirements") or [], ensure_ascii=False
    )
    profile.hiring_risks_json = json.dumps(profile_data.get("hiring_risks") or [], ensure_ascii=False)
    profile.summary = profile_data.get("profile_summary") or ""
    profile.raw_json = json.dumps(raw, ensure_ascii=False)
    profile.updated_at = _now()


def _auto_match_if_ready(db, position_id: int, candidate_id: int) -> None:
    """岗位画像与候选人画像都就绪且尚无报告时，自动创建并执行匹配任务。"""
    position = db.get(Position, position_id)
    candidate = db.get(Candidate, candidate_id)
    if position is None or candidate is None or candidate.status != "parsed":
        return
    if db.query(JobProfile).filter_by(position_id=position_id).first() is None:
        return
    if (
        db.query(MatchResult)
        .filter_by(position_id=position_id, candidate_id=candidate_id)
        .first()
        is not None
    ):
        return
    task = AnalysisHistory(
        position_id=position_id,
        candidate_id=candidate_id,
        type="match_score",
        status="pending",
        position_title=position.title,
        candidate_name=candidate.name,
        model=settings.llm_model,
    )
    db.add(task)
    db.commit()
    run_match_score_task(task.id)


def _save_candidate_profile(db, candidate: Candidate, profile_data: dict, raw: dict) -> None:
    profile = db.query(CandidateProfile).filter_by(candidate_id=candidate.id).first()
    if profile is None:
        profile = CandidateProfile(candidate_id=candidate.id)
        db.add(profile)
    basic = json.loads(candidate.parsed_json or "{}")
    profile.skills_json = json.dumps(basic.get("skills") or [], ensure_ascii=False)
    profile.work_experience_json = json.dumps(
        basic.get("work_experience") or [], ensure_ascii=False
    )
    profile.projects_json = json.dumps(basic.get("projects") or [], ensure_ascii=False)
    profile.ai_tags_json = json.dumps(profile_data.get("ai_tags") or [], ensure_ascii=False)
    profile.strengths_json = json.dumps(profile_data.get("strengths") or [], ensure_ascii=False)
    profile.weaknesses_json = json.dumps(profile_data.get("weaknesses") or [], ensure_ascii=False)
    profile.risks_json = json.dumps(profile_data.get("risks") or [], ensure_ascii=False)
    profile.credibility_json = json.dumps(
        profile_data.get("credibility") or {}, ensure_ascii=False
    )
    profile.recommendation_direction = profile_data.get("recommendation_direction") or ""
    profile.summary = profile_data.get("profile_summary") or ""
    profile.raw_json = json.dumps(raw, ensure_ascii=False)
    profile.updated_at = _now()

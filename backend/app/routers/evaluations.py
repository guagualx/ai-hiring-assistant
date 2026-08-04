from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import (
    AnalysisHistory,
    Candidate,
    CandidateProfile,
    JobProfile,
    MatchResult,
    Position,
    PositionCandidate,
)
from app.models import User
from app.schemas import (
    CandidateOut,
    CandidateProfileOut,
    JobProfileOut,
    MatchResultOut,
    PositionOut,
)
from app.services.llm import require_llm_configured
from app.services.auth import get_current_user, require_auth
from app.services.report_pdf import build_candidate_report_pdf
from app.services.task_runner import run_match_score_task

router = APIRouter(tags=["evaluations"], dependencies=[Depends(require_auth)])


@router.post("/positions/{position_id}/evaluate")
def evaluate_position(
    position_id: int,
    background: BackgroundTasks,
    candidate_ids: str | None = Query(default=None),
    force: bool = False,
    db: Session = Depends(get_db),
    _: None = Depends(require_llm_configured),
    user: User = Depends(get_current_user),
):
    """为岗位创建匹配评分任务。

    - candidate_ids：逗号分隔的候选人 ID，只评估选中的候选人（可覆盖已有报告）；
    - 未传 candidate_ids 时：默认只评估还没有报告的候选人（省钱、不覆盖旧报告）；
    - force=True 时重新评估全部候选人。
    """
    position = (
        db.query(Position)
        .filter(Position.id == position_id, Position.owner_id == user.id)
        .first()
    )
    if position is None:
        raise HTTPException(status_code=404, detail="岗位不存在")
    if position.status != "parsed" or not position.parsed_json:
        raise HTTPException(status_code=400, detail="岗位尚未解析成功，请先完成 JD 解析")
    if db.query(JobProfile).filter_by(position_id=position_id).first() is None:
        raise HTTPException(status_code=400, detail="岗位画像尚未生成，请先完成 JD 解析")
    candidates = (
        db.query(Candidate)
        .join(PositionCandidate, PositionCandidate.candidate_id == Candidate.id)
        .join(Position, Position.id == PositionCandidate.position_id)
        .filter(
            PositionCandidate.position_id == position_id,
            Position.owner_id == user.id,
            Candidate.owner_id == user.id,
            Candidate.status == "parsed",
        )
        .all()
    )
    if not candidates:
        raise HTTPException(
            status_code=400,
            detail="暂无已解析成功的候选人，请先上传并解析简历",
        )
    selected_ids = None
    if candidate_ids:
        try:
            selected_ids = {int(item) for item in candidate_ids.split(",") if item.strip()}
        except ValueError:
            raise HTTPException(status_code=400, detail="候选人参数格式错误")
    existing_ids = {
        match_result.candidate_id
        for match_result in db.query(MatchResult)
        .filter(MatchResult.position_id == position_id)
        .all()
    }
    if selected_ids is not None:
        targets = [c for c in candidates if c.id in selected_ids]
        if not targets:
            raise HTTPException(status_code=400, detail="所选候选人不存在或尚未解析")
        already_evaluated = sum(1 for c in targets if c.id in existing_ids)
    else:
        targets = candidates if force else [c for c in candidates if c.id not in existing_ids]
        already_evaluated = len(candidates) - len(targets)
    if not targets:
        return {
            "data": {
                "count": 0,
                "tasks": [],
                "already_evaluated": already_evaluated,
                "force": force,
            }
        }
    tasks = []
    for candidate in targets:
        task = AnalysisHistory(
            position_id=position_id,
            candidate_id=candidate.id,
            type="match_score",
            status="pending",
            position_title=position.title,
            candidate_name=candidate.name,
            model=settings.llm_model,
        )
        db.add(task)
        db.commit()
        db.refresh(task)
        background.add_task(run_match_score_task, task.id)
        tasks.append({"task_id": task.id, "candidate_id": candidate.id, "name": candidate.name})
    return {
        "data": {
            "count": len(tasks),
            "tasks": tasks,
            "already_evaluated": already_evaluated,
            "force": force,
        }
    }


@router.get("/positions/{position_id}/ranking")
def get_ranking(
    position_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """候选人排名：已评估的按综合分降序在前，未评估的在后。"""
    owned_position = (
        db.query(Position)
        .filter(Position.id == position_id, Position.owner_id == user.id)
        .first()
    )
    if owned_position is None:
        raise HTTPException(status_code=404, detail="岗位不存在")
    candidates = (
        db.query(Candidate)
        .join(PositionCandidate, PositionCandidate.candidate_id == Candidate.id)
        .join(Position, Position.id == PositionCandidate.position_id)
        .filter(
            PositionCandidate.position_id == position_id,
            Position.owner_id == user.id,
            Candidate.owner_id == user.id,
        )
        .order_by(Candidate.created_at)
        .all()
    )
    items = []
    for candidate in candidates:
        match_result = (
            db.query(MatchResult)
            .filter_by(position_id=position_id, candidate_id=candidate.id)
            .first()
        )
        match_payload = None
        if match_result:
            match_payload = MatchResultOut.model_validate(match_result).model_dump(mode="json")
        items.append(
            {
                "candidate_id": candidate.id,
                "name": candidate.name,
                "candidate_status": candidate.status,
                "total_score": match_result.total_score if match_result else None,
                "recommendation": match_result.recommendation if match_result else None,
                "hr_decision": candidate.hr_decision,
                "summary": match_result.summary if match_result else None,
                "strengths": match_payload["strengths"] if match_payload else [],
                "weaknesses": match_payload["weaknesses"] if match_payload else [],
                "risks": match_payload["risks"] if match_payload else [],
            }
        )
    items.sort(key=lambda item: (item["total_score"] is not None, item["total_score"] or 0), reverse=True)
    return {"data": items}


def _build_report(
    db: Session, position_id: int, candidate_id: int, user: User
) -> dict:
    candidate = (
        db.query(Candidate)
        .filter(Candidate.id == candidate_id, Candidate.owner_id == user.id)
        .first()
    )
    if candidate is None:
        raise HTTPException(status_code=404, detail="候选人不存在")
    position = (
        db.query(Position)
        .filter(Position.id == position_id, Position.owner_id == user.id)
        .first()
    )
    if position is None:
        raise HTTPException(status_code=404, detail="岗位不存在")
    match_result = (
        db.query(MatchResult)
        .filter_by(position_id=position_id, candidate_id=candidate_id)
        .first()
    )
    if match_result is None:
        raise HTTPException(
            status_code=404, detail="该候选人尚未生成该岗位的评估报告，请先执行匹配评分"
        )
    job_profile = db.query(JobProfile).filter_by(position_id=position_id).first()
    candidate_profile = db.query(CandidateProfile).filter_by(candidate_id=candidate_id).first()
    return {
        "data": {
            "position": PositionOut.model_validate(position).model_dump(mode="json"),
            "candidate": CandidateOut.model_validate(candidate).model_dump(mode="json"),
            "job_profile": (
                JobProfileOut.model_validate(job_profile).model_dump(mode="json")
                if job_profile
                else None
            ),
            "candidate_profile": (
                CandidateProfileOut.model_validate(candidate_profile).model_dump(mode="json")
                if candidate_profile
                else None
            ),
            "evaluation": MatchResultOut.model_validate(match_result).model_dump(mode="json"),
        }
    }


@router.get("/positions/{position_id}/candidates/{candidate_id}/report")
def get_report(
    position_id: int,
    candidate_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """指定岗位 × 候选人的完整 AI 评估报告。"""
    return _build_report(db, position_id, candidate_id, user)


@router.get("/positions/{position_id}/candidates/{candidate_id}/report.pdf")
def get_report_pdf(
    position_id: int,
    candidate_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """导出候选人 AI 评估报告为 PDF。"""
    report_data = _build_report(db, position_id, candidate_id, user)["data"]
    pdf_bytes = build_candidate_report_pdf(
        position=report_data["position"],
        candidate=report_data["candidate"],
        job_profile=report_data["job_profile"],
        candidate_profile=report_data["candidate_profile"],
        evaluation=report_data["evaluation"],
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="report-{candidate_id}.pdf"'
        },
    )


@router.get("/candidates/{candidate_id}/report")
def get_report_legacy(
    candidate_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """兼容旧链接：仅当候选人只有一个匹配报告时可用。"""
    results = (
        db.query(MatchResult)
        .join(Candidate, Candidate.id == MatchResult.candidate_id)
        .filter(
            MatchResult.candidate_id == candidate_id,
            Candidate.owner_id == user.id,
        )
        .all()
    )
    if len(results) != 1:
        raise HTTPException(
            status_code=400,
            detail="该候选人参与多个岗位，请通过岗位详情查看对应岗位的评估报告",
        )
    return _build_report(db, results[0].position_id, candidate_id, user)

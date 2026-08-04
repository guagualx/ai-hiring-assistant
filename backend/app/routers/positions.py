from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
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
    JobProfileOut,
    PositionCreate,
    PositionOut,
    PositionProfileDetail,
    PositionStatusUpdate,
)
from app.services.llm import require_llm_configured
from app.services.auth import get_current_user, require_auth
from app.services.task_runner import run_jd_parse_task

router = APIRouter(tags=["positions"], dependencies=[Depends(require_auth)])


def _create_jd_task(db: Session, position: Position) -> AnalysisHistory:
    task = AnalysisHistory(
        position_id=position.id,
        type="jd_parse",
        status="pending",
        position_title=position.title,
        model=settings.llm_model,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


@router.post("/positions")
def create_position(
    payload: PositionCreate,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    _: None = Depends(require_llm_configured),
    user: User = Depends(get_current_user),
):
    """创建岗位，并自动触发 JD 解析任务。"""
    position = Position(
        title=payload.title.strip(),
        jd_text=payload.jd_text.strip(),
        status="pending",
        owner_id=user.id,
    )
    db.add(position)
    db.commit()
    db.refresh(position)
    task = _create_jd_task(db, position)
    background.add_task(run_jd_parse_task, task.id)
    out = PositionOut.model_validate(position).model_dump(mode="json")
    out["task_id"] = task.id
    return {"data": out}


@router.get("/positions")
def list_positions(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    positions = (
        db.query(Position)
        .filter(Position.owner_id == user.id)
        .order_by(Position.created_at.desc())
        .all()
    )
    return {
        "data": [PositionOut.model_validate(p).model_dump(mode="json") for p in positions]
    }


@router.get("/positions/{position_id}")
def get_position(
    position_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    position = (
        db.query(Position)
        .filter(Position.id == position_id, Position.owner_id == user.id)
        .first()
    )
    if position is None:
        raise HTTPException(status_code=404, detail="岗位不存在")
    return {"data": PositionOut.model_validate(position).model_dump(mode="json")}


@router.get("/positions/{position_id}/profile")
def get_position_profile(
    position_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """岗位详情：岗位画像（类型/能力权重/技能/隐性要求/招聘风险）+ 关联统计。"""
    position = (
        db.query(Position)
        .filter(Position.id == position_id, Position.owner_id == user.id)
        .first()
    )
    if position is None:
        raise HTTPException(status_code=404, detail="岗位不存在")
    profile = db.query(JobProfile).filter_by(position_id=position_id).first()
    candidate_count = (
        db.query(PositionCandidate).filter(PositionCandidate.position_id == position_id).count()
    )
    match_count = db.query(MatchResult).filter(MatchResult.position_id == position_id).count()
    detail = PositionProfileDetail(
        position=PositionOut.model_validate(position),
        profile=JobProfileOut.model_validate(profile) if profile else None,
        candidate_count=candidate_count,
        match_count=match_count,
    )
    return {"data": detail.model_dump(mode="json")}


@router.post("/positions/{position_id}/analyze")
def analyze_position(
    position_id: int,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    _: None = Depends(require_llm_configured),
    user: User = Depends(get_current_user),
):
    """手动触发 JD 解析（失败后可重跑）。"""
    position = (
        db.query(Position)
        .filter(Position.id == position_id, Position.owner_id == user.id)
        .first()
    )
    if position is None:
        raise HTTPException(status_code=404, detail="岗位不存在")
    task = _create_jd_task(db, position)
    position.status = "pending"
    db.commit()
    background.add_task(run_jd_parse_task, task.id)
    return {"data": {"task_id": task.id, "position_id": position.id}}


@router.patch("/positions/{position_id}/status")
def update_position_status(
    position_id: int,
    payload: PositionStatusUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """更新岗位招聘状态：招聘中 / 已完成 / 暂停。"""
    allowed = {"招聘中", "已完成", "暂停"}
    if payload.job_status not in allowed:
        raise HTTPException(status_code=400, detail="岗位状态只能是：招聘中 / 已完成 / 暂停")
    position = (
        db.query(Position)
        .filter(Position.id == position_id, Position.owner_id == user.id)
        .first()
    )
    if position is None:
        raise HTTPException(status_code=404, detail="岗位不存在")
    position.job_status = payload.job_status
    db.commit()
    return {"data": PositionOut.model_validate(position).model_dump(mode="json")}


@router.delete("/positions/{position_id}")
def delete_position(
    position_id: int,
    cleanup_resumes: bool = False,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """删除暂停/已完成的岗位（招聘中的岗位需先变更状态）。"""
    position = (
        db.query(Position)
        .filter(Position.id == position_id, Position.owner_id == user.id)
        .first()
    )
    if position is None:
        raise HTTPException(status_code=404, detail="岗位不存在")
    if position.job_status == "招聘中":
        raise HTTPException(
            status_code=400, detail="招聘中的岗位不能删除，请先将状态改为「暂停」或「已完成」"
        )

    links = db.query(PositionCandidate).filter_by(position_id=position_id).all()
    for link in links:
        candidate = db.get(Candidate, link.candidate_id)
        if candidate is None:
            continue
        other_links = (
            db.query(PositionCandidate)
            .filter(
                PositionCandidate.candidate_id == candidate.id,
                PositionCandidate.position_id != position_id,
            )
            .count()
        )
        if other_links == 0:
            # 只属于该岗位的候选人一并清理
            if cleanup_resumes:
                try:
                    resume_path = Path(candidate.resume_path)
                    if resume_path.is_file():
                        resume_path.unlink()
                except OSError:
                    pass
            db.query(MatchResult).filter_by(candidate_id=candidate.id).delete()
            db.query(CandidateProfile).filter_by(candidate_id=candidate.id).delete()
            db.delete(candidate)

    db.query(MatchResult).filter_by(position_id=position_id).delete()
    db.query(AnalysisHistory).filter_by(position_id=position_id).delete()
    db.query(JobProfile).filter_by(position_id=position_id).delete()
    db.query(PositionCandidate).filter_by(position_id=position_id).delete()
    db.delete(position)
    db.commit()
    return {"data": {"deleted": True, "id": position_id}}

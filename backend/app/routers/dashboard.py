import sqlite3
import time
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import AnalysisHistory, Candidate, MatchResult, Position, PositionCandidate
from app.models import User
from app.schemas import ActivityItem, DashboardStats, FunnelOut, HistoryOut
from app.services.auth import get_current_user, require_auth

router = APIRouter(tags=["dashboard"], dependencies=[Depends(require_auth)])


@router.get("/dashboard/stats")
def get_stats(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    owned_position_ids = (
        select(Position.id).where(Position.owner_id == user.id)
    )
    owned_candidate_ids = (
        select(Candidate.id).where(Candidate.owner_id == user.id)
    )
    stats = DashboardStats(
        position_count=db.query(Position).filter(Position.owner_id == user.id).count(),
        candidate_count=db.query(Candidate).filter(Candidate.owner_id == user.id).count(),
        task_count=db.query(AnalysisHistory)
        .filter(
            (AnalysisHistory.position_id.in_(owned_position_ids))
            | (AnalysisHistory.candidate_id.in_(owned_candidate_ids))
        )
        .count(),
    )
    return {"data": stats.model_dump()}


@router.get("/positions/{position_id}/funnel")
def get_funnel(
    position_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """招聘漏斗：收到简历 → AI初筛 → 高匹配 → 推荐面试 → 待确认。"""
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
        .all()
    )
    match_results = {
        match_result.candidate_id: match_result
        for match_result in db.query(MatchResult)
        .filter(MatchResult.position_id == position_id)
        .all()
    }
    funnel = FunnelOut(
        received=len(candidates),
        high_match=sum(1 for match_result in match_results.values() if match_result.total_score >= 70),
        recommended_interview=sum(
            1 for match_result in match_results.values() if match_result.recommendation == "建议面试"
        ),
        invited=sum(1 for c in candidates if c.hr_decision == "邀约面试"),
        eliminated=sum(1 for c in candidates if c.hr_decision == "已淘汰"),
        pending_confirmation=sum(1 for c in candidates if c.hr_decision == "待确认"),
    )
    return {"data": funnel.model_dump()}


@router.get("/dashboard/activity")
def get_activity(
    limit: int = 10,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """最近分析动态（取自任务表，前端展示相对时间）。"""
    owned_position_ids = (
        select(Position.id).where(Position.owner_id == user.id)
    )
    owned_candidate_ids = (
        select(Candidate.id).where(Candidate.owner_id == user.id)
    )
    tasks = (
        db.query(AnalysisHistory)
        .filter(
            AnalysisHistory.finished_at.isnot(None),
            (AnalysisHistory.position_id.in_(owned_position_ids))
            | (AnalysisHistory.candidate_id.in_(owned_candidate_ids)),
        )
        .order_by(AnalysisHistory.finished_at.desc())
        .limit(min(max(limit, 1), 50))
        .all()
    )
    items = []
    for task in tasks:
        text = ""
        if task.type == "jd_parse":
            text = f"{task.position_title or '岗位'} 岗位画像生成完成"
        elif task.type == "resume_parse":
            text = f"{task.candidate_name or '候选人'} 简历分析完成"
        elif task.type == "match_score":
            text = f"{task.candidate_name or '候选人'} 匹配评分完成"
        if task.status == "failed":
            text += "（失败）"
        items.append(
            ActivityItem(
                id=task.id,
                type=task.type,
                status=task.status,
                text=text,
                created_at=task.created_at,
                finished_at=task.finished_at,
            ).model_dump(mode="json")
        )
    return {"data": items}


@router.get("/analysis-history")
def get_analysis_history(
    position_id: int | None = None,
    candidate_id: int | None = None,
    type: str | None = None,
    limit: int = 50,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """分析历史查询：按岗位/候选人/任务类型筛选。"""
    owned_position_ids = (
        select(Position.id).where(Position.owner_id == user.id)
    )
    owned_candidate_ids = (
        select(Candidate.id).where(Candidate.owner_id == user.id)
    )
    query = db.query(AnalysisHistory).filter(
        (AnalysisHistory.position_id.in_(owned_position_ids))
        | (AnalysisHistory.candidate_id.in_(owned_candidate_ids))
    )
    if position_id is not None:
        query = query.filter(AnalysisHistory.position_id == position_id)
    if candidate_id is not None:
        query = query.filter(AnalysisHistory.candidate_id == candidate_id)
    if type is not None:
        query = query.filter(AnalysisHistory.type == type)
    tasks = (
        query.order_by(AnalysisHistory.created_at.desc())
        .limit(min(max(limit, 1), 200))
        .all()
    )
    return {
        "data": [HistoryOut.model_validate(task).model_dump(mode="json") for task in tasks]
    }


@router.post("/dashboard/backup")
def backup_database():
    """一键备份数据库到 data/backups/，防止数据丢失。"""
    if not settings.database_url.startswith("sqlite:///"):
        raise HTTPException(status_code=400, detail="当前数据库不支持备份")
    db_path = Path(settings.database_url[len("sqlite:///"):])
    if not db_path.exists():
        raise HTTPException(status_code=404, detail="数据库文件不存在")
    backup_dir = db_path.parent / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    dest = backup_dir / f"app-{stamp}.db"
    source = sqlite3.connect(str(db_path))
    target = sqlite3.connect(str(dest))
    try:
        source.backup(target)
    finally:
        target.close()
        source.close()
    return {"data": {"filename": dest.name, "created_at": stamp}}

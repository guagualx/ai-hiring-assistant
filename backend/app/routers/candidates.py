import hashlib
import uuid
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile
from sqlalchemy.exc import IntegrityError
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
    CandidateProfileDetail,
    CandidateProfileOut,
    DecisionUpdate,
    MatchResultOut,
    NoteUpdate,
    PositionOut,
)
from app.services.llm import require_llm_configured
from app.services.auth import get_current_user, require_auth
from app.services.task_runner import run_match_score_task, run_resume_parse_task

router = APIRouter(tags=["candidates"], dependencies=[Depends(require_auth)])

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB


@router.post("/positions/{position_id}/candidates")
def upload_candidates(
    position_id: int,
    files: list[UploadFile] = File(...),
    background: BackgroundTasks = None,
    db: Session = Depends(get_db),
    _: None = Depends(require_llm_configured),
    user: User = Depends(get_current_user),
):
    """批量上传候选人 PDF 简历，逐个创建并触发解析任务。"""
    position = (
        db.query(Position)
        .filter(Position.id == position_id, Position.owner_id == user.id)
        .first()
    )
    if position is None:
        raise HTTPException(status_code=404, detail="岗位不存在")
    if not files:
        raise HTTPException(status_code=400, detail="请选择至少一个 PDF 文件")

    resume_dir = settings.storage_dir / "resumes"
    resume_dir.mkdir(parents=True, exist_ok=True)
    results = []
    for upload in files:
        filename = (upload.filename or "").strip()
        if not filename.lower().endswith(".pdf"):
            raise HTTPException(status_code=400, detail=f"文件「{filename}」不是 PDF 格式")
        content = upload.file.read()
        if not content:
            raise HTTPException(status_code=400, detail=f"文件「{filename}」内容为空")
        if len(content) > MAX_FILE_SIZE:
            raise HTTPException(status_code=400, detail=f"文件「{filename}」超过 10MB 限制")

        file_hash = hashlib.sha256(content).hexdigest()
        existing = (
            db.query(Candidate)
            .filter(
                Candidate.resume_hash == file_hash,
                Candidate.owner_id == user.id,
            )
            .first()
        )
        if existing is not None:
            _handle_existing_candidate(db, background, position, user, existing, results)
            continue

        stored_name = f"{uuid.uuid4().hex}.pdf"
        dest = resume_dir / stored_name
        dest.write_bytes(content)
        candidate = Candidate(
            name=Path(filename).stem[:100] or "未命名",
            resume_path=str(dest),
            status="pending",
            resume_hash=file_hash,
            owner_id=user.id,
        )
        db.add(candidate)
        try:
            db.commit()
            db.refresh(candidate)
        except IntegrityError:
            db.rollback()
            # 并发上传同一文件：唯一约束冲突时改为复用已有候选人
            existing = (
                db.query(Candidate)
                .filter(
                    Candidate.resume_hash == file_hash,
                    Candidate.owner_id == user.id,
                )
                .first()
            )
            if existing is None:
                raise
            _handle_existing_candidate(db, background, position, user, existing, results)
            continue

        db.add(PositionCandidate(position_id=position_id, candidate_id=candidate.id))
        db.commit()

        task = AnalysisHistory(
            position_id=position_id,
            candidate_id=candidate.id,
            type="resume_parse",
            status="pending",
            position_title=position.title,
            candidate_name=candidate.name,
            model=settings.llm_model,
        )
        db.add(task)
        db.commit()
        db.refresh(task)
        background.add_task(run_resume_parse_task, task.id)
        results.append(
            {
                "candidate": CandidateOut.model_validate(candidate).model_dump(mode="json"),
                "task_id": task.id,
                "reused": False,
                "reparsed": False,
            }
        )
    return {"data": results}


def _handle_existing_candidate(
    db, background, position: Position, user: User, existing: Candidate, results
):
    """已存在候选人：确保岗位关联；解析失败的重新解析；已解析的补自动匹配。"""
    link = (
        db.query(PositionCandidate)
        .filter_by(position_id=position.id, candidate_id=existing.id)
        .first()
    )
    if link is None:
        db.add(PositionCandidate(position_id=position.id, candidate_id=existing.id))
        db.commit()

    if existing.status != "parsed" or not existing.parsed_json:
        task = AnalysisHistory(
            position_id=position.id,
            candidate_id=existing.id,
            type="resume_parse",
            status="pending",
            position_title=position.title,
            candidate_name=existing.name,
            model=settings.llm_model,
        )
        db.add(task)
        db.commit()
        db.refresh(task)
        background.add_task(run_resume_parse_task, task.id)
        results.append(
            {
                "candidate": CandidateOut.model_validate(existing).model_dump(mode="json"),
                "task_id": task.id,
                "reused": True,
                "reparsed": True,
            }
        )
        return

    match_task_id = None
    if db.query(JobProfile).filter_by(position_id=position.id).first() is not None:
        has_match = (
            db.query(MatchResult)
            .filter_by(position_id=position.id, candidate_id=existing.id)
            .first()
            is not None
        )
        if not has_match:
            task = AnalysisHistory(
                position_id=position.id,
                candidate_id=existing.id,
                type="match_score",
                status="pending",
                position_title=position.title,
                candidate_name=existing.name,
                model=settings.llm_model,
            )
            db.add(task)
            db.commit()
            db.refresh(task)
            background.add_task(run_match_score_task, task.id)
            match_task_id = task.id
    results.append(
        {
            "candidate": CandidateOut.model_validate(existing).model_dump(mode="json"),
            "task_id": None,
            "reused": True,
            "reparsed": False,
            "match_task_id": match_task_id,
        }
    )


@router.get("/candidates")
def list_candidates(
    position_id: int | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = db.query(Candidate).filter(Candidate.owner_id == user.id)
    if position_id is not None:
        query = query.join(
            PositionCandidate, PositionCandidate.candidate_id == Candidate.id
        )
        query = query.join(Position, Position.id == PositionCandidate.position_id)
        query = query.filter(
            PositionCandidate.position_id == position_id,
            Position.owner_id == user.id,
        )
    candidates = query.order_by(Candidate.created_at.desc()).all()
    return {
        "data": [CandidateOut.model_validate(c).model_dump(mode="json") for c in candidates]
    }


@router.get("/candidates/{candidate_id}")
def get_candidate(
    candidate_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    candidate = (
        db.query(Candidate)
        .filter(Candidate.id == candidate_id, Candidate.owner_id == user.id)
        .first()
    )
    if candidate is None:
        raise HTTPException(status_code=404, detail="候选人不存在")
    return {"data": CandidateOut.model_validate(candidate).model_dump(mode="json")}


@router.post("/candidates/{candidate_id}/analyze")
def analyze_candidate(
    candidate_id: int,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    _: None = Depends(require_llm_configured),
    user: User = Depends(get_current_user),
):
    """手动触发简历解析（失败后可重跑）。"""
    candidate = (
        db.query(Candidate)
        .filter(Candidate.id == candidate_id, Candidate.owner_id == user.id)
        .first()
    )
    if candidate is None:
        raise HTTPException(status_code=404, detail="候选人不存在")
    link = db.query(PositionCandidate).filter_by(candidate_id=candidate_id).first()
    position_id = link.position_id if link else None
    position_title = db.get(Position, position_id).title if position_id else None
    task = AnalysisHistory(
        position_id=position_id,
        candidate_id=candidate.id,
        type="resume_parse",
        status="pending",
        position_title=position_title,
        candidate_name=candidate.name,
        model=settings.llm_model,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    candidate.status = "pending"
    db.commit()
    background.add_task(run_resume_parse_task, task.id)
    return {"data": {"task_id": task.id, "candidate_id": candidate.id}}


@router.patch("/candidates/{candidate_id}/decision")
def update_candidate_decision(
    candidate_id: int,
    payload: DecisionUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """HR 决策：待确认 / 邀约面试 / 已淘汰。"""
    allowed = {"待确认", "邀约面试", "已淘汰"}
    if payload.decision not in allowed:
        raise HTTPException(status_code=400, detail="决策只能是：待确认 / 邀约面试 / 已淘汰")
    candidate = (
        db.query(Candidate)
        .filter(Candidate.id == candidate_id, Candidate.owner_id == user.id)
        .first()
    )
    if candidate is None:
        raise HTTPException(status_code=404, detail="候选人不存在")
    candidate.hr_decision = payload.decision
    db.commit()
    return {"data": CandidateOut.model_validate(candidate).model_dump(mode="json")}


@router.delete("/candidates/{candidate_id}")
def delete_candidate(
    candidate_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """删除候选人：连同画像、匹配报告、聊天记录、岗位关联与简历文件。"""
    candidate = (
        db.query(Candidate)
        .filter(Candidate.id == candidate_id, Candidate.owner_id == user.id)
        .first()
    )
    if candidate is None:
        raise HTTPException(status_code=404, detail="候选人不存在")
    db.query(MatchResult).filter_by(candidate_id=candidate_id).delete()
    db.query(CandidateProfile).filter_by(candidate_id=candidate_id).delete()
    db.query(PositionCandidate).filter_by(candidate_id=candidate_id).delete()
    db.query(AnalysisHistory).filter_by(candidate_id=candidate_id).delete()
    try:
        resume_path = Path(candidate.resume_path)
        if resume_path.is_file():
            resume_path.unlink()
    except OSError:
        pass
    db.delete(candidate)
    db.commit()
    return {"data": {"deleted": True, "id": candidate_id}}


@router.patch("/candidates/{candidate_id}/note")
def update_candidate_note(
    candidate_id: int,
    payload: NoteUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """保存 HR 备注（面试时间、联系方式等）。"""
    candidate = (
        db.query(Candidate)
        .filter(Candidate.id == candidate_id, Candidate.owner_id == user.id)
        .first()
    )
    if candidate is None:
        raise HTTPException(status_code=404, detail="候选人不存在")
    candidate.note = payload.note.strip() or None
    db.commit()
    return {"data": CandidateOut.model_validate(candidate).model_dump(mode="json")}


@router.get("/candidates/{candidate_id}/profile")
def get_candidate_profile(
    candidate_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """候选人详情：候选人画像 + 参与岗位 + 历史匹配记录。"""
    candidate = (
        db.query(Candidate)
        .filter(Candidate.id == candidate_id, Candidate.owner_id == user.id)
        .first()
    )
    if candidate is None:
        raise HTTPException(status_code=404, detail="候选人不存在")
    profile = db.query(CandidateProfile).filter_by(candidate_id=candidate_id).first()

    links = db.query(PositionCandidate).filter_by(candidate_id=candidate_id).all()
    positions = []
    for link in links:
        position = db.get(Position, link.position_id)
        if position:
            positions.append(
                {"id": position.id, "title": position.title, "job_status": position.job_status}
            )

    match_rows = (
        db.query(MatchResult)
        .filter_by(candidate_id=candidate_id)
        .order_by(MatchResult.created_at.desc())
        .all()
    )
    match_results = []
    for match_result in match_rows:
        position = db.get(Position, match_result.position_id)
        payload = MatchResultOut.model_validate(match_result).model_dump(mode="json")
        payload["position_title"] = position.title if position else ""
        match_results.append(payload)

    detail = CandidateProfileDetail(
        candidate=CandidateOut.model_validate(candidate),
        profile=CandidateProfileOut.model_validate(profile) if profile else None,
        positions=positions,
        match_results=match_results,
    )
    return {"data": detail.model_dump(mode="json")}

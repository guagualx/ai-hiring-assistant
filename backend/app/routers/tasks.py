from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AnalysisHistory
from app.models import Candidate, Position, User
from app.schemas import TaskOut
from app.services.auth import get_current_user, require_auth

router = APIRouter(tags=["tasks"], dependencies=[Depends(require_auth)])


@router.get("/tasks/{task_id}")
def get_task(
    task_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    task = db.get(AnalysisHistory, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    if task.position_id is not None:
        position = (
            db.query(Position)
            .filter(Position.id == task.position_id, Position.owner_id == user.id)
            .first()
        )
        if position is None:
            raise HTTPException(status_code=404, detail="任务不存在")
    if task.candidate_id is not None:
        candidate = (
            db.query(Candidate)
            .filter(Candidate.id == task.candidate_id, Candidate.owner_id == user.id)
            .first()
        )
        if candidate is None:
            raise HTTPException(status_code=404, detail="任务不存在")
    return {"data": TaskOut.model_validate(task).model_dump(mode="json")}

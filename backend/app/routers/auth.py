from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import User
from app.schemas import LoginRequest, RegisterRequest
from app.services.auth import issue_token, register_user, verify_password

router = APIRouter(tags=["auth"])


@router.post("/auth/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    # 管理员账号（.env 配置）
    if (
        settings.app_password
        and payload.username == settings.app_username
        and payload.password == settings.app_password
    ):
        return {
            "data": {
                "token": issue_token(payload.username),
                "username": payload.username,
            }
        }
    # 注册用户
    user = db.query(User).filter(User.username == payload.username.strip()).first()
    if user and verify_password(payload.password, user.password_hash):
        return {
            "data": {
                "token": issue_token(user.username),
                "username": user.username,
            }
        }
    raise HTTPException(status_code=401, detail="用户名或密码错误")


@router.post("/auth/register")
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    user = register_user(db, payload.username, payload.password)
    return {
        "data": {
            "token": issue_token(user.username),
            "username": user.username,
        }
    }

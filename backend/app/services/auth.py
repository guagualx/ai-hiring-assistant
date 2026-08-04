"""登录鉴权：内存 Token + 用户表 + .env 管理员账号 + 数据归属。"""

import hashlib
import secrets

from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal, get_db
from app.models import User

_tokens: dict[str, str] = {}  # token -> username


def issue_token(username: str) -> str:
    token = secrets.token_hex(24)
    _tokens[token] = username
    return token


def _get_username(token: str) -> str | None:
    return _tokens.get(token)


def _hash_password(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000
    ).hex()
    return f"{salt}${digest}"


def verify_password(password: str, stored: str) -> bool:
    try:
        salt, digest = stored.split("$", 1)
    except ValueError:
        return False
    return secrets.compare_digest(
        _hash_password(password, salt).split("$", 1)[1], digest
    )


def register_user(db: Session, username: str, password: str) -> User:
    username = username.strip()
    if not (2 <= len(username) <= 20):
        raise HTTPException(status_code=400, detail="用户名长度需为 2-20 个字符")
    if len(password) < 6:
        raise HTTPException(status_code=400, detail="密码至少需要 6 位")
    if username == settings.app_username:
        raise HTTPException(status_code=400, detail="该用户名不可注册")
    if db.query(User).filter(User.username == username).first() is not None:
        raise HTTPException(status_code=400, detail="用户名已存在")
    user = User(username=username, password_hash=_hash_password(password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def require_auth(authorization: str | None = Header(default=None)) -> None:
    """FastAPI 依赖：未配置密码时不鉴权；配置后所有业务接口需携带 Bearer Token。"""
    if not settings.app_password:
        return
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="未登录或登录已过期")
    token = authorization[7:].strip()
    if _get_username(token) is None:
        raise HTTPException(status_code=401, detail="未登录或登录已过期")


def get_current_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    """当前登录用户；数据隔离按此用户的 id 过滤。"""
    if settings.app_password:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="未登录或登录已过期")
        username = _get_username(authorization[7:].strip())
        if username is None:
            raise HTTPException(status_code=401, detail="未登录或登录已过期")
        user = db.query(User).filter(User.username == username).first()
        if user is None:
            raise HTTPException(status_code=401, detail="未登录或登录已过期")
        return user
    # 本地开发模式（未启用登录）：使用管理员账号作为归属
    user = db.query(User).filter(User.username == settings.app_username).first()
    if user is None:
        user = db.query(User).first()
    if user is None:
        raise HTTPException(status_code=500, detail="用户数据异常")
    return user


def ensure_admin_and_backfill_owner() -> None:
    """启动时确保管理员账号存在，并把历史数据归属给管理员。"""
    from app.models import Candidate, Position

    with SessionLocal() as db:
        admin = db.query(User).filter(User.username == settings.app_username).first()
        if admin is None:
            admin = User(
                username=settings.app_username,
                password_hash=_hash_password(settings.app_password or secrets.token_hex(8)),
            )
            db.add(admin)
            db.commit()
            db.refresh(admin)
        db.query(Position).filter(Position.owner_id.is_(None)).update(
            {Position.owner_id: admin.id}
        )
        db.query(Candidate).filter(Candidate.owner_id.is_(None)).update(
            {Candidate.owner_id: admin.id}
        )
        db.commit()

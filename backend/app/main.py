from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException

from app.config import BASE_DIR, settings
from app.database import init_db
from app.routers import auth, candidates, dashboard, evaluations, positions, tasks
from app.services.auth import ensure_admin_and_backfill_owner


class SPAStaticFiles(StaticFiles):
    """Vue 路由（history 模式）回退：找不到的文件返回 index.html，/api 路径除外。"""

    async def get_response(self, path: str, scope):
        try:
            return await super().get_response(path, scope)
        except HTTPException as exc:
            normalized = path.replace("\\", "/")
            if exc.status_code == 404 and not normalized.startswith("api/"):
                return await super().get_response("index.html", scope)
            raise


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    (settings.storage_dir / "resumes").mkdir(parents=True, exist_ok=True)
    init_db()
    ensure_admin_and_backfill_owner()
    yield


app = FastAPI(title="AI 智能招聘评估系统", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(positions.router, prefix="/api")
app.include_router(candidates.router, prefix="/api")
app.include_router(evaluations.router, prefix="/api")
app.include_router(tasks.router, prefix="/api")
app.include_router(dashboard.router, prefix="/api")
app.include_router(auth.router, prefix="/api")


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "llm_configured": settings.llm_configured,
        "auth_required": bool(settings.app_password),
    }


# 生产模式：托管前端构建产物（frontend/dist），一个进程即可演示
frontend_dist = BASE_DIR.parent / "frontend" / "dist"
if frontend_dist.exists():
    app.mount("/", SPAStaticFiles(directory=frontend_dist, html=True), name="frontend")

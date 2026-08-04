from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import settings

# 确保 SQLite 数据目录存在
if settings.database_url.startswith("sqlite:///"):
    _db_path = settings.database_url[len("sqlite:///"):]
    if _db_path and _db_path != ":memory:":
        Path(_db_path).parent.mkdir(parents=True, exist_ok=True)

engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False, "timeout": 30},
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


def init_db() -> None:
    """建表 + 幂等迁移（不删除任何数据）。"""
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    _migrate_legacy_tables(engine)
    _ensure_columns(engine)
    _ensure_indexes(engine)
    _backfill_position_candidates(engine)
    _rebuild_candidates_table(engine)
    _ensure_indexes(engine)
    _recover_stale_tasks()


def _recover_stale_tasks() -> None:
    """服务重启后，把上次中断仍处于 processing 的任务标记为失败。"""
    from app.models import AnalysisHistory

    with SessionLocal() as db:
        db.query(AnalysisHistory).filter(AnalysisHistory.status == "processing").update(
            {"status": "failed", "error": "服务重启，任务中断"}
        )
        db.commit()


def _migrate_legacy_tables(bind) -> None:
    """旧版表升级：evaluations→match_results、analysis_tasks→analysis_history（复制数据后删除旧表）。"""
    with bind.begin() as conn:
        existing = {
            row[0]
            for row in conn.exec_driver_sql(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        if "evaluations" in existing and "match_results" in existing:
            conn.exec_driver_sql(
                """
                INSERT OR IGNORE INTO match_results(
                    id, position_id, candidate_id, scores_json, strengths_json,
                    weaknesses_json, risks_json, interview_questions_json,
                    stability_json, credibility_json, summary, total_score,
                    recommendation, created_at
                )
                SELECT id, position_id, candidate_id, scores_json, strengths_json,
                       weaknesses_json, risks_json, interview_questions_json,
                       stability_json, credibility_json, summary, total_score,
                       recommendation, created_at
                FROM evaluations
                """
            )
            conn.exec_driver_sql("DROP TABLE evaluations")
        if "analysis_tasks" in existing and "analysis_history" in existing:
            conn.exec_driver_sql(
                """
                INSERT OR IGNORE INTO analysis_history(
                    id, position_id, candidate_id, type, status, result_json,
                    error, created_at, finished_at
                )
                SELECT id, position_id, candidate_id, type, status, result_json,
                       error, created_at, finished_at
                FROM analysis_tasks
                """
            )
            conn.exec_driver_sql("DROP TABLE analysis_tasks")
        if "chat_messages" in existing:
            conn.exec_driver_sql("DROP TABLE chat_messages")


def _ensure_columns(bind) -> None:
    """幂等迁移：为已存在的旧表补充升级新增的列，不删除任何数据。"""
    required_columns = {
        "positions": [
            ("job_status", "VARCHAR(20) DEFAULT '招聘中'"),
            ("owner_id", "INTEGER"),
        ],
        "candidates": [
            ("hr_decision", "VARCHAR(20)"),
            ("resume_hash", "VARCHAR(64)"),
            ("note", "TEXT"),
            ("owner_id", "INTEGER"),
        ],
        "match_results": [
            ("stability_json", "TEXT"),
            ("credibility_json", "TEXT"),
            ("summary", "TEXT"),
            ("profile_snapshot_json", "TEXT"),
            ("report_json", "TEXT"),
        ],
        "analysis_history": [
            ("position_title", "VARCHAR(200)"),
            ("candidate_name", "VARCHAR(100)"),
            ("model", "VARCHAR(100)"),
        ],
    }
    with bind.begin() as conn:
        for table, columns in required_columns.items():
            existing = {
                row[1] for row in conn.exec_driver_sql(f"PRAGMA table_info({table})")
            }
            for column, ddl in columns:
                if column not in existing:
                    conn.exec_driver_sql(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")


def _ensure_indexes(bind) -> None:
    with bind.begin() as conn:
        conn.exec_driver_sql("DROP INDEX IF EXISTS ux_candidate_hash")
        conn.exec_driver_sql(
            "CREATE UNIQUE INDEX IF NOT EXISTS ux_owner_resume_hash "
            "ON candidates(owner_id, resume_hash)"
        )
        conn.exec_driver_sql(
            "CREATE UNIQUE INDEX IF NOT EXISTS ux_match_position_candidate "
            "ON match_results(position_id, candidate_id)"
        )
        conn.exec_driver_sql(
            "CREATE UNIQUE INDEX IF NOT EXISTS ux_position_candidate "
            "ON position_candidates(position_id, candidate_id)"
        )


def _backfill_position_candidates(bind) -> None:
    """旧版数据回填：根据 candidates 遗留的 position_id 生成多对多关联。"""
    with bind.begin() as conn:
        candidate_cols = {
            row[1] for row in conn.exec_driver_sql("PRAGMA table_info(candidates)")
        }
        if "position_id" not in candidate_cols:
            return  # 全新库无遗留列，无需回填
        conn.exec_driver_sql(
            """
            INSERT OR IGNORE INTO position_candidates(position_id, candidate_id, created_at)
            SELECT position_id, id, created_at
            FROM candidates
            WHERE position_id IS NOT NULL
            """
        )


def _rebuild_candidates_table(bind) -> None:
    """删除旧版 candidates 遗留的 position_id NOT NULL 列（重建表，保留全部数据）。"""
    with bind.begin() as conn:
        candidate_cols = {
            row[1] for row in conn.exec_driver_sql("PRAGMA table_info(candidates)")
        }
        if "position_id" not in candidate_cols:
            return  # 全新库无遗留列
        conn.exec_driver_sql("DROP INDEX IF EXISTS ux_candidate_hash")
        conn.exec_driver_sql(
            """
            CREATE TABLE candidates_new (
                id INTEGER NOT NULL PRIMARY KEY,
                name VARCHAR(100) NOT NULL DEFAULT '未命名',
                resume_path VARCHAR(500) NOT NULL,
                raw_text TEXT,
                parsed_json TEXT,
                status VARCHAR(20) NOT NULL DEFAULT 'pending',
                hr_decision VARCHAR(20),
                resume_hash VARCHAR(64),
                owner_id INTEGER,
                created_at DATETIME NOT NULL
            )
            """
        )
        conn.exec_driver_sql(
            """
            INSERT INTO candidates_new(
                id, name, resume_path, raw_text, parsed_json, status,
                hr_decision, resume_hash, owner_id, created_at
            )
            SELECT id, name, resume_path, raw_text, parsed_json, status,
                   hr_decision, resume_hash, owner_id, created_at
            FROM candidates
            """
        )
        conn.exec_driver_sql("DROP TABLE candidates")
        conn.exec_driver_sql("ALTER TABLE candidates_new RENAME TO candidates")


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

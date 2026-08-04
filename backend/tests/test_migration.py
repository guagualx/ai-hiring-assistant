from app.database import engine, init_db
from app.database import SessionLocal
from app.models import AnalysisHistory


def test_init_db_is_idempotent_and_adds_upgrade_columns():
    init_db()
    init_db()
    with engine.connect() as conn:
        tables = {
            row[0]
            for row in conn.exec_driver_sql(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        match_cols = {
            row[1] for row in conn.exec_driver_sql("PRAGMA table_info(match_results)")
        }
        history_cols = {
            row[1] for row in conn.exec_driver_sql("PRAGMA table_info(analysis_history)")
        }
        candidate_cols = {
            row[1] for row in conn.exec_driver_sql("PRAGMA table_info(candidates)")
        }
        job_cols = {
            row[1] for row in conn.exec_driver_sql("PRAGMA table_info(job_profiles)")
        }
    expected_tables = {
        "positions",
        "candidates",
        "job_profiles",
        "candidate_profiles",
        "position_candidates",
        "match_results",
        "analysis_history",
    }
    assert expected_tables <= tables
    assert "evaluations" not in tables
    assert "analysis_tasks" not in tables
    assert "chat_messages" not in tables
    assert {"profile_snapshot_json", "report_json"} <= match_cols
    assert {"position_title", "candidate_name", "model"} <= history_cols
    assert "resume_hash" in candidate_cols
    assert "position_type" in job_cols


def test_recover_stale_tasks_marks_failed():
    with SessionLocal() as db:
        task = AnalysisHistory(type="jd_parse", status="processing")
        db.add(task)
        db.commit()
        task_id = task.id
    init_db()
    with SessionLocal() as db:
        task = db.get(AnalysisHistory, task_id)
        assert task.status == "failed"
        assert "重启" in (task.error or "")

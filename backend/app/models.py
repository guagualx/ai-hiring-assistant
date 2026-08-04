from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Position(Base):
    __tablename__ = "positions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    jd_text: Mapped[str] = mapped_column(Text)
    parsed_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending/parsed/failed
    job_status: Mapped[str] = mapped_column(String(20), default="招聘中")  # 招聘中/已完成/暂停
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class JobProfile(Base):
    """岗位画像：AI 分析 JD 后生成的长期资产。"""

    __tablename__ = "job_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    position_id: Mapped[int] = mapped_column(ForeignKey("positions.id"), unique=True)
    position_type: Mapped[str] = mapped_column(String(100), default="")
    core_abilities_json: Mapped[str] = mapped_column(Text, default="{}")
    required_skills_json: Mapped[str] = mapped_column(Text, default="[]")
    plus_skills_json: Mapped[str] = mapped_column(Text, default="[]")
    hidden_requirements_json: Mapped[str] = mapped_column(Text, default="[]")
    hiring_risks_json: Mapped[str] = mapped_column(Text, default="[]")
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    position: Mapped["Position"] = relationship()


class Candidate(Base):
    __tablename__ = "candidates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), default="未命名")
    resume_path: Mapped[str] = mapped_column(String(500))
    raw_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    parsed_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending/parsed/failed
    hr_decision: Mapped[str | None] = mapped_column(String(20), nullable=True)  # 待确认/邀约面试/已淘汰
    resume_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)  # HR 备注（面试时间/联系方式等）
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class CandidateProfile(Base):
    """候选人画像：AI 解析简历后生成的长期资产，可跨岗位复用。"""

    __tablename__ = "candidate_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    candidate_id: Mapped[int] = mapped_column(ForeignKey("candidates.id"), unique=True)
    skills_json: Mapped[str] = mapped_column(Text, default="[]")
    work_experience_json: Mapped[str] = mapped_column(Text, default="[]")
    projects_json: Mapped[str] = mapped_column(Text, default="[]")
    ai_tags_json: Mapped[str] = mapped_column(Text, default="[]")
    strengths_json: Mapped[str] = mapped_column(Text, default="[]")
    weaknesses_json: Mapped[str] = mapped_column(Text, default="[]")
    risks_json: Mapped[str] = mapped_column(Text, default="[]")
    credibility_json: Mapped[str] = mapped_column(Text, default="{}")
    recommendation_direction: Mapped[str | None] = mapped_column(Text, nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    raw_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    candidate: Mapped["Candidate"] = relationship()


class PositionCandidate(Base):
    """岗位-候选人多对多关联。"""

    __tablename__ = "position_candidates"
    __table_args__ = (
        UniqueConstraint("position_id", "candidate_id", name="ux_position_candidate"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    position_id: Mapped[int] = mapped_column(ForeignKey("positions.id"))
    candidate_id: Mapped[int] = mapped_column(ForeignKey("candidates.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)

    position: Mapped["Position"] = relationship()
    candidate: Mapped["Candidate"] = relationship()


class AnalysisHistory(Base):
    """分析历史：记录每次 AI 分析（JD/简历/匹配）。"""

    __tablename__ = "analysis_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    position_id: Mapped[int | None] = mapped_column(ForeignKey("positions.id"), nullable=True)
    candidate_id: Mapped[int | None] = mapped_column(ForeignKey("candidates.id"), nullable=True)
    type: Mapped[str] = mapped_column(String(20))  # jd_parse/resume_parse/match_score
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending/processing/success/failed
    result_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    position_title: Mapped[str | None] = mapped_column(String(200), nullable=True)
    candidate_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)


class MatchResult(Base):
    """匹配结果：岗位画像 × 候选人画像 → 评分报告（含双方画像快照）。"""

    __tablename__ = "match_results"
    __table_args__ = (
        UniqueConstraint("position_id", "candidate_id", name="ux_match_position_candidate"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    position_id: Mapped[int] = mapped_column(ForeignKey("positions.id"))
    candidate_id: Mapped[int] = mapped_column(ForeignKey("candidates.id"))
    scores_json: Mapped[str] = mapped_column(Text)
    strengths_json: Mapped[str] = mapped_column(Text)
    weaknesses_json: Mapped[str] = mapped_column(Text)
    risks_json: Mapped[str] = mapped_column(Text)
    interview_questions_json: Mapped[str] = mapped_column(Text)
    stability_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    credibility_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    profile_snapshot_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    report_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    total_score: Mapped[int] = mapped_column(Integer)
    recommendation: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)

    position: Mapped["Position"] = relationship()
    candidate: Mapped["Candidate"] = relationship()

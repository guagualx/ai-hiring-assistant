import json
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _loads(v):
    if isinstance(v, str) and v:
        try:
            return json.loads(v)
        except json.JSONDecodeError:
            return None
    return v


class PositionCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    jd_text: str = Field(..., min_length=1)


class PositionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    jd_text: str
    parsed_json: Optional[dict] = None
    status: str
    job_status: str = "招聘中"
    created_at: datetime

    @field_validator("parsed_json", mode="before")
    @classmethod
    def _parse_json(cls, v):
        return _loads(v)


class CandidateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    resume_path: str
    raw_text: Optional[str] = None
    parsed_json: Optional[dict] = None
    status: str
    hr_decision: Optional[str] = None
    note: Optional[str] = None
    created_at: datetime

    @field_validator("parsed_json", mode="before")
    @classmethod
    def _parse_json(cls, v):
        return _loads(v)


class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    position_id: Optional[int] = None
    candidate_id: Optional[int] = None
    type: str
    status: str
    result_json: Optional[dict] = None
    error: Optional[str] = None
    created_at: datetime
    finished_at: Optional[datetime] = None

    @field_validator("result_json", mode="before")
    @classmethod
    def _parse_json(cls, v):
        return _loads(v)


class MatchResultOut(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: int
    candidate_id: int
    position_id: int
    scores: dict = Field(validation_alias="scores_json")
    strengths: list[str] = Field(validation_alias="strengths_json")
    weaknesses: list[str] = Field(validation_alias="weaknesses_json")
    risks: list[str] = Field(validation_alias="risks_json")
    interview_questions: list[str] = Field(validation_alias="interview_questions_json")
    stability: Optional[dict] = Field(default=None, validation_alias="stability_json")
    credibility: Optional[dict] = Field(default=None, validation_alias="credibility_json")
    summary: Optional[str] = None
    profile_snapshot: Optional[dict] = Field(default=None, validation_alias="profile_snapshot_json")
    total_score: int
    recommendation: str
    created_at: datetime

    @field_validator(
        "scores",
        "strengths",
        "weaknesses",
        "risks",
        "interview_questions",
        "stability",
        "credibility",
        "profile_snapshot",
        mode="before",
    )
    @classmethod
    def _parse_json(cls, v):
        return _loads(v) if isinstance(v, str) else v


class DashboardStats(BaseModel):
    position_count: int
    candidate_count: int
    task_count: int


class PositionStatusUpdate(BaseModel):
    job_status: str


class DecisionUpdate(BaseModel):
    decision: str


class NoteUpdate(BaseModel):
    note: str = ""


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1)
    password: str = Field(..., min_length=1)


class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=50)
    password: str = Field(..., min_length=1)


class FunnelOut(BaseModel):
    received: int
    high_match: int
    recommended_interview: int
    invited: int
    eliminated: int
    pending_confirmation: int


class ActivityItem(BaseModel):
    id: int
    type: str
    status: str
    text: str
    created_at: datetime
    finished_at: Optional[datetime] = None


class JobProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    position_id: int
    position_type: str
    core_abilities: dict = Field(validation_alias="core_abilities_json")
    required_skills: list[str] = Field(validation_alias="required_skills_json")
    plus_skills: list[str] = Field(validation_alias="plus_skills_json")
    hidden_requirements: list[str] = Field(validation_alias="hidden_requirements_json")
    hiring_risks: list[str] = Field(validation_alias="hiring_risks_json")
    summary: Optional[str] = None
    raw_json: Optional[dict] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    @field_validator(
        "core_abilities",
        "required_skills",
        "plus_skills",
        "hidden_requirements",
        "hiring_risks",
        "raw_json",
        mode="before",
    )
    @classmethod
    def _parse_json(cls, v):
        return _loads(v) if isinstance(v, str) else v


class CandidateProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    candidate_id: int
    skills: list[str] = Field(validation_alias="skills_json")
    work_experience: list[str] = Field(validation_alias="work_experience_json")
    projects: list[str] = Field(validation_alias="projects_json")
    ai_tags: list[str] = Field(validation_alias="ai_tags_json")
    strengths: list[str] = Field(validation_alias="strengths_json")
    weaknesses: list[str] = Field(validation_alias="weaknesses_json")
    risks: list[str] = Field(validation_alias="risks_json")
    credibility: dict = Field(validation_alias="credibility_json")
    recommendation_direction: Optional[str] = None
    summary: Optional[str] = None
    raw_json: Optional[dict] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    @field_validator(
        "skills",
        "work_experience",
        "projects",
        "ai_tags",
        "strengths",
        "weaknesses",
        "risks",
        "credibility",
        "raw_json",
        mode="before",
    )
    @classmethod
    def _parse_json(cls, v):
        return _loads(v) if isinstance(v, str) else v


class PositionProfileDetail(BaseModel):
    position: PositionOut
    profile: Optional[JobProfileOut] = None
    candidate_count: int
    match_count: int


class CandidateProfileDetail(BaseModel):
    candidate: CandidateOut
    profile: Optional[CandidateProfileOut] = None
    positions: list[dict]
    match_results: list[dict]


class HistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    position_id: Optional[int] = None
    candidate_id: Optional[int] = None
    type: str
    status: str
    result_json: Optional[dict] = None
    error: Optional[str] = None
    position_title: Optional[str] = None
    candidate_name: Optional[str] = None
    model: Optional[str] = None
    created_at: datetime
    finished_at: Optional[datetime] = None

    @field_validator("result_json", mode="before")
    @classmethod
    def _parse_json(cls, v):
        return _loads(v)

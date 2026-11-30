"""Pydantic models: the snapshot schema (import) and the records Neo4j stores (read)."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Economy = Literal["Digital", "Care", "Green"]
Difficulty = Literal["Foundation", "Intermediate", "Advanced"]


class Node(BaseModel):
    model_config = ConfigDict(strict=True)
    id: str = Field(min_length=1)
    name: str = Field(min_length=1)


class Sector(Node):
    economy: Economy


class Track(Node):
    sector_id: str


# *Record models are what Neo4j stores; list fields only exist in the snapshot.
class SkillRecord(Node):
    difficulty: Difficulty
    economy: Economy
    transferability: Literal["High", "Medium", "Low"]
    sdfe_priority: bool


class Skill(SkillRecord):
    track_ids: list[str]


class Role(Node):
    sector_id: str
    economy: Economy
    seniority: str


class CourseRecord(Node):
    provider: str
    duration_hours: int = Field(gt=0)
    difficulty: Difficulty
    sfc_funded: bool


class Course(CourseRecord):
    skill_ids: list[str]


class Edge(BaseModel):
    model_config = ConfigDict(strict=True)
    source: str
    target: str
    note: str | None = None


class Edges(BaseModel):
    model_config = ConfigDict(strict=True)
    sector_has_track: list[Edge]
    skill_required_by_role: list[Edge]
    skill_prerequisite_of: list[Edge]


class Learner(Node):
    current_skills: list[str]
    target_role: str


class Dataset(BaseModel):
    model_config = ConfigDict(strict=True)
    sectors: list[Sector]
    skill_tracks: list[Track]
    skills: list[Skill]
    job_roles: list[Role]
    courses: list[Course]
    edges: Edges
    sample_learner_profiles: list[Learner] = []

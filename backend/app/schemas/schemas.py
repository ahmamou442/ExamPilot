from typing import Optional

from pydantic import BaseModel, Field


class Concept(BaseModel):
    name: str
    definition: str = ""
    learning_objective: str = ""
    prerequisites: list[str] = Field(default_factory=list)
    misconceptions: list[str] = Field(default_factory=list)
    source_refs: list[str] = Field(default_factory=list)


class Chapter(BaseModel):
    title: str
    description: str = ""
    concepts: list[Concept] = Field(default_factory=list)


class CourseAnalysis(BaseModel):
    title: str
    description: str = ""
    chapters: list[Chapter] = Field(default_factory=list)


class Question(BaseModel):
    question: str
    options: dict[str, str]
    correct_answer: str
    explanation: str = ""
    concept_id: str = ""
    difficulty: str = "medium"
    source_refs: list[str] = Field(default_factory=list)


class QuestionsOutput(BaseModel):
    questions: list[Question]


class TeachStageOutput(BaseModel):
    content: str
    check_question: Optional[Question] = None


class PlanTask(BaseModel):
    title: str
    description: str
    concept_id: Optional[str] = None
    priority: str = "medium"


class StudyPlanOutput(BaseModel):
    summary: str
    tasks: list[PlanTask] = Field(default_factory=list)

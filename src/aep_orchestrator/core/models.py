from __future__ import annotations
from enum import Enum
from typing import Any
from pydantic import BaseModel, Field

class Risk(str, Enum):
    READ='read'; WRITE='write'; HIGH='high'
class StepStatus(str, Enum):
    PENDING='pending'; RUNNING='running'; WAITING_APPROVAL='waiting_approval'; SUCCEEDED='succeeded'; FAILED='failed'; SKIPPED='skipped'

class UserContext(BaseModel):
    user_id: str
    roles: set[str] = Field(default_factory=set)
    sandbox: str = 'prod'
    tenant_id: str = 'default'

class AgentRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=16000)
    conversation_id: str | None = None
    user: UserContext

class PlanStep(BaseModel):
    id: str
    agent: str
    action: str
    args: dict[str, Any] = Field(default_factory=dict)
    depends_on: list[str] = Field(default_factory=list)
    risk: Risk = Risk.READ
    status: StepStatus = StepStatus.PENDING

class Plan(BaseModel):
    objective: str
    steps: list[PlanStep]

class AgentResult(BaseModel):
    step_id: str
    ok: bool
    data: Any = None
    error: str | None = None

class OrchestrationResponse(BaseModel):
    run_id: str
    status: str
    plan: Plan
    results: list[AgentResult] = Field(default_factory=list)
    summary: str = ''

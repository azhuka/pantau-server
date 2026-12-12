from typing import Literal, Optional
from pydantic import BaseModel, Field


AiProviderType = Literal["gemini", "openai_compatible", "ollama"]


class AiAdvisorConfigUpdate(BaseModel):
    enabled: bool = False
    provider: AiProviderType = "gemini"
    endpoint_url: str = Field(default="", max_length=300)
    model: str = Field(default="gemini-2.5-flash", max_length=120)
    api_key: Optional[str] = Field(default=None, max_length=500)
    clear_api_key: bool = False
    timeout_seconds: int = Field(default=25, ge=5, le=300)


class AiAdvisorRootCause(BaseModel):
    likelihood: Literal["high", "medium", "low"] = "medium"
    cause: str = ""
    evidence: str = ""


class AiAdvisorSolution(BaseModel):
    order: int = 1
    title: str = ""
    steps: str = ""
    suggested_command: str = ""
    risk: Literal["low", "medium", "high"] = "low"


class AiAdvisorAnalysis(BaseModel):
    summary: str = ""
    root_causes: list[AiAdvisorRootCause] = Field(default_factory=list)
    impacts: list[str] = Field(default_factory=list)
    solutions: list[AiAdvisorSolution] = Field(default_factory=list)


class AiAdvisorAskRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=600)


class AiLogAnalyzeRequest(BaseModel):
    source: str = Field(default="system", max_length=120)
    log_text: str = Field(..., min_length=10, max_length=12000)

from pydantic import BaseModel


class ChatRequest(BaseModel):
    message: str
    client_id: str
    thread_id: str


class HealthResponse(BaseModel):
    status: str
    service: str


class ThreadOut(BaseModel):
    id: str
    client_id: str
    title: str
    created_at: str
    updated_at: str


class MessageOut(BaseModel):
    id: str
    thread_id: str
    role: str
    content: str
    created_at: str


class EvalCaseResult(BaseModel):
    case_id: int
    client_id: str
    category: str
    query: str
    expected_answer: str
    actual_answer: str
    passed: bool
    reason: str
    elapsed_ms: float


class EvalRunResponse(BaseModel):
    run_id: str
    total: int
    passed: int
    failed: int
    pass_pct: float
    elapsed_ms: float
    results: list[EvalCaseResult]

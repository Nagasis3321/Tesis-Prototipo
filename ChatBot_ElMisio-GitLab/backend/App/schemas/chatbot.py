from pydantic import BaseModel
from typing import Optional

class DataQuestion(BaseModel):
    question: str
    conversation_id: Optional[int] = None

class DataAnswer(BaseModel):
    conversation_id: int
    message_id: int
    answer: str
    category: Optional[str] = None
    tokens_in: Optional[int] = None
    tokens_out: Optional[int] = None
    latency_ms: Optional[int] = None
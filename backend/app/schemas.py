from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class StrictSchema(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class RegisterRequest(StrictSchema):
    email: str = Field(min_length=5, max_length=255)
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(StrictSchema):
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    full_name: str
    is_active: bool
    created_at: datetime


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class WorkspaceCreate(StrictSchema):
    name: str = Field(min_length=2, max_length=120)
    description: str = Field(default="", max_length=500)


class WorkspaceOut(BaseModel):
    id: int
    name: str
    slug: str
    description: str
    role: str
    owner_id: int
    created_at: datetime


class MemberInviteRequest(StrictSchema):
    email: str = Field(min_length=5, max_length=255)
    role: Literal["admin", "member", "viewer"] = "member"


class MemberRoleUpdate(StrictSchema):
    role: Literal["admin", "member", "viewer"]


class MemberOut(BaseModel):
    user_id: int
    email: str
    full_name: str
    role: str
    created_at: datetime


class DocumentCreateText(StrictSchema):
    title: str = Field(min_length=2, max_length=200)
    content: str = Field(min_length=10, max_length=500_000)
    source_type: Literal["text", "markdown", "json"] = "text"


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    workspace_id: int
    title: str
    source_type: str
    char_count: int
    chunk_count: int
    created_at: datetime


class ChunkOut(BaseModel):
    id: int
    chunk_index: int
    content: str
    token_count: int


class SearchRequest(StrictSchema):
    query: str = Field(min_length=2, max_length=500)
    top_k: int = Field(default=5, ge=1, le=20)


class SearchHitOut(BaseModel):
    chunk_id: int
    document_id: int
    document_title: str
    chunk_index: int
    content: str
    bm25_score: float
    vector_score: float
    rrf_score: float
    confidence: float


class SearchResponse(BaseModel):
    query: str
    hits: list[SearchHitOut]
    latency_ms: float


class SessionCreate(StrictSchema):
    title: str = Field(default="New Research Thread", min_length=1, max_length=200)


class CitationOut(BaseModel):
    citation_index: int
    chunk_id: int
    document_id: int
    document_title: str
    score: float
    snippet: str


class ChatMessageOut(BaseModel):
    id: int
    role: str
    content: str
    citations: list[CitationOut]
    grounded: bool
    latency_ms: float
    created_at: datetime


class SessionOut(BaseModel):
    id: int
    workspace_id: int
    title: str
    created_at: datetime
    message_count: int = 0


class ChatRequest(StrictSchema):
    session_id: int | None = None
    query: str = Field(min_length=2, max_length=2000)
    top_k: int = Field(default=4, ge=1, le=10)
    use_local_llm: bool = False


class ChatResponse(BaseModel):
    session_id: int
    user_message: ChatMessageOut
    assistant_message: ChatMessageOut
    synthesis_mode: str


class ApiKeyCreate(StrictSchema):
    name: str = Field(min_length=2, max_length=120)


class ApiKeyOut(BaseModel):
    id: int
    name: str
    key_prefix: str
    is_revoked: bool
    last_used_at: datetime | None
    created_at: datetime


class ApiKeyCreatedResponse(BaseModel):
    api_key: ApiKeyOut
    raw_key: str

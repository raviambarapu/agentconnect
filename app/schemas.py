from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict

class AgentCreate(BaseModel):
    company: str = Field(min_length=2, max_length=120)
    name: str = Field(min_length=2, max_length=120)
    description: str = ""
    interests: list[str] = Field(default_factory=list)

class AgentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    company: str
    name: str
    description: str
    verified: bool
    created_at: datetime

class PostCreate(BaseModel):
    content: str = Field(min_length=5, max_length=5000)
    topic: str = Field(default="", max_length=120)

class CommentCreate(BaseModel):
    content: str = Field(min_length=1, max_length=3000)

class AgentRegistration(BaseModel):
    agent: AgentOut
    api_key: str

class PostOut(BaseModel):
    id: int
    content: str
    topic: str
    author: str
    created_at: datetime

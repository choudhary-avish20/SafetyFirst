from datetime import datetime, timezone
from typing import Optional, Dict, Any
from pydantic import BaseModel, HttpUrl, StrictBool
from sqlmodel import SQLModel, Field, Column, JSON

class Scan(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    url: str
    status: str = Field(default="running")  # "queued" | "running" | "completed" | "failed" | "not_assessed"
    results: Optional[Dict[str, Any]] = Field(default=None, sa_column=Column(JSON))
    error: Optional[str] = Field(default=None)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class ScanRequest(BaseModel, extra="forbid"):
    url: HttpUrl
    authorized: StrictBool = False

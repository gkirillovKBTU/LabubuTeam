from __future__ import annotations
import uuid
from typing import List, Optional, Sequence, Any
from dataclasses import dataclass
from datetime import datetime


@dataclass
class SchemaEmbeddingItem:
    id: str
    model_name: str
    element_type: str
    element_ref: str
    human_label: Optional[str]
    snippet: Optional[str]
    embedding: List[float]
    created_at: datetime


@dataclass
class HistoryEmbeddingItem:
    id: str
    thread_id: str
    role: str
    text_body: str
    embedding: List[float]
    meta_json: Optional[dict]
    created_at: datetime

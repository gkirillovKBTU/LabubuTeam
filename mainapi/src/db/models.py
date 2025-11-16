import uuid
from sqlalchemy import (
    create_engine, Column, String, Text, DateTime, func, select, insert, Table, MetaData
)
from sqlalchemy.dialects.postgresql import ARRAY, UUID, DOUBLE_PRECISION
from sqlalchemy.orm import declarative_base, Session, sessionmaker
from sqlalchemy.sql import text


Base = declarative_base()
metadata = Base.metadata


class SchemaEmbeddingsModel(Base):
    __tablename__ = "schema_embeddings"
    id = Column(UUID(as_uuid=False), primary_key=True, default=lambda: str(uuid.uuid4()))
    model_name = Column(String, index=True, nullable=True)
    element_type = Column(String, nullable=False)
    element_ref = Column(String, nullable=False)
    human_label = Column(String, nullable=True)
    snippet = Column(Text, nullable=True)
    embedding = Column(ARRAY(DOUBLE_PRECISION), nullable=False)  # float8[]
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class HistoryEmbeddingsModel(Base):
    __tablename__ = "history_embeddings"
    id = Column(UUID(as_uuid=False), primary_key=True, default=lambda: str(uuid.uuid4()))
    thread_id = Column(UUID(as_uuid=False), index=True, nullable=True)
    role = Column(String, nullable=False)
    text_body = Column(Text, nullable=False)
    embedding = Column(ARRAY(DOUBLE_PRECISION), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    # meta_json omitted in ORM model for simplicity; you can add JSONB if needed
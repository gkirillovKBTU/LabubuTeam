from typing import List, Optional, Sequence, Any
from functools import lru_cache

from sqlalchemy import (
    create_engine, Column, String, Text, DateTime, func, select, insert, Table
)
from sqlalchemy.dialects.postgresql import ARRAY, UUID, DOUBLE_PRECISION
from sqlalchemy.orm import declarative_base, Session, sessionmaker
from sqlalchemy.sql import text


from src.helpers.custom_objects import SchemaEmbeddingItem, HistoryEmbeddingItem
from src.db.models import SchemaEmbeddingsModel, HistoryEmbeddingsModel, metadata
from config import settings


class EmbeddingStore:
    """Abstract interface describing embedding storage operations."""

    def save_schema_embedding(self, item: SchemaEmbeddingItem) -> None:
        raise NotImplementedError

    def save_history_embedding(self, item: HistoryEmbeddingItem) -> None:
        raise NotImplementedError

    def retrieve_similar_schema(
        self, query_embedding: Sequence[float], model_name: Optional[str], top_k: int = 5
    ) -> List[SchemaEmbeddingItem]:
        raise NotImplementedError

    def retrieve_similar_history(
        self, query_embedding: Sequence[float], thread_id: Optional[str], top_k: int = 5
    ) -> List[HistoryEmbeddingItem]:
        raise NotImplementedError


class PostgresEmbeddingStore(EmbeddingStore):
    """
    Postgres-backed embedding store using SQLAlchemy.
    Embeddings stored as PostgreSQL float8[].
    Retrieval uses cosine similarity computed in SQL (portable).
    """

    def __init__(self, pg_uri: str, echo: bool = False):
        """
        :param pg_uri: e.g. "postgresql+psycopg2://user:pass@localhost/dbname"
        """
        self.engine = create_engine(pg_uri, echo=echo, future=True)
        self.sessionL = sessionmaker(bind=self.engine, expire_on_commit=False)
        # create tables if they don't exist
        # MetaData.create_all(bind=self.engine)

    def save_schema_embedding(self, item: SchemaEmbeddingItem) -> None:
        stmt = insert(SchemaEmbeddingsModel).values(
            id=item.id,
            model_name=item.model_name,
            element_type=item.element_type,
            element_ref=item.element_ref,
            human_label=item.human_label,
            snippet=item.snippet,
            embedding=item.embedding
        ).on_conflict_do_update(
            index_elements=['id'],
            set_={
                "model_name": item.model_name,
                "element_type": item.element_type,
                "element_ref": item.element_ref,
                "human_label": item.human_label,
                "snippet": item.snippet,
                "embedding": item.embedding
            }
        )

        with self.sessionL() as s:
            s.execute(stmt)
            s.commit()

    def save_history_embedding(self, item: HistoryEmbeddingItem) -> None:
        stmt = insert(HistoryEmbeddingsModel).values(
            id=item.id,
            thread_id=item.thread_id,
            role=item.role,
            text_body=item.text_body,
            embedding=item.embedding
        ).on_conflict_do_update(
            index_elements=['id'],
            set_={
                "thread_id": item.thread_id,
                "role": item.role,
                "text_body": item.text_body,
                "embedding": item.embedding
            }
        )
        with self.sessionL() as s:
            s.execute(stmt)
            s.commit()

    # -- Retrieval helpers --
    def _cosine_rank_query(self, table_name: str, embedding_col: str, q_param_name: str, where_clause: Optional[str], limit: int):

        where_sql = f"WHERE {where_clause}" if where_clause else ""
        sql = f"""
        SELECT
            *,
            (
                -- dot product
                (SELECT SUM(a*b) FROM unnest({embedding_col}) WITH ORDINALITY AS t1(a, idx)
                 JOIN unnest(:{q_param_name}) WITH ORDINALITY AS t2(b, idx2) ON t1.idx = t2.idx2)
                /
                -- product of norms
                (sqrt((SELECT SUM(x*x) FROM unnest({embedding_col}) x)) * sqrt((SELECT SUM(y*y) FROM unnest(:{q_param_name}) y)))
            ) AS cosine_sim
        FROM {table_name}
        {where_sql}
        ORDER BY cosine_sim DESC NULLS LAST
        LIMIT :limit
        ;
        """
        return text(sql)

    def retrieve_similar_schema(
        self, query_embedding: Sequence[float], model_name: Optional[str] = None, top_k: int = 5
    ) -> List[SchemaEmbeddingItem]:
        where = "model_name = :model_name" if model_name else None
        stmt = self._cosine_rank_query(
            table_name="schema_embeddings",
            embedding_col="embedding",
            q_param_name="q_vec",
            where_clause=where,
            limit=top_k
        )
        params = {"q_vec": list(query_embedding), "limit": top_k}
        if model_name:
            params["model_name"] = model_name

        with self.engine.connect() as conn:
            rows = conn.execute(stmt, params).fetchall()

        results: List[SchemaEmbeddingItem] = []
        for r in rows:
            # map row to dataclass
            results.append(
                SchemaEmbeddingItem(
                    id=str(r["id"]),
                    model_name=r["model_name"],
                    element_type=r["element_type"],
                    element_ref=r["element_ref"],
                    human_label=r.get("human_label"),
                    snippet=r.get("snippet"),
                    embedding=r["embedding"],
                    created_at=r["created_at"]
                )
            )
        return results

    def retrieve_similar_history(
        self, query_embedding: Sequence[float], thread_id: Optional[str] = None, top_k: int = 5
    ) -> List[HistoryEmbeddingItem]:
        where = "thread_id = :thread_id" if thread_id else None
        stmt = self._cosine_rank_query(
            table_name="history_embeddings",
            embedding_col="embedding",
            q_param_name="q_vec",
            where_clause=where,
            limit=top_k
        )
        params = {"q_vec": list(query_embedding), "limit": top_k}
        if thread_id:
            params["thread_id"] = thread_id

        with self.engine.connect() as conn:
            rows = conn.execute(stmt, params).fetchall()

        results: List[HistoryEmbeddingItem] = []
        for r in rows:
            results.append(
                HistoryEmbeddingItem(
                    id=str(r["id"]),
                    thread_id=str(r.get("thread_id")) if r.get("thread_id") else None,
                    role=r["role"],
                    text_body=r["text_body"],
                    embedding=r["embedding"],
                    meta_json=None,
                    created_at=r["created_at"]
                )
            )
        return results


@lru_cache()
def get_default_retriever() -> EmbeddingStore:
    """Return a cached PostgresEmbeddingStore initialized from settings.DATABASE_URL.

    Raises RuntimeError if the DATABASE_URL setting is not configured.
    """
    pg_uri = settings.DATABASE_URL
    if not pg_uri:
        raise RuntimeError("DATABASE_URL is not configured; cannot initialize PostgresEmbeddingStore")
    return PostgresEmbeddingStore(pg_uri)
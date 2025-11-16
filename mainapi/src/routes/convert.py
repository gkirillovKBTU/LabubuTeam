import logging

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from src.helpers.schemas import ConvertRequest, ConvertResponse
from src.service.auth import get_bearer_token
from src.service.nl2sql import nl_to_sql, generate_output, get_query_embedding
from src.helpers.utils import contains_forbidden
from src.service.retriever import EmbeddingStore, get_default_retriever
from src.mcp.client import MCPClient
from config import settings

router = APIRouter(prefix="", tags=["convert"])

logger = logging.getLogger(__name__)


@router.post("/convert", response_model=ConvertResponse)
async def convert(
    req: ConvertRequest,
    verbose: Optional[bool] = False,
    retriever: EmbeddingStore = Depends(get_default_retriever),
    token: str = Depends(get_bearer_token),
    mcp_client: MCPClient = Depends()
) -> ConvertResponse:
    if contains_forbidden(req.nl):
        raise HTTPException(
            status_code=400, detail="Prompt contains forbidden operations"
        )

    additional_context = ""
    text = ""
    try:
        embeddings = get_query_embedding(req.nl, settings.VLLM_MODEL)
        additional_context_schema = retriever.retrieve_similar_schema(embeddings, settings.VLLM_MODEL)
        additional_context_history = retriever.retrieve_similar_history(embeddings, settings.VLLM_MODEL)
        additional_context = additional_context_schema + additional_context_history

    except Exception as e:
        logger.error(f"RAG failed, {e}")

    result = await nl_to_sql(req.nl,
                             req.dialect,
                             additional_context=additional_context)

    sql_text = result.get("sql", None)
    if (sql_text is None):
        return ConvertResponse(
            data="Error occured",
            meta={"explain": result.get("explain")},
        )
    data = mcp_client.raw_query(sql_text, token)

    if verbose:
        text = generate_output(data)

    return ConvertResponse(
        data=data,
        text=text,
        meta={"explain": result.get("explain")},
    )

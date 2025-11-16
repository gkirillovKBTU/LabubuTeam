from typing import Optional, Dict, Any
import asyncio
import logging
import os
try:
    import sqlparse
except Exception:  # pragma: no cover - optional dependency
    sqlparse = None


from vllm import LLM, SamplingParams
from vllm.sampling_params import GuidedDecodingParams
import openai
import requests

from config import settings
from src.service.grammar import simplified_sql_grammar

_llm_client = None

# Module logger
logger = logging.getLogger(__name__)


def _get_llm():
    """Return a lazily-initialized vLLM LLM instance.

    NOTE: The model identifier must be available on the host running this code
    (local path or HF model id). We choose a placeholder model id here; you
    should configure it via environment or change this to a local path.
    """
    global _llm_client
    if _llm_client is None:
        if LLM is None:
            raise RuntimeError(
                "vllm is not installed. Please install the 'vllm' package."
            )
        _llm_client = LLM(model=settings.VLLM_MODEL)
    return _llm_client


def _strip_markdown(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        # remove fenced code block markers
        text = text.strip('`')
    return text.strip()


def _is_valid_sql(text: str) -> bool:
    """Very lightweight SQL validation using sqlparse. Returns True when
    sqlparse can produce at least one statement.
    """
    if sqlparse is None:
        # If sqlparse isn't installed, we cannot reliably validate.
        return False
    try:
        parsed = sqlparse.parse(text)
        return bool(parsed and len(parsed) > 0)
    except Exception:
        return False


def _generate_sync(prompt: str, max_tokens: int = 512, structured:bool = True) -> str:
    """Blocking wrapper around vLLM generate API. Returns the text of the
    first output.
    """
    llm = _get_llm()

    # Constrained decoding configuration required
    guided_decoding_params = None
    if structured: guided_decoding_params = GuidedDecodingParams(grammar=simplified_sql_grammar)
    sampling_params = SamplingParams(
        temperature=0.0,
        top_p=0.95,
        max_tokens=max_tokens,
        guided_decoding=guided_decoding_params
    )
    outputs = llm.generate(prompt, sampling_params=sampling_params)
    logger.info("vLLM generate outputs: %s", outputs)
    for out in outputs:
        if out.outputs:
            return out.outputs[0].text
    return ""


def _call_external_api(prompt: str, max_tokens: int = 512, structured:bool  = True) -> str:
    """Call an external OpenAI-like API (prefer `openai` package if present,
    fallback to a direct HTTP request to OPENAI_API_BASE.

    Environment variables used (all optional, with sensible defaults):
    - OPENAI_API_KEY
    - OPENAI_API_BASE (e.g. https://api.openai.com)
    - OPENAI_API_MODEL (e.g. gpt-4o or gpt-4)
    """
    model = settings.OPENAI_API_MODEL
    api_key = settings.OPENAI_API_KEY
    api_base = settings.OPENAI_API_BASE

    if not api_key:
        raise RuntimeError("OPENAI_API_KEY settings is not set")

    # Prefer official openai package when available
    extra_body = None
    if structured:
        extra_body = dict(
                    guided_grammar=simplified_sql_grammar
            )       

    if openai is not None:
        if api_key:
            openai.api_key = api_key
        if api_base:
            openai.api_base = api_base
        try:
            resp = openai.ChatCompletion.create(
                model=model,
                messages=[
                          {"role": "system", "content": "You are an assistant that outputs ONLY a single SQL statement with no explanation."},
                          {"role": "user", "content": prompt}
                         ],
                max_tokens=max_tokens,
                temperature=0.0,
                extra_body=extra_body
            )
            if resp and resp.choices:
                return resp.choices[0].message.get("content", "") if isinstance(resp.choices[0].message, dict) else resp.choices[0].message
        except Exception:
            pass

    # url = api_base.rstrip("/") + "/v1/chat/completions"
    # headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    # payload = {
    #     "model": model,
    #     "messages": [
    #         # {"role": "system", "content": "You are an assistant that outputs ONLY a single SQL statement with no explanation."},
    #         {"role": "user", "content": prompt},
    #     ],
    #     "max_tokens": max_tokens,
    #     "temperature": 0.0,
    # }
    # resp = requests.post(url, headers=headers, json=payload, timeout=30)
    # resp.raise_for_status()
    # data = resp.json()

    # try:
    #     return data["choices"][0]["message"]["content"]
    # except Exception:
    #     # Best-effort: try other shapes
    #     try:
    #         return data["choices"][0]["text"]
    #     except Exception:
    #         return ""

def get_query_embedding(query: str, model_name: Optional[str] = None) -> List[float]:
    # Dummy embedding for example; replace with real model call
    return [float(ord(c)) / 100 for c in query][:512]

async def generate_output(data: str, backend: str = "vllm") -> Dict[str, Any]:
    """Convert natural language to SQL using vLLM.

    Strategy:
    - Generate with a clear system prompt asking for SQL only.
    - Parse and validate with sqlparse. If invalid, retry once with a stricter
      instruction asking for a single valid SQL statement and no surrounding
      markdown or commentary.

    This is an approximation of "context-free constrained decoding" by
    validating and re-prompting. For strict token-level CFG enforcement you
    would need to build a token-level acceptor and plug it into vLLM's
    constrained decoding API (advanced).
    """
    backend = (backend or "vllm").lower()

    prompt = f"Received data: {data}\n\n--"
    if backend in ("vllm", "local"):

        try:
            generated = await asyncio.to_thread(_generate_sync, prompt, 512, False)
            return generated
        except RuntimeError as e:
            logger.exception("vLLM unavailable: %s", e)
            return {
                "sql": None,
                "explain": "vllm_unavailable",
            }

    if backend in ("openai", "api", "external"):
        try:
            generated = await asyncio.to_thread(_call_external_api, prompt, 512, False)
            return generated
        except Exception as e:
            logger.exception("External API unavailable: %s", e)
            return {"sql": None,
                    "explain": "api_unavailable"}

    logger.warning("Failed to generate valid SQL for NL (external API): %s", nl[:200])

    raise ValueError(f"Unknown backend: {backend}")


async def nl_to_sql(nl: str, dialect: Optional[str] = None, backend: str = "vllm", additional_context: str = "") -> Dict[str, Any]:
    """Convert natural language to SQL using vLLM.

    Strategy:
    - Generate with a clear system prompt asking for SQL only.
    - Parse and validate with sqlparse. If invalid, retry once with a stricter
      instruction asking for a single valid SQL statement and no surrounding
      markdown or commentary.

    This is an approximation of "context-free constrained decoding" by
    validating and re-prompting. For strict token-level CFG enforcement you
    would need to build a token-level acceptor and plug it into vLLM's
    constrained decoding API (advanced).
    """
    backend = (backend or "vllm").lower()
    system_prompt = (
        "You are an assistant that converts natural language into a single "
        "SQL statement. Output ONLY the SQL statement and nothing else.Do "
        "NOT add explanations, delimiters, or markdown."
    )

    # try:

    prompt = f"{system_prompt}\nRelated context: {additional_context}\n\n-- Natural language:\n{nl}\n\n-- SQL:"
    if backend in ("vllm", "local"):

        try:
            sql_text = await asyncio.to_thread(_generate_sync, prompt)
        except RuntimeError as e:
            logger.exception("vLLM unavailable: %s", e)
            return {
                "sql": None,
                "explain": "vllm_unavailable",
            }

        sql_text = _strip_markdown(sql_text)

        if _is_valid_sql(sql_text):
            return {
                "sql": sql_text,
                "explain": "generated",
            }

        logger.warning("Failed to generate valid SQL for NL (vLLM): %s", nl[:200])

        return {
            "sql": None,
            "explain": "failed_validation",
        }

    if backend in ("openai", "api", "external"):
        try:
            generated = await asyncio.to_thread(_call_external_api, prompt)
        except Exception as e:
            logger.exception("External API unavailable: %s", e)
            return {"sql": None,
                    "explain": "api_unavailable"}

        sql_text = _strip_markdown(generated)
        if _is_valid_sql(sql_text):
            return {"sql": sql_text, "explain": "generated_api"}

    logger.warning("Failed to generate valid SQL for NL (external API): %s", nl[:200])

    raise ValueError(f"Unknown backend: {backend}")

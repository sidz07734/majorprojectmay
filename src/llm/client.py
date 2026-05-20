from typing import TypeVar
from openai import OpenAI
from pydantic import BaseModel

from src import config
from src.utils.logger import log

T = TypeVar("T", bound=BaseModel)

_client: OpenAI | None = None


def get_client() -> OpenAI:
    global _client
    if _client is None:
        if not config.OPENAI_API_KEY:
            raise RuntimeError("OPENAI_API_KEY is not set in .env")
        _client = OpenAI(api_key=config.OPENAI_API_KEY)
    return _client


def parse(model: str, system: str, user: str, schema: type[T], temperature: float = 0.0) -> T:
    """Single structured-output call. Returns a parsed pydantic instance."""
    client = get_client()
    completion = client.beta.chat.completions.parse(
        model=model,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        response_format=schema,
        temperature=temperature,
    )
    msg = completion.choices[0].message
    if msg.refusal:
        log.warning(f"[llm] refusal: {msg.refusal}")
        raise RuntimeError(f"LLM refusal: {msg.refusal}")
    if msg.parsed is None:
        raise RuntimeError("LLM returned no parsed response")
    return msg.parsed

"""
Free LLM providers for Raziel.

Every provider listed here exposes an OpenAI-compatible endpoint, so a single
client (langchain_openai.ChatOpenAI with a custom base_url) covers all of them.

Each pipeline stage is configured independently through environment variables:

    <STAGE>_PROVIDER     groq | openrouter | ollama | gemini   (default: groq)
    <STAGE>_MODEL        model id for that provider            (default per stage)
    <STAGE>_TEMPERATURE  sampling temperature in [0.0, 2.0]    (default per stage)

Stages:
    CONTEXT   first pass: extracts context from the query    (was Gemini)
    RESPONSE  builds the final answer                        (was GPT-4o)
    REVIEW    optional reviewer that adds or approves        (was Claude)

API keys:
    GROQ_API_KEY        https://console.groq.com/keys          (free tier, no card)
    OPENROUTER_API_KEY  https://openrouter.ai/keys             (use models ending in ":free")
    GEMINI_API_KEY      https://aistudio.google.com/apikey     (free tier of AI Studio)
    Ollama runs locally and needs no key (OLLAMA_BASE_URL to change the host).
"""
from __future__ import annotations

import logging
import math
import os
from dataclasses import dataclass
from typing import Optional

from langchain_openai import ChatOpenAI

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ProviderSpec:
    base_url: str
    key_env: Optional[str]  # None = no key required (local)


PROVIDERS: dict[str, ProviderSpec] = {
    "groq": ProviderSpec("https://api.groq.com/openai/v1", "GROQ_API_KEY"),
    "openrouter": ProviderSpec("https://openrouter.ai/api/v1", "OPENROUTER_API_KEY"),
    "gemini": ProviderSpec(
        "https://generativelanguage.googleapis.com/v1beta/openai/", "GEMINI_API_KEY"
    ),
    "ollama": ProviderSpec("http://localhost:11434/v1", None),
}

DEFAULT_MODELS: dict[str, dict[str, str]] = {
    "groq": {
        "CONTEXT": "openai/gpt-oss-20b",
        "RESPONSE": "openai/gpt-oss-120b",
        "REVIEW": "openai/gpt-oss-120b",
    },
    "openrouter": {
        "CONTEXT": "meta-llama/llama-3.3-70b-instruct:free",
        "RESPONSE": "meta-llama/llama-3.3-70b-instruct:free",
        "REVIEW": "meta-llama/llama-3.3-70b-instruct:free",
    },
    # gemini-2.0-flash was shut down on 2026-06-01; see
    # https://ai.google.dev/gemini-api/docs/deprecations . Flash-Lite has a
    # much larger free daily quota than Flash, which suits a public server.
    "gemini": {
        "CONTEXT": "gemini-3.5-flash-lite",
        "RESPONSE": "gemini-3.5-flash-lite",
        "REVIEW": "gemini-3.5-flash-lite",
    },
    "ollama": {
        "CONTEXT": "llama3.2",
        "RESPONSE": "llama3.2",
        "REVIEW": "llama3.2",
    },
}


@dataclass
class StageModel:
    stage: str
    provider: str
    model: str
    llm: Optional[ChatOpenAI]
    error: Optional[str] = None

    @property
    def available(self) -> bool:
        return self.llm is not None

    @property
    def label(self) -> str:
        return f"{self.provider}/{self.model}"


def resolve_stage_temperature(stage: str, default: float) -> float:
    """Return the sampling temperature for *stage* from ``<STAGE>_TEMPERATURE``.

    Empty or unset values return *default*. Invalid or out-of-range values
    (outside ``[0.0, 2.0]`` or non-finite) log a warning and fall back to *default*.
    """
    env_name = f"{stage.upper()}_TEMPERATURE"
    raw = os.getenv(env_name)
    if raw is None or not raw.strip():
        return default

    try:
        value = float(raw.strip())
    except ValueError:
        logger.warning(f"Invalid {env_name}='{raw}'; using default {default}")
        return default

    if not math.isfinite(value) or not (0.0 <= value <= 2.0):
        logger.warning(f"Out-of-range {env_name}='{raw}' (expected 0.0..2.0); using default {default}")
        return default

    return value


def _build_client(stage: str, provider: str, model: Optional[str], temperature: float,
                  max_tokens: Optional[int]) -> StageModel:
    """Build one OpenAI-compatible client for *provider*, or a StageModel with the error."""
    spec = PROVIDERS.get(provider)
    if spec is None:
        msg = f"Unknown provider '{provider}' for {stage} (options: {', '.join(PROVIDERS)})"
        logger.error(msg)
        return StageModel(stage, provider, "", None, msg)

    model = model or DEFAULT_MODELS[provider][stage]

    if spec.key_env:
        api_key = os.getenv(spec.key_env)
        if not api_key:
            msg = f"{spec.key_env} not set - {stage} stage disabled"
            logger.warning(msg)
            return StageModel(stage, provider, model, None, msg)
    else:
        api_key = "ollama"  # the client requires a value; Ollama ignores it

    base_url = spec.base_url
    if provider == "ollama":
        base_url = os.getenv("OLLAMA_BASE_URL", base_url)

    try:
        llm = ChatOpenAI(
            model=model,
            api_key=api_key,
            base_url=base_url,
            temperature=temperature,
            max_tokens=max_tokens,
            timeout=60,
            max_retries=2,
        )
        return StageModel(stage, provider, model, llm)
    except Exception as e:  # pragma: no cover - construction rarely fails
        msg = f"{stage} init failed: {type(e).__name__}: {e}"
        logger.error(msg)
        return StageModel(stage, provider, model, None, msg)


def build_stage_model(stage: str, temperature: float = 0.7, max_tokens: Optional[int] = None) -> StageModel:
    """Build the chat model for one pipeline stage from environment variables.

    ``<STAGE>_FALLBACK_PROVIDER`` (and optionally ``<STAGE>_FALLBACK_MODEL``)
    adds a second provider that is tried when the first one fails, for
    example when its free daily quota is used up.
    """
    stage = stage.upper()
    temperature = resolve_stage_temperature(stage, temperature)
    provider = os.getenv(f"{stage}_PROVIDER", "groq").strip().lower()
    primary = _build_client(stage, provider, os.getenv(f"{stage}_MODEL"), temperature, max_tokens)

    fallback_provider = (os.getenv(f"{stage}_FALLBACK_PROVIDER") or "").strip().lower()
    if not fallback_provider:
        if primary.available:
            logger.info(f"{stage} stage ready: {primary.label}")
        return primary

    fallback = _build_client(stage, fallback_provider, os.getenv(f"{stage}_FALLBACK_MODEL"),
                             temperature, max_tokens)
    if not fallback.available:
        logger.warning(f"{stage} fallback unavailable: {fallback.error}")
        if primary.available:
            logger.info(f"{stage} stage ready: {primary.label}")
        return primary
    if not primary.available:
        logger.warning(f"{stage} primary unavailable ({primary.error}); using {fallback.label}")
        return fallback

    combined = StageModel(
        stage, f"{primary.provider}+{fallback.provider}",
        f"{primary.model} (fallback {fallback.label})",
        primary.llm.with_fallbacks([fallback.llm]),
    )
    logger.info(f"{stage} stage ready: {primary.label}, fallback {fallback.label}")
    return combined

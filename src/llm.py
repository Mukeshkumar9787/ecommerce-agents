"""LLM Provider Factory supporting Google Gemini models."""

import logging
import os
from typing import Optional
from langchain_core.language_models import BaseChatModel
from src.config import get_settings

logger = logging.getLogger(__name__)


def get_gemini_llm(
    model: Optional[str] = None,
    temperature: float = 0.0,
    with_fallbacks: bool = True,
) -> Optional[BaseChatModel]:
    """
    Instantiate and return a ChatGoogleGenerativeAI model configured with GEMINI_API_KEY.
    Includes built-in fallback chain to GEMINI_FALLBACK_MODEL (e.g. Gemini Pro)
    if the primary model encounters rate limits or errors.

    Args:
        model: Model name override (defaults to GEMINI_MODEL setting, e.g. gemini-2.5-flash).
        temperature: Sampling temperature.
        with_fallbacks: Whether to attach secondary Gemini fallback model.

    Returns:
        ChatGoogleGenerativeAI instance if API key is provided, or None if in offline/mock mode.
    """
    settings = get_settings()
    api_key = (
        settings.effective_gemini_api_key
        or os.environ.get("GEMINI_API_KEY", "")
        or os.environ.get("GOOGLE_API_KEY", "")
    )
    primary_model_name = model or settings.GEMINI_MODEL or "gemini-2.5-flash"
    fallback_model_name = settings.GEMINI_FALLBACK_MODEL or "gemini-1.5-pro"

    if not api_key or api_key.startswith("your-") or api_key == "mock-key":
        logger.debug("No active GEMINI_API_KEY configured. Running in offline/deterministic mode.")
        return None

    try:
        from langchain_google_genai import ChatGoogleGenerativeAI

        primary_llm = ChatGoogleGenerativeAI(
            model=primary_model_name,
            google_api_key=api_key,
            temperature=temperature,
            max_retries=2,
        )

        if with_fallbacks and fallback_model_name and fallback_model_name != primary_model_name:
            secondary_llm = ChatGoogleGenerativeAI(
                model=fallback_model_name,
                google_api_key=api_key,
                temperature=temperature,
                max_retries=2,
            )
            # Production resilience: bind fallback model chain
            resilient_llm = primary_llm.with_fallbacks([secondary_llm])
            logger.info(
                "Initialized Gemini LLM (primary='%s', fallback='%s')",
                primary_model_name,
                fallback_model_name,
            )
            return resilient_llm

        logger.info("Initialized Gemini LLM with model='%s'", primary_model_name)
        return primary_llm
    except Exception as exc:
        logger.warning("Could not initialize ChatGoogleGenerativeAI: %s", exc)
        return None

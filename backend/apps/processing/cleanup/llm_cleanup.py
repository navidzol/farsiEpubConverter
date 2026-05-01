import hashlib
import json
import logging
import os

import requests

logger = logging.getLogger(__name__)

# Cache cleaned text to avoid re-processing identical blocks
_cleanup_cache: dict[str, str] = {}

CLEANUP_PROMPT = """You are correcting OCR output from a Persian/Farsi text.
Fix OCR errors, broken words, spacing issues, and punctuation.
Do NOT rewrite the style or modernize the language.
Do NOT add new content or summarize.
Do NOT translate.
Return ONLY the corrected Persian text, nothing else."""


def cleanup_text(text: str, provider: str = "anthropic") -> str:
    """
    Clean up OCR text using an LLM.

    Args:
        text: Raw or normalized OCR text to clean.
        provider: LLM provider ("anthropic", "openai", or "ollama" for local).

    Returns:
        Cleaned text, or original text if cleanup fails.
    """
    if not text or not text.strip():
        return text

    # Check cache
    cache_key = hashlib.sha256(text.encode()).hexdigest()
    if cache_key in _cleanup_cache:
        logger.debug("LLM cleanup cache hit for key %s", cache_key[:12])
        return _cleanup_cache[cache_key]

    try:
        if provider == "anthropic":
            result = _call_anthropic(text)
        elif provider == "openai":
            result = _call_openai(text)
        elif provider == "ollama":
            result = _call_ollama(text)
        else:
            logger.warning("Unknown LLM provider: %s", provider)
            return text

        _cleanup_cache[cache_key] = result
        return result
    except Exception as e:
        logger.error("LLM cleanup failed: %s", e)
        return text


def _call_anthropic(text: str) -> str:
    """Call Anthropic Claude API for text cleanup."""
    api_key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not api_key:
        raise ValueError("ANTHROPIC_API_KEY not set")

    response = requests.post(
        "https://api.anthropic.com/v1/messages",
        headers={
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        },
        json={
            "model": "claude-haiku-4-5-20251001",
            "max_tokens": 4096,
            "messages": [
                {"role": "user", "content": f"{CLEANUP_PROMPT}\n\n---\n\n{text}"}
            ],
        },
        timeout=30,
    )
    response.raise_for_status()
    data = response.json()
    return data["content"][0]["text"]


def _call_openai(text: str) -> str:
    """Call OpenAI API for text cleanup."""
    api_key = os.environ.get("OPENAI_API_KEY", "")
    if not api_key:
        raise ValueError("OPENAI_API_KEY not set")

    response = requests.post(
        "https://api.openai.com/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        json={
            "model": "gpt-4o-mini",
            "messages": [
                {"role": "system", "content": CLEANUP_PROMPT},
                {"role": "user", "content": text},
            ],
            "max_tokens": 4096,
        },
        timeout=30,
    )
    response.raise_for_status()
    data = response.json()
    return data["choices"][0]["message"]["content"]


def _call_ollama(text: str) -> str:
    """Call local Ollama server for text cleanup."""
    ollama_url = os.environ.get("OLLAMA_URL", "http://localhost:11434")
    model = os.environ.get("OLLAMA_MODEL", "llama3")

    response = requests.post(
        f"{ollama_url}/api/generate",
        json={
            "model": model,
            "prompt": f"{CLEANUP_PROMPT}\n\n---\n\n{text}",
            "stream": False,
        },
        timeout=60,
    )
    response.raise_for_status()
    data = response.json()
    return data["response"]


def should_cleanup(confidence: float, threshold: float = 70.0) -> bool:
    """Determine if a page needs LLM cleanup based on confidence."""
    return 0 < confidence < threshold


def cleanup_page_blocks(
    text: str, max_block_size: int = 2000, provider: str = "anthropic"
) -> str:
    """
    Split text into blocks and clean each one.
    Never send entire book to LLM at once.

    Args:
        text: Full page text to clean.
        max_block_size: Maximum characters per LLM request.
        provider: LLM provider name.

    Returns:
        Cleaned text with all blocks joined.
    """
    if not text or not text.strip():
        return text

    if len(text) <= max_block_size:
        return cleanup_text(text, provider)

    # Split on paragraph boundaries
    paragraphs = text.split("\n\n")
    current_block: list[str] = []
    current_size = 0
    cleaned_blocks: list[str] = []

    for para in paragraphs:
        if current_size + len(para) > max_block_size and current_block:
            block_text = "\n\n".join(current_block)
            cleaned_blocks.append(cleanup_text(block_text, provider))
            current_block = []
            current_size = 0
        current_block.append(para)
        current_size += len(para)

    if current_block:
        block_text = "\n\n".join(current_block)
        cleaned_blocks.append(cleanup_text(block_text, provider))

    return "\n\n".join(cleaned_blocks)

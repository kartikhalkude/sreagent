import os
from dataclasses import dataclass

_runtime_overrides = {}


@dataclass(frozen=True)
class LLMConfig:
    provider: str
    model: str
    api_key: str


def get_llm_config() -> LLMConfig:
    provider = _runtime_overrides.get("provider", os.getenv("LLM_PROVIDER", "openrouter")).strip().lower()
    model = _runtime_overrides.get("model", os.getenv("LLM_MODEL", "nvidia/nemotron-3-ultra:free")).strip()

    if provider == "openrouter":
        api_key = _runtime_overrides.get("api_key", os.getenv("OPENROUTER_API_KEY", "")).strip()
        if not api_key:
            raise RuntimeError("OPENROUTER_API_KEY is missing")
        return LLMConfig(provider=provider, model=model, api_key=api_key)

    if provider == "gemini":
        api_key = _runtime_overrides.get("api_key", os.getenv("GEMINI_API_KEY", "")).strip()
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY is missing")
        return LLMConfig(provider=provider, model=_runtime_overrides.get("model", os.getenv("GEMINI_MODEL", "gemini-2.5-flash")), api_key=api_key)

    raise RuntimeError(f"Unsupported LLM_PROVIDER: {provider}. Use openrouter or gemini.")


def set_runtime_llm_config(provider: str, model: str, api_key: str = "") -> dict:
    provider = provider.strip().lower()
    model = model.strip()
    if provider not in ("openrouter", "gemini"):
        raise ValueError("Unsupported provider. Use openrouter or gemini.")
    if not model:
        raise ValueError("Model is required")

    _runtime_overrides["provider"] = provider
    _runtime_overrides["model"] = model
    if api_key:
        _runtime_overrides["api_key"] = api_key
    else:
        _runtime_overrides.pop("api_key", None)
    return get_llm_status()


def clear_runtime_llm_config() -> None:
    _runtime_overrides.clear()


def get_llm_status() -> dict:
    provider = _runtime_overrides.get("provider", os.getenv("LLM_PROVIDER", "openrouter")).strip().lower()
    model = _runtime_overrides.get("model", os.getenv("LLM_MODEL", "nvidia/nemotron-3-ultra:free")).strip()
    api_key = _runtime_overrides.get("api_key", os.getenv("OPENROUTER_API_KEY", "") if provider == "openrouter" else os.getenv("GEMINI_API_KEY", "")).strip()
    masked = f"************{api_key[-4:]}" if len(api_key) > 4 else ("************" if api_key else "")
    return {
        "provider": provider,
        "model": model,
        "api_key_configured": bool(api_key),
        "api_key_masked": masked or None,
        "connection": "Not checked",
    }

import os


def create_adk_model():
    from agent.model_config import get_llm_config

    config = get_llm_config()
    if config.provider == "openrouter":
        os.environ["OPENROUTER_API_KEY"] = config.api_key
        from google.adk.models.lite_llm import LiteLlm
        return LiteLlm(model=f"openrouter/{config.model}", timeout=60)

    from google.adk import Agent
    os.environ["GOOGLE_GENAI_API_KEY"] = config.api_key
    return config.model

import os
import httpx


class OpenRouterError(RuntimeError):
    pass


async def generate_openrouter_json(prompt: str, model: str, api_key: str, timeout: float = 60.0) -> dict:
    """Call OpenRouter with a JSON-only response contract. This is evidence-grounded reporting, not remediation."""
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": os.getenv("OPENROUTER_SITE_URL", "http://localhost"),
        "X-Title": os.getenv("OPENROUTER_APP_NAME", "Local SRE Agent"),
    }
    payload = {
        "model": model,
        "temperature": 0,
        "messages": [
            {"role": "system", "content": "You are an SRE report generator. Analyze only the supplied evidence. Never invent telemetry or claim remediation success. Return valid JSON only."},
            {"role": "user", "content": prompt},
        ],
        "response_format": {"type": "json_object"},
    }

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post("https://openrouter.ai/api/v1/chat/completions", headers=headers, json=payload)
    except httpx.TimeoutException as exc:
        raise OpenRouterError("OpenRouter request timed out") from exc
    except httpx.RequestError as exc:
        raise OpenRouterError(f"OpenRouter connection failed: {exc}") from exc

    if response.status_code == 429:
        raise OpenRouterError("OpenRouter rate limit reached")
    if response.status_code >= 400:
        raise OpenRouterError(f"OpenRouter returned HTTP {response.status_code}: {response.text[:300]}")

    try:
        body = response.json()
        content = body["choices"][0]["message"]["content"]
        import json
        parsed = json.loads(content)
        if not isinstance(parsed, dict):
            raise ValueError("response is not a JSON object")
        return parsed
    except (KeyError, ValueError, json.JSONDecodeError) as exc:
        raise OpenRouterError("OpenRouter returned a malformed or unavailable structured response") from exc

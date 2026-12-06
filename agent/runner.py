import asyncio
import os
from dotenv import load_dotenv
from google.adk import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types
from agent.model_config import get_llm_config

load_dotenv()

async def investigate(user_query: str, approved: bool = False):
    try:
        config = get_llm_config()
    except RuntimeError as exc:
        return f"ERROR: {exc}. No remediation was executed."

    from agent.agent import root_agent

    service = InMemorySessionService()
    await service.create_session(app_name="sre-agent-poc", user_id="local-sre", session_id="incident")
    runner = Runner(app_name="sre-agent-poc", agent=root_agent, session_service=service)
    approval_text = "Explicit human approval: APPROVED for rollback v1." if approved else "Explicit human approval: NOT APPROVED. Do not call rollback."
    message = types.Content(role="user", parts=[types.Part(text=f"LLM provider: {config.provider}. LLM model: {config.model}.\n{approval_text}\n\n{user_query}")])
    events = []
    async for event in runner.run_async(user_id="local-sre", session_id="incident", new_message=message):
        events.append(event)
    text = []
    for event in events:
        content = getattr(event, "content", None)
        if content:
            for part in content.parts:
                if getattr(part, "text", None):
                    text.append(part.text)
    return "\n".join(text) if text else "ERROR: the configured LLM returned no investigation report."

if __name__ == "__main__":
    print(asyncio.run(investigate(input("SRE instruction: "))))

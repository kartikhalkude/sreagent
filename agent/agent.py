import os
from google.adk import Agent
from google.adk.tools.mcp_tool.mcp_toolset import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StreamableHTTPConnectionParams
from agent.prompts import SYSTEM_INSTRUCTION
from agent.model_factory import create_adk_model

mcp_toolset = McpToolset(
    connection_params=StreamableHTTPConnectionParams(
        url=os.getenv("MCP_URL", "http://127.0.0.1:8081/mcp"),
        timeout=10.0,
    ),
    require_confirmation=True,
)

root_agent = Agent(
    name="sre_investigator",
    model=create_adk_model(),
    instruction=SYSTEM_INSTRUCTION,
    tools=[mcp_toolset],
)

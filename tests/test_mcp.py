import pytest
from mcp import Client
from mcp_server.server import mcp

@pytest.mark.asyncio
async def test_mcp_tool_discovery_and_deployment_tool():
    async with Client(mcp) as client:
        result = await client.list_tools()
        names = {tool.name for tool in result.tools}
        assert "get_service_health_tool" in names
        assert "get_metrics_tool" in names
        assert "rollback_deployment_tool" in names

        health = await client.call_tool("get_service_health_tool", {})
        assert health is not None

        deployment = await client.call_tool("get_current_deployment_tool", {})
        assert deployment is not None

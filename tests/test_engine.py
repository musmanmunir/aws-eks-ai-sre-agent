
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

import app.agent.engine as engine


@pytest.mark.anyio
async def test_investigate_incident(monkeypatch):
    # Mock MCP tools.
    tool_names = [
        "inspect_nodes",
        "inspect_pods",
        "inspect_deployments",
        "inspect_pod_logs",
        "inspect_pod_events",
        "inspect_aws_identity",
        "inspect_ec2_instances",
        "inspect_cloudwatch_logs",
    ]

    mcp_tools = [
        SimpleNamespace(
            name=name,
            description=f"Mock {name}",
            input_schema={"type": "object", "properties": {}},
        )
        for name in tool_names
    ]

    # Mock baseline MCP output.
    baseline_outputs = {
        "inspect_nodes": "[]",
        "inspect_pods": json.dumps([
            {"name": "nginx-abc", "phase": "Pending"}
        ]),
        "inspect_deployments": "[]",
    }

    async def fake_call_tool(name, arguments):
        return SimpleNamespace(
            is_error=False,
            content=[
                SimpleNamespace(
                    text=baseline_outputs.get(
                        name,
                        '[{"reason": "ImagePullBackOff"}]',
                    )
                )
            ],
            structured_content=None,
        )

    fake_mcp_client = SimpleNamespace(
        list_tools=AsyncMock(
            return_value=SimpleNamespace(tools=mcp_tools)
        ),
        call_tool=AsyncMock(side_effect=fake_call_tool),
    )

    class FakeMCPContext:
        async def __aenter__(self):
            return fake_mcp_client

        async def __aexit__(self, *args):
            return None

    monkeypatch.setattr(
        engine,
        "Client",
        lambda _: FakeMCPContext(),
    )

    # Mock DeepSeek response.
    fake_message = SimpleNamespace(
        content=(
            "SYMPTOMS:\n"
            "- nginx pod is Pending.\n\n"
            "LIKELY CAUSES:\n"
            "- Image pull failure.\n\n"
            "EVIDENCE:\n"
            "- Pod inspection shows ImagePullBackOff.\n\n"
            "RECOMMENDATIONS:\n"
            "- Check registry DNS connectivity."
        ),
        tool_calls=None,
        model_dump=lambda **kwargs: {
            "role": "assistant",
            "content": "Investigation completed.",
        },
    )

    fake_deepseek = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(
                create=AsyncMock(
                    return_value=SimpleNamespace(
                        choices=[
                            SimpleNamespace(message=fake_message)
                        ]
                    )
                )
            )
        )
    )

    monkeypatch.setattr(
        engine,
        "create_deepseek_client",
        lambda: fake_deepseek,
    )

    result = await engine.investigate_incident(
        incident="nginx pod is stuck in Pending state",
        namespace="default",
        severity="high",
    )

    assert result["status"] == "completed"
    assert "SYMPTOMS:" in result["report"]
    assert "Image pull failure" in result["report"]

    assert result["tools_called"] == [
        "inspect_nodes",
        "inspect_pods",
        "inspect_deployments",
    ]

    assert result["failures"] == []

    fake_deepseek.chat.completions.create.assert_awaited_once()
    fake_mcp_client.list_tools.assert_awaited_once()

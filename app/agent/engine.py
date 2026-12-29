
import json
import os

from dotenv import load_dotenv
from openai import AsyncOpenAI
from mcp import Client

from app.tools.mcp_server import mcp

load_dotenv()

DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-flash")

MAX_TOOL_ROUNDS = 3
MAX_TOOL_CALLS = 8
MAX_TOOL_OUTPUT = 6000

ALLOWED_TOOLS = {
    "inspect_pods",
    "inspect_deployments",
    "inspect_nodes",
    "inspect_pod_logs",
    "inspect_pod_events",
    "inspect_aws_identity",
    "inspect_ec2_instances",
    "inspect_cloudwatch_logs",
}

SYSTEM_PROMPT = """
You are an AI Site Reliability Engineering incident investigator.

Investigate incidents using the available read-only AWS and Kubernetes tools.

Rules:
1. Base conclusions on actual tool output, not assumptions.
2. Never invent infrastructure data, pod names, logs, or metrics.
3. Distinguish observed evidence from possible causes.
4. Do not claim a root cause is confirmed unless evidence supports it.
5. Never modify infrastructure or perform remediation.
6. Only inspect logs and events for pod names supplied by inspection evidence.
7. Only inspect resources in the namespace specified by the user.
8. If evidence is unavailable, explicitly say so.
9. Recommend safe next steps for a human operator.
10. Keep the report concise and technically useful.

Return these sections:

SYMPTOMS:
LIKELY CAUSES:
EVIDENCE:
RECOMMENDATIONS:
"""


def create_deepseek_client():
    """Create the DeepSeek API client."""

    api_key = os.getenv("DEEPSEEK_API_KEY")

    if not api_key:
        raise RuntimeError("DEEPSEEK_API_KEY is missing")

    return AsyncOpenAI(
        api_key=api_key,
        base_url="https://api.deepseek.com",
    )


def convert_mcp_tools(mcp_tools, discovered_pods):
    """Expose only permitted MCP tools."""

    deepseek_tools = []

    for tool in mcp_tools:
        if tool.name not in ALLOWED_TOOLS:
            continue

        if tool.name in {
            "inspect_pod_logs",
            "inspect_pod_events",
        } and not discovered_pods:
            continue

        deepseek_tools.append({
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description or tool.name,
                "parameters": tool.input_schema,
            },
        })

    return deepseek_tools


def extract_tool_result(result):
    """Convert MCP response content into readable text."""

    output = []

    for item in result.content:
        item_text = getattr(item, "text", None)

        if item_text:
            output.append(item_text)
        else:
            output.append(str(item))

    # Include structured content when available.
    structured = getattr(result, "structured_content", None)

    if structured and not output:
        output.append(json.dumps(structured, default=str))

    return "\n".join(output)[:MAX_TOOL_OUTPUT]


def discover_pod_names(pod_output):
    """Extract actual pod names from Kubernetes inspection output."""

    try:
        data = json.loads(pod_output)
    except (json.JSONDecodeError, TypeError):
        # MCP may return one JSON object per text content block.
        data = []

        for line in pod_output.splitlines():
            try:
                item = json.loads(line)
                if isinstance(item, dict):
                    data.append(item)
            except json.JSONDecodeError:
                continue

    if isinstance(data, dict):
        data = data.get("result", data.get("pods", []))

    if not isinstance(data, list):
        return set()

    return {
        pod["name"]
        for pod in data
        if isinstance(pod, dict)
        and isinstance(pod.get("name"), str)
    }


async def call_inspection_tool(client, name, arguments):
    """Execute an MCP inspection tool."""

    try:
        result = await client.call_tool(name, arguments)

        # MCP 2.x uses is_error, not isError.
        if result.is_error:
            error_output = extract_tool_result(result)

            return False, error_output or (
                "MCP reported a tool execution error."
            )

        return True, extract_tool_result(result)

    except Exception as exc:
        return False, (
            f"Tool execution error: {type(exc).__name__}"
        )


def validate_pod_inspection(
    tool_name,
    arguments,
    discovered_pods,
    namespace,
):
    """Restrict pod logs and events to discovered pods."""

    if tool_name not in {
        "inspect_pod_logs",
        "inspect_pod_events",
    }:
        return True, None

    pod_name = arguments.get("pod_name")
    requested_namespace = arguments.get("namespace", "default")

    if pod_name not in discovered_pods:
        return False, (
            "Pod inspection rejected: pod name must come "
            "from discovered Kubernetes inspection results."
        )

    if requested_namespace != namespace:
        return False, (
            "Pod inspection rejected: namespace must match "
            "the investigation namespace."
        )

    return True, None


async def investigate_incident(incident, namespace, severity):
    """Investigate an incident using evidence-first MCP execution."""

    deepseek = create_deepseek_client()

    failures = []
    tools_called = []
    total_tool_calls = 0

    async with Client(mcp) as mcp_client:

        mcp_response = await mcp_client.list_tools()

        available_tools = {
            tool.name: tool
            for tool in mcp_response.tools
        }

        # Step 1: Collect baseline Kubernetes evidence.
        baseline_tools = [
            ("inspect_nodes", {}),
            ("inspect_pods", {"namespace": namespace}),
            ("inspect_deployments", {"namespace": namespace}),
        ]

        baseline_evidence = []
        discovered_pods = set()

        for tool_name, arguments in baseline_tools:
            total_tool_calls += 1
            tools_called.append(tool_name)

            if tool_name not in available_tools:
                message = "Tool unavailable"

                failures.append(f"{tool_name}: {message}")
                baseline_evidence.append(
                    f"{tool_name} FAILED: {message}"
                )
                continue

            success, output = await call_inspection_tool(
                mcp_client,
                tool_name,
                arguments,
            )

            if success:
                baseline_evidence.append(
                    f"{tool_name} result:\n{output}"
                )

                if tool_name == "inspect_pods":
                    discovered_pods = discover_pod_names(output)

            else:
                failures.append(f"{tool_name}: {output}")

                baseline_evidence.append(
                    f"{tool_name} FAILED: {output}"
                )

        # Step 2: Give the model the permitted inspection tools.
        tools = convert_mcp_tools(
            mcp_response.tools,
            discovered_pods,
        )

        messages = [
            {
                "role": "system",
                "content": SYSTEM_PROMPT,
            },
            {
                "role": "user",
                "content": (
                    f"Incident: {incident}\n"
                    f"Namespace: {namespace}\n"
                    f"Severity: {severity}\n\n"
                    "Baseline Kubernetes evidence:\n"
                    + "\n\n".join(baseline_evidence)
                    + "\n\n"
                    "Analyze the evidence. Inspect relevant pod events "
                    "and logs where useful. Use AWS tools only when "
                    "relevant. Do not assume a root cause."
                ),
            },
        ]

        report = None

        # Step 3: Allow limited additional evidence collection.
        for _ in range(MAX_TOOL_ROUNDS):

            response = await deepseek.chat.completions.create(
                model=DEEPSEEK_MODEL,
                messages=messages,
                tools=tools,
                tool_choice="auto" if tools else "none",
                max_tokens=1000,
                extra_body={
                    "thinking": {
                        "type": "disabled"
                    }
                },
            )

            assistant_message = response.choices[0].message

            messages.append(
                assistant_message.model_dump(exclude_none=True)
            )

            tool_calls = assistant_message.tool_calls

            if not tool_calls:
                report = assistant_message.content or (
                    "The model returned an empty investigation report."
                )
                break

            for tool_call in tool_calls:

                tool_name = tool_call.function.name

                try:
                    arguments = json.loads(
                        tool_call.function.arguments
                    )
                except (json.JSONDecodeError, TypeError):
                    arguments = None

                if total_tool_calls >= MAX_TOOL_CALLS:
                    success = False
                    output = "Tool-call limit reached."

                elif tool_name not in ALLOWED_TOOLS:
                    success = False
                    output = "Tool is not permitted."

                elif not isinstance(arguments, dict):
                    success = False
                    output = "Invalid tool arguments."

                elif tool_name not in available_tools:
                    success = False
                    output = "Tool is unavailable."

                else:
                    allowed, rejection_reason = validate_pod_inspection(
                        tool_name,
                        arguments,
                        discovered_pods,
                        namespace,
                    )

                    if not allowed:
                        success = False
                        output = rejection_reason

                    else:
                        total_tool_calls += 1
                        tools_called.append(tool_name)

                        success, output = await call_inspection_tool(
                            mcp_client,
                            tool_name,
                            arguments,
                        )

                if not success:
                    failures.append(f"{tool_name}: {output}")

                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": output,
                })

        # Step 4: Request a final report if tool rounds are exhausted.
        if report is None:

            final_response = await deepseek.chat.completions.create(
                model=DEEPSEEK_MODEL,
                messages=messages + [{
                    "role": "user",
                    "content": (
                        "The investigation tool-call limit has been reached. "
                        "Provide your final report using only the evidence "
                        "collected. Clearly disclose missing evidence."
                    ),
                }],
                max_tokens=1000,
                extra_body={
                    "thinking": {
                        "type": "disabled"
                    }
                },
            )

            report = (
                final_response.choices[0].message.content
                or "Investigation ended without a report."
            )

    return {
        "report": report,
        "tools_called": tools_called,
        "failures": failures,
        "status": "partial" if failures else "completed",
    }

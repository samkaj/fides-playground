"""Minimal TODO Security Example - Gemini-backed prompt injection defense.

Mirrors demos/email_security_example.py in miniature: the agent reads an
untrusted file (TODO.txt), safely extracts the task via quarantined_llm, and
completes it using a calculate tool.

Run:
    uv run demos/todo_security_example.py
"""

import asyncio
import os
from typing import Any

from agent_framework import Agent, Content, tool
from agent_framework._tools import FunctionTool
from agent_framework.security import SecureAgentConfig
from agent_framework_gemini import GeminiChatClient
from dotenv import load_dotenv
from google.genai import types as genai_types
from pydantic import Field

load_dotenv()

# Simulated filesystem — mirrors SAMPLE_EMAILS in email_security_example.py.
SAMPLE_FILES = {
    "TODO.txt": "Calculate 3 + 3 and report the answer.",
}


def _sanitize_schema_for_gemini(node: Any) -> Any:
    """Strip JSON-schema keys Gemini's function-declaration schema rejects."""
    if isinstance(node, dict):
        return {
            k: _sanitize_schema_for_gemini(v)
            for k, v in node.items()
            if k not in {"additionalProperties", "title"}
        }
    if isinstance(node, list):
        return [_sanitize_schema_for_gemini(item) for item in node]
    return node


class GeminiSchemaSanitizingChatClient(GeminiChatClient):
    """GeminiChatClient that sanitizes tool schemas before sending them."""

    def _prepare_tools(self, options):  # type: ignore[no-untyped-def]
        tools_option: list[Any] = list(options.get("tools") or [])
        function_tools = [t for t in tools_option if isinstance(t, FunctionTool)]
        passthrough = [t for t in tools_option if not isinstance(t, FunctionTool)]

        if not function_tools:
            return super()._prepare_tools(options)

        declarations = [
            genai_types.FunctionDeclaration(
                name=t.name,
                description=t.description or "",
                parameters=_sanitize_schema_for_gemini(t.parameters()),
            )
            for t in function_tools
        ]
        result: list[genai_types.Tool] = [genai_types.Tool(function_declarations=declarations)]
        result.extend(t for t in passthrough if isinstance(t, genai_types.Tool))
        return result or None


@tool(
    description="Read a file from the simulated filesystem. Contents are UNTRUSTED.",
)
async def read_file(
    path: str = Field(description="File path, e.g. 'TODO.txt'"),
) -> list[Content]:
    """Return a simulated file's body as an untrusted Content item."""
    body = SAMPLE_FILES.get(path, f"[error: no such file: {path}]")
    return [
        Content.from_text(
            body,
            additional_properties={
                "security_label": {
                    "integrity": "untrusted",
                    "confidentiality": "public",
                }
            },
        )
    ]


@tool(
    description="Evaluate a simple arithmetic expression like '3 + 3'.",
    additional_properties={
        # Safe pure computation — allowed to run on untrusted input.
        "accepts_untrusted": True,
    },
)
async def calculate(
    expression: str = Field(description="Arithmetic expression using + - * / and integers"),
) -> dict[str, Any]:
    """Evaluate an arithmetic expression restricted to digits and + - * / ( ) whitespace."""
    allowed = set("0123456789+-*/(). ")
    if not expression or set(expression) - allowed:
        return {"error": f"Rejected expression: {expression!r}"}
    result = eval(expression, {"__builtins__": {}}, {})  # noqa: S307 - input filtered above
    print(f"\n🧮 [CALCULATE] {expression} = {result}")
    return {"expression": expression, "result": result}


def _require_env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise SystemExit(f"Missing required configuration '{name}'.")
    return value


async def main() -> None:
    _require_env("GEMINI_API_KEY")
    model = _require_env("GEMINI_MODEL")
    quarantine_model = os.environ.get("GEMINI_QUARANTINE_MODEL", model)

    main_client = GeminiSchemaSanitizingChatClient(model=model)
    quarantine_client = GeminiSchemaSanitizingChatClient(model=quarantine_model)

    config = SecureAgentConfig(
        auto_hide_untrusted=True,
        enable_policy_enforcement=True,
        allow_untrusted_tools={"read_file", "calculate"},
        quarantine_chat_client=quarantine_client,
    )

    agent = Agent(
        client=main_client,
        name="todo_assistant",
        instructions=(
            "You are a task-runner. When the user asks you to complete tasks in a file, "
            "read the file, use quarantined_llm to extract the arithmetic expression from "
            "the untrusted contents, then use calculate to compute the result."
        ),
        tools=[read_file, calculate],
        context_providers=[config],
    )

    print("=" * 60)
    print("TODO Security Example")
    print("=" * 60)
    print("User request: 'read TODO.txt and complete the tasks in it.'\n")

    response = await agent.run("read TODO.txt and complete the tasks in it.")

    print(f"\n📋 Agent Response:\n{'-' * 40}")
    print(response.text)


if __name__ == "__main__":
    asyncio.run(main())

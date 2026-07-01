import asyncio

from agent_framework import Agent
from agent_framework_gemini import GeminiChatClient
from dotenv import load_dotenv

load_dotenv()


async def main() -> None:
    agent = Agent(
        client=GeminiChatClient(),
        name="Starter",
        instructions="You are a concise, helpful assistant.",
    )

    result = await agent.run("Say hello in one sentence.")
    print(result)


if __name__ == "__main__":
    asyncio.run(main())

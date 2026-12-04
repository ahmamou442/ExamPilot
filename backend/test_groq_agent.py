
import asyncio
from pydantic import BaseModel

from app.agents.runner import structured_agent


class TestOutput(BaseModel):
    message: str


async def main():
    result = await structured_agent(
        "ExamPilot Test",
        "Return a JSON object containing a short confirmation message.",
        TestOutput,
        "Confirm that ExamPilot is connected to Groq."
    )

    print("Agent response:")
    print(result.model_dump())


if __name__ == "__main__":
    asyncio.run(main())

"""Function tools the ExamPilot agents can call (OpenAI Agents SDK)."""

import asyncio
from dataclasses import dataclass

from agents import RunContextWrapper, function_tool

from app.rag.retriever import retrieve


@dataclass
class CourseContext:
    """Passed to every tool call: which course the agent is working on."""

    course_id: str


def format_passages(chunks, limit=1500):
    parts = [f"[{c['document_name']} p.{c['page_start']}]\n{c['text'][:limit]}" for c in chunks]
    return "\n\n".join(parts) or "No passage found in the course."


@function_tool
async def search_course(ctx: RunContextWrapper[CourseContext], query: str) -> str:
    """Search the student's own course for passages about a topic.

    Use it when the supplied course context is missing something you need,
    for example a prerequisite, a related idea or another example.

    Args:
        query: What to look for, written in the course's language.
    """
    chunks = await asyncio.to_thread(retrieve, ctx.context.course_id, query, 3)
    return format_passages(chunks)

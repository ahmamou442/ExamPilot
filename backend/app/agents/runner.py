"""Runs one ExamPilot agent with the OpenAI Agents SDK and returns a validated Pydantic object.

Each call builds an `Agent` (name, instructions, tools, Pydantic output type) and
runs it with `Runner.run`. The SDK handles the tool-calling loop and parses the
final answer into the output type.

Returns None when no AI key is configured (demo mode), so callers can use
their offline fallback. Raises AIServiceError when the provider fails.
"""

import asyncio
import logging

from app.core.config import LLM_API_KEY, LLM_BASE_URL, LLM_PROVIDER, LLM_TIMEOUT, MODEL
from app.core.errors import AIServiceError

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 2
MAX_TURNS = 6  # model answers + tool calls in one run

# Reasoning models (o-series, gpt-5) do not accept a temperature.
TEMPERATURE = None if MODEL.startswith(("o", "gpt-5")) else 0.3

_client = None
_client_loop = None
_tracing_ready = False


def get_client():
    """Reuse one OpenAI-compatible client per event loop (its connections belong to that loop)."""
    global _client, _client_loop
    loop = asyncio.get_running_loop()
    if _client is None or _client_loop is not loop:
        from openai import AsyncOpenAI

        _client = AsyncOpenAI(api_key=LLM_API_KEY, base_url=LLM_BASE_URL, timeout=LLM_TIMEOUT, max_retries=2)
        _client_loop = loop
    return _client


def _setup_tracing():
    """With OpenAI, every agent run shows up in the OpenAI dashboard (Logs > Traces)."""
    global _tracing_ready
    if _tracing_ready:
        return
    from agents import set_tracing_disabled, set_tracing_export_api_key

    if LLM_PROVIDER == "openai":
        set_tracing_export_api_key(LLM_API_KEY)
    else:
        set_tracing_disabled(True)
    _tracing_ready = True


def get_model():
    """OpenAI uses the Responses API; other providers (Groq) use Chat Completions."""
    from agents import OpenAIChatCompletionsModel, OpenAIResponsesModel

    if LLM_PROVIDER == "openai":
        return OpenAIResponsesModel(model=MODEL, openai_client=get_client())
    return OpenAIChatCompletionsModel(model=MODEL, openai_client=get_client())


async def structured_agent(name, instructions, output_type, input_text, tools=None, context=None):
    """Run the agent `name` and return an `output_type` object (None in demo mode).

    `tools` are SDK function tools the agent may call; `context` is passed to them.
    """
    if not LLM_API_KEY:
        return None

    from agents import Agent, AgentOutputSchema, ModelSettings, RunConfig, Runner
    from agents.exceptions import AgentsException, MaxTurnsExceeded, ModelBehaviorError
    from openai import APIError, APIStatusError, APITimeoutError, AuthenticationError, RateLimitError

    _setup_tracing()
    agent = Agent(
        name=name,
        instructions=instructions,
        model=get_model(),
        tools=tools or [],
        # Not strict: some outputs use free-form maps (e.g. answer options A-D).
        output_type=AgentOutputSchema(output_type, strict_json_schema=False),
        model_settings=ModelSettings(temperature=TEMPERATURE),
    )

    run_input = input_text
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            result = await Runner.run(
                agent,
                run_input,
                context=context,
                max_turns=MAX_TURNS,
                run_config=RunConfig(workflow_name=f"ExamPilot - {name}"),
            )
            output = result.final_output
            if isinstance(output, output_type):
                return output
            return output_type.model_validate(output)
        except ModelBehaviorError as exc:
            # The answer did not match the schema: ask once more, saying what was wrong.
            problem = str(exc)[:600]
            logger.warning("%s: invalid answer on attempt %s: %s", name, attempt, problem)
            run_input = (
                input_text
                + "\n\nYour previous answer did not match the required JSON format. Problem:\n"
                + problem
                + "\nAnswer again with a valid object."
            )
        except MaxTurnsExceeded as exc:
            raise AIServiceError(f"The AI ({name}) took too many steps. Try again.") from exc
        except AuthenticationError as exc:
            raise AIServiceError("The AI provider rejected the API key. Check the key in backend/.env.") from exc
        except RateLimitError as exc:
            raise AIServiceError("The AI provider's rate limit was reached. Wait a minute and try again.") from exc
        except APITimeoutError as exc:
            raise AIServiceError("The AI provider took too long to answer. Try again.") from exc
        except APIStatusError as exc:
            if exc.status_code == 413:
                raise AIServiceError(
                    "Too much course text for your AI plan's limit. "
                    "Lower ANALYSIS_CONTEXT_CHARS and QUESTION_CONTEXT_CHARS in backend/.env."
                ) from exc
            if exc.status_code == 404:
                raise AIServiceError(f"The AI model '{MODEL}' was not found. Check the model name in backend/.env.") from exc
            logger.exception("%s: AI provider error", name)
            raise AIServiceError(f"The AI provider returned an error: {exc.message}") from exc
        except APIError as exc:
            logger.exception("%s: AI provider error", name)
            raise AIServiceError(f"The AI provider returned an error: {exc.message}") from exc
        except AgentsException as exc:
            logger.exception("%s: agent run failed", name)
            raise AIServiceError(f"The AI ({name}) could not finish. Try again.") from exc
        except (ValueError, TypeError) as exc:
            logger.warning("%s: unusable answer on attempt %s: %s", name, attempt, exc)

    raise AIServiceError(f"The AI ({name}) did not return a usable answer. Try again.")

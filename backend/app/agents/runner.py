# import json
# from app.core.config import API_KEY, MODEL
# async def structured_agent(name,instructions,output_type,input_text):
#     if not API_KEY: return None
#     from agents import Agent, Runner
#     agent=Agent(name=name,instructions=instructions,model=MODEL,output_type=output_type)
#     result=await Runner.run(agent,input_text)
#     return result.final_output


import json
from openai import OpenAI

from app.core.config import (
    LLM_API_KEY,
    LLM_BASE_URL,
    MODEL,
)


async def structured_agent(name, instructions, output_type, input_text):
    if not LLM_API_KEY:
        return None

    schema = output_type.model_json_schema()

    system_prompt = (
        instructions
        + "\n\nIMPORTANT OUTPUT RULES:"
        + "\nReturn one valid JSON object."
        + "\nFollow the supplied JSON schema exactly."
        + "\nUse the exact property names from the schema."
        + "\nDo not rename, translate, or invent property names."
        + "\nDo not wrap the response in another object."
        + "\nDo not include Markdown or explanations outside JSON."
        + "\n\nRequired JSON schema:\n"
        + json.dumps(schema)
    )

    client = OpenAI(
        api_key=LLM_API_KEY,
        base_url=LLM_BASE_URL
    )

    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {
                "role": "system",
                "content": system_prompt
            },
            {
                "role": "user",
                "content": input_text
            }
        ],
        response_format={"type": "json_object"}
    )

    content = response.choices[0].message.content

    if not content:
        raise ValueError(f"{name} returned an empty response.")

    return output_type.model_validate_json(content)

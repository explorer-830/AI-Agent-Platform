import json
import logging
import os
from functools import lru_cache

from dotenv import load_dotenv
from openai import OpenAI

from backend.prompts import templates as prompts

logger = logging.getLogger(__name__)
MODEL = "deepseek-v4-flash"


@lru_cache(maxsize=1)
def get_client() -> OpenAI:
    load_dotenv()
    return OpenAI(base_url="https://api.deepseek.com", api_key=os.getenv("Deepseek_API_KEY"))


def request_text(prompt: str) -> str:
    response = get_client().chat.completions.create(
        model=MODEL,
        messages=[{"role": "system", "content": prompt}],
    )
    return response.choices[0].message.content


def request_json(system_prompt, payload, contract, validator=None):
    """Validate JSON/semantics; allow one correction, never accept invalid output."""
    schema = json.dumps(contract.model_json_schema(), ensure_ascii=False)
    instruction = system_prompt + prompts.JSON_SCHEMA_TEMPLATE.format(schema=schema)
    correction_reason = ""
    for attempt in range(2):
        correction = prompts.CORRECTION_TEMPLATE.format(reason=correction_reason) if correction_reason else ""
        response = get_client().chat.completions.create(
            model=MODEL, temperature=0,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": instruction + correction},
                {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
            ],
        )
        try:
            result = contract.model_validate_json(response.choices[0].message.content or "")
            if validator is not None:
                validator(result)
            return result
        except ValueError as exc:
            # Do not echo a malformed model response back as new instructions.
            correction_reason = json.dumps(exc.errors(include_input=False, include_url=False),
                                           ensure_ascii=False, default=str)[:600] if hasattr(exc, "errors") else str(exc)[:600]
            if attempt == 1:
                raise
            logger.warning("Model JSON validation failed; requesting one correction: %s", type(exc).__name__)
    raise RuntimeError("Model correction attempts exhausted")

import os
import subprocess

from groq import BadRequestError, Groq
from pydantic import BaseModel, ValidationError


MODEL = "openai/gpt-oss-120b"
#MODEL = os.environ.get("LLM_MODEL", "openai/gpt-oss-120b")
class Finding(BaseModel):
    function: str
    problem: str
    severity: str 


class Review(BaseModel):
    findings: list[Finding]


EXAMPLE = '{"findings": [{"function": "name", "problem": "what is wrong", "severity": "high"}]}'

# Groq makes the model follow this schema, which keeps the JSON valid.
REVIEW_FORMAT = {
    "type": "json_schema",
    "json_schema": {
        "name": "review",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                "findings": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "function": {"type": "string"},
                            "problem": {"type": "string"},
                            "severity": {"type": "string", "enum": ["high", "medium", "low"]},
                        },
                        "required": ["function", "problem", "severity"],
                        "additionalProperties": False,
                    },
                },
            },
            "required": ["findings"],
            "additionalProperties": False,
        },
    },
}


def is_bad_json(error):
    return "json_validate_failed" in str(error)


def ask_llm(prompt, attempts=3):
    client = Groq(api_key=os.environ["GROQ_API_KEY"], max_retries=6)
    for attempt in range(attempts):
        try:
            response = client.chat.completions.create(
                model=MODEL,
                messages=[
                    {"role": "system", "content": "Reply only with a JSON object shaped "
                     "exactly like this example (use an empty list if there are no bugs): "
                     + EXAMPLE},
                    {"role": "user", "content": prompt},
                ],
                response_format=REVIEW_FORMAT,
            )
            return Review.model_validate_json(response.choices[0].message.content or "")
        except (BadRequestError, ValidationError) as error:
            if isinstance(error, BadRequestError) and not is_bad_json(error):
                raise
            print(f"  (bad JSON from the model, retry {attempt + 1}/{attempts})")
    # An empty review would look like "no bugs found", so report the problem instead.
    raise RuntimeError(f"The model returned bad JSON {attempts} times, please try again")


def main():
    diff = subprocess.run(["git", "diff"], capture_output=True, text=True).stdout
    review = ask_llm(f"You are a code reviewer. Find real bugs in this diff.\n\n{diff}")
    for f in review.findings:
        print(f"[{f.severity}] {f.function}: {f.problem}")


if __name__ == "__main__":
    main()

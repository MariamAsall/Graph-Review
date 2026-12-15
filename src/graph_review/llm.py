import os
import subprocess
from groq import Groq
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


def ask_llm(prompt, attempts=3):
    client = Groq(api_key=os.environ["GROQ_API_KEY"], max_retries=6)
    for attempt in range(attempts):
        response = client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": "Reply only with a JSON object shaped "
                 "exactly like this example (use an empty list if there are no bugs): "
                 + EXAMPLE},
                {"role": "user", "content": prompt},
            ],
            response_format={"type": "json_object"},
        )
        try:
            return Review.model_validate_json(response.choices[0].message.content)
        except ValidationError:
            print(f"  (bad JSON from the model, retry {attempt + 1}/{attempts})")
    return Review(findings=[])

def main():
    diff = subprocess.run(["git", "diff"], capture_output=True, text=True).stdout
    review = ask_llm(f"You are a code reviewer. Find real bugs in this diff.\n\n{diff}")
    for f in review.findings:
        print(f"[{f.severity}] {f.function}: {f.problem}")


if __name__ == "__main__":
    main()
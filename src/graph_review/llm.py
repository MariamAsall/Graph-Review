import os
import subprocess
from groq import Groq
from pydantic import BaseModel

MODEL = "openai/gpt-oss-120b"


class Finding(BaseModel):
    function: str
    problem: str
    severity: str 


class Review(BaseModel):
    findings: list[Finding]


def ask_llm(prompt):
    client = Groq(api_key=os.environ["GROQ_API_KEY"], max_retries=6)
    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": "Reply only with JSON matching this schema: "
             + str(Review.model_json_schema())},
            {"role": "user", "content": prompt},
        ],
        response_format={"type": "json_object"},
    )
    return Review.model_validate_json(response.choices[0].message.content)


def main():
    diff = subprocess.run(["git", "diff"], capture_output=True, text=True).stdout
    review = ask_llm(f"You are a code reviewer. Find real bugs in this diff.\n\n{diff}")
    for f in review.findings:
        print(f"[{f.severity}] {f.function}: {f.problem}")


if __name__ == "__main__":
    main()
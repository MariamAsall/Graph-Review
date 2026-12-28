from types import SimpleNamespace

import httpx
import pytest
from groq import BadRequestError

from graph_review import llm

GOOD = '{"findings": [{"function": "echo", "problem": "says \\"hi\\"", "severity": "high"}]}'


def groq_error(code):
    response = httpx.Response(400, request=httpx.Request("POST", "https://api.groq.com"))
    return BadRequestError(f"Error code: 400 - {code}", response=response, body=None)


@pytest.fixture
def answers(monkeypatch):
    """Replace Groq with a list of prepared answers."""
    queue = []

    def create(**options):
        answer = queue.pop(0)
        if isinstance(answer, Exception):
            raise answer
        message = SimpleNamespace(content=answer)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])

    completions = SimpleNamespace(create=create)
    client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
    monkeypatch.setenv("GROQ_API_KEY", "test")
    monkeypatch.setattr(llm, "Groq", lambda **options: client)
    return queue


def test_bad_json_is_retried(answers):
    answers += [groq_error("json_validate_failed"), '{"findings": "oops"}', GOOD]
    assert llm.ask_llm("review this").findings[0].function == "echo"


def test_repeated_bad_json_is_an_error_not_an_empty_review(answers):
    answers += [groq_error("json_validate_failed")] * 3
    with pytest.raises(RuntimeError):
        llm.ask_llm("review this")


def test_other_groq_errors_are_not_hidden(answers):
    answers += [groq_error("model_not_found")]
    with pytest.raises(BadRequestError):
        llm.ask_llm("review this")

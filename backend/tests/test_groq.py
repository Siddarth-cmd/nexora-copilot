import json
from types import SimpleNamespace

import httpx
import pytest

from app.ai.providers import LLMProviderError
from app.ai.providers.groq import GroqProvider
from app.services.ai_features import filtered_rewrites
from app.services.ai_gateway import Check, Suggestions, configured, selection


def provider(handler):
    return GroqProvider(
        model="test/model",
        api_key="synthetic",
        timeout_ms=2000,
        transport=httpx.MockTransport(handler),
    )


def response(content):
    return httpx.Response(
        200,
        json={
            "model": "test/model",
            "usage": {"total_tokens": 60},
            "choices": [{"finish_reason": "stop", "message": {"content": content}}],
        },
    )


def test_selection():
    s = SimpleNamespace(
        ai_provider="groq", groq_model="test/model", ai_enabled=True, groq_api_key=None
    )
    assert configured(s) == "Credentials missing"
    s.groq_api_key = "synthetic"
    assert configured(s) == "Configured"
    assert selection(s) == ("Groq", "test/model", "external_groq")
    s.ai_provider = "deterministic"
    assert configured(s) == "Disabled"


def test_groq_schema_and_grounding():
    def serve(req):
        body = json.loads(req.content)
        assert str(req.url) == "https://api.groq.com/openai/v1/chat/completions"
        assert req.headers["Authorization"] == "Bearer synthetic"
        fmt = body["response_format"]["json_schema"]
        assert fmt["strict"] and fmt["schema"]["additionalProperties"] is False
        assert set(fmt["schema"]["$defs"]["Choice"]["required"]) == {"index", "field", "value"}
        return response(
            json.dumps(
                {
                    "items": [
                        {"field": "wording", "index": i, "value": val}
                        for i, val in enumerate(
                            [
                                "Used Python.",
                                "AWS certified",
                                "Built 20 maps",
                                "A: 50, B: 20",
                                "JavaScript",
                                "invented",
                            ]
                        )
                    ]
                }
            )
        )

    p = provider(serve)
    out = p.generate_structured(prompt="synthetic", response_model=Suggestions)
    blocks = [
        {"key": key, "original": v, "text": v}
        for key, v in zip(
            ["summary", "a.description", "b.description", "c.description", "d.description"],
            ["Utilized Python.", "AWS", "Built maps", "A: 20, B: 50", "Java"],
            strict=True,
        )
    ]
    assert filtered_rewrites(blocks, out) == {"summary": "Used Python."}
    assert p.http_status == 200 and p.usage == {"total_token_count": 60}


@pytest.mark.parametrize(
    ("code", "category"),
    [
        (400, "invalid_request"),
        (401, "authentication"),
        (403, "permission"),
        (404, "model"),
        (429, "rate_limit"),
        (503, "server"),
    ],
)
def test_groq_errors(code, category):
    p = provider(lambda _: httpx.Response(code, text="private response"))
    with pytest.raises(LLMProviderError) as err:
        p.generate_structured(prompt="private", response_model=Check)
    assert err.value.category == category and err.value.retryable == (code == 503)
    assert "private" not in str(err.value)


@pytest.mark.parametrize("content", ['{"answer":"5"}', '{"answer":5,"extra":1}', "malformed"])
def test_groq_invalid(content):
    with pytest.raises(LLMProviderError, match="Invalid"):
        provider(lambda _: response(content)).generate_structured(
            prompt="synthetic", response_model=Check
        )


@pytest.mark.parametrize(
    ("issue", "category"), [(httpx.ReadTimeout, "timeout"), (httpx.ConnectError, "connection")]
)
def test_groq_transport(issue, category):
    def fail(_):
        raise issue("private")

    with pytest.raises(LLMProviderError) as err:
        provider(fail).generate_structured(prompt="synthetic", response_model=Check)
    assert err.value.category == category

"""Server-only Groq structured chat transport. Retries belong to the gateway."""

import re

import httpx
from pydantic import BaseModel

from .base import T, _provider_error


def strict_schema(model: type[BaseModel]):
    # Groq constrained decoding accepts a subset. Reapply every bound locally.
    def convert(node):
        if isinstance(node, list):
            return [convert(x) for x in node]
        if not isinstance(node, dict):
            return node
        result = {
            k: convert(v)
            for k, v in node.items()
            if k
            not in {
                "title",
                "default",
                "minimum",
                "maximum",
                "minLength",
                "maxLength",
                "maxItems",
                "minItems",
            }
        }
        if result.get("type") == "object":
            result["additionalProperties"] = False
            result["required"] = list(result["properties"])
        return result

    return convert(model.model_json_schema())


class GroqProvider:
    name = "groq"

    def __init__(self, *, api_key: str, model: str, timeout_ms: int, transport=None):
        self._key = api_key
        self.model = model
        self.timeout = timeout_ms / 1000
        self.transport = transport
        self.usage = None
        self.actual_model = None
        self.http_status = None

    def generate_structured(self, *, prompt: str, response_model: type[T]) -> T:
        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "max_completion_tokens": 3072,
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": response_model.__name__,
                    "strict": True,
                    "schema": strict_schema(response_model),
                },
            },
        }
        try:
            with httpx.Client(
                transport=self.transport,
                timeout=self.timeout,
                follow_redirects=False,
                trust_env=False,
            ) as client:
                response = client.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    json=payload,
                    headers={"Authorization": "Bearer " + self._key},
                )
        except httpx.TimeoutException:
            raise _provider_error("Groq timed out", category="timeout") from None
        except httpx.HTTPError:
            raise _provider_error("Groq network failure", category="connection") from None
        code = self.http_status = response.status_code
        if code != 200:
            category = {
                400: "invalid_request",
                401: "authentication",
                403: "permission",
                404: "model",
                408: "timeout",
                422: "invalid_response",
                429: "rate_limit",
            }.get(code, "server" if code >= 500 else "provider")
            raise _provider_error(
                "Groq request failed",
                category=category,
                retryable=code in {408, 500, 502, 503, 504},
            )
        try:
            data = response.json()
            model = data["model"]
            if not re.fullmatch(r"[A-Za-z0-9./_-]{1,100}", model) or model != self.model:
                raise ValueError
            self.actual_model = model
            usage = data.get("usage") or {}
            self.usage = {
                dest: usage[src]
                for src, dest in (
                    ("prompt_tokens", "prompt_token_count"),
                    ("completion_tokens", "candidates_token_count"),
                    ("total_tokens", "total_token_count"),
                )
                if type(usage.get(src)) is int and usage[src] >= 0
            } or None
            choice = data["choices"][0]
            text = choice["message"]["content"]
            if choice["finish_reason"] != "stop" or not isinstance(text, str) or len(text) > 32000:
                raise ValueError
            return response_model.model_validate_json(text, strict=True)
        except (KeyError, IndexError, ValueError, TypeError, AttributeError):
            raise _provider_error(
                "Invalid Groq response", category="invalid_response", retryable=False
            ) from None

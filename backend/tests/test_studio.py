from copy import deepcopy
from types import SimpleNamespace

import pytest

from app.ai.providers import LLMService
from app.ai.resume_tailoring.studio import Proposal, assist, build, digest, validate
from benchmark_studio import FORBIDDEN, inputs, run


def test_render_benchmark(tmp_path):
    m = run(tmp_path)
    assert m["consistent"] == m["pdf"] == m["docx"] == m["complete"] == m["blocked"] == 20
    assert not (m["leak"] or m["unsupported"] or m["invalid"])


@pytest.mark.parametrize("claim", FORBIDDEN)
def test_unsupported_edits(claim):
    draft = build(*inputs(1), "resume")
    modified = deepcopy(draft)
    next(b for b in modified["blocks"] if b["key"] == "summary")["text"] = claim
    assert validate(modified, draft)["errors"]
    assert digest(modified) != digest(draft)


def test_evidence_changes():
    p, f, j = inputs(3)
    draft = build(p, f, j, "resume")
    f[0]["status"] = "archived"
    assert validate(draft, build(p, f, j, "resume"))["errors"]
    f[0]["status"] = "confirmed"
    f[0]["revision"] += 1
    assert validate(draft, build(p, f, j, "resume"))["errors"]
    f[0]["revision"] -= 1
    j["revision"] += 1
    assert validate(draft, build(p, f, j, "resume"))["errors"]


def test_provider_contract():
    draft = build(*inputs(0), "letter")

    class Fake:
        def generate_structured(self, **args):
            assert "Asha Example" not in args["prompt"]
            return SimpleNamespace(
                is_fallback=False, value=Proposal(order=[0], wording=["I build accessible tools."])
            )

    assist(draft, Fake(), "contract-only")
    assert draft["mode"].startswith("Gemini")
    assert validate(draft, build(*inputs(0), "letter"))["errors"] == []


def test_provider_timeout():
    draft = build(*inputs(2), "resume")

    class Timeout:
        def generate_structured(self, **kwargs):
            raise TimeoutError

    assist(draft, LLMService(provider=Timeout()), "test")
    assert draft["mode"] == "Deterministic" and draft["note"]


def test_provider_fabrication():
    draft = build(*inputs(2), "resume")

    class Fabricated:
        def generate_structured(self, **kwargs):
            return SimpleNamespace(
                is_fallback=False, value=Proposal(order=[0], wording=["Won the hackathon"])
            )

    assist(draft, Fabricated(), "test")
    assert draft["mode"] == "Deterministic"

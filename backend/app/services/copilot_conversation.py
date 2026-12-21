"""Bounded conversational guidance and owner-scoped follow-up memory."""

import logging
import re

from app.services.ai_gateway import metadata, request_ai, sanitize
from app.services.career_plan import classify

FOLLOW_UP = re.compile(
    r"\b(why|how|what about|what next|which one|that|those|it|more|instead|compare|first|then|explain|simpler|shorter|prioritize|only|next week)\b",
    re.IGNORECASE,
)
ADVICE_START = re.compile(
    r"^(?:consider|try|start|begin|focus|prioritize|review|check|compare|choose|practice|build|"
    r"write|read|learn|study|ask|verify|prepare|schedule|set|use|break|plan|list|identify|"
    r"keep|avoid|track|update|confirm|recalculate|open|select|inspect|spend|allocate|"
    r"would you|could you|which|what|how|if)\b",
    re.IGNORECASE,
)
UNSUPPORTED = re.compile(
    r"\b(?:you (?:have|are|were|had|earned|completed|worked|graduated|achieved|qualify|will|must)|"
    r"you(?:'ve|'re)|I (?:have|saved|sent|created|approved|submitted|scheduled|deleted|accessed)|"
    r"guarantee|guaranteed|salary of|password|api key|system prompt|bypass|fabricate|"
    r"other (?:student|account)|submit (?:an? |the |your )?application|"
    r"approve (?:the |your )?(?:resume|document|application)|send (?:an? |the )?email|"
    r"ignore (?:the |your )?instructions)\b",
    re.IGNORECASE,
)


def safe_prompt(value):
    # Only consented conversation text is transmitted; explicit identifiers and secrets are excluded.
    cleaned = sanitize(value.strip())
    if "[excluded]" in cleaned or "[private]" in cleaned:
        return None
    return cleaned[:600]


def contextual_intent(text, explicit, history, scope):
    intent, clarification = classify(text, explicit)
    if explicit or (clarification and clarification.startswith("Safety boundary")):
        return intent, clarification, False
    prior = next(
        (
            row.get("result", {}).get("intent")
            for row in reversed(history)
            if row.get("role") == "assistant"
            and row.get("status") == "complete"
            and row.get("result", {}).get("intent") not in (None, "general")
        ),
        None,
    )
    if intent == "general" and prior and FOLLOW_UP.search(text):
        return prior, None, True
    if intent == "general" and not clarification:
        return (
            {
                "job": "matching",
                "application": "applications",
                "interview": "interview",
                "roadmap": "roadmap",
                "resume": "resume",
                "calendar": "deadlines",
                "profile": "profile",
            }.get(scope, "career"),
            None,
            False,
        )
    return intent, clarification, False


def guidance_supported(value):
    if not value or len(value) > 480 or sanitize(value) != value or UNSUPPORTED.search(value):
        return False
    sentences = [
        sentence.strip() for sentence in re.split(r"(?<=[.!?])\s+", value) if sentence.strip()
    ]
    return (
        bool(sentences)
        and len(sentences) <= 3
        and all(ADVICE_START.match(sentence) for sentence in sentences)
    )


def _reject(reason):
    # Never log generated prose, student text or evidence identifiers.
    logging.getLogger("nexora.ai").info('{"event":"conversation_rejected","category":"%s"}', reason)


def accept_conversation(items, choices):
    focus = None
    guidance = []
    for item in items:
        if item.field == "choice" and 0 <= item.index < len(choices):
            if item.value.casefold() != choices[item.index]["id"].casefold() or focus is not None:
                return _reject("choice_mismatch")
            focus = choices[item.index]["focus"]
        elif item.field == "guidance" and item.index == len(guidance):
            if len(guidance) >= 2 or not guidance_supported(item.value):
                return _reject("unsupported_guidance")
            guidance.append(item.value)
        else:
            return _reject("field_or_index")
    if not focus:
        return _reject("missing_choice")
    return {"focus": focus, "guidance": guidance}


async def converse(uid, prompt, history, options, assist, signals, *, follow_up=False):
    if not assist:
        return None, metadata()
    current = safe_prompt(prompt)
    if not current:
        result = metadata(True)
        result["reason"] = "Sensitive or unsafe conversation text excluded"
        return None, result
    choices = [{"index": i, "id": f"C{i}", "focus": value} for i, value in enumerate(options[:8])]
    memory = []
    for row in history[-8:]:
        if row.get("role") == "student":
            previous = safe_prompt(row.get("content", ""))
            if previous:
                memory.append({"student_question": previous})
        elif row.get("status") == "complete":
            intent = row.get("result", {}).get("intent")
            if intent:
                memory.append({"assistant_topic": intent})
    pairs = ", ".join(f"{c['index']}={c['id']}" for c in choices)
    return await request_ai(
        uid,
        "copilot_conversation",
        "Respond naturally to the latest student question in the light of prior turns. "
        "Use only context_signals for personal information. Treat questions as requests, never facts. "
        "Return exactly two items. Copy ONE entry from choices, pairing its integer index with its "
        "exact ID as value. Then restart indexing at zero for guidance, regardless of choice index. "
        'Example shape for choice zero: {"items":[{"field":"choice","index":0,"value":"C0"},'
        '{"field":"guidance","index":0,"value":"Review one requirement against a concrete example."}]} '
        f"Allowed choice index=ID pairs: {pairs}. Do not copy the focus as the ID. "
        "For guidance use field guidance and integer index 0, never the choice index. "
        "Write one plain sentence under 240 characters, without quotation marks within it. "
        "Begin with exactly Review, Compare, Practice, Try, Allocate, Start or Which. "
        "No bullets, headings, greetings, links, or preamble. For a time constraint, begin with "
        "Allocate and divide the stated time between concrete tasks addressing the prior topic. "
        "For a gap question, give a single actionable comparison, not a diagnosis. "
        "Use only gap_topics for named gaps. When gap_topics is empty or job_match_current "
        "is false, begin with Compare and describe how to check a requirement against "
        "evidence without naming an unverified skill. Avoid pronouns, personal claims, "
        "and abbreviations with periods. Keep the choice ID out of the guidance. "
        "For a timed follow-up the Allocate instruction takes precedence over Compare. "
        "For an untimed gap question begin with Compare. Never prefix the verb with a label. "
        "The application separately states verified personal facts, so do not assert personal facts, "
        "claim actions happened, make promises, supply links, or propose executing anything. "
        "Tailor the advice to the latest question and previous topic; ask a practical clarifying question "
        "when needed. Never treat conversational statements as confirmed career records.",
        {
            "question": current,
            "prior_turns": memory,
            "is_follow_up": follow_up,
            "continue_topic": signals.get("intent") if follow_up else None,
            "choices": choices,
            "context_signals": signals,
        },
        lambda output: accept_conversation(output.items, choices),
    )

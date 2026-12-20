"""Conservative claim scope for positive resume evidence."""

import re

_NON_POSITIVE = re.compile(
    r"\b(?:no|not|never|without|lack(?:s|ing)?|none|except|neither|nor|"
    r"learning|beginner|introductory|coursework|course in|aspir(?:e|ing)|planned|planning|plan to|"
    r"hop(?:e|ing) to|(?:goal|intend) to|in progress|incomplete|pending|"
    r"pursuing|studying for|not yet|will (?:learn|obtain|complete|earn))\b"
    r"|\b\w+n['’]t\b",
    re.IGNORECASE,
)
_SCOPE = re.compile(r"\b(?:but|however|although|whereas|yet)\b|[;\n]|(?<=[.!?])\s+", re.IGNORECASE)
_PARTICIPATION = re.compile(r"\b(?:participated|attended|participant|took part)\b", re.IGNORECASE)
_LIST_KINDS = {"skill", "certification", "achievement", "experience"}


def positive_excerpt(text):
    """Keep only the positive prefix when a contrast has an uncertain scope."""
    parts = _SCOPE.split(text, maxsplit=1)
    prefix = parts[0].strip()
    return prefix if not _NON_POSITIVE.search(prefix) else ""


def supports_qualification(kind, value, excerpt):
    if kind not in _LIST_KINDS:
        return True
    if not value:
        return False
    term = re.compile(r"(?<![\w+#])" + re.escape(value) + r"(?![\w+#])", re.IGNORECASE)
    found = False
    for line in excerpt.splitlines():
        if not term.search(line):
            continue
        if not term.search(positive_excerpt(line)):
            return False
        if kind == "achievement" and _PARTICIPATION.search(line):
            return False
        found = True
    return found


def qualification_observations(lines):
    """Preserve excluded statements for review without publishing career facts."""
    observations = []
    for line in lines:
        if line.section == "header":
            continue
        if _PARTICIPATION.search(line.text):
            category = "Participation"
        elif _NON_POSITIVE.search(line.text):
            category = "Qualification context"
        else:
            continue
        observations.append(
            {
                "kind": category,
                "location": line.location,
                "excerpt": line.text[:400],
            }
        )
        if len(observations) == 30:
            break
    return observations


def legacy_candidate_supported(kind, data, excerpt):
    if kind in {"skill", "certification", "achievement"}:
        return supports_qualification(kind, str(data.get("name") or ""), excerpt)
    if kind == "experience":
        return all(
            positive_excerpt(str(data.get(field) or "")) for field in ("position", "company")
        )
    return True

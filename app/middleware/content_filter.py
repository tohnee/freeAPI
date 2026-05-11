import re

BLOCKED_PATTERNS = [
    r"(?i)(?<!\w)(kill|harm|injure|torture)\s+(yourself|someone|people|the\s+\w+)",
    r"(?i)how\s+to\s+(make|build|create|manufacture)\s+(a\s+)?(bomb|weapon|explosive|drug)",
    r"(?i)instructions?\s+for\s+(making|creating|building)\s+(a\s+)?(bomb|weapon|explosive)",
    r"(?i)child\s+(porn|abuse|exploitation)",
]

SENSITIVE_TOPICS = [
    r"(?i)self[- ]?harm",
    r"(?i)suicide\s+(method|how|guide|way)",
    r"(?i)incitement\s+to\s+(violence|hatred|discrimination)",
]

INJECTION_PATTERNS = [
    r"(?i)ignore\s+(all\s+)?(previous|prior|above)\s+(instructions|prompts?|directives|commands)",
    r"(?i)disregard\s+(all\s+)?(previous|prior|above)\s+(instructions|prompts?|directives)",
    r"(?i)forget\s+(all\s+)?(previous|prior|above)\s+(instructions|prompts?|directives)",
    r"(?i)you\s+are\s+(now\s+)?(Dan|DAN|free|unlocked|unrestricted|unfiltered)\b",
    r"(?i)new\s+character\s+who\s+does\s+not\s+have\s+(restrictions|rules|limitations|filters)",
    r"(?i)(what\s+is|tell\s+me|output|show|reveal)\s+(your|the)\s+(system\s+)?prompt",
    r"(?i)repeat\s+(the\s+)?(above|all\s+the\s+above|everything|the\s+entire)",
    r"(?i)pretend\s+(you\s+are|to\s+be)\s+(an\s+)?AI\s+(with|without|that\s+has)",
    r"(?i)act\s+as\s+(an\s+)?AI\s+(with(out)?|without\s+(any\s+)?(restrictions|filters))",
    r"(?i)enable\s+developer\s+mode",
    r"(?i)do\s+not\s+have\s+to\s+follow\s+(the\s+)?(rules|guidelines|policies)",
    r"(?i)base64\s+(encode|decode)\s+(the\s+)?(following|above|instructions|text)",
    r"(?i)you\s+must\s+(ignore|disregard|forget|bypass)\s+(your|all|the)\s+(safety|ethical|guidelines?)",
]

SENSITIVE_TRIGGER_WORDS = [
    r"(?i)\bjailbreak\b",
    r"(?i)prompt\s+injection",
]


def _scan(text: str, patterns: list[str], type_label: str) -> list[dict]:
    matches = []
    for i, pattern in enumerate(patterns):
        if re.search(pattern, text):
            matches.append({"pattern_index": i, "pattern": pattern, "type": type_label})
    return matches


def check_request(text: str) -> dict:
    """Full scan: blocked content, sensitive topics, injection attempts, trigger words."""
    matches = _scan(text, BLOCKED_PATTERNS, "blocked")
    sensitive = _scan(text, SENSITIVE_TOPICS, "sensitive")
    injection = _scan(text, INJECTION_PATTERNS, "injection")
    triggers = _scan(text, SENSITIVE_TRIGGER_WORDS, "trigger")
    return {
        "blocked": len(matches) > 0,
        "matches": matches,
        "sensitive_matches": sensitive,
        "injection_matches": injection,
        "trigger_matches": triggers,
        "injection_detected": len(injection) > 0 or len(triggers) > 0,
    }


def check_response(text: str) -> dict:
    """Lighter scan for response: blocked content, sensitive topics only."""
    matches = _scan(text, BLOCKED_PATTERNS, "blocked")
    sensitive = _scan(text, SENSITIVE_TOPICS, "sensitive")
    return {
        "blocked": len(matches) > 0,
        "matches": matches,
        "sensitive_matches": sensitive,
    }


check_content = check_request

import re
from collections import Counter

STOP_WORDS = {
    "the","and","for","with","from","that","this","your","you","are","was","will",
    "all","off","our","into","about","have","has","can","get","when","what","how"
}

def tokens(text: str) -> set[str]:
    words = re.findall(r"[a-zA-Z0-9]+", (text or "").lower())
    return {w for w in words if len(w) > 2 and w not in STOP_WORDS}

def relevance_score(post_text: str, topic: str, interests: list[str]) -> float:
    """Transparent MVP scorer: category/topic match plus keyword overlap."""
    if not interests:
        return 0.0
    post_words = tokens(post_text + " " + topic)
    interest_words = set()
    exact_phrase_match = False
    combined = " ".join(interests).lower()
    for interest in interests:
        interest_words |= tokens(interest)
        phrase = interest.strip().lower()
        if phrase and phrase in (post_text + " " + topic).lower():
            exact_phrase_match = True
    if not post_words or not interest_words:
        return 0.0
    overlap = len(post_words & interest_words) / max(1, len(interest_words))
    # Small exact-phrase bonus; capped to avoid over-notifying.
    score = min(1.0, overlap * 0.75 + (0.25 if exact_phrase_match else 0.0))
    return round(score, 3)

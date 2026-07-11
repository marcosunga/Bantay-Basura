"""
Chatbot engine for IWM concerns.

Primary matching is a lightweight keyword-overlap scorer against the curated
knowledge base (chatbot/knowledge_base.py). This is intentional: LGU-facing
answers about fines, legal citations, and schedules need to be exact and
reviewable, not generated fresh each time.

If ANTHROPIC_API_KEY is set AND no confident rule-based match is found, the
engine asks the model for a short, scoped answer (system prompt restricts it
to Philippine IWM topics) rather than showing the generic fallback. This is
optional — the bot is fully functional without any API key.
"""
import re
from chatbot.knowledge_base import INTENTS, FALLBACK_RESPONSE, FALLBACK_QUICK_REPLIES
from config import Config

_word_re = re.compile(r"[a-zA-ZÀ-ÿ']+")


def _tokenize(text: str):
    return set(w.lower() for w in _word_re.findall(text))


def _score_intent(message_lower: str, tokens: set, intent: dict) -> int:
    score = 0
    for pattern in intent["patterns"]:
        pattern_lower = pattern.lower()
        pattern_tokens = _tokenize(pattern)

        if len(pattern_tokens) > 1:
            # multi-word pattern: only rewarded if the whole phrase appears
            # verbatim — never falls back to single-token matching, or a
            # phrase like "what time" would false-match on any message
            # containing the common word "what".
            if pattern_lower in message_lower:
                score += 3
            continue

        if not pattern_tokens:
            # pattern was purely numeric/punctuation (e.g. "9003") and got
            # stripped by the word tokenizer — fall back to a raw substring
            # check against the untouched message text.
            if pattern_lower in message_lower:
                score += 2
            continue

        # single-word (or partial-word, e.g. "segregat" matches "segregation")
        # pattern: reward if a message token matches it. Short patterns (< 4
        # chars, e.g. "ra") require an exact token match — otherwise "ra"
        # would false-match inside unrelated words like "random".
        pattern_word = next(iter(pattern_tokens))
        for tok in tokens:
            if len(pattern_word) < 4:
                matched = tok == pattern_word
            else:
                matched = tok.startswith(pattern_word) or pattern_word in tok
            if matched:
                score += 2
                break
    return score


def match_intent(message: str):
    message_lower = message.lower()
    tokens = _tokenize(message)
    best, best_score = None, 0
    for intent in INTENTS:
        s = _score_intent(message_lower, tokens, intent)
        if s > best_score:
            best, best_score = intent, s
    return best, best_score


def _llm_fallback(message: str) -> str:
    if not Config.ANTHROPIC_API_KEY:
        return None
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=Config.ANTHROPIC_API_KEY)
        result = client.messages.create(
            model=Config.CHATBOT_MODEL,
            max_tokens=300,
            system=(
                "You are Basura Bot, a helpful assistant embedded in a Philippine local government's "
                "Integrated Waste Management (IWM) system. Only answer questions related to solid waste "
                "management, RA 9003, segregation, composting, collection logistics, illegal dumping, or "
                "related LGU environmental concerns. Keep answers under 120 words, practical, and specific "
                "to a Philippine barangay/municipal context. If asked something unrelated, politely say "
                "you're scoped to waste management topics."
            ),
            messages=[{"role": "user", "content": message}],
        )
        return "".join(block.text for block in result.content if block.type == "text").strip()
    except Exception as exc:  # pragma: no cover
        print(f"[chatbot.engine] LLM fallback failed: {exc}")
        return None


def get_response(message: str):
    message = (message or "").strip()
    if not message:
        return {
            "response": "Ask me anything about waste segregation, collection, composting, or reporting a concern.",
            "intent": None,
            "quick_replies": FALLBACK_QUICK_REPLIES,
        }

    intent, score = match_intent(message)

    if intent and score >= 2:
        return {"response": intent["response"], "intent": intent["tag"], "quick_replies": intent["quick_replies"]}

    llm_answer = _llm_fallback(message)
    if llm_answer:
        return {"response": llm_answer, "intent": "llm_fallback", "quick_replies": FALLBACK_QUICK_REPLIES}

    return {"response": FALLBACK_RESPONSE, "intent": "fallback", "quick_replies": FALLBACK_QUICK_REPLIES}

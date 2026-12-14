"""
Lightweight language detection for answer-language instructions.

No external dependencies. Non-Latin scripts are identified by Unicode ranges;
Latin-script languages by counting common function words. The result is only
used to tell the models which language to answer in, so a wrong guess on a
very short or mixed-language message falls back to "the same language as the
user's question".
"""

import re

FALLBACK = "the same language as the user's question"

_SCRIPTS = [
    # (name, pattern) checked in order; kana before Han so Japanese wins over Chinese.
    ("Japanese", re.compile(r"[぀-ヿ]")),
    ("Korean", re.compile(r"[가-힯ᄀ-ᇿ]")),
    ("Chinese", re.compile(r"[一-鿿]")),
    ("Russian", re.compile(r"[Ѐ-ӿ]")),
    ("Arabic", re.compile(r"[؀-ۿ]")),
]

_STOPWORDS = {
    "Spanish": {"el", "la", "los", "las", "de", "del", "que", "y", "en", "un", "una",
                "por", "para", "con", "es", "cómo", "como", "qué", "cuál", "se", "al",
                "lo", "su", "sus", "pero", "porque", "cuando", "dónde", "son", "está"},
    "English": {"the", "and", "of", "to", "in", "is", "are", "what", "how", "why",
                "does", "do", "a", "an", "for", "with", "on", "it", "this", "that",
                "can", "which", "when", "where", "be", "from", "my", "your"},
    "German": {"der", "die", "das", "und", "ist", "nicht", "ein", "eine", "wie",
               "warum", "was", "mit", "für", "auf", "den", "dem", "des", "bei",
               "wird", "werden", "sich", "auch", "an", "zu", "im", "von"},
    "Portuguese": {"o", "os", "as", "do", "da", "dos", "das", "que", "e", "em", "um",
                   "uma", "por", "para", "com", "não", "é", "como", "qual", "porque",
                   "você", "isso", "mais", "ao", "na", "no"},
    "French": {"le", "la", "les", "de", "des", "du", "et", "est", "un", "une", "pour",
               "dans", "que", "qui", "comment", "pourquoi", "quel", "quelle", "avec",
               "sur", "pas", "ce", "il", "elle", "au", "aux"},
    "Italian": {"il", "lo", "la", "gli", "le", "di", "del", "della", "che", "e", "è",
                "un", "una", "per", "con", "come", "perché", "quale", "non", "sono",
                "nel", "nella", "al", "alla"},
}

_WORD = re.compile(r"[^\W\d_]+", re.UNICODE)


def detect_language(text: str) -> str:
    """Return an English language name for the text, or FALLBACK if unsure."""
    if not text or not text.strip():
        return FALLBACK

    for name, pattern in _SCRIPTS:
        if pattern.search(text):
            return name

    words = [w.lower() for w in _WORD.findall(text)]
    if not words:
        return FALLBACK

    scores = {
        name: sum(1 for w in words if w in vocab)
        for name, vocab in _STOPWORDS.items()
    }
    # Spanish-only characters are a strong hint that function words can miss.
    if re.search(r"[ñ¿¡]", text):
        scores["Spanish"] += 2
    if re.search(r"[ß]|[äöü]", text.lower()):
        scores["German"] += 1

    best = max(scores, key=scores.get)
    ranked = sorted(scores.values(), reverse=True)
    if ranked[0] == 0 or (len(ranked) > 1 and ranked[0] == ranked[1]):
        return FALLBACK
    return best

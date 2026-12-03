"""Answer generation. Default is a fully local extractive answerer (no API, no cost, cannot
hallucinate: every sentence is copied from a cited passage). If LLM_API_KEY is set, an
OpenAI-compatible model writes the answer from the same retrieved passages, and we fall back
to the extractive answer if the call fails."""
import json
import math
import urllib.request
from collections import Counter

from . import config
from .synonyms import expand
from .text import sentences, tokenize

MIN_CONFIDENCE = 0.4
MIN_COVERAGE = 0.5      # fraction of question terms that must appear in the best passage
NOT_FOUND = "I couldn't find that in your documents. Try rephrasing, or upload a document that covers it."


def _weights(corpus, q_terms):
    n = len(corpus) or 1
    df = Counter()
    for c in corpus:
        for t in set(c["tokens"]):
            df[t] += 1
    return {t: math.log(1 + n / (df[t] + 0.5)) for t in set(q_terms)}


def extractive(question, hits, corpus, q_terms):
    w = _weights(corpus, q_terms)
    picks = []
    for rank, h in enumerate(hits[:3]):
        for pos, s in enumerate(sentences(h["text"])):
            toks = set(tokenize(s))
            sc = sum(w[t] * (1.0 if t in toks else 0.6) for t in w if t in toks or any(x in toks for x in expand(t)))
            if sc > 0:
                picks.append((sc * (1 - 0.1 * rank), rank, h["position"], pos, s))
    if not picks:
        return None
    picks.sort(key=lambda p: p[0], reverse=True)
    best = picks[0][0]
    chosen = [p for p in picks if p[0] >= 0.55 * best][:3]
    chosen.sort(key=lambda p: (p[1], p[2], p[3]))       # reading order within ranked passage
    seen, parts = set(), []
    for _, rank, _, _, s in chosen:
        if s in seen:
            continue
        seen.add(s)
        parts.append(f"{s.rstrip()} [{rank + 1}]")
    return " ".join(parts)


def llm_answer(question, hits):
    ctx = "\n\n".join(f"[{i + 1}] ({h['name']}, p.{h['page']})\n{h['text']}" for i, h in enumerate(hits[:5]))
    body = {
        "model": config.LLM_MODEL,
        "temperature": 0,
        "messages": [
            {"role": "system", "content": "Answer the question using ONLY the numbered passages. Cite sources like [1] after each claim. "
             "If the passages do not contain the answer, reply exactly: NOT_FOUND. Be concise."},
            {"role": "user", "content": f"Passages:\n{ctx}\n\nQuestion: {question}"},
        ],
    }
    req = urllib.request.Request(config.LLM_BASE_URL.rstrip("/") + "/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer {config.LLM_API_KEY}"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    return data["choices"][0]["message"]["content"].strip()


def answer(question, hits, corpus, q_terms):
    """Returns (answer_text, mode, confidence, used_hits)."""
    if not hits or hits[0]["coverage"] < MIN_COVERAGE:
        return NOT_FOUND, "none", round(hits[0]["coverage"], 2) if hits else 0.0, []
    conf = round(min(1.0, hits[0]["coverage"] * (0.5 + 0.5 * min(1, hits[0]["score"] / 8))), 2)
    if conf < MIN_CONFIDENCE:
        return NOT_FOUND, "none", conf, []
    if config.LLM_API_KEY:
        try:
            text = llm_answer(question, hits)
            if text and "NOT_FOUND" not in text:
                return text, "llm", conf, hits[:5]
            return NOT_FOUND, "llm", conf, []
        except Exception:
            pass
    text = extractive(question, hits, corpus, q_terms)
    if not text:
        return NOT_FOUND, "none", conf, []
    return text, "extractive", conf, hits[:3]

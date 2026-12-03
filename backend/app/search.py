"""BM25 retrieval with a phrase/proximity bonus, computed per workspace."""
import json
import math
from collections import Counter

from . import db
from .synonyms import expand
from .text import tokenize

K1, B = 1.4, 0.75


def load_corpus(ws: str, doc_ids=None):
    sql = ("SELECT c.id, c.document_id, c.page, c.position, c.text, c.tokens, d.name "
           "FROM chunks c JOIN documents d ON d.id=c.document_id WHERE c.workspace_id=?")
    args = [ws]
    if doc_ids:
        sql += " AND c.document_id IN (%s)" % ",".join("?" * len(doc_ids))
        args += list(doc_ids)
    with db.tx() as c:
        rows = c.execute(sql, args).fetchall()
    return [dict(r, tokens=json.loads(r["tokens"])) for r in rows]


def bm25_search(query: str, corpus: list[dict], k: int = 5):
    q_terms = tokenize(query)
    if not q_terms or not corpus:
        return [], q_terms
    n = len(corpus)
    avg = sum(len(c["tokens"]) for c in corpus) / n or 1
    df = Counter()
    for c in corpus:
        for t in set(c["tokens"]):
            df[t] += 1
    uniq = list(dict.fromkeys(q_terms))
    SYN_W = 0.6                                   # synonym matches count a bit less than exact ones

    def idf(t):
        return math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))

    total_idf = sum(idf(t) for t in uniq) or 1.0
    scored = []
    for c in corpus:
        tf = Counter(c["tokens"])
        dl = len(c["tokens"]) or 1
        score, matched = 0.0, 0.0
        for t in uniq:
            best = 0.0
            for cand, w in [(t, 1.0)] + [(x, SYN_W) for x in expand(t)]:
                f = tf.get(cand, 0)
                if f:
                    v = w * idf(cand) * f * (K1 + 1) / (f + K1 * (1 - B + B * dl / avg))
                    best = max(best, v)
            if best:
                matched += idf(t)
                score += best
        if score <= 0:
            continue
        toks = c["tokens"]
        pairs = sum(1 for a, b in zip(q_terms, q_terms[1:]) if a != b and _adjacent(toks, a, b))
        score *= 1 + 0.15 * pairs
        coverage = min(1.0, matched / total_idf)   # idf-weighted: an unseen rare word counts heavily against us
        scored.append((score * (0.6 + 0.4 * coverage), coverage, c))
    scored.sort(key=lambda x: x[0], reverse=True)
    top = scored[0][0] if scored else 0
    out = []
    for s, cov, c in scored[:k]:
        out.append({**c, "score": round(s, 3), "coverage": round(cov, 2), "rel": round(s / top, 3) if top else 0})
    return out, q_terms


def _adjacent(toks, a, b, window=3):
    pos_a = [i for i, t in enumerate(toks) if t == a]
    if not pos_a:
        return False
    pos_b = set(i for i, t in enumerate(toks) if t == b)
    return any(any(abs(i - j) <= window for j in pos_b) for i in pos_a)

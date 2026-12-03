"""Retrieval + answer quality evaluation on the bundled sample document.

Metrics
  hit@1 / hit@3   a retrieved passage contains the expected fact (top-1 / top-3)
  page@1          the top citation points at the correct PDF page
  answer          the generated answer contains the expected fact
  abstain         unanswerable questions correctly refused (no hallucinated answer)
Run:  python eval/run_eval.py
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "backend"))
os.environ["ASKDOCS_DB"] = os.path.join(tempfile.mkdtemp(), "eval.db")

from app import answer, db, ingest, search  # noqa: E402

db.init()
WS = "evalworkspace0000000"
db.touch_workspace(WS)
with open(os.path.join(HERE, "..", "backend", "samples", "remote-work-policy.pdf"), "rb") as f:
    ingest.add_document(WS, "remote-work-policy.pdf", f.read())
corpus = search.load_corpus(WS)
qa = json.load(open(os.path.join(HERE, "qa.json")))
unans = json.load(open(os.path.join(HERE, "unanswerable.json")))

h1 = h3 = p1 = ans = 0
misses = []
for item in qa:
    hits, terms = search.bm25_search(item["q"], corpus, k=5)
    has = lambda h: any(e.lower() in h["text"].lower() for e in item["expect"])
    ok1 = bool(hits) and has(hits[0])
    ok3 = any(has(h) for h in hits[:3])
    h1 += ok1
    h3 += ok3
    p1 += bool(hits) and hits[0]["page"] == item["page"]
    text, mode, conf, used = answer.answer(item["q"], hits, corpus, terms)
    good = any(e.lower() in text.lower() for e in item["expect"])
    ans += good
    if not good:
        misses.append((item["q"], text[:120]))
ab = 0
for q in unans:
    hits, terms = search.bm25_search(q, corpus, k=5)
    text, mode, conf, used = answer.answer(q, hits, corpus, terms)
    ab += mode == "none"
n, m = len(qa), len(unans)
print(f"questions: {n} answerable, {m} unanswerable")
print(f"hit@1   {h1}/{n} = {h1 / n:.0%}")
print(f"hit@3   {h3}/{n} = {h3 / n:.0%}")
print(f"page@1  {p1}/{n} = {p1 / n:.0%}")
print(f"answer  {ans}/{n} = {ans / n:.0%}")
print(f"abstain {ab}/{m} = {ab / m:.0%}")
for q, t in misses:
    print("MISS:", q, "->", t)

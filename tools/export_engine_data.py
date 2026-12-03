"""Exports the Python tokenizer's stop words and synonym table so the browser engine uses identical data."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
from app.synonyms import SYN
from app.text import STOPWORDS

out = os.path.join(os.path.dirname(__file__), "..", "frontend", "src", "engine", "data.json")
json.dump({"stopwords": sorted(STOPWORDS), "synonyms": SYN}, open(out, "w"), ensure_ascii=False, indent=0)
print("wrote", out)

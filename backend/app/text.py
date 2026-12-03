"""Tokenising, chunking and sentence splitting."""
import re
import unicodedata

from . import config

STOPWORDS = set("""
a an and are as at be by for from has have how i in is it its of on or that the their this to was were what when where which who why will with
long much many get need needed allowed happen happens take give may must also very just
do does did can could should would about into than then there these those you your we our they them he she his her not no yes if but so
في من على الى إلى عن مع هو هي هذا هذه ذلك التي الذي ما ماذا كيف متى اين أين هل و او أو ان أن كان كانت يكون كم متي يتم لماذا الي اين عند هل لدي لدى كل
""".split())

_WORD = re.compile(r"[\w]+", re.UNICODE)
_ARABIC_MARKS = re.compile(r"[\u064B-\u0652\u0640]")


def normalize(s: str) -> str:
    s = unicodedata.normalize("NFKC", s).lower()
    s = _ARABIC_MARKS.sub("", s)
    s = s.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")
    return re.sub("ا{2,}", "ا", s)  # some PDF generators emit lam-alef ligatures as a doubled alef


_ARABIC = re.compile("[\u0600-\u06FF]")


def _stem_ar(w: str) -> str:
    """Light Arabic stemmer: drops the definite article, common plural/gender endings and a leading alef."""
    for pre in ("وال", "بال", "كال", "فال", "لل", "ال"):
        if w.startswith(pre) and len(w) - len(pre) >= 3:
            w = w[len(pre):]
            break
    for suf in ("ات", "ين", "ون", "ان", "ها", "ه", "ي", "ا"):
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            w = w[: -len(suf)]
            break
    if w.startswith("ا") and len(w) > 3:
        w = w[1:]
    return w


def stem(w: str) -> str:
    """Very small suffix stripper so 'policies'/'policy', 'days'/'day' match."""
    if _ARABIC.search(w):
        return _stem_ar(w)
    if len(w) > 8 and w.endswith("ment"):
        return w[:-4]
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 5 and w.endswith("ing"):
        return w[:-3]
    if len(w) > 4 and w.endswith("ed"):
        return w[:-2]
    if len(w) > 3 and w.endswith("es") and w[-3] in "sxz":
        return w[:-2]
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        return w[:-1]
    return w


def _final_e(w: str) -> str:
    return w[:-1] if len(w) > 5 and w.endswith("e") else w


def tokenize(s: str, keep_stop: bool = False) -> list[str]:
    out = []
    for w in _WORD.findall(normalize(s)):
        if not keep_stop and w in STOPWORDS:
            continue
        out.append(_final_e(stem(w)))
    return out


def clean(s: str) -> str:
    s = s.replace("\x00", " ")
    s = re.sub(r"-\n(?=\w)", "", s)           # de-hyphenate line breaks
    s = re.sub(r"[ \t\r\f\v]+", " ", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()


_SENT = re.compile(r"(?<=[.!?؟])\s+|\n+")


def sentences(s: str) -> list[str]:
    parts = [p.strip() for p in _SENT.split(s)]
    return [p for p in parts if len(p) > 2]


def chunk_page(text: str, words_per: int = None, overlap: int = None) -> list[str]:
    """Sliding window over words, snapping to sentence ends when possible."""
    words_per = words_per or config.CHUNK_WORDS
    overlap = config.CHUNK_OVERLAP if overlap is None else overlap
    sents = sentences(text)
    chunks, cur, cur_len = [], [], 0
    for s in sents:
        n = len(s.split())
        if cur and cur_len + n > words_per:
            chunks.append(" ".join(cur))
            # carry over trailing sentences up to `overlap` words
            carry, c = [], 0
            for prev in reversed(cur):
                pn = len(prev.split())
                if c + pn > overlap:
                    break
                carry.insert(0, prev)
                c += pn
            cur, cur_len = carry, c
        cur.append(s)
        cur_len += n
    if cur:
        tail = " ".join(cur)
        if not chunks or tail != chunks[-1]:
            chunks.append(tail)
    return [c for c in chunks if len(c.split()) >= 3]

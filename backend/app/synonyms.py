"""Small hand-written query-expansion table (stemmed). Lets 'vacation' match 'leave', 'wifi' match 'VPN', etc.
It is deliberately tiny: a production system would use embeddings. See README 'Limitations'."""
from .text import _final_e, stem

_RAW = {
    "vacation": ["leave", "holiday"], "holiday": ["leave", "vacation"], "pto": ["leave"], "off": ["leave"],
    "computer": ["laptop", "equipment", "device"], "laptop": ["computer", "equipment", "device"], "pc": ["laptop", "equipment"],
    "break": ["damage", "repair"], "broke": ["damage", "repair"], "broken": ["damage", "repair"], "fix": ["repair"],
    "late": ["overtime"], "extra": ["overtime", "additional"], "overtime": ["late"],
    "wifi": ["vpn", "network"], "internet": ["wifi", "network"], "cafe": ["public"], "coffee": ["public"],
    "furniture": ["desk", "chair", "stipend"], "desk": ["stipend"], "chair": ["stipend"],
    "money": ["stipend", "reimburse", "cost", "paid"], "pay": ["paid", "salary", "rate"], "salary": ["paid", "rate"],
    "cost": ["price", "fee", "reimburse"], "refund": ["reimburse", "return"],
    "fire": ["terminate", "disciplinary"], "quit": ["resign", "notice"], "sick": ["medical", "illness"],
    "boss": ["manager"], "staff": ["employee"], "worker": ["employee"], "people": ["employee"],
    "hour": ["time", "schedule"], "schedule": ["hour", "time"], "meeting": ["standup", "meet"],
    "notice": ["advance", "request"], "fast": ["hour", "within"], "quickly": ["within", "hour"], "soon": ["within"], "abroad": ["country", "overseas"], "overseas": ["abroad", "country"], "travel": ["abroad", "country"],
    "password": ["credential", "authentication"], "hack": ["security", "incident"], "phishing": ["security", "incident"],
}
_t = lambda w: _final_e(stem(w))
SYN = {_t(k): [_t(v) for v in vs] for k, vs in _RAW.items()}


def expand(term: str) -> list[str]:
    return SYN.get(term, [])

"""Search over the policy files. There are few sections, so keyword scoring is enough."""

import math
import re
from collections import Counter
from functools import cache
from typing import NamedTuple

from . import config

_HEADING = re.compile(r"^## ([A-Z]+-\d+) (.+)$", re.MULTILINE)
_STOP = set("a an and are as at be by for from has have i if in is it its my not of on or our "
            "that the their they this to we what when which with you your".split())  # fmt: skip


class Section(NamedTuple):
    id: str
    title: str
    text: str


def _words(text: str) -> list[str]:
    # Dropping a final "s" is enough to match "refunds" with "refund".
    found = re.findall(r"[a-z0-9]+", text.lower())
    return [w.rstrip("s") if len(w) > 3 else w for w in found if w not in _STOP]


@cache
def sections() -> tuple[Section, ...]:
    out = []
    for path in sorted(config.POLICY_DIR.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        heads = list(_HEADING.finditer(text))
        for head, following in zip(heads, [*heads[1:], None], strict=True):
            body = text[head.end() : following.start() if following else None].strip()
            out.append(Section(head[1], head[2], body))
    return tuple(out)


def search(query: str, limit: int = 4) -> list[Section]:
    counts = [Counter(_words(f"{s.title} {s.title} {s.text}")) for s in sections()]
    scored = []
    for section, count in zip(sections(), counts, strict=True):
        score = 0.0
        for word in set(_words(query)):
            seen_in = sum(word in c for c in counts)
            if count[word]:
                score += math.log(1 + len(counts) / seen_in) * count[word] / (count[word] + 1)
        if score:
            scored.append((score, section))
    scored.sort(key=lambda pair: -pair[0])
    return [section for _, section in scored[:limit]]

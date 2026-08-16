from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import Any

WORD_RE = re.compile(r"\b[\wÀ-ÿ'-]+\b", flags=re.UNICODE)
EDITORIAL_LABEL_RE = re.compile(r"^\s*\*\*(GANCHO|FECHAMENTO|CTA\s+BLOCO\s+\d+|BLOCO\s+\d+\s*-\s*.+?)\*\*\s*$", flags=re.IGNORECASE)
BLOCK_NO_RE = re.compile(r"BLOCO\s+(\d+)", flags=re.IGNORECASE)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def normalize_ws(text: str) -> str:
    return " ".join(str(text).split())


def literal_span_present(source: str, span: str) -> bool:
    """Accept exact contiguous text or the same contiguous text with whitespace normalized.

    The evidence ledger is still literal: words/punctuation must be copied from B; only line wrapping
    and repeated whitespace may differ.
    """
    span = str(span or "")
    if not span.strip():
        return False
    if span in source:
        return True
    return normalize_ws(span) in normalize_ws(source)


def evidence_span_word_count(span: str) -> int:
    return len(WORD_RE.findall(str(span or "")))


MAX_ANCHOR_WORDS = 20


def _all_occurrences(hay: str, needle: str) -> list[int]:
    """Every start offset of `needle` in `hay`, case-sensitive then case-folded."""
    out: list[int] = []
    start = 0
    while True:
        i = hay.find(needle, start)
        if i < 0:
            break
        out.append(i)
        start = i + 1
    if out:
        return out
    lo_hay, lo_needle = hay.casefold(), needle.casefold()
    start = 0
    while True:
        i = lo_hay.find(lo_needle, start)
        if i < 0:
            break
        out.append(i)
        start = i + 1
    return out


def resolve_span_from_anchors(
    source: str,
    start_anchor: str,
    end_anchor: str,
    max_words: int = 90,
    span_words: int | None = None,
) -> tuple[str | None, str | None, dict[str, Any]]:
    """Rebuild a literal, contiguous span of `source` delimited by two anchors.

    Returns (span, error, meta). The span is sliced directly out of the
    whitespace-normalized source, so `literal_span_present(source, span)` is
    guaranteed to hold. That is a stronger guarantee than trusting a model to
    transcribe the span correctly, and it removes the single largest block of
    generated tokens in the pipeline.

    Ambiguity handling: an anchor may legitimately occur more than once in B.
    All valid (start, end) pairings are enumerated and, when the decompiler
    supplied `span_words`, the candidate whose length is closest to that hint
    wins. Without a hint the shortest valid candidate wins, which is the
    conservative choice because it minimises the chance of absorbing unrelated
    propositions. `meta["ambiguous"]` stays True whenever more than one candidate
    existed, so Fidelity knows to look harder at that claim.
    """
    meta: dict[str, Any] = {"ambiguous": False, "candidate_count": 0}
    hay = normalize_ws(source)
    sa = normalize_ws(start_anchor)
    ea = normalize_ws(end_anchor)
    if not sa or not ea:
        return None, "anchor_empty", meta
    if evidence_span_word_count(sa) > MAX_ANCHOR_WORDS:
        return None, "start_anchor_too_long", meta
    if evidence_span_word_count(ea) > MAX_ANCHOR_WORDS:
        return None, "end_anchor_too_long", meta

    starts = _all_occurrences(hay, sa)
    if not starts:
        return None, "start_anchor_not_literal", meta
    ends = _all_occurrences(hay, ea)
    if not ends:
        return None, "end_anchor_not_literal", meta

    candidates: list[str] = []
    for i in starts:
        for j in ends:
            if j < i:
                continue
            span = hay[i:j + len(ea)]
            wc = evidence_span_word_count(span)
            if 2 <= wc <= max_words:
                candidates.append(span)
                break
    if not candidates:
        return None, "no_valid_span_between_anchors", meta

    meta["candidate_count"] = len(candidates)
    meta["ambiguous"] = len(candidates) > 1
    if span_words and span_words > 0:
        span = min(candidates, key=lambda s: abs(evidence_span_word_count(s) - int(span_words)))
        meta["disambiguated_by"] = "span_words_hint"
    else:
        span = min(candidates, key=evidence_span_word_count)
        meta["disambiguated_by"] = "shortest_candidate"
    return span, None, meta


def canonical_alias_map(normalization: dict[str, Any]) -> dict[str, str]:
    out: dict[str, str] = {}
    for item in normalization.get("entities") or []:
        if not isinstance(item, dict):
            continue
        status = str(item.get("status", "")).upper()
        src = str(item.get("source_form", "")).strip()
        dst = str(item.get("normalized_form", "")).strip()
        if status in {"ASR_NORMALIZED", "CANON_CORRECTED"} and src and dst and src.casefold() != dst.casefold():
            out[src] = dst
    return out


def _phrase_present(text: str, phrase: str) -> bool:
    if not phrase.strip():
        return False
    # Token-boundary matching is deliberately conservative around punctuation.
    pat = r"(?<!\w)" + re.escape(phrase) + r"(?!\w)"
    return re.search(pat, text, flags=re.IGNORECASE | re.UNICODE) is not None


def canon_alias_leaks(text: str, normalization: dict[str, Any]) -> list[dict[str, str]]:
    leaks: list[dict[str, str]] = []
    for src, dst in canonical_alias_map(normalization).items():
        if _phrase_present(text, src):
            leaks.append({"source_form": src, "normalized_form": dst})
    return leaks


def canonical_conflicts(text: str, normalization: dict[str, Any]) -> list[dict[str, str]]:
    """Detect simultaneous source alias + corrected canonical form in the final draft."""
    conflicts: list[dict[str, str]] = []
    for src, dst in canonical_alias_map(normalization).items():
        if _phrase_present(text, src) and _phrase_present(text, dst):
            conflicts.append({"source_form": src, "normalized_form": dst})
    return conflicts


@dataclass(frozen=True)
class ScriptSection:
    label: str
    body: str
    start: int
    body_start: int
    end: int


def script_sections(text: str) -> list[ScriptSection]:
    """Return labeled sections while preserving exact character slices for safe splicing."""
    lines = text.splitlines(keepends=True)
    offsets: list[int] = []
    pos = 0
    labels: list[tuple[str, int, int]] = []
    for line in lines:
        offsets.append(pos)
        stripped = line.strip()
        if EDITORIAL_LABEL_RE.match(stripped):
            label_start = pos + (len(line) - len(line.lstrip()))
            labels.append((stripped, label_start, pos + len(line)))
        pos += len(line)
    out: list[ScriptSection] = []
    for i, (label, start, line_end) in enumerate(labels):
        end = labels[i + 1][1] if i + 1 < len(labels) else len(text)
        # Body begins after the label line and any immediate blank lines.
        body_start = line_end
        while body_start < end and text[body_start] in "\r\n":
            body_start += 1
        body = text[body_start:end].rstrip("\r\n")
        out.append(ScriptSection(label=label, body=body, start=start, body_start=body_start, end=end))
    return out


def locate_anchor_section(text: str, anchor: str) -> str | None:
    needle = normalize_ws(anchor).casefold()
    if not needle:
        return None
    for sec in script_sections(text):
        if needle in normalize_ws(sec.body).casefold():
            return sec.label
    return None


def section_number(label: str) -> int | None:
    m = BLOCK_NO_RE.search(label or "")
    return int(m.group(1)) if m else None


def replace_section_bodies(text: str, replacements: dict[str, str]) -> str:
    sections = script_sections(text)
    known = {s.label for s in sections}
    missing = [x for x in replacements if x not in known]
    if missing:
        raise ValueError("unknown_section_labels:" + ",".join(missing))
    # Character-offset splice from end to beginning keeps earlier offsets stable.
    result = text
    for sec in reversed(sections):
        if sec.label not in replacements:
            continue
        new_body = str(replacements[sec.label]).strip()
        prefix = result[:sec.body_start]
        suffix = result[sec.end:]
        # Preserve conventional blank line between label and narration, and between sections.
        replacement = new_body
        if replacement:
            replacement += "\n\n"
        result = prefix + replacement + suffix.lstrip("\r\n")
    return result.rstrip() + "\n"


def local_context(text: str, labels: list[str], tail_words: int = 45) -> list[dict[str, Any]]:
    secs = script_sections(text)
    index = {s.label: i for i, s in enumerate(secs)}
    rows: list[dict[str, Any]] = []
    for label in labels:
        if label not in index:
            continue
        i = index[label]
        prev = secs[i - 1].body if i > 0 else ""
        nxt = secs[i + 1].body if i + 1 < len(secs) else ""
        prev_tokens = prev.split()
        next_tokens = nxt.split()
        rows.append({
            "label": label,
            "current_body": secs[i].body,
            "previous_tail": " ".join(prev_tokens[-tail_words:]),
            "next_head": " ".join(next_tokens[:tail_words]),
        })
    return rows

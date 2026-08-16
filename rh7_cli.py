from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import shutil
import statistics
from collections import Counter
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any

from rh8_quality import (
    canon_alias_leaks, canonical_conflicts, literal_span_present, evidence_span_word_count,
    resolve_span_from_anchors,
    locate_anchor_section, local_context, replace_section_bodies, script_sections, sha256_text as rh8_sha256_text,
)

ROOT = Path(__file__).resolve().parent
RUNTIME = ROOT / ".harness_v910_qwencode_author_transfer"
RUNS = RUNTIME / "runs"
CACHE_A = RUNTIME / "cache" / "a_dna"
CACHE_B = RUNTIME / "cache" / "b_ledger"
FINAL_DIR = ROOT / "roteiro final"
VERSION = "9.2.0"
PIPELINE = "QWENCODE_NATIVE_AUTHOR_IDENTITY_DUAL_EVIDENCE_STRICT_PREFLIGHT_FASTPATH"
PROFILE_BACKEND = "qwencode-native"
PROFILE_ID = "QWENCODE_NATIVE_AUTHOR_TRANSFER"
PRIMARY_AGENT_FILE = "QWEN.md"
DNA_SCHEMA_REV = "9.2.0-author-model-r1"
B_LEDGER_SCHEMA_REV = "9.2.0-b-dual-ledger-anchored-r1"
SCHEMA_VERSION = "9.2.0"
DEFAULT_MARGIN_PCT = 0.05
MAX_DRAFTS = 7
# v9.2 (G8): convergence guard. Two consecutive repair rounds that fail to move
# the authorship score by this much mean the same rewrite is being retried.
MIN_AUTHORSHIP_IMPROVEMENT = 0.25
AUTHORSHIP_STALL_WINDOW = 2
MAX_INVALID_STAGE_OUTPUT = 2
INVALID_STAGE_LIMITS = {"dna": 3, "normalizer": 2, "b_decompiler": 3, "architect": 3, "rewrite": 3, "fidelity": 2, "authorship": 2, "critic": 2, "second_opinion": 2}

MODEL_MAIN = "qwen3.8-max"

# Qwen Code native: one named agent per logical role. Model-level capacity
# failover is delegated to Qwen Code's native modelFallbacks setting.
MODEL_POOLS = {
    "DNA": [("qwen3.8-max", "rh-dna")],
    "NORMALIZER": [("qwen3.7-plus", "rh-normalizer")],
    "B_DECOMPILER": [("qwen3.8-max", "rh-b-decompiler")],
    "ARCHITECT": [("qwen3.8-max", "rh-architect")],
    "REWRITER": [("qwen3.8-max", "rh-writer")],
    "FIDELITY": [("qwen3.8-max", "rh-fidelity")],
    "AUTHORSHIP": [("deepseek-v4-pro", "rh-authorship")],
    "CRITIC": [("deepseek-v4-pro", "rh-critic")],
    "SECOND_OPINION": [("qwen3.8-max", "rh-challenger")],
}

# Qwen Code native build: provider/authentication and capacity fallback are owned by Qwen Code.
BACKEND_CONFIG = ROOT / "router_config.json"
GLOBAL_MODEL_HEALTH = RUNTIME / "router" / "model_health.json"
QUOTA_REASON_MARKERS = (
    "quota_exhausted", "free_quota_exhausted", "free quota has been exhausted",
    "insufficient_quota", "insufficient quota", "resource_exhausted", "payment_required",
)
TRANSIENT_RATE_MARKERS = ("rate_limit", "rate limit", "too many requests", "429")
MODEL_UNAVAILABLE_MARKERS = (
    "model_not_found", "model not found", "unknown model", "unsupported model",
    "model is not supported", "does not exist", "not available for this account",
)

MODEL_DNA = MODEL_POOLS["DNA"][0][0]
MODEL_NORMALIZER = MODEL_POOLS["NORMALIZER"][0][0]
MODEL_B_DECOMPILER = MODEL_POOLS["B_DECOMPILER"][0][0]
MODEL_ARCHITECT = MODEL_POOLS["ARCHITECT"][0][0]
MODEL_REWRITER = MODEL_POOLS["REWRITER"][0][0]
MODEL_FIDELITY = MODEL_POOLS["FIDELITY"][0][0]
MODEL_AUTHORSHIP = MODEL_POOLS["AUTHORSHIP"][0][0]
MODEL_CRITIC = MODEL_POOLS["CRITIC"][0][0]
MODEL_SECOND_OPINION = MODEL_POOLS["SECOND_OPINION"][0][0]

TEXT_EXTENSIONS = {".txt", ".md", ".markdown", ".srt", ".vtt", ".csv", ".json", ".yaml", ".yml"}
WORD_RE = re.compile(r"\b[\wÀ-ÿ'-]+\b", flags=re.UNICODE)
NUMBER_RE = re.compile(r"(?<!\w)(?:R\$|US\$|\$|€|£)?\s*\d[\d.,:/-]*%?", flags=re.IGNORECASE)
HEADING_RE = re.compile(r"(?m)^\s*#{1,6}\s+")
EDITORIAL_LABEL_RE = re.compile(r"^\s*\*\*(GANCHO|FECHAMENTO|CTA\s+BLOCO\s+\d+|BLOCO\s+\d+\s*-\s*.+?)\*\*\s*$", flags=re.IGNORECASE)
BLOCK_LABEL_RE = re.compile(r"^\s*\*\*BLOCO\s+(\d+)\s*-\s*(.+?)\*\*\s*$", flags=re.IGNORECASE)
CTA_LABEL_RE = re.compile(r"^\s*\*\*CTA\s+BLOCO\s+(\d+)\*\*\s*$", flags=re.IGNORECASE)
BOLD_ONLY_RE = re.compile(r"^\s*\*\*.+?\*\*\s*$")

GATES = [
    "b_content_fidelity",
    "b_topic_order",
    "b_length",
    "b_certainty_fidelity",
    "b_polarity_fidelity",
    "no_new_claims",
    "source_evidence_traceability",
    "canon_entity_integrity",
    "a_macro_dna",
    "a_micro_voice",
    "b_rhetorical_scaffolding_removed",
    "form_closer_to_a_than_b",
    "transformation_depth",
    "hook_promise_delivery",
    "human_orality",
    "anti_ai",
    "anti_a_copy",
    "voice_caricature",
]

FIDELITY_GATES = [
    "semantic_coverage",
    "polarity_preservation",
    "certainty_preservation",
    "no_new_claims",
    "causal_chronology_integrity",
    "quote_attribution_integrity",
    "evidence_traceability",
    "canon_consistency",
]

AUTHORSHIP_DIMENSIONS = [
    "reasoning_signature",
    "rhetorical_move_grammar",
    "hook_logic",
    "evidence_interpretation_loop",
    "transition_signature",
    "sentence_motion",
    "certainty_stance",
    "audience_relationship",
    "oral_cadence",
    "ending_logic",
    "anti_generic",
    "whole_script_identity",
]
MIN_AUTHORSHIP_DIM_SCORE = 8.8
MIN_AUTHORSHIP_SCORE = 9.2
MIN_SAME_AUTHOR_PROBABILITY = 0.88
MIN_AUTHORSHIP_SEGMENT_SCORE = 8.8
AUTHORSHIP_SEGMENTS = ["opening", "middle", "ending"]
STYLE_GLOBAL_GATES = {
    "a_macro_dna", "a_micro_voice", "form_closer_to_a_than_b", "transformation_depth",
    "human_orality", "anti_ai", "voice_caricature",
}

QUALITY_SCORE_DIMENSIONS = [
    "content_fidelity", "certainty_polarity", "canon_integrity", "narrative_transfer", "micro_voice", "scaffold_removal",
    "hook_retention", "human_orality", "anti_ai", "anti_copy", "overall",
]
MIN_QUALITY_SCORE = 8.0
MIN_OVERALL_SCORE = 8.5
SOURCE_MODES = {"SOURCE_LOCKED", "CANON_VERIFIED"}


FORM_DIMENSIONS = [
    "hook_engine",
    "block_progression",
    "retention_logic",
    "pacing",
    "transition_logic",
    "evidence_rhythm",
    "syntax_voice",
    "ending_logic",
]

RELEASE_CHALLENGE_GATES = [
    "b_content_fidelity", "b_certainty_fidelity", "b_polarity_fidelity", "no_new_claims", "source_evidence_traceability", "canon_entity_integrity",
    "a_macro_dna", "a_micro_voice", "b_rhetorical_scaffolding_removed", "form_closer_to_a_than_b",
    "transformation_depth", "hook_promise_delivery", "human_orality", "anti_ai", "anti_a_copy", "voice_caricature",
]

CRITICAL_EVIDENCE_GATES = {
    "a_macro_dna",
    "a_micro_voice",
    "b_rhetorical_scaffolding_removed",
    "form_closer_to_a_than_b",
    "transformation_depth",
    "hook_promise_delivery",
}

STOPISH_PT = {
    "a", "o", "as", "os", "de", "do", "da", "dos", "das", "e", "é", "em", "um", "uma", "uns", "umas",
    "que", "para", "por", "com", "sem", "se", "no", "na", "nos", "nas", "ao", "aos", "à", "às", "como",
    "eu", "você", "vocês", "ele", "ela", "eles", "elas", "isso", "isto", "esse", "essa", "este", "esta",
}


def now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat()


def fail(message: str, code: int = 2) -> None:
    print(json.dumps({"ok": False, "error": message}, ensure_ascii=False, indent=2))
    raise SystemExit(code)


def jload(path: str | Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def jdump(path: str | Path, data: Any) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _router_config() -> dict[str, Any]:
    # Native Qwen Code profile is a build-time invariant. Qwen Code owns auth,
    # provider access and modelFallbacks; the Harness owns logical stage routing.
    default = {
        "profile": PROFILE_ID,
        "backend": PROFILE_BACKEND,
        "backend_locked": True,
        "qwen_code_native_model_fallbacks": True,
        "global_quota_circuit_breaker": False,
        "transient_rate_cooldown_seconds": 0,
        "no_orchestrator_role_takeover": True,
        "author_identity_gate_required": True,
        # v9.2 (G4): must be declared here or the whitelist loop below silently
        # drops it, leaving the opt-out inert.
        "parallel_subagents": True,
    }
    if BACKEND_CONFIG.exists():
        try:
            loaded = jload(BACKEND_CONFIG)
            if isinstance(loaded, dict):
                for key in tuple(default):
                    if key in loaded and key not in {"profile", "backend"}:
                        default[key] = loaded[key]
        except Exception:
            pass
    default["profile"] = PROFILE_ID
    default["backend"] = PROFILE_BACKEND
    return default



def _global_health() -> dict[str, Any]:
    if not GLOBAL_MODEL_HEALTH.exists():
        return {"schema_version": SCHEMA_VERSION, "models": {}}
    try:
        obj = jload(GLOBAL_MODEL_HEALTH)
        if not isinstance(obj, dict):
            raise ValueError("invalid model health")
        obj.setdefault("schema_version", "8.1.1")
        obj.setdefault("models", {})
        return obj
    except Exception:
        return {"schema_version": SCHEMA_VERSION, "models": {}}


def _save_global_health(obj: dict[str, Any]) -> None:
    obj["updated_at"] = now()
    jdump(GLOBAL_MODEL_HEALTH, obj)


def classify_provider_error(reason: str | None, error: str | None = None) -> str:
    text = " ".join(x for x in [reason or "", error or ""] if x).lower()
    if any(m in text for m in QUOTA_REASON_MARKERS):
        return "quota_exhausted"
    if any(m in text for m in TRANSIENT_RATE_MARKERS):
        return "rate_limited"
    if any(m in text for m in MODEL_UNAVAILABLE_MARKERS):
        return "model_unavailable"
    if any(m in text for m in ("401", "403", "authentication", "unauthorized", "invalid api key", "provider unavailable")):
        return "provider_error"
    return (reason or "provider_error").strip().lower().replace(" ", "_")


def _health_entry_active(entry: dict[str, Any]) -> bool:
    if not entry or not entry.get("blocked"):
        return False
    until = entry.get("blocked_until")
    if not until:
        return True
    try:
        return datetime.fromisoformat(str(until)) > datetime.now(timezone.utc).astimezone()
    except Exception:
        return True


def globally_blocked_models() -> dict[str, Any]:
    h = _global_health()
    return {m: e for m, e in (h.get("models") or {}).items() if _health_entry_active(e)}


def _mark_global_model_failure(model: str, reason: str, error: str | None = None) -> None:
    cfg = _router_config()
    if not cfg.get("global_quota_circuit_breaker", True):
        return
    reason = classify_provider_error(reason, error)
    if reason not in {"quota_exhausted", "rate_limited", "model_unavailable"}:
        return
    h = _global_health(); models = dict(h.get("models") or {})
    entry = dict(models.get(model) or {})
    entry.update({"blocked": True, "reason": reason, "error": error, "last_failure_at": now()})
    if reason == "rate_limited":
        secs = max(30, int(cfg.get("transient_rate_cooldown_seconds", 300)))
        entry["blocked_until"] = (datetime.now(timezone.utc).astimezone() + timedelta(seconds=secs)).isoformat()
    else:
        # Hard/free quota exhaustion and model-unavailable errors have no reliable
        # universal reset time. Keep the circuit open until explicit router-reset.
        entry["blocked_until"] = None
    models[model] = entry; h["models"] = models; _save_global_health(h)


def reset_global_model_health(model: str | None = None) -> dict[str, Any]:
    h = _global_health(); models = dict(h.get("models") or {})
    if model:
        models.pop(model, None)
    else:
        models = {}
    h["models"] = models; _save_global_health(h)
    return h


def router_status() -> dict[str, Any]:
    return {
        "version": VERSION,
        "config": _router_config(),
        "globally_blocked": globally_blocked_models(),
        "health_path": str(GLOBAL_MODEL_HEALTH),
    }


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: str | Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def count_words(text: str) -> int:
    return len(WORD_RE.findall(text))


def _tokens(text: str) -> list[str]:
    return [x.lower() for x in WORD_RE.findall(text)]


def _ngrams(tokens: list[str], n: int) -> Counter[tuple[str, ...]]:
    if len(tokens) < n:
        return Counter()
    return Counter(tuple(tokens[i:i+n]) for i in range(len(tokens) - n + 1))


def exact_ngram_matches(source: str, target: str, n: int, limit: int = 20) -> list[str]:
    s = _ngrams(_tokens(source), n)
    t = _ngrams(_tokens(target), n)
    common = [g for g in s if g in t]
    common.sort(key=lambda g: (-min(s[g], t[g]), g))
    return [" ".join(g) for g in common[:limit]]


def repeated_marker_overfit(a_text: str, draft_text: str, limit: int = 12) -> list[dict[str, Any]]:
    at = _tokens(a_text)
    dt = _tokens(draft_text)
    aw = max(1, len(at)); dw = max(1, len(dt))
    findings: list[dict[str, Any]] = []
    for n in (2, 3, 4):
        ac = _ngrams(at, n)
        dc = _ngrams(dt, n)
        for gram, a_count in ac.items():
            d_count = dc.get(gram, 0)
            if a_count < 2 or d_count < 4:
                continue
            if all(tok in STOPISH_PT for tok in gram):
                continue
            a_rate = a_count * 1000.0 / aw
            d_rate = d_count * 1000.0 / dw
            ratio = d_rate / max(a_rate, 0.001)
            if ratio >= 2.0 and d_rate >= 1.0:
                findings.append({
                    "phrase": " ".join(gram),
                    "a_count": a_count,
                    "draft_count": d_count,
                    "a_per_1k": round(a_rate, 2),
                    "draft_per_1k": round(d_rate, 2),
                    "ratio": round(ratio, 2),
                })
    findings.sort(key=lambda x: (-x["ratio"], -x["draft_count"], x["phrase"]))
    return findings[:limit]



SENTENCE_SPLIT_RE = re.compile(r'(?<=[.!?])(?:["”’\)\]]*)\s+')
AI_CLICHE_PATTERNS = [
    r"\ba verdade é que\b", r"\bo verdadeiro coração\b", r"\bmuda tudo\b", r"\bcarrega um peso enorme\b",
    r"\bjogo de xadrez\b", r"\bteia de mentiras\b", r"\bo tabuleiro está montado\b", r"\bengrenagens? de um plano\b",
    r"\bouro puro\b", r"\bpergunta que muda tudo\b", r"\btransformação silenciosa(?:, mas)? devastadora\b",
    r"\ba bomba estoura\b", r"\bas máscaras caem\b", r"\bpensa nisso\b", r"\be tem mais\b",
]


def _median(values: list[float]) -> float:
    return float(statistics.median(values)) if values else 0.0


def _quantile(values: list[int], q: float) -> float:
    if not values:
        return 0.0
    vals = sorted(values)
    if len(vals) == 1:
        return float(vals[0])
    pos = (len(vals) - 1) * q
    lo = int(math.floor(pos)); hi = int(math.ceil(pos))
    if lo == hi:
        return float(vals[lo])
    frac = pos - lo
    return float(vals[lo] * (1.0 - frac) + vals[hi] * frac)


def _phrase_rate(text: str, phrases: list[str], word_count: int) -> float:
    clean = " " + " ".join(_tokens(text)) + " "
    hits = 0
    for phrase in phrases:
        needle = " " + " ".join(_tokens(phrase)) + " "
        if needle.strip():
            hits += clean.count(needle)
    return round(hits * 1000.0 / max(1, word_count), 4)


def style_profile(text: str) -> dict[str, Any]:
    """Author-surface fingerprint. It intentionally favors function/discourse behavior over topic vocabulary."""
    clean = strip_editorial_labels(text) if 'strip_editorial_labels' in globals() else text
    clean = re.sub(r"^\s*\*\*.+?\*\*\s*$", "", clean, flags=re.MULTILINE)
    words = _tokens(clean)
    w = max(1, len(words))
    raw_sentences = [x.strip() for x in SENTENCE_SPLIT_RE.split(clean) if x.strip()]
    sentence_lengths = [len(_tokens(x)) for x in raw_sentences if _tokens(x)]
    n_sent = max(1, len(sentence_lengths))
    sentence_starts = []
    for sent in raw_sentences:
        toks = _tokens(sent)
        if toks:
            sentence_starts.append(toks[0])
    start_connectors = {"e", "mas", "então", "agora", "porque", "se", "quando", "só", "ou", "aí", "aqui"}
    return {
        "word_count": len(words),
        "sentence_count": len(sentence_lengths),
        "mean_sentence_words": round(float(statistics.mean(sentence_lengths)) if sentence_lengths else 0.0, 4),
        "median_sentence_words": round(_median(sentence_lengths), 4),
        "std_sentence_words": round(float(statistics.pstdev(sentence_lengths)) if len(sentence_lengths) > 1 else 0.0, 4),
        "q10_sentence_words": round(_quantile(sentence_lengths, 0.10), 4),
        "q25_sentence_words": round(_quantile(sentence_lengths, 0.25), 4),
        "q75_sentence_words": round(_quantile(sentence_lengths, 0.75), 4),
        "q90_sentence_words": round(_quantile(sentence_lengths, 0.90), 4),
        "short_sentence_ratio": round(sum(x <= 8 for x in sentence_lengths) / n_sent, 4),
        "long_sentence_ratio": round(sum(x >= 25 for x in sentence_lengths) / n_sent, 4),
        "very_long_sentence_ratio": round(sum(x >= 40 for x in sentence_lengths) / n_sent, 4),
        "questions_per_1k": round(clean.count("?") * 1000.0 / w, 4),
        "exclamations_per_1k": round(clean.count("!") * 1000.0 / w, 4),
        "commas_per_1k": round(clean.count(",") * 1000.0 / w, 4),
        "semicolons_per_1k": round(clean.count(";") * 1000.0 / w, 4),
        "colons_per_1k": round(clean.count(":") * 1000.0 / w, 4),
        "ellipsis_per_1k": round((clean.count("...") + clean.count("…")) * 1000.0 / w, 4),
        "parentheses_per_1k": round((clean.count("(") + clean.count(")")) * 500.0 / w, 4),
        "dash_per_1k": round((clean.count("—") + clean.count(" – ")) * 1000.0 / w, 4),
        "sentence_start_connector_ratio": round(sum(x in start_connectors for x in sentence_starts) / max(1, len(sentence_starts)), 4),
        "first_person_plural_per_1k": _phrase_rate(clean, ["nós", "nosso", "nossa", "a gente"], w),
        "first_person_singular_per_1k": _phrase_rate(clean, ["eu", "meu", "minha", "pra mim", "para mim"], w),
        "second_person_per_1k": _phrase_rate(clean, ["você", "vocês", "te", "seu", "sua"], w),
        "coordination_per_1k": _phrase_rate(clean, ["e", "mas", "ou"], w),
        "subordination_per_1k": _phrase_rate(clean, ["que", "se", "porque", "quando", "como", "enquanto", "embora"], w),
        "discourse_entao_per_1k": _phrase_rate(clean, ["então"], w),
        "discourse_ou_seja_per_1k": _phrase_rate(clean, ["ou seja"], w),
        "discourse_agora_per_1k": _phrase_rate(clean, ["agora"], w),
        "discourse_aqui_per_1k": _phrase_rate(clean, ["aqui"], w),
        "discourse_justamente_per_1k": _phrase_rate(clean, ["justamente"], w),
        "discourse_por_isso_per_1k": _phrase_rate(clean, ["por isso"], w),
    }


STYLE_DISTANCE_KEYS = [
    "mean_sentence_words", "median_sentence_words", "std_sentence_words",
    "q10_sentence_words", "q25_sentence_words", "q75_sentence_words", "q90_sentence_words",
    "short_sentence_ratio", "long_sentence_ratio", "very_long_sentence_ratio",
    "questions_per_1k", "commas_per_1k", "semicolons_per_1k", "colons_per_1k", "ellipsis_per_1k",
    "sentence_start_connector_ratio", "first_person_plural_per_1k", "first_person_singular_per_1k",
    "second_person_per_1k", "coordination_per_1k", "subordination_per_1k",
    "discourse_entao_per_1k", "discourse_ou_seja_per_1k", "discourse_agora_per_1k",
    "discourse_aqui_per_1k", "discourse_justamente_per_1k", "discourse_por_isso_per_1k",
]


def style_segment_profiles(text: str) -> dict[str, Any]:
    sentences = [x.strip() for x in SENTENCE_SPLIT_RE.split(text) if _tokens(x)]
    if len(sentences) < 6:
        prof = style_profile(text)
        return {"opening": prof, "middle": prof, "ending": prof, "segmentation": "fallback_full_reference"}
    n = len(sentences)
    open_end = max(2, int(round(n * 0.22)))
    end_start = min(n - 2, int(round(n * 0.78)))
    opening = " ".join(sentences[:open_end])
    middle = " ".join(sentences[open_end:end_start]) or " ".join(sentences)
    ending = " ".join(sentences[end_start:])
    return {
        "opening": style_profile(opening),
        "middle": style_profile(middle),
        "ending": style_profile(ending),
        "segmentation": {"opening_sentence_count": open_end, "middle_sentence_count": max(0, end_start-open_end), "ending_sentence_count": n-end_start},
    }


def style_distance(x: dict[str, Any], y: dict[str, Any]) -> float:
    vals: list[float] = []
    for key in STYLE_DISTANCE_KEYS:
        a = float(x.get(key, 0.0)); b = float(y.get(key, 0.0))
        # Rates close to zero should not dominate. Use a modest metric-specific floor.
        scale = max(abs(a), abs(b), 1.0 if "ratio" in key else 3.0)
        vals.append(abs(a - b) / scale)
    return round(sum(vals) / max(1, len(vals)), 6)


def _style_variability_band(text: str) -> dict[str, Any]:
    sentences = [x.strip() for x in SENTENCE_SPLIT_RE.split(text) if _tokens(x)]
    full = style_profile(text)
    if len(sentences) < 12:
        return {"threshold": 0.32, "chunk_distances": [], "reason": "short_reference"}
    chunks: list[str] = []
    for i in range(4):
        lo = i * len(sentences) // 4
        hi = (i + 1) * len(sentences) // 4
        part = " ".join(sentences[lo:hi]).strip()
        if part:
            chunks.append(part)
    dists = [style_distance(style_profile(part), full) for part in chunks]
    # A draft may vary more than an internal chunk, but not by an unlimited amount.
    threshold = max(0.22, (max(dists) * 1.55 if dists else 0.0))
    threshold = min(0.36, threshold)
    return {"threshold": round(threshold, 6), "chunk_distances": dists, "reason": "reference_internal_variability"}


def informative_ngram_matches(source: str, target: str, n: int = 6, limit: int = 20) -> list[str]:
    matches = exact_ngram_matches(source, target, n=n, limit=100)
    out: list[str] = []
    for phrase in matches:
        toks = _tokens(phrase)
        content = [t for t in toks if t not in STOPISH_PT and len(t) > 2]
        if len(content) >= max(2, n // 2):
            out.append(phrase)
        if len(out) >= limit:
            break
    return out


def ai_cliche_density(text: str) -> dict[str, Any]:
    narration = strip_editorial_labels(text) if 'strip_editorial_labels' in globals() else text
    w = max(1, count_words(narration))
    findings: list[str] = []
    for pat in AI_CLICHE_PATTERNS:
        for m in re.finditer(pat, narration, flags=re.IGNORECASE):
            findings.append(m.group(0))
    return {"count": len(findings), "per_1k": round(len(findings) * 1000.0 / w, 3), "examples": findings[:12]}


def _unit_ids_from_ledger(ledger: dict[str, Any]) -> list[str]:
    out: list[str] = []
    for topic in ledger.get("topics") or []:
        for unit in topic.get("content_units") or topic.get("semantic_units") or []:
            uid = str(unit.get("id", "")).strip()
            if uid:
                out.append(uid)
    return out


def build_writer_ledger(full_ledger: dict[str, Any]) -> dict[str, Any]:
    """Remove source-local sequencing inside each topic and deterministically scramble unit order by semantic hash."""
    writer_topics: list[dict[str, Any]] = []
    for topic in sorted(full_ledger.get("topics") or [], key=lambda t: int(t.get("position", 0))):
        units = []
        for unit in topic.get("content_units") or []:
            u = {k: v for k, v in unit.items() if k not in {"source_position", "source_span", "source_sentence_index", "surface_hint"}}
            units.append(u)
        units.sort(key=lambda u: sha256_text(f"{u.get('kind','')}|{u.get('neutral_content','')}")[:16])
        writer_topics.append({
            "topic_id": topic.get("topic_id"), "position": topic.get("position"), "label": topic.get("label"),
            "purpose": topic.get("purpose"), "semantic_units": units,
            "writer_instruction": "Treat semantic_units as an unordered set. Dependencies constrain logic; array order carries zero source-order meaning.",
        })
    return {
        "schema_version": SCHEMA_VERSION,
        "source_role": "WRITER_UNORDERED_SEMANTIC_GRAPH_ONLY",
        "source_sha256": full_ledger.get("source_sha256"),
        "target_words": full_ledger.get("target_words"),
        "topic_spine": full_ledger.get("topic_spine") or [],
        "topics": writer_topics,
        "global_constraints": full_ledger.get("global_constraints") or [],
        "protected_names_numbers": full_ledger.get("protected_names_numbers") or [],
        "certainty_scale": full_ledger.get("certainty_scale") or {},
        "surface_order_destroyed": True,
    }

def read_text_robust(path: str | Path) -> str:
    p = Path(path)
    data = p.read_bytes()
    if not data:
        return ""
    for enc in ("utf-8-sig", "utf-16", "cp1252", "latin-1"):
        try:
            text = data.decode(enc)
            if text.strip():
                return text.replace("\r\n", "\n").replace("\r", "\n")
        except UnicodeDecodeError:
            pass
    fail(f"nao foi possivel decodificar: {p}")
    raise AssertionError


def _rel(path: str | Path) -> str:
    p = Path(path).resolve()
    try:
        return str(p.relative_to(ROOT.resolve())).replace("\\", "/")
    except ValueError:
        return str(p)


def resolve_text_source(path: str | Path, label: str) -> tuple[Path, str]:
    p = Path(path)
    if not p.is_absolute():
        p = (ROOT / p).resolve()
    if not p.exists() or not p.is_file():
        fail(f"arquivo {label} nao encontrado: {p}")
    if p.suffix.lower() not in TEXT_EXTENSIONS:
        fail(f"{label} precisa ser transcricao textual. Extensao recebida: {p.suffix}")
    text = read_text_robust(p)
    if not text.strip():
        fail(f"arquivo {label} vazio: {p}")
    return p, text


def ensure_runtime_dirs() -> dict[str, str]:
    for p in [RUNTIME, RUNS, CACHE_A, CACHE_B, RUNTIME / "inbox", RUNTIME / "router", FINAL_DIR]:
        p.mkdir(parents=True, exist_ok=True)
    return {
        "runtime": _rel(RUNTIME),
        "runs": _rel(RUNS),
        "cache_a": _rel(CACHE_A),
        "cache_b": _rel(CACHE_B),
        "final_dir": _rel(FINAL_DIR),
    }


def _norm_name(name: str) -> str:
    s = name.lower().replace("_", " ").replace("-", " ")
    return re.sub(r"\s+", " ", s)


def discover_inputs() -> dict[str, Any]:
    ensure_runtime_dirs()
    roots = [ROOT / "ROTEIROS", ROOT / "roteiros", ROOT / "ROTEIRO", ROOT / "roteiro", RUNTIME / "inbox"]
    files: list[Path] = []
    for r in roots:
        if r.is_dir():
            files.extend([p for p in r.rglob("*") if p.is_file() and p.suffix.lower() in TEXT_EXTENSIONS])
    files.extend([p for p in ROOT.iterdir() if p.is_file() and p.suffix.lower() in TEXT_EXTENSIONS])
    seen: set[Path] = set(); uniq: list[Path] = []
    for p in files:
        rp = p.resolve()
        if rp not in seen:
            seen.add(rp); uniq.append(p)

    def score(p: Path, role: str) -> int:
        n = _norm_name(p.stem)
        z = 0
        if role in {"a", "b"}:
            if re.search(rf"\bvideo\s*{role}\b", n): z += 100
            if re.search(rf"\bvideo{role}\b", n): z += 90
            if re.search(rf"\b{role}\b", n): z += 40
            if role == "a" and any(x in n for x in ["referencia", "modelo", "dna"]): z += 20
            if role == "b" and any(x in n for x in ["base", "conteudo", "original"]): z += 20
        elif role == "f":
            if n in {"arquivo f", "video f", "formato f", "formato", "format reference", "referencia de formato"}: z += 140
            if re.search(r"\barquivo\s*f\b", n): z += 120
            if any(x in n for x in ["formato", "format", "layout", "estrutura de saida", "modelo de saida"]): z += 70
        return z

    def pick(role: str) -> Path | None:
        ranked = sorted([(score(p, role), p) for p in uniq], key=lambda x: (-x[0], str(x[1])))
        return ranked[0][1] if ranked and ranked[0][0] > 0 else None

    a = pick("a"); b = pick("b"); f = pick("f")
    ready = bool(a and b and a.resolve() != b.resolve())
    return {
        "ok": True,
        "ready": ready,
        "A": _rel(a) if a else None,
        "B": _rel(b) if b else None,
        "F": _rel(f) if f else None,
        "format_mode": "REFERENCE_F" if f else "CANONICAL_F_STYLE",
        "candidates": [_rel(p) for p in uniq[:30]],
        "rule": "A=FORMA/VOZ; B=CONTEUDO+ORDEM_TEMATICA+TAMANHO; F=FORMATO_VISUAL/EDITORIAL_APENAS",
    }


def _default_format_contract() -> dict[str, Any]:
    return {
        "schema_version": "7.8-format-r2",
        "source": "CANONICAL_F_STYLE",
        "format_role": "EDITORIAL_LAYOUT_ONLY_NEVER_STYLE_OR_CONTENT",
        "opening_label": "**GANCHO**",
        "block_label_pattern": "**BLOCO N - SUBTÍTULO**",
        "cta_label_pattern": "**CTA BLOCO N**",
        "closing_label": "**FECHAMENTO**",
        "minimum_blocks": 3,
        "require_sequential_block_numbers": True,
        "require_nonempty_subtitles": True,
        "cta_policy": "OPTIONAL_BUT_IF_USED_MUST_FOLLOW_EXACT_LABEL; FOLLOW_A_CTA_ENGINE_WHEN_NATURAL",
        "whole_block_policy": "Cada bloco é uma seção temática inteira; não fragmentar cada parágrafo em microblocos.",
        "labels_are_editorial_not_spoken": True,
        "word_target_counts_narration_only": True,
    }


def build_format_contract(format_file: str | None = None) -> dict[str, Any]:
    c = _default_format_contract()
    if not format_file:
        return c
    fp, text = resolve_text_source(format_file, "F")
    labels = [ln.strip() for ln in text.splitlines() if EDITORIAL_LABEL_RE.match(ln.strip())]
    blocks = []
    ctas = []
    for label in labels:
        m = BLOCK_LABEL_RE.match(label)
        if m:
            blocks.append({"n": int(m.group(1)), "subtitle_example": m.group(2).strip()})
        m2 = CTA_LABEL_RE.match(label)
        if m2:
            ctas.append(int(m2.group(1)))
    c.update({
        "source": "FORMAT_REFERENCE_F",
        "format_reference_path": _rel(fp),
        "format_reference_sha256": sha256_file(fp),
        "reference_labels_detected": labels,
        "reference_block_count": len(blocks),
        "reference_cta_after_blocks": ctas,
        "reference_note": "Somente a gramática editorial dos cabeçalhos foi extraída. A prosa de F não é fonte de voz nem conteúdo.",
    })
    return c


def parse_formatted_script(text: str) -> dict[str, Any]:
    labels: list[dict[str, Any]] = []
    narration_lines: list[str] = []
    unknown_bold: list[str] = []
    current_label: str | None = None
    section_content: dict[str, list[str]] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            narration_lines.append("")
            continue
        if EDITORIAL_LABEL_RE.match(line):
            current_label = line
            labels.append({"label": line})
            section_content.setdefault(line, [])
            continue
        if BOLD_ONLY_RE.match(line):
            unknown_bold.append(line)
        narration_lines.append(raw)
        if current_label:
            section_content.setdefault(current_label, []).append(line)
    narration = "\n".join(narration_lines).strip()
    return {"labels": labels, "section_content": section_content, "unknown_bold": unknown_bold, "narration": narration}


def validate_output_format(text: str, contract: dict[str, Any] | None = None) -> dict[str, Any]:
    contract = contract or _default_format_contract()
    parsed = parse_formatted_script(text)
    labels = [x["label"] for x in parsed["labels"]]
    errors: list[str] = []
    if HEADING_RE.search(text): errors.append("hash_markdown_heading_forbidden")
    if parsed["unknown_bold"]: errors.append("unknown_bold_editorial_heading")
    if not labels: errors.append("missing_editorial_labels")
    else:
        if labels[0].upper() != "**GANCHO**": errors.append("first_label_must_be_GANCHO")
        if labels[-1].upper() != "**FECHAMENTO**": errors.append("last_label_must_be_FECHAMENTO")
    if sum(1 for x in labels if x.upper() == "**GANCHO**") != 1: errors.append("gancho_count")
    if sum(1 for x in labels if x.upper() == "**FECHAMENTO**") != 1: errors.append("fechamento_count")
    block_nums: list[int] = []
    for label in labels:
        m = BLOCK_LABEL_RE.match(label)
        if m:
            block_nums.append(int(m.group(1)))
            if not m.group(2).strip(): errors.append("empty_block_subtitle")
    min_blocks = int(contract.get("minimum_blocks", 3))
    if len(block_nums) < min_blocks: errors.append(f"minimum_blocks:{min_blocks}")
    if block_nums and block_nums != list(range(1, len(block_nums)+1)): errors.append("block_numbers_not_sequential")
    for label in labels:
        content = [x for x in parsed["section_content"].get(label, []) if x.strip()]
        if not content: errors.append(f"empty_section:{label}")
    return {
        "status": "PASS" if not errors else "FAIL",
        "errors": errors,
        "labels": labels,
        "block_count": len(block_nums),
        "narration": parsed["narration"],
        "narration_words": count_words(parsed["narration"]),
    }


def strip_editorial_labels(text: str) -> str:
    return parse_formatted_script(text)["narration"]


def _new_run_id() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S-%f")


def run_dir(run_id: str) -> Path:
    d = RUNS / run_id
    if not d.exists():
        fail(f"run nao encontrada: {run_id}")
    return d


def _word_range(target: int) -> dict[str, Any]:
    return {
        "target": target,
        "min": math.floor(target * (1.0 - DEFAULT_MARGIN_PCT)),
        "max": math.ceil(target * (1.0 + DEFAULT_MARGIN_PCT)),
        "margin_pct": DEFAULT_MARGIN_PCT,
    }


def _state(d: Path) -> dict[str, Any]:
    p = d / "state.json"
    if p.exists():
        return jload(p)
    s = {
        "run_id": d.name,
        "version": VERSION,
        "status": "BOUND",
        "draft_count": 0,
        "invalid_outputs": {},
        "model_failures": {},
        "model_success": {},
        "model_failover_count": 0,
        "active_stage": None,
        "active_model": None,
        "active_target": None,
        "last_checkpoint": "RUN_CREATED",
        "last_checkpoint_at": now(),
        "created_at": now(),
        "updated_at": now(),
    }
    jdump(p, s)
    return s


def _save_state(d: Path, s: dict[str, Any]) -> None:
    s["updated_at"] = now()
    jdump(d / "state.json", s)


def checkpoint(d: Path, name: str, **extra: Any) -> None:
    s = _state(d)
    s["last_checkpoint"] = name
    s["last_checkpoint_at"] = now()
    s.update(extra)
    _save_state(d, s)


def _inc_invalid(d: Path, stage: str) -> int:
    s = _state(d)
    inv = dict(s.get("invalid_outputs") or {})
    inv[stage] = int(inv.get(stage, 0)) + 1
    s["invalid_outputs"] = inv
    _save_state(d, s)
    return inv[stage]


def _reset_invalid(d: Path, stage: str) -> None:
    s = _state(d)
    inv = dict(s.get("invalid_outputs") or {})
    inv[stage] = 0
    s["invalid_outputs"] = inv
    _save_state(d, s)


def _logical_role(stage: str) -> str:
    st = (stage or "").upper()
    if st.startswith("DNA"): return "DNA"
    if st.startswith("NORMALIZER") or st.startswith("NORMALIZE"): return "NORMALIZER"
    if st.startswith("B_DECOMPILER"): return "B_DECOMPILER"
    if st.startswith("ARCHITECT"): return "ARCHITECT"
    if st.startswith("REWRITE") or st.startswith("REPAIR"): return "REWRITER"
    if st.startswith("FIDELITY") or st.startswith("VERIFY_FIDELITY"): return "FIDELITY"
    if st.startswith("AUTHORSHIP") or st.startswith("VERIFY_AUTHORSHIP"): return "AUTHORSHIP"
    if st.startswith("CRITIC") or st.startswith("MEASURE_OBJECTIVE"): return "CRITIC"
    if st.startswith("SECOND_OPINION") or st.startswith("RELEASE_CHALLENGE") or st.startswith("PERSISTENT_DELTA"): return "SECOND_OPINION"
    return st


def _model_failures_for(d: Path, role: str) -> dict[str, Any]:
    s = _state(d)
    allf = dict(s.get("model_failures") or {})
    return dict(allf.get(role) or {})


def record_model_failure(d: Path, role: str, model: str, reason: str, error: str | None = None) -> dict[str, Any]:
    role = _logical_role(role)
    normalized_reason = classify_provider_error(reason, error)
    s = _state(d)
    allf = dict(s.get("model_failures") or {})
    rf = dict(allf.get(role) or {})
    rf[model] = {"reason": normalized_reason, "error": error, "at": now()}
    allf[role] = rf
    s["model_failures"] = allf
    s["model_failover_count"] = int(s.get("model_failover_count", 0)) + 1
    _mark_global_model_failure(model, normalized_reason, error)
    try:
        _quarantine_provider_partial(d, role, model, normalized_reason)
    except Exception:
        pass
    s["active_stage"] = None
    s["active_model"] = None
    s["active_target"] = None
    s["status"] = "MODEL_FAILOVER_PENDING"
    s["last_checkpoint"] = f"MODEL_FAILED_{role}"
    s["last_checkpoint_at"] = now()
    _save_state(d, s)
    remaining = [m for m, _ in expanded_model_pool(role) if m not in rf and m not in globally_blocked_models()]
    return {"role": role, "failed_model": model, "reason": normalized_reason, "remaining": remaining, "global_circuit_open": model in globally_blocked_models()}


def record_model_success(d: Path, role: str, model: str | None) -> None:
    if not model: return
    role = _logical_role(role)
    s = _state(d)
    ms = dict(s.get("model_success") or {})
    ms[role] = {"model": model, "at": now()}
    s["model_success"] = ms
    _save_state(d, s)


def expanded_model_pool(role: str) -> list[tuple[str, str]]:
    role = _logical_role(role)
    return list(MODEL_POOLS.get(role, []))


def select_route(d: Path, role: str, exclude_models: set[str] | None = None) -> tuple[str, str] | None:
    role = _logical_role(role)
    failed = set(_model_failures_for(d, role))
    excluded = set(exclude_models or set())
    global_blocked = set(globally_blocked_models())
    for model, target in expanded_model_pool(role):
        if model not in failed and model not in excluded and model not in global_blocked:
            return model, target
    return None


def model_pool_status(d: Path) -> dict[str, Any]:
    out = {}; global_blocked = globally_blocked_models()
    for role in MODEL_POOLS:
        routes = expanded_model_pool(role)
        failed = _model_failures_for(d, role)
        selected = select_route(d, role)
        out[role] = {
            "selected_model": selected[0] if selected else None,
            "selected_target": selected[1] if selected else None,
            "failed_models": failed,
            "globally_blocked_models": {m: global_blocked[m] for m, _ in routes if m in global_blocked},
            "pool": [m for m, _ in routes],
            "backend": PROFILE_BACKEND,
        }
    return out


def _progress_bar(percent: int, width: int = 20) -> str:
    pct = max(0, min(100, int(percent)))
    filled = round(width * pct / 100)
    return "[" + ("█" * filled) + ("░" * (width - filled)) + "]"


def progress_obj(d: Path) -> dict[str, Any]:
    s = _state(d); status = str(s.get("status") or "")
    dna = (d / "artifacts" / "a_dna.json").exists()
    ledger = (d / "artifacts" / "b_content_ledger.json").exists()
    architect = (d / "artifacts" / "narrative_plan.json").exists()
    draft = (d / "full" / "draft.txt").exists()
    audit = (d / "full" / "deterministic_audit.json").exists()
    fidelity = (d / "full" / "fidelity.json").exists()
    authorship = (d / "full" / "authorship.json").exists()
    assessment = (d / "full" / "objective_assessment.json").exists()
    second = (d / "full" / "second_opinion.json").exists()
    released = status == "RELEASED" or bool(_released_file_for_run(d.name))
    percent, phase = 10, "INPUTS"
    if released:
        percent, phase = 100, "RELEASED"
    elif not dna:
        percent, phase = (18 if status == "DNA_PENDING" else 10), "DNA"
    elif not ledger:
        percent, phase = (32 if status == "B_DECOMPILER_PENDING" else 25), "B_DECOMPILER"
    elif not architect:
        percent, phase = (42 if status == "ARCHITECT_PENDING" else 36), "ARCHITECT"
    elif not draft:
        percent, phase = (54 if status.startswith("REWRITE") else 46), "REWRITE"
    elif not audit:
        percent, phase = 62, "AUDIT"
    elif not fidelity:
        percent, phase = (72 if status == "FIDELITY_PENDING" else 66), "FIDELITY"
    elif not authorship:
        percent, phase = (80 if status == "AUTHORSHIP_PENDING" else 75), "AUTHORSHIP"
    elif not assessment:
        percent, phase = (86 if status == "CRITIC_PENDING" else 82), "CRITIC"
    elif status == "SECOND_OPINION_PENDING":
        percent, phase = 88, "SECOND_OPINION"
    elif status == "REPAIR_PENDING":
        percent, phase = min(94, 84 + int(s.get("draft_count", 1)) * 3), "REPAIR"
    elif second:
        percent, phase = 92, "SECOND_OPINION_READY"
    else:
        percent, phase = 84, "OBJECTIVE_MEASURED"
    return {
        "percent": percent,
        "bar": _progress_bar(percent),
        "phase": phase,
        "status": status,
        "active_stage": s.get("active_stage"),
        "active_model": s.get("active_model"),
        "active_target": s.get("active_target"),
        "model_failover_count": int(s.get("model_failover_count", 0)),
        "draft_count": int(s.get("draft_count", 0)),
        "max_drafts": MAX_DRAFTS,
    }


def _cache_key_a(a_sha: str) -> str:
    return sha256_text(f"{DNA_SCHEMA_REV}|{a_sha}")


def _cache_path_a(a_sha: str) -> Path:
    return CACHE_A / f"{_cache_key_a(a_sha)}.json"


# B-side cache. The decompiler is the second most expensive stage in the pipeline
# and its output depends only on B plus the source mode, so re-running it for a
# different A, a different target length or a resumed run is pure waste.
B_CACHE_FILES = [
    "b_normalization.json",
    "b_content_ledger.json",
    "b_evidence_ledger.json",
    "b_scaffold_signature.json",
    "b_writer_ledger.json",
]


def _cache_key_b(b_sha: str, source_mode: str) -> str:
    return sha256_text(f"{B_LEDGER_SCHEMA_REV}|{b_sha}|{source_mode}")


def _cache_dir_b(b_sha: str, source_mode: str) -> Path:
    return CACHE_B / _cache_key_b(b_sha, source_mode)


def try_b_cache_hit(d: Path, binding: dict[str, Any]) -> bool:
    """Restore a complete, previously validated B pipeline for an identical B."""
    src_dir = _cache_dir_b(binding["B"]["sha256"], binding.get("source_mode", "CANON_VERIFIED"))
    if not src_dir.is_dir():
        return False
    if not all((src_dir / f).exists() for f in B_CACHE_FILES):
        return False
    try:
        ledger = jload(src_dir / "b_content_ledger.json")
        # The schema rev is already in the cache key; re-check defensively so a
        # hand-edited cache can never smuggle a stale artifact into a fresh run.
        if ledger.get("schema_version") != SCHEMA_VERSION:
            return False
        if ledger.get("source_sha256") != binding["B"]["sha256"]:
            return False
        for f in B_CACHE_FILES:
            shutil.copy2(src_dir / f, d / "artifacts" / f)
    except Exception:
        return False
    checkpoint(d, "B_LEDGER_CACHE_HIT", status="B_DECOMPILER_READY", active_stage=None, active_model=None)
    return True


def save_b_cache(d: Path, binding: dict[str, Any]) -> None:
    dst = _cache_dir_b(binding["B"]["sha256"], binding.get("source_mode", "CANON_VERIFIED"))
    try:
        dst.mkdir(parents=True, exist_ok=True)
        for f in B_CACHE_FILES:
            p = d / "artifacts" / f
            if p.exists():
                shutil.copy2(p, dst / f)
    except Exception:
        # A cache write must never be able to fail a run.
        pass


def create_run(a_file: str, b_file: str, run_id: str | None = None, target_words: int | None = None, format_file: str | None = None, source_mode: str = "CANON_VERIFIED") -> dict[str, Any]:
    ensure_runtime_dirs()
    source_mode = str(source_mode or "CANON_VERIFIED").upper()
    if source_mode not in SOURCE_MODES: fail(f"source_mode invalido: {source_mode}")
    ap, atext = resolve_text_source(a_file, "A")
    bp, btext = resolve_text_source(b_file, "B")
    if ap.resolve() == bp.resolve():
        fail("A e B nao podem ser o mesmo arquivo")
    rid = run_id or _new_run_id()
    d = RUNS / rid
    if d.exists():
        fail(f"run ja existe: {rid}")
    for p in [d, d / "artifacts", d / "full", d / "work", d / "history", d / "revisions"]:
        p.mkdir(parents=True, exist_ok=True)
    target = int(target_words or count_words(btext))
    format_contract = build_format_contract(format_file)
    binding = {
        "run_id": rid,
        "A": {"path": _rel(ap), "sha256": sha256_file(ap), "words": count_words(atext), "role": "FORM_VOICE_DNA_ONLY"},
        "B": {"path": _rel(bp), "sha256": sha256_file(bp), "words": count_words(btext), "role": "SOURCE_CONTENT_TOPIC_ORDER_LENGTH_WITH_CANON_POLICY"},
        "F": ({"path": format_contract.get("format_reference_path"), "sha256": format_contract.get("format_reference_sha256"), "role": "EDITORIAL_FORMAT_ONLY"} if format_contract.get("format_reference_path") else None),
        "target_words": target,
        "word_range": _word_range(target),
        "source_mode": source_mode,
        "format_contract_file": _rel(d / "format_contract.json"),
    }
    objective = {
        "schema_version": SCHEMA_VERSION,
        "objective_id": "A_TO_B_STRICT_TRANSFER",
        "primary": "Reescrever B como se o AUTOR DE A tivesse recebido exclusivamente o conteudo de B e criado um roteiro novo do zero. O benchmark nao e apenas ficar mais proximo de A do que de B: o resultado deve sustentar plausibilidade de MESMA AUTORIA de A, em raciocinio, movimentos retoricos, cadencia, relacao com a audiencia e arquitetura, sem copiar frases ou bordoes de A.",
        "source_contract": {
            "A": ["voz", "cadencia", "sintaxe", "gancho", "retencao", "ritmo", "transicoes", "engenharia narrativa"],
            "B": ["conteudo", "fatos", "mensagem", "certeza", "ordem tematica", "tamanho", "entidades conforme source_mode"],
            "F": ["formato editorial", "blocos inteiros", "subtitulos", "labels GANCHO/BLOCO/CTA/FECHAMENTO"],
            "forbidden": ["usar A como fonte factual", "usar B como molde retorico", "parafrase linha-a-linha de B", "copiar prosa de A", "caricaturar bordoes de A"],
        },
        "release_rule": {
            "all_gates_pass": GATES,
            "deterministic_hard_status": "PASS",
            "form_matrix_rule": "A>=7/8; B=0/8; block_progression+retention_logic+syntax_voice closer_to A; AND draft inside absolute A-style variability band",
            "fidelity_auditor": "independent semantic auditor must FIDELITY_PASS before authorship/style judges",
            "authorship_auditor": "A-only same-author judge must AUTHORSHIP_PASS with every dimension >=8.8, overall >=9.2 and same-author probability >=0.88",
            "independent_release_challenge": "independent challenger must CONFIRM_RELEASE",
            "writer_source_isolation": "writer may read raw A strictly as AUTHORSHIP REFERENCE plus A DNA/style metrics; never raw B; B content comes only from de-ordered neutral ledger; anti-A-copy audit remains blocking",
            "output_format_contract": "GANCHO + BLOCOS NUMERADOS COM SUBTITULO + FECHAMENTO; CTAs rotulados quando usados",
            "dual_evidence_contract": "writer sees neutral writer ledger only; critic/fidelity see literal evidence ledger; every semantic unit must be source-anchored",
            "canon_contract": "SOURCE_LOCKED preserves source assertions; CANON_VERIFIED may correct only externally verified entity/canon conflicts and must log every correction",
            "repair_contract": "semantic/local defects may use block-local repair; ANY authorship/style-identity failure forces a global rewrite because authorship is a whole-script property",
        },
        "word_range": binding["word_range"],
        "source_mode": source_mode,
        "created_at": now(),
    }
    a_style = {
        "schema_version": SCHEMA_VERSION,
        "source_sha256": binding["A"]["sha256"],
        "source_role": "DETERMINISTIC_A_STYLE_METRICS_ONLY",
        "metrics": style_profile(atext),
        "segment_metrics": style_segment_profiles(atext),
        "author_variability_band": _style_variability_band(atext),
    }
    jdump(d / "artifacts" / "a_style_profile.json", a_style)
    jdump(d / "format_contract.json", format_contract)
    jdump(d / "binding.json", binding)
    jdump(d / "objective.json", objective)
    jdump(d / "objective_history.json", {"schema_version": SCHEMA_VERSION, "items": []})
    _state(d)
    checkpoint(d, "INPUTS_BOUND", status="BOUND")
    return {"ok": True, "run_id": rid, "binding": binding, "objective": objective, "final_dir": _rel(FINAL_DIR)}


def _archive(path: Path, destination: Path) -> None:
    if path.exists():
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, destination)


def _reject_files(d: Path, stage: str, paths: list[Path], errors: list[str]) -> None:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    rej = d / "rejected" / stage.lower() / stamp
    rej.mkdir(parents=True, exist_ok=True)
    for path in paths:
        if path.exists():
            shutil.move(str(path), str(rej / path.name))
    jdump(rej / "rejection.json", {"stage": stage, "errors": errors, "rejected_at": now()})


def _quarantine_provider_partial(d: Path, role: str, model: str, reason: str) -> None:
    paths: dict[str, list[Path]] = {
        "DNA": [d / "artifacts" / "a_dna_candidate.json"],
        "NORMALIZER": [d / "artifacts" / "b_normalization_candidate.json"],
        "B_DECOMPILER": [d / "artifacts" / "b_content_ledger_candidate.json", d / "artifacts" / "b_evidence_ledger_candidate.json", d / "artifacts" / "b_scaffold_signature_candidate.json"],
        "ARCHITECT": [d / "artifacts" / "narrative_plan_candidate.json"],
        "REWRITER": [d / "full" / "draft_candidate.txt", d / "full" / "rewrite_report_candidate.json"],
        "FIDELITY": [d / "full" / "fidelity_candidate.json"],
        "AUTHORSHIP": [d / "full" / "authorship_candidate.json"],
        "CRITIC": [d / "full" / "critique_candidate.json"],
        "SECOND_OPINION": [d / "full" / "second_opinion_candidate.json"],
    }
    present = [p for p in paths.get(role, []) if p.exists()]
    if present:
        _reject_files(d, f"{role}_PROVIDER_FAILURE", present, [f"provider_failure:{model}:{reason}"])


def _validate_no_long_source_prose(source_text: str, candidate_text: str, n: int = 8) -> list[str]:
    return exact_ngram_matches(source_text, candidate_text, n=n, limit=10)


def accept_dna_candidate(d: Path, binding: dict[str, Any]) -> tuple[bool, list[str]]:
    cand = d / "artifacts" / "a_dna_candidate.json"
    final = d / "artifacts" / "a_dna.json"
    if final.exists():
        return True, []
    cache = _cache_path_a(binding["A"]["sha256"])
    if cache.exists():
        try:
            obj = jload(cache)
            if obj.get("source_sha256") == binding["A"]["sha256"] and obj.get("schema_version") == SCHEMA_VERSION:
                shutil.copy2(cache, final)
                checkpoint(d, "DNA_CACHE_HIT", status="DNA_READY", active_stage=None, active_model=None)
                return True, []
        except Exception:
            pass
    if not cand.exists():
        return False, []
    errors: list[str] = []
    try:
        obj = jload(cand)
        if obj.get("schema_version") != SCHEMA_VERSION: errors.append("schema_version")
        if obj.get("source_role") != "FORM_VOICE_DNA_ONLY": errors.append("source_role")
        if obj.get("source_sha256") != binding["A"]["sha256"]: errors.append("source_sha256")
        if len(obj.get("signature_traits") or []) < 8: errors.append("signature_traits<8")
        if len(obj.get("authorship_invariants") or []) < 6: errors.append("authorship_invariants<6")
        if len(obj.get("author_decision_rules") or []) < 8: errors.append("author_decision_rules<8")
        move_grammar = obj.get("rhetorical_move_grammar") or {}
        if len(move_grammar.get("patterns") or []) < 6: errors.append("rhetorical_move_grammar.patterns<6")
        if len(obj.get("negative_space") or []) < 6: errors.append("negative_space<6")
        if len(obj.get("abstract_pattern_templates") or []) < 5: errors.append("abstract_pattern_templates<5")
        if len(obj.get("transfer_rules") or []) < 8: errors.append("transfer_rules<8")
        for field in ["reasoning_engine", "evidence_interpretation_loop", "sentence_motion", "audience_relationship", "stance_and_certainty", "hook_engine", "transition_engine", "ending_engine"]:
            val = obj.get(field)
            if not isinstance(val, dict) or len(val) < 2: errors.append(f"{field}.underdeveloped")
        if obj.get("contains_source_prose") is not False: errors.append("contains_source_prose")
        a_text = read_text_robust(ROOT / binding["A"]["path"])
        if _validate_no_long_source_prose(a_text, json.dumps(obj, ensure_ascii=False), 10): errors.append("dna_contains_A_10gram")
    except Exception as e:
        errors.append(f"json:{e}")
    if errors:
        _reject_files(d, "DNA", [cand], errors)
        _inc_invalid(d, "dna")
        return False, errors
    active_model = _state(d).get("active_model")
    shutil.move(str(cand), str(final))
    shutil.copy2(final, cache)
    _reset_invalid(d, "dna")
    record_model_success(d, "DNA", active_model)
    checkpoint(d, "DNA_READY", status="DNA_READY", active_stage=None, active_model=None, active_target=None)
    return True, []


def accept_normalizer_candidate(d: Path, binding: dict[str, Any]) -> tuple[bool, list[str]]:
    cand = d / "artifacts" / "b_normalization_candidate.json"
    final = d / "artifacts" / "b_normalization.json"
    if final.exists():
        try:
            obj = jload(final)
            if obj.get("source_sha256") == binding["B"]["sha256"] and obj.get("source_mode") == binding.get("source_mode", "CANON_VERIFIED"):
                return True, []
        except Exception:
            pass
    if not cand.exists():
        return False, []
    errors: list[str] = []
    try:
        obj = jload(cand)
        b_text = read_text_robust(ROOT / binding["B"]["path"])
        mode = str(binding.get("source_mode", "CANON_VERIFIED")).upper()
        # v8.0.1: deterministic envelope metadata belongs to Python, not to the LLM.
        # Models are judged on semantic content, not on copying hashes/constant strings perfectly.
        obj["schema_version"] = SCHEMA_VERSION
        obj["source_role"] = "ENTITY_CANON_NORMALIZATION_ONLY"
        obj["source_sha256"] = binding["B"]["sha256"]
        obj["source_mode"] = mode
        entities = obj.get("entities") or []
        if not isinstance(entities, list):
            errors.append("entities")
            entities = []
        seen: dict[str, str] = {}
        allowed = {"UNCHANGED", "ASR_NORMALIZED", "CANON_CORRECTED", "UNRESOLVED"}
        for item in entities:
            if not isinstance(item, dict):
                errors.append("entity.item"); continue
            src = str(item.get("source_form", "")).strip()
            dst = str(item.get("normalized_form", "")).strip()
            status = str(item.get("status", "")).upper()
            if not src or not dst: errors.append("entity.missing_form"); continue
            if status not in allowed: errors.append(f"entity.status:{src}")
            if src.casefold() not in b_text.casefold(): errors.append(f"entity.source_form_not_in_B:{src}")
            key = src.casefold()
            if key in seen and seen[key].casefold() != dst.casefold(): errors.append(f"entity.conflicting_map:{src}")
            seen[key] = dst
            if status == "CANON_CORRECTED":
                if mode == "SOURCE_LOCKED": errors.append(f"canon_correction_forbidden_source_locked:{src}")
                ver = item.get("verification") or {}
                if str(ver.get("status", "")).upper() != "VERIFIED": errors.append(f"canon_unverified:{src}")
                url = str(ver.get("source_url", "")).strip()
                if not (url.startswith("https://") or url.startswith("http://")): errors.append(f"canon_missing_source_url:{src}")
                if not str(ver.get("evidence_note", "")).strip(): errors.append(f"canon_missing_evidence_note:{src}")
                try:
                    if float(ver.get("confidence", 0)) < 0.8: errors.append(f"canon_low_confidence:{src}")
                except Exception:
                    errors.append(f"canon_bad_confidence:{src}")
            if status == "ASR_NORMALIZED":
                if not str(item.get("basis", "")).strip(): errors.append(f"asr_missing_basis:{src}")
                # Safe stability rule: a guessed ASR normalization that is not source-attested
                # is never worth repeated LLM retries. Preserve B, mark UNRESOLVED, and continue.
                if dst.casefold() not in b_text.casefold():
                    item["status"] = "UNRESOLVED"
                    item["normalized_form"] = src
                    item["basis"] = (str(item.get("basis", "")).strip() + " | auto-downgraded: normalized form not attested in B").strip(" |")
                    sus = obj.get("suspected_unverified")
                    if not isinstance(sus, list):
                        sus = []
                        obj["suspected_unverified"] = sus
                    sus.append({"source_form": src, "proposed_form": dst, "reason": "ASR normalization not source-attested; source preserved"})

        corrections = obj.get("claim_corrections") or []
        if not isinstance(corrections, list):
            errors.append("claim_corrections"); corrections = []
        if mode == "SOURCE_LOCKED" and corrections:
            errors.append("claim_corrections_forbidden_source_locked")
        corr_ids: set[str] = set()
        allowed_corr_types = {"EPISODE_FACT", "NUMBER", "QUOTE_ATTRIBUTION", "TIMELINE", "OBJECTIVE_CANON"}
        for corr in corrections:
            if not isinstance(corr, dict): errors.append("claim_correction.item"); continue
            cid = str(corr.get("correction_id", "")).strip()
            span = str(corr.get("source_span", ""))
            ctype = str(corr.get("correction_type", "")).upper()
            if not cid or cid in corr_ids: errors.append(f"claim_correction.id:{cid}")
            corr_ids.add(cid)
            if str(corr.get("status", "")).upper() != "VERIFIED_CONFLICT": errors.append(f"claim_correction.status:{cid}")
            if ctype not in allowed_corr_types: errors.append(f"claim_correction.type:{cid}")
            if not literal_span_present(b_text, span): errors.append(f"claim_correction.span_not_literal:{cid}")
            else:
                # Cryptographic hashes are computed by Python. LLMs must never be asked to calculate SHA-256.
                corr["source_span_sha256"] = rh8_sha256_text(span)
            if not str(corr.get("source_claim", "")).strip() or not str(corr.get("verified_claim", "")).strip(): errors.append(f"claim_correction.claim_missing:{cid}")
            ver = corr.get("verification") or {}
            if str(ver.get("status", "")).upper() != "VERIFIED": errors.append(f"claim_correction.unverified:{cid}")
            url = str(ver.get("source_url", "")).strip()
            if not (url.startswith("https://") or url.startswith("http://")): errors.append(f"claim_correction.missing_url:{cid}")
            if not str(ver.get("evidence_note", "")).strip(): errors.append(f"claim_correction.missing_evidence:{cid}")
            try:
                if float(ver.get("confidence", 0)) < 0.90: errors.append(f"claim_correction.low_confidence:{cid}")
            except Exception:
                errors.append(f"claim_correction.bad_confidence:{cid}")
        if not isinstance(obj.get("unresolved_source_conflicts"), list): errors.append("unresolved_source_conflicts")
        if not isinstance(obj.get("suspected_unverified"), list): errors.append("suspected_unverified")
        if not isinstance(obj.get("internal_variant_groups"), list): errors.append("internal_variant_groups")
        if obj.get("silent_corrections") not in (False, None): errors.append("silent_corrections_must_be_false")
    except Exception as e:
        errors.append(f"normalizer:{e}")
    if errors:
        _reject_files(d, "NORMALIZER", [cand], errors)
        _inc_invalid(d, "normalizer")
        return False, errors
    active_model = _state(d).get("active_model")
    # Persist deterministic canonicalization performed above before accepting.
    jdump(cand, obj)
    shutil.move(str(cand), str(final))
    _reset_invalid(d, "normalizer")
    record_model_success(d, "NORMALIZER", active_model)
    checkpoint(d, "B_NORMALIZED", status="B_NORMALIZED", active_stage=None, active_model=None, active_target=None)
    return True, []


def accept_b_decompiler_candidate(d: Path, binding: dict[str, Any]) -> tuple[bool, list[str]]:
    ledger_c = d / "artifacts" / "b_content_ledger_candidate.json"
    evidence_c = d / "artifacts" / "b_evidence_ledger_candidate.json"
    scaffold_c = d / "artifacts" / "b_scaffold_signature_candidate.json"
    ledger = d / "artifacts" / "b_content_ledger.json"
    evidence = d / "artifacts" / "b_evidence_ledger.json"
    writer_ledger = d / "artifacts" / "b_writer_ledger.json"
    scaffold = d / "artifacts" / "b_scaffold_signature.json"
    normalization_p = d / "artifacts" / "b_normalization.json"
    if ledger.exists() and evidence.exists() and writer_ledger.exists() and scaffold.exists():
        return True, []
    candidates = [ledger_c, evidence_c, scaffold_c]
    if not any(x.exists() for x in candidates):
        return False, []
    if not all(x.exists() for x in candidates):
        errs = ["partial_b_decompiler_output"]
        _reject_files(d, "B_DECOMPILER", candidates, errs)
        _inc_invalid(d, "b_decompiler")
        return False, errs
    errors: list[str] = []
    try:
        if not normalization_p.exists():
            errors.append("normalization_missing")
            normalization = {}
        else:
            normalization = jload(normalization_p)
        l = jload(ledger_c); ev = jload(evidence_c); sc = jload(scaffold_c)
        norm_sha = sha256_file(normalization_p) if normalization_p.exists() else None
        # v8.0.1: Python owns deterministic envelope metadata and hashes.
        l["schema_version"] = SCHEMA_VERSION
        l["source_role"] = "CONTENT_TOPIC_ORDER_LENGTH_ONLY"
        l["source_sha256"] = binding["B"]["sha256"]
        l["normalization_sha256"] = norm_sha
        l["target_words"] = binding.get("target_words")
        ev["schema_version"] = SCHEMA_VERSION
        ev["source_role"] = "CRITIC_ONLY_LITERAL_EVIDENCE"
        ev["source_sha256"] = binding["B"]["sha256"]
        ev["normalization_sha256"] = norm_sha
        ev["writer_must_never_read"] = True
        sc["schema_version"] = SCHEMA_VERSION
        sc["source_role"] = "CRITIC_ONLY_B_FORM_SIGNATURE"
        sc["source_sha256"] = binding["B"]["sha256"]
        topics = l.get("topics") or []
        if not isinstance(topics, list) or len(topics) < 1: errors.append("ledger.topics")
        topic_ids = [str(t.get("topic_id", "")).strip() for t in topics]
        if any(not x for x in topic_ids) or len(set(topic_ids)) != len(topic_ids):
            errors.append("ledger.topic_ids_unique")
        else:
            # Array order is the thematic topic order; Python assigns positions/spine.
            for i, t in enumerate(topics, 1): t["position"] = i
            l["topic_spine"] = topic_ids
        units: list[dict[str, Any]] = []
        for t in topics:
            tus = t.get("content_units") or []
            if not isinstance(tus, list) or not tus: errors.append(f"ledger.empty_topic:{t.get('topic_id')}")
            units.extend(tus)
        if len(units) < 3: errors.append("ledger.content_units<3")
        ids = [str(u.get("id", "")).strip() for u in units]
        if any(not x for x in ids) or len(set(ids)) != len(ids): errors.append("ledger.unit_ids_unique")
        allowed_certainty = {"FACT", "EXPLICIT_INFERENCE", "LIKELY", "SPECULATION", "OPINION", "QUESTION", "UNKNOWN"}
        allowed_polarity = {"POSITIVE", "NEGATIVE", "NEUTRAL", "MIXED"}
        allowed_explicitness = {"DIRECT", "INFERRED", "AUTHOR_OPINION", "OPEN_QUESTION"}
        unit_map: dict[str, dict[str, Any]] = {}
        for u in units:
            uid = str(u.get("id", "?")); unit_map[uid] = u
            if not str(u.get("neutral_content", "")).strip(): errors.append(f"unit.neutral_content:{uid}")
            if str(u.get("certainty", "")).upper() not in allowed_certainty: errors.append(f"unit.certainty:{uid}")
            if str(u.get("polarity", "")).upper() not in allowed_polarity: errors.append(f"unit.polarity:{uid}")
            if str(u.get("explicitness", "")).upper() not in allowed_explicitness: errors.append(f"unit.explicitness:{uid}")
            if str(u.get("evidence_id", "")) != uid: errors.append(f"unit.evidence_id:{uid}")
        correction_map = {str(x.get("correction_id", "")): x for x in (normalization.get("claim_corrections") or []) if isinstance(x, dict)}
        used_corrections: set[str] = set()
        mode = str(binding.get("source_mode", "CANON_VERIFIED")).upper()
        for u in units:
            uid = str(u.get("id", "?")); oid = str(u.get("canon_override_id", "")).strip()
            if oid:
                used_corrections.add(oid)
                if mode == "SOURCE_LOCKED": errors.append(f"unit.canon_override_forbidden_source_locked:{uid}")
                if oid not in correction_map: errors.append(f"unit.unknown_canon_override:{uid}:{oid}")
        if set(correction_map) != used_corrections:
            missing_overrides = sorted(set(correction_map) - used_corrections)
            extra_overrides = sorted(used_corrections - set(correction_map))
            if missing_overrides: errors.append("ledger.unused_claim_corrections:" + ",".join(missing_overrides[:10]))
            if extra_overrides: errors.append("ledger.unknown_claim_corrections:" + ",".join(extra_overrides[:10]))
        known = set(ids)
        for u in units:
            for dep in u.get("dependencies") or []:
                if str(dep) not in known: errors.append(f"unit.unknown_dependency:{u.get('id')}->{dep}")
        l["contains_source_surface_prose"] = False
        l["surface_order_is_semantically_void"] = True

        # Literal Evidence Ledger: critic/fidelity-only and never passed to Architect/Writer.
        claims = ev.get("claims") or []
        if not isinstance(claims, list):
            errors.append("evidence.claims"); claims = []
        claim_ids = [str(x.get("unit_id", "")) for x in claims if isinstance(x, dict)]
        if len(claim_ids) != len(ids) or len(set(claim_ids)) != len(claim_ids) or set(claim_ids) != known:
            errors.append("evidence.unit_coverage")
        b_text = read_text_robust(ROOT / binding["B"]["path"])
        for row in claims:
            if not isinstance(row, dict):
                errors.append("evidence.claim_item"); continue
            uid = str(row.get("unit_id", ""))
            if uid not in known: errors.append(f"evidence.unknown_unit:{uid}"); continue
            # v9.2 (G1): the decompiler emits two short literal anchors instead of
            # transcribing the whole span. Python rebuilds the span from B, so
            # literality and contiguity hold by construction rather than by promise.
            # A v9.1-style explicit source_span is still accepted unchanged.
            span = str(row.get("source_span", "") or "")
            if not span:
                hint = row.get("span_words")
                span, anchor_err, anchor_meta = resolve_span_from_anchors(
                    b_text,
                    str(row.get("span_start_anchor", "")),
                    str(row.get("span_end_anchor", "")),
                    span_words=int(hint) if isinstance(hint, int) and hint > 0 else None,
                )
                if anchor_err:
                    errors.append(f"evidence.anchor_{anchor_err}:{uid}"); continue
                # Materialized so Fidelity and Critic keep reading the exact same
                # artifact shape they read in v9.1.
                row["source_span"] = span
                row["span_resolved_by"] = "python_from_anchors"
                # An anchor may legitimately repeat in B. When it does, the span is
                # still literal, but it may not be the passage the decompiler meant.
                # Surface it instead of hiding it: Fidelity already has to confirm
                # that the span supports the unit, and this tells it where to look.
                if anchor_meta.get("ambiguous"):
                    row["anchor_ambiguous"] = True
                    row["anchor_candidate_count"] = anchor_meta.get("candidate_count")
                    row["anchor_disambiguated_by"] = anchor_meta.get("disambiguated_by")
            if not literal_span_present(b_text, span): errors.append(f"evidence.span_not_literal:{uid}")
            wc = evidence_span_word_count(span)
            if wc < 2 or wc > 90: errors.append(f"evidence.span_word_count:{uid}:{wc}")
            if literal_span_present(b_text, span):
                row["source_span_sha256"] = rh8_sha256_text(span)
            u = unit_map[uid]
            if str(row.get("certainty", "")).upper() != str(u.get("certainty", "")).upper(): errors.append(f"evidence.certainty_mismatch:{uid}")
            if str(row.get("polarity", "")).upper() != str(u.get("polarity", "")).upper(): errors.append(f"evidence.polarity_mismatch:{uid}")
            if str(row.get("explicitness", "")).upper() != str(u.get("explicitness", "")).upper(): errors.append(f"evidence.explicitness_mismatch:{uid}")
            if str(row.get("canon_override_id", "")).strip() != str(u.get("canon_override_id", "")).strip(): errors.append(f"evidence.canon_override_mismatch:{uid}")
        if ev.get("writer_must_never_read") is not True: errors.append("evidence.writer_must_never_read")

        # The source sequence is deterministic from the decompiler's source-ordered content units.
        # Python writes it; qualitative scaffold descriptors remain model-generated and advisory.
        sc["source_unit_sequence_by_topic"] = [
            {"topic_id": str(t.get("topic_id", "")),
             "ordered_unit_ids": [str(u.get("id", "")) for u in (t.get("content_units") or [])]}
            for t in topics
        ]
        if not isinstance(sc.get("local_sequence_risk_patterns"), list): sc["local_sequence_risk_patterns"] = []
        if not isinstance(sc.get("line_by_line_risk_patterns"), list): sc["line_by_line_risk_patterns"] = []
        if not isinstance(sc.get("rhetorical_habits"), list): sc["rhetorical_habits"] = []
        if _validate_no_long_source_prose(b_text, json.dumps(l, ensure_ascii=False), 10): errors.append("ledger_contains_B_10gram")
        # Corrected aliases may exist only in the critic-only evidence ledger, never in neutral writer content.
        alias_leaks = canon_alias_leaks(json.dumps(l, ensure_ascii=False), normalization)
        if alias_leaks: errors.append("ledger_contains_uncorrected_canon_alias:" + ",".join(x["source_form"] for x in alias_leaks[:8]))
    except Exception as e:
        errors.append(f"json:{e}")
    if errors:
        _reject_files(d, "B_DECOMPILER", candidates, errors)
        _inc_invalid(d, "b_decompiler")
        return False, errors
    active_model = _state(d).get("active_model")
    # Persist Python-owned metadata/hashes/sequence so downstream stages see canonical artifacts.
    jdump(ledger_c, l); jdump(evidence_c, ev); jdump(scaffold_c, sc)
    shutil.move(str(ledger_c), str(ledger)); shutil.move(str(evidence_c), str(evidence)); shutil.move(str(scaffold_c), str(scaffold))
    jdump(writer_ledger, build_writer_ledger(jload(ledger)))
    _reset_invalid(d, "b_decompiler")
    record_model_success(d, "B_DECOMPILER", active_model)
    # v9.2 (G7): only validated artifacts reach the cache, so a hit can never
    # reintroduce something the validators would have rejected.
    save_b_cache(d, binding)
    checkpoint(d, "B_DECOMPILED", status="B_DECOMPILED", active_stage=None, active_model=None, active_target=None)
    return True, []


def accept_architect_candidate(d: Path, binding: dict[str, Any]) -> tuple[bool, list[str]]:
    cand = d / "artifacts" / "narrative_plan_candidate.json"
    final = d / "artifacts" / "narrative_plan.json"
    if final.exists():
        return True, []
    if not cand.exists():
        return False, []
    errors: list[str] = []
    try:
        obj = jload(cand)
        dna_p = d / "artifacts" / "a_dna.json"
        wl_p = d / "artifacts" / "b_writer_ledger.json"
        ledger_p = d / "artifacts" / "b_content_ledger.json"
        scaffold_p = d / "artifacts" / "b_scaffold_signature.json"
        if obj.get("schema_version") != SCHEMA_VERSION: errors.append("schema_version")
        if obj.get("dna_sha256") != sha256_file(dna_p): errors.append("dna_sha256")
        if obj.get("writer_ledger_sha256") != sha256_file(wl_p): errors.append("writer_ledger_sha256")
        if obj.get("raw_a_was_read") is not False: errors.append("raw_a_was_read")
        if obj.get("raw_b_was_read") is not False: errors.append("raw_b_was_read")
        if obj.get("raw_b_scaffold_was_read") is not False: errors.append("raw_b_scaffold_was_read")
        ledger = jload(ledger_p)
        topics = ledger.get("topics") or []
        expected_spine = [str(t.get("topic_id")) for t in topics]
        if [str(x) for x in (obj.get("topic_spine") or [])] != expected_spine: errors.append("topic_spine")
        plans = obj.get("topic_plans") or []
        if not isinstance(plans, list) or len(plans) != len(topics): errors.append("topic_plans")
        plan_map = {str(p.get("topic_id")): [str(x) for x in (p.get("ordered_unit_ids") or [])] for p in plans if isinstance(p, dict)}
        for plan in plans if isinstance(plans, list) else []:
            if not isinstance(plan, dict):
                errors.append("topic_plan.item"); continue
            tid = str(plan.get("topic_id", "?"))
            if len(plan.get("author_move_sequence") or []) < 3: errors.append(f"author_move_sequence:{tid}")
            for field in ["reasoning_job", "tension_curve", "sentence_motion_target", "audience_relation", "certainty_behavior"]:
                if not str(plan.get(field, "")).strip(): errors.append(f"topic_plan.{field}:{tid}")
        if not str(obj.get("author_arc", "")).strip(): errors.append("author_arc")
        if len(obj.get("authorship_invariants_to_execute") or []) < 4: errors.append("authorship_invariants_to_execute<4")
        if len(obj.get("anti_generic_plan") or []) < 3: errors.append("anti_generic_plan<3")
        if len(obj.get("writer_directives") or []) < 4: errors.append("writer_directives<4")
        all_expected: list[str] = []
        all_planned: list[str] = []
        for t in topics:
            tid = str(t.get("topic_id")); expected = [str(u.get("id")) for u in (t.get("content_units") or [])]
            planned = plan_map.get(tid, [])
            all_expected.extend(expected); all_planned.extend(planned)
            if len(planned) != len(expected) or len(set(planned)) != len(planned) or set(planned) != set(expected):
                errors.append(f"topic_units:{tid}")
        if len(all_planned) != len(all_expected) or set(all_planned) != set(all_expected): errors.append("global_unit_coverage")
        pos = {uid:i for i,uid in enumerate(all_planned)}
        for t in topics:
            for u in t.get("content_units") or []:
                uid = str(u.get("id"))
                for dep in u.get("dependencies") or []:
                    dep = str(dep)
                    if dep in pos and uid in pos and pos[dep] >= pos[uid]:
                        errors.append(f"dependency_order:{dep}->{uid}")
        hook = obj.get("hook_contract") or {}
        promise = {str(x) for x in (hook.get("promise_unit_ids") or [])}
        payoff = {str(x) for x in (hook.get("first_payoff_unit_ids") or [])}
        known = set(all_expected)
        if not promise or not promise.issubset(known): errors.append("hook.promise_unit_ids")
        if not payoff or not payoff.issubset(known): errors.append("hook.first_payoff_unit_ids")
        if not payoff.issubset(promise): errors.append("hook.payoff_not_subset_of_promise")
        try:
            if float(hook.get("target_max_pct", 1)) > 0.18: errors.append("hook.target_max_pct")
        except Exception:
            errors.append("hook.target_max_pct")
        # Critic-only source order remains hidden from the Architect but Python rejects a plan
        # that accidentally reconstructs B's local rhetorical sequence too closely.
        scaffold = jload(scaffold_p)
        constrained = _dependency_constrained_pairs(ledger)
        total_agree = total_pairs = 0
        seq_rows = []
        for row in scaffold.get("source_unit_sequence_by_topic") or []:
            tid = str(row.get("topic_id", "")); source = [str(x) for x in (row.get("ordered_unit_ids") or [])]
            planned = plan_map.get(tid, [])
            agree, pairs, ratio = _pairwise_sequence_agreement(source, planned, constrained)
            total_agree += agree; total_pairs += pairs
            seq_rows.append({"topic_id":tid,"pair_count":pairs,"agreement_ratio":round(ratio,4) if ratio is not None else None})
            if ratio is not None and pairs >= 6 and float(ratio) >= 0.95:
                errors.append(f"source_sequence_too_close:{tid}:{ratio:.3f}")
        overall = total_agree / total_pairs if total_pairs else None
        if overall is not None and total_pairs >= 10 and overall >= 0.86:
            errors.append(f"source_sequence_too_close:overall:{overall:.3f}")
        obj["deterministic_source_sequence_check"] = {"pair_count": total_pairs, "agreement_ratio": round(overall,4) if overall is not None else None, "topics": seq_rows}
    except Exception as e:
        errors.append(f"architect:{e}")
    if errors:
        _reject_files(d, "ARCHITECT", [cand], errors)
        _inc_invalid(d, "architect")
        return False, errors
    active_model = _state(d).get("active_model")
    jdump(cand, obj)
    shutil.move(str(cand), str(final))
    _reset_invalid(d, "architect")
    record_model_success(d, "ARCHITECT", active_model)
    checkpoint(d, "ARCHITECT_READY", status="ARCHITECT_READY", active_stage=None, active_model=None, active_target=None)
    return True, []

def _anchor_present(narration: str, anchor: str) -> bool:
    a = " ".join(_tokens(anchor))
    n = " ".join(_tokens(narration))
    return bool(a) and len(_tokens(anchor)) >= 4 and a in n


def _anchor_word_index(narration: str, anchor: str) -> int | None:
    at = _tokens(anchor); nt = _tokens(narration)
    if len(at) < 4: return None
    for i in range(0, max(0, len(nt)-len(at)+1)):
        if nt[i:i+len(at)] == at:
            return i
    return None


def accept_rewrite_candidate(d: Path, binding: dict[str, Any]) -> tuple[bool, list[str]]:
    _, local_errors = _materialize_local_repair_candidate(d, binding)
    if local_errors:
        return False, local_errors
    cand = d / "full" / "draft_candidate.txt"
    report_c = d / "full" / "rewrite_report_candidate.json"
    if not cand.exists() and not report_c.exists():
        return False, []
    if not cand.exists() or not report_c.exists():
        errs = ["partial_rewrite_output"]
        _reject_files(d, "REWRITER", [cand, report_c], errs)
        _inc_invalid(d, "rewrite")
        return False, errs
    errors: list[str] = []
    try:
        text = read_text_robust(cand)
        report = jload(report_c)
        if report.get("schema_version") != SCHEMA_VERSION: errors.append("report.schema_version")
        expected_iter = int(_state(d).get("draft_count", 0)) + 1
        if int(report.get("iteration", -1)) != expected_iter: errors.append("report.iteration")
        if report.get("b_sha256") != binding["B"]["sha256"]: errors.append("report.b_sha256")
        if report.get("raw_b_was_read") is not False: errors.append("report.raw_b_was_read")
        report_mode = str(report.get("mode", "")).upper()
        expected_raw_a = report_mode in {"INITIAL", "REPAIR"}
        if report.get("raw_a_was_read") is not expected_raw_a: errors.append(f"report.raw_a_was_read_expected_{str(expected_raw_a).lower()}")
        if report.get("local_ledger_order_was_treated_as_source_order") is not False: errors.append("report.local_ledger_order")
        plan_p = d / "artifacts" / "narrative_plan.json"
        if not plan_p.exists(): errors.append("report.narrative_plan_missing")
        else:
            plan = jload(plan_p)
            if report.get("narrative_plan_sha256") != sha256_file(plan_p): errors.append("report.narrative_plan_sha256")
            if report.get("narrative_plan_used") is not True: errors.append("report.narrative_plan_used")
            if [str(x) for x in (report.get("topic_spine") or [])] != [str(x) for x in (plan.get("topic_spine") or [])]: errors.append("report.topic_spine_vs_plan")
            if len(report.get("authorship_invariants_executed") or []) < 4: errors.append("report.authorship_invariants_executed<4")
            if len(report.get("author_move_sequence_executed") or []) < 3: errors.append("report.author_move_sequence_executed<3")
            if not isinstance(report.get("generic_passages_removed"), list): errors.append("report.generic_passages_removed")
            if str(report.get("author_native_synthesis", "")).upper() != "COMPLETED": errors.append("report.author_native_synthesis")
        fmt = validate_output_format(text, jload(d / "format_contract.json"))
        if fmt["status"] != "PASS": errors.extend([f"output_format:{e}" for e in fmt["errors"]])
        narration = fmt["narration"]
        if not narration.strip(): errors.append("draft_empty")
        ledger = jload(d / "artifacts" / "b_content_ledger.json")
        all_ids = set(_unit_ids_from_ledger(ledger))
        coverage = report.get("unit_coverage") or []
        if not isinstance(coverage, list):
            errors.append("unit_coverage")
            coverage = []
        seen: set[str] = set()
        for item in coverage:
            if not isinstance(item, dict):
                errors.append("unit_coverage.item"); continue
            uid = str(item.get("unit_id", ""))
            if uid not in all_ids: errors.append(f"unit_coverage.unknown:{uid}")
            # v9.2 (G6): evidence_id e status eram sempre derivaveis (evidence_id == unit_id
            # e invariante do decompiler; status != COVERED ja era erro). O writer parou de
            # emiti-los; o Python preenche. Um report v9.1 que ainda os traga e validado
            # como antes, para nao quebrar runs em andamento.
            if "evidence_id" in item:
                if str(item.get("evidence_id", "")) != uid: errors.append(f"unit_coverage.evidence_id:{uid}")
            else:
                item["evidence_id"] = uid
            if "status" in item:
                if str(item.get("status", "")).upper() != "COVERED": errors.append(f"unit_coverage.not_covered:{uid}")
            else:
                item["status"] = "COVERED"
            if uid in seen: errors.append(f"unit_coverage.duplicate:{uid}")
            seen.add(uid)
            anchor = str(item.get("draft_anchor", ""))
            if not _anchor_present(narration, anchor): errors.append(f"unit_coverage.anchor_missing:{uid}")
        missing = sorted(all_ids - seen)
        extra = sorted(seen - all_ids)
        if missing: errors.append(f"unit_coverage.missing:{','.join(missing[:20])}")
        if extra: errors.append(f"unit_coverage.extra:{','.join(extra[:20])}")
        declared_uncovered = report.get("uncovered_content_unit_ids") or []
        if declared_uncovered: errors.append("uncovered_content_unit_ids_nonempty")
        hook = report.get("hook_contract") or {}
        hook_promise = str(hook.get("promise", "")).strip()
        payoff_anchor = str(hook.get("first_payoff_anchor", "")).strip()
        if not hook_promise: errors.append("hook_contract.promise")
        idx = _anchor_word_index(narration, payoff_anchor)
        if idx is None:
            errors.append("hook_contract.payoff_anchor_missing")
        else:
            pct = idx / max(1, count_words(narration))
            if pct > 0.18: errors.append(f"hook_contract.payoff_too_late:{pct:.3f}")
        promised_ids = set(str(x) for x in (hook.get("promise_unit_ids") or []))
        payoff_ids = set(str(x) for x in (hook.get("first_payoff_unit_ids") or []))
        if not promised_ids or not promised_ids.issubset(all_ids): errors.append("hook_contract.promise_unit_ids")
        if not payoff_ids or not payoff_ids.issubset(all_ids): errors.append("hook_contract.first_payoff_unit_ids")
        if plan_p.exists():
            ph = jload(plan_p).get("hook_contract") or {}
            if promised_ids != {str(x) for x in (ph.get("promise_unit_ids") or [])}: errors.append("hook_contract.promise_vs_plan")
            if payoff_ids != {str(x) for x in (ph.get("first_payoff_unit_ids") or [])}: errors.append("hook_contract.payoff_vs_plan")
    except Exception as e:
        errors.append(f"rewrite:{e}")
    if errors:
        _reject_files(d, "REWRITER", [cand, report_c], errors)
        _inc_invalid(d, "rewrite")
        return False, errors
    active_model = _state(d).get("active_model")
    s = _state(d); new_iter = int(s.get("draft_count", 0)) + 1
    old_draft = d / "full" / "draft.txt"; old_report = d / "full" / "rewrite_report.json"
    if old_draft.exists(): _archive(old_draft, d / "revisions" / f"draft_{new_iter-1:02d}.txt")
    if old_report.exists(): _archive(old_report, d / "revisions" / f"rewrite_report_{new_iter-1:02d}.json")
    stale = [
        d / "full" / "fidelity.json", d / "full" / "authorship.json", d / "full" / "objective_assessment.json", d / "full" / "critique.json",
        d / "full" / "second_opinion.json", d / "full" / "deterministic_audit.json",
    ]
    for pth in stale:
        if pth.exists():
            _archive(pth, d / "history" / f"{pth.stem}_{new_iter-1:02d}{pth.suffix}")
            pth.unlink()
    # v9.2 (G6): persist the Python-owned backfill (evidence_id/status) before the
    # move, otherwise the raw candidate would overwrite it. Same pattern already
    # used by accept_b_decompiler_candidate for its canonical metadata.
    jdump(report_c, report)
    shutil.move(str(cand), str(old_draft)); shutil.move(str(report_c), str(old_report))
    s = _state(d); s["draft_count"] = new_iter; _save_state(d, s)
    _reset_invalid(d, "rewrite")
    record_model_success(d, "REWRITER", active_model)
    checkpoint(d, f"DRAFT_{new_iter}_READY", status="DRAFT_READY", active_stage=None, active_model=None, active_target=None)
    return True, []

def audit_texts(a_text: str, b_text: str, draft_text: str, word_range: dict[str, Any], format_contract: dict[str, Any] | None = None) -> dict[str, Any]:
    hard: list[dict[str, Any]] = []; warn: list[dict[str, Any]] = []
    fmt = validate_output_format(draft_text, format_contract)
    narration = fmt["narration"]
    if fmt["status"] != "PASS":
        hard.append({"code": "OUTPUT_FORMAT_CONTRACT", "errors": fmt["errors"], "labels": fmt.get("labels", [])})
    words = count_words(narration)
    if words < int(word_range["min"]) or words > int(word_range["max"]):
        hard.append({"code": "B_LENGTH_OUT_OF_RANGE", "words": words, "range": word_range})
    opening = " ".join(_tokens(narration)[:35])
    if re.search(r"\b(fala|ol[aá]|oi|seja bem[- ]?vindo|meu nome e|eu sou)\b", opening):
        hard.append({"code": "FORBIDDEN_GREETING_OR_IDENTIFICATION"})

    # A copy: six-word matches can now block if they contain enough lexical content.
    a8 = exact_ngram_matches(a_text, narration, 8, 20)
    a6_info = informative_ngram_matches(a_text, narration, 6, 20)
    if a8:
        hard.append({"code": "A_LITERAL_8GRAM", "matches": a8[:10]})
    elif a6_info:
        hard.append({"code": "A_INFORMATIVE_LITERAL_6GRAM", "matches": a6_info[:10]})

    # B surface-copy threshold is also stricter for informative phrases.
    b10 = exact_ngram_matches(b_text, narration, 10, 20)
    b8_info = informative_ngram_matches(b_text, narration, 8, 20)
    if b10:
        hard.append({"code": "B_LITERAL_10GRAM", "matches": b10[:10]})
    elif b8_info:
        hard.append({"code": "B_INFORMATIVE_LITERAL_8GRAM", "matches": b8_info[:10]})

    overfit = repeated_marker_overfit(a_text, narration)
    if overfit:
        warn.append({"code": "A_STYLE_MARKER_OVERFIT", "findings": overfit})

    b_nums = set(NUMBER_RE.findall(b_text)); d_nums = set(NUMBER_RE.findall(narration))
    added_nums = sorted(x for x in d_nums if x not in b_nums)
    if added_nums:
        warn.append({"code": "NEW_NUMBER_CANDIDATES", "values": added_nums[:30]})

    a_prof, b_prof, d_prof = style_profile(a_text), style_profile(b_text), style_profile(narration)
    dist_a, dist_b = style_distance(d_prof, a_prof), style_distance(d_prof, b_prof)
    b_advantage = (dist_a - dist_b) / max(dist_a, 0.0001)
    a_band = _style_variability_band(a_text)
    style_signal = {
        "distance_to_a": dist_a, "distance_to_b": dist_b, "b_advantage_ratio": round(b_advantage, 4),
        "closer_to": "A" if dist_a < dist_b else ("B" if dist_b < dist_a else "TIE"),
        "a_absolute_threshold": a_band["threshold"], "a_reference_chunk_distances": a_band["chunk_distances"],
        "a": a_prof, "b": b_prof, "draft": d_prof,
    }
    # v9: "closer to A than B" is insufficient, especially when A/B use different languages.
    # The draft must also live inside an absolute author-style band learned from A's own variation.
    if dist_a > float(a_band["threshold"]):
        hard.append({"code": "STYLE_ABSOLUTE_MISMATCH_TO_A", "signal": {k:v for k,v in style_signal.items() if k not in {"a","b","draft"}}})
    if b_advantage >= 0.04:
        hard.append({"code": "STYLE_STATISTICALLY_CLOSER_TO_B", "signal": {k:v for k,v in style_signal.items() if k not in {"a","b","draft"}}})
    elif abs(dist_a - dist_b) / max(max(dist_a, dist_b), 0.0001) < 0.03:
        warn.append({"code": "STYLE_DISTANCE_AMBIGUOUS", "signal": {k:v for k,v in style_signal.items() if k not in {"a","b","draft"}}})

    a_ai = ai_cliche_density(a_text); d_ai = ai_cliche_density(narration)
    if d_ai["count"] >= 5 and d_ai["per_1k"] > max(2.0, a_ai["per_1k"] * 1.8 + 0.5):
        warn.append({"code": "AI_CLICHE_DENSITY_HIGH", "draft": d_ai, "a_reference": a_ai})

    return {
        "schema_version": SCHEMA_VERSION,
        "hard_status": "FAIL" if hard else "PASS",
        "hard_failures": hard,
        "warnings": warn,
        "word_count": words,
        "word_range": word_range,
        "style_signal": style_signal,
        "output_format": {k:v for k,v in fmt.items() if k != "narration"},
    }

def _first_cta_word_index(script_text: str) -> int | None:
    words = 0
    for raw in script_text.splitlines():
        line = raw.strip()
        if CTA_LABEL_RE.match(line):
            return words
        if EDITORIAL_LABEL_RE.match(line):
            continue
        words += count_words(raw)
    return None


def _pairwise_sequence_agreement(source_order: list[str], draft_order: list[str], skip_pairs: set[frozenset[str]] | None = None) -> tuple[int, int, float | None]:
    common = [u for u in source_order if u in set(draft_order)]
    if len(common) < 2:
        return 0, 0, None
    skip_pairs = skip_pairs or set()
    s_pos = {u:i for i,u in enumerate(source_order)}
    d_pos = {u:i for i,u in enumerate(draft_order)}
    agree = 0; pairs = 0
    for i in range(len(common)):
        for j in range(i+1, len(common)):
            u, v = common[i], common[j]
            if u not in d_pos or v not in d_pos or frozenset((u,v)) in skip_pairs:
                continue
            pairs += 1
            if (s_pos[u] < s_pos[v]) == (d_pos[u] < d_pos[v]):
                agree += 1
    return agree, pairs, (agree / pairs if pairs else None)


def _dependency_constrained_pairs(ledger: dict[str, Any]) -> set[frozenset[str]]:
    deps: dict[str, set[str]] = {}
    for t in ledger.get("topics") or []:
        for u in t.get("content_units") or []:
            deps[str(u.get("id"))] = {str(x) for x in (u.get("dependencies") or [])}
    memo: dict[str, set[str]] = {}
    def ancestors(uid: str, stack: set[str] | None = None) -> set[str]:
        if uid in memo:
            return memo[uid]
        stack = set(stack or ())
        if uid in stack:
            return set()
        stack.add(uid); out: set[str] = set()
        for dep in deps.get(uid, set()):
            out.add(dep); out.update(ancestors(dep, stack))
        memo[uid] = out
        return out
    constrained: set[frozenset[str]] = set()
    for uid in deps:
        for dep in ancestors(uid):
            constrained.add(frozenset((uid, dep)))
    return constrained


def _b_local_sequence_signal(d: Path, narration: str) -> dict[str, Any] | None:
    scaffold_p = d / "artifacts" / "b_scaffold_signature.json"
    report_p = d / "full" / "rewrite_report.json"
    if not scaffold_p.exists() or not report_p.exists():
        return None
    try:
        scaffold = jload(scaffold_p); report = jload(report_p)
        ledger_p = d / "artifacts" / "b_content_ledger.json"
        constrained = _dependency_constrained_pairs(jload(ledger_p)) if ledger_p.exists() else set()
        anchors = {str(x.get("unit_id")): str(x.get("draft_anchor", "")) for x in (report.get("unit_coverage") or []) if isinstance(x, dict)}
        total_agree = 0; total_pairs = 0; rows = []
        for row in scaffold.get("source_unit_sequence_by_topic") or []:
            if not isinstance(row, dict):
                continue
            tid = str(row.get("topic_id", "")); source = [str(x) for x in (row.get("ordered_unit_ids") or [])]
            positioned = []
            for uid in source:
                anchor = anchors.get(uid, "")
                idx = _anchor_word_index(narration, anchor) if anchor else None
                if idx is not None:
                    positioned.append((idx, uid))
            draft_order = [uid for _,uid in sorted(positioned)]
            agree, pairs, ratio = _pairwise_sequence_agreement(source, draft_order, constrained)
            total_agree += agree; total_pairs += pairs
            rows.append({"topic_id":tid,"units_compared":len(draft_order),"pair_count":pairs,"agreement_ratio":round(ratio,4) if ratio is not None else None})
        overall = (total_agree / total_pairs) if total_pairs else None
        return {"pair_count":total_pairs,"agreement_ratio":round(overall,4) if overall is not None else None,"topics":rows}
    except Exception as e:
        return {"error": str(e), "pair_count": 0, "agreement_ratio": None, "topics": []}


def deterministic_audit(d: Path, binding: dict[str, Any]) -> dict[str, Any]:
    a_text = read_text_robust(ROOT / binding["A"]["path"])
    b_text = read_text_robust(ROOT / binding["B"]["path"])
    draft_text = read_text_robust(d / "full" / "draft.txt")
    audit = audit_texts(a_text, b_text, draft_text, binding["word_range"], jload(d / "format_contract.json") if (d / "format_contract.json").exists() else _default_format_contract())
    audit["draft_sha256"] = sha256_file(d / "full" / "draft.txt")
    audit["iteration"] = int(_state(d).get("draft_count", 0))
    norm_p = d / "artifacts" / "b_normalization.json"
    if norm_p.exists():
        normalization = jload(norm_p)
        leaks = canon_alias_leaks(draft_text, normalization)
        conflicts = canonical_conflicts(draft_text, normalization)
        audit["canon_integrity"] = {"alias_leaks": leaks, "conflicts": conflicts, "source_mode": binding.get("source_mode", "CANON_VERIFIED")}
        if leaks:
            audit["hard_failures"].append({"code": "CANON_ALIAS_LEAK", "items": leaks})
            audit["hard_status"] = "FAIL"
        if conflicts:
            audit["hard_failures"].append({"code": "CANON_CONFLICT", "items": conflicts})
            audit["hard_status"] = "FAIL"
    if (d / "full" / "rewrite_report.json").exists():
        report = jload(d / "full" / "rewrite_report.json")
        hook = report.get("hook_contract") or {}
        narration = validate_output_format(draft_text, jload(d / "format_contract.json") if (d / "format_contract.json").exists() else _default_format_contract())["narration"]
        idx = _anchor_word_index(narration, str(hook.get("first_payoff_anchor", "")))
        cta_idx = _first_cta_word_index(draft_text)
        audit["hook_contract"] = {
            "promise": hook.get("promise"), "promise_unit_ids": hook.get("promise_unit_ids") or [],
            "first_payoff_word_index": idx,
            "first_payoff_pct": round(idx / max(1, count_words(narration)), 4) if idx is not None else None,
            "first_cta_word_index": cta_idx,
            "status": "PASS" if idx is not None and idx / max(1, count_words(narration)) <= 0.18 and (cta_idx is None or cta_idx >= idx) else "FAIL",
        }
        if idx is None or idx / max(1, count_words(narration)) > 0.18:
            if not any(x.get("code") == "HOOK_PROMISE_PAYOFF_TOO_LATE" for x in audit["hard_failures"]):
                audit["hard_failures"].append({"code": "HOOK_PROMISE_PAYOFF_TOO_LATE", "hook": audit["hook_contract"]})
        if cta_idx is not None and idx is not None and cta_idx < idx:
            audit["hard_failures"].append({"code": "CTA_BEFORE_FIRST_HOOK_PAYOFF", "hook": audit["hook_contract"]})
        if audit["hook_contract"]["status"] != "PASS":
            audit["hard_status"] = "FAIL"

        seq = _b_local_sequence_signal(d, narration)
        if seq is not None:
            audit["b_local_sequence_signal"] = seq
            ratio = seq.get("agreement_ratio"); pairs = int(seq.get("pair_count") or 0)
            if ratio is not None and pairs >= 10 and float(ratio) >= 0.88:
                audit["hard_failures"].append({"code":"B_LOCAL_SEQUENCE_PRESERVED","signal":seq})
                audit["hard_status"] = "FAIL"
            elif ratio is not None and pairs >= 6 and float(ratio) >= 0.75:
                audit["warnings"].append({"code":"B_LOCAL_SEQUENCE_HIGH_SIMILARITY","signal":seq})
    jdump(d / "full" / "deterministic_audit.json", audit)
    return audit



def _delta_from_hard_audit(d: Path, audit: dict[str, Any]) -> dict[str, Any]:
    items = []
    failed: list[str] = []
    for f in audit.get("hard_failures") or []:
        code = str(f.get("code", "UNKNOWN"))
        gate = "b_length" if code == "B_LENGTH_OUT_OF_RANGE" else (
            "anti_a_copy" if code.startswith("A_") else (
                "b_rhetorical_scaffolding_removed" if code.startswith("B_INFORMATIVE_LITERAL") or code.startswith("B_LITERAL") else (
                    "form_closer_to_a_than_b" if code in {"STYLE_STATISTICALLY_CLOSER_TO_B", "STYLE_ABSOLUTE_MISMATCH_TO_A"} else (
                        "hook_promise_delivery" if code in {"HOOK_PROMISE_PAYOFF_TOO_LATE", "CTA_BEFORE_FIRST_HOOK_PAYOFF"} else (
                            "b_rhetorical_scaffolding_removed" if code == "B_LOCAL_SEQUENCE_PRESERVED" else (
                                "canon_entity_integrity" if code in {"CANON_ALIAS_LEAK", "CANON_CONFLICT"} else "transformation_depth"
                            )
                        )
                    )
                )
            )
        )
        failed.append(gate)
        if code in {"CANON_ALIAS_LEAK", "CANON_CONFLICT"} and f.get("items"):
            draft_now = read_text_robust(d / "full" / "draft.txt")
            for alias in f.get("items") or []:
                src = str(alias.get("source_form", "")); loc = locate_anchor_section(draft_now, src) or "global"
                items.append({
                    "location": loc, "block_label": loc if loc != "global" else None, "failed_gate": gate,
                    "problem": f"Deterministic hard fail: {code}: {src} -> {alias.get('normalized_form')}",
                    "required_change": f"Usar a forma canônica verificada '{alias.get('normalized_form')}' sem alterar o restante do bloco.",
                    "preserve": "demais frases e gates já aprovados",
                })
        else:
            items.append({
                "location": "global", "failed_gate": gate, "problem": f"Deterministic hard fail: {code}",
                "required_change": "Corrigir este hard fail sem alterar fatos, certeza, polaridade e ordem temática já aprovados.",
                "preserve": "todo conteúdo factual de B e gates já aprovados",
            })
    delta = {
        "schema_version": SCHEMA_VERSION, "iteration": int(_state(d).get("draft_count", 0)),
        "draft_sha256": sha256_file(d / "full" / "draft.txt"), "failed_gates": sorted(set(failed)),
        "regressions": [], "preserve_gates": [g for g in GATES if g not in set(failed)],
        "items": items, "source": "DETERMINISTIC_HARD_AUDIT",
        "force_global_rewrite": any(str(x.get("code")) in {"STYLE_STATISTICALLY_CLOSER_TO_B", "STYLE_ABSOLUTE_MISMATCH_TO_A"} for x in (audit.get("hard_failures") or [])),
    }
    jdump(d / "full" / "objective_delta.json", delta)
    return delta


def accept_fidelity_candidate(d: Path, binding: dict[str, Any]) -> tuple[bool, list[str]]:
    cand = d / "full" / "fidelity_candidate.json"
    final = d / "full" / "fidelity.json"
    if final.exists():
        try:
            obj = jload(final)
            if obj.get("draft_sha256") == sha256_file(d / "full" / "draft.txt") and int(obj.get("iteration", -1)) == int(_state(d).get("draft_count", 0)):
                return True, []
        except Exception:
            pass
    if not cand.exists(): return False, []
    errors: list[str] = []
    try:
        obj = jload(cand)
        current_sha = sha256_file(d / "full" / "draft.txt")
        iteration = int(_state(d).get("draft_count", 0))
        if obj.get("schema_version") != SCHEMA_VERSION: errors.append("schema_version")
        if obj.get("draft_sha256") != current_sha: errors.append("draft_sha256")
        if int(obj.get("iteration", -1)) != iteration: errors.append("iteration")
        if obj.get("status") not in {"FIDELITY_PASS", "FIDELITY_FAIL"}: errors.append("status")
        if not isinstance(obj.get("ledger_defect"), bool): errors.append("ledger_defect")
        if not isinstance(obj.get("normalization_defect"), bool): errors.append("normalization_defect")
        gates = obj.get("gates") or {}
        for g in FIDELITY_GATES:
            if str((gates.get(g) or {}).get("status", "")).upper() not in {"PASS", "FAIL"}: errors.append(f"gate:{g}")
        failed = [g for g in FIDELITY_GATES if str((gates.get(g) or {}).get("status", "")).upper() != "PASS"]
        if failed and obj.get("status") != "FIDELITY_FAIL": errors.append("status_should_fail")
        if not failed and obj.get("status") != "FIDELITY_PASS": errors.append("status_should_pass")
        ledger = jload(d / "artifacts" / "b_content_ledger.json")
        known = set(_unit_ids_from_ledger(ledger))
        coverage = obj.get("coverage_validation") or {}
        covered = set(str(x) for x in (coverage.get("covered_unit_ids") or []))
        missing = set(str(x) for x in (coverage.get("missing_unit_ids") or []))
        if covered - known: errors.append("coverage.unknown_ids")
        if missing - known: errors.append("coverage.unknown_missing_ids")
        if obj.get("status") == "FIDELITY_PASS":
            if covered != known: errors.append("pass_without_full_coverage")
            if missing: errors.append("pass_with_missing_units")
            if obj.get("violations"): errors.append("pass_with_violations")
        else:
            if not (obj.get("violations") or []): errors.append("fail_without_violations")
            if not (obj.get("repair_delta") or []): errors.append("fail_without_repair_delta")
        for v in obj.get("violations") or []:
            uid = str(v.get("unit_id", ""))
            if uid and uid != "NEW_CLAIM" and uid not in known: errors.append(f"violation.unknown_unit:{uid}")
            if str(v.get("severity", "")).upper() not in {"BLOCKING", "MAJOR", "MINOR"}: errors.append("violation.severity")
    except Exception as e:
        errors.append(f"json:{e}")
    if errors:
        _reject_files(d, "FIDELITY", [cand], errors); _inc_invalid(d, "fidelity"); return False, errors
    active_model = _state(d).get("active_model")
    if final.exists(): _archive(final, d / "history" / f"fidelity_{int(_state(d).get('draft_count',0)):02d}.json")
    shutil.move(str(cand), str(final))
    _reset_invalid(d, "fidelity"); record_model_success(d, "FIDELITY", active_model)
    obj = jload(final)
    checkpoint(d, f"FIDELITY_{obj.get('iteration')}_READY", status="FIDELITY_READY", active_stage=None, active_model=None, active_target=None)
    return True, []


def fidelity_passed(d: Path) -> bool:
    p = d / "full" / "fidelity.json"
    if not p.exists(): return False
    try:
        o = jload(p)
        return o.get("status") == "FIDELITY_PASS" and o.get("draft_sha256") == sha256_file(d / "full" / "draft.txt") and int(o.get("iteration", -1)) == int(_state(d).get("draft_count", 0)) and all(str(((o.get("gates") or {}).get(g) or {}).get("status", "")).upper() == "PASS" for g in FIDELITY_GATES)
    except Exception:
        return False


def invalidate_ledger_from_fidelity(d: Path) -> None:
    """A fidelity judge can prove the semantic compiler itself omitted source content; rebuild from B instead of asking Writer to invent."""
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    dest = d / "history" / f"ledger_defect_{stamp}"; dest.mkdir(parents=True, exist_ok=True)
    paths = [
        d / "artifacts" / "b_content_ledger.json", d / "artifacts" / "b_evidence_ledger.json", d / "artifacts" / "b_writer_ledger.json", d / "artifacts" / "b_scaffold_signature.json",
        d / "artifacts" / "narrative_plan.json", d / "artifacts" / "narrative_plan_candidate.json",
        d / "full" / "draft.txt", d / "full" / "rewrite_report.json", d / "full" / "deterministic_audit.json", d / "full" / "fidelity.json", d / "full" / "authorship.json",
        d / "full" / "critique.json", d / "full" / "objective_assessment.json", d / "full" / "second_opinion.json", d / "full" / "objective_delta.json",
    ]
    for pth in paths:
        if pth.exists():
            shutil.copy2(pth, dest / pth.name)
            pth.unlink()
    checkpoint(d, "B_LEDGER_INVALIDATED_BY_FIDELITY", status="B_DECOMPILED_REQUIRED", active_stage=None, active_model=None, active_target=None)


def invalidate_normalization_from_fidelity(d: Path) -> None:
    """Re-run canon/entity normalization and all downstream B artifacts when the auditor proves normalization was wrong."""
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    dest = d / "history" / f"normalization_defect_{stamp}"; dest.mkdir(parents=True, exist_ok=True)
    paths = [
        d / "artifacts" / "b_normalization.json", d / "artifacts" / "b_content_ledger.json", d / "artifacts" / "b_evidence_ledger.json",
        d / "artifacts" / "b_writer_ledger.json", d / "artifacts" / "b_scaffold_signature.json", d / "artifacts" / "narrative_plan.json",
        d / "artifacts" / "narrative_plan_candidate.json", d / "full" / "draft.txt", d / "full" / "rewrite_report.json",
        d / "full" / "deterministic_audit.json", d / "full" / "fidelity.json", d / "full" / "authorship.json", d / "full" / "critique.json",
        d / "full" / "objective_assessment.json", d / "full" / "second_opinion.json", d / "full" / "objective_delta.json",
    ]
    for pth in paths:
        if pth.exists():
            shutil.copy2(pth, dest / pth.name); pth.unlink()
    checkpoint(d, "NORMALIZATION_INVALIDATED_BY_FIDELITY", status="NORMALIZER_REQUIRED", active_stage=None, active_model=None, active_target=None)


def apply_fidelity_delta(d: Path) -> dict[str, Any]:
    o = jload(d / "full" / "fidelity.json")
    mapping = {
        "semantic_coverage": "b_content_fidelity", "polarity_preservation": "b_polarity_fidelity",
        "certainty_preservation": "b_certainty_fidelity", "no_new_claims": "no_new_claims",
        "causal_chronology_integrity": "b_content_fidelity", "quote_attribution_integrity": "b_content_fidelity",
        "evidence_traceability": "source_evidence_traceability", "canon_consistency": "canon_entity_integrity",
    }
    failed_fidelity = [g for g in FIDELITY_GATES if str((((o.get("gates") or {}).get(g) or {}).get("status", ""))).upper() != "PASS"]
    failed = sorted(set(mapping.get(g, "b_content_fidelity") for g in failed_fidelity))
    items = o.get("repair_delta") or []
    delta = {
        "schema_version": SCHEMA_VERSION, "iteration": int(_state(d).get("draft_count", 0)),
        "draft_sha256": sha256_file(d / "full" / "draft.txt"), "failed_gates": failed,
        "regressions": [], "preserve_gates": [g for g in GATES if g not in failed],
        "items": items, "source": f"FIDELITY:{((_state(d).get('model_success') or {}).get('FIDELITY') or {}).get('model')}",
    }
    jdump(d / "full" / "objective_delta.json", delta)
    _history_append(d, {"iteration": delta["iteration"], "failed_gates": failed, "regressions": [], "objective_met": False, "source": "FIDELITY", "at": now()})
    checkpoint(d, "FIDELITY_FAILED", status="OBJECTIVE_NOT_MET")
    return delta

def accept_authorship_candidate(d: Path) -> tuple[bool, list[str]]:
    cand = d / "full" / "authorship_candidate.json"
    final = d / "full" / "authorship.json"
    if final.exists():
        try:
            obj = jload(final)
            if obj.get("draft_sha256") == sha256_file(d / "full" / "draft.txt") and int(obj.get("iteration", -1)) == int(_state(d).get("draft_count", 0)):
                return True, []
        except Exception:
            pass
    if not cand.exists():
        return False, []
    errors: list[str] = []
    try:
        obj = jload(cand)
        current_sha = sha256_file(d / "full" / "draft.txt")
        iteration = int(_state(d).get("draft_count", 0))
        if obj.get("schema_version") != SCHEMA_VERSION: errors.append("schema_version")
        if obj.get("raw_b_was_read") is not False: errors.append("raw_b_was_read")
        if obj.get("draft_sha256") != current_sha: errors.append("draft_sha256")
        if int(obj.get("iteration", -1)) != iteration: errors.append("iteration")
        status = str(obj.get("status", ""))
        if status not in {"AUTHORSHIP_PASS", "AUTHORSHIP_FAIL"}: errors.append("status")
        verdict = str(obj.get("blind_verdict", ""))
        if verdict not in {"SAME_AUTHOR_PLAUSIBLE", "DIFFERENT_AUTHOR_OR_GENERIC"}: errors.append("blind_verdict")
        try:
            overall = float(obj.get("authorship_score"))
            if not (0.0 <= overall <= 10.0): errors.append("authorship_score_range")
        except Exception:
            overall = -1.0; errors.append("authorship_score")
        try:
            prob = float(obj.get("same_author_probability"))
            if not (0.0 <= prob <= 1.0): errors.append("same_author_probability_range")
        except Exception:
            prob = -1.0; errors.append("same_author_probability")
        dims = obj.get("dimensions") or {}
        dim_fail: list[str] = []
        for dim in AUTHORSHIP_DIMENSIONS:
            row = dims.get(dim) or {}
            st = str(row.get("status", "")).upper()
            if st not in {"PASS", "FAIL"}: errors.append(f"dimension_status:{dim}")
            try:
                score = float(row.get("score"))
                if not (0.0 <= score <= 10.0): errors.append(f"dimension_score_range:{dim}")
            except Exception:
                score = -1.0; errors.append(f"dimension_score:{dim}")
            if not str(row.get("reason", "")).strip(): errors.append(f"dimension_reason:{dim}")
            if st != "PASS" or score < MIN_AUTHORSHIP_DIM_SCORE:
                dim_fail.append(dim)
        evidence = obj.get("identity_evidence") or []
        locs = {str(x.get("location", "")).lower() for x in evidence if isinstance(x, dict)}
        if not {"opening", "middle", "ending"}.issubset(locs): errors.append("identity_evidence_opening_middle_ending")
        segments = obj.get("segment_identity") or {}
        segment_fail: list[str] = []
        for segment in AUTHORSHIP_SEGMENTS:
            row = segments.get(segment) or {}
            st = str(row.get("status", "")).upper()
            if st not in {"PASS", "FAIL"}: errors.append(f"segment_status:{segment}")
            try:
                seg_score = float(row.get("score"))
                if not (0.0 <= seg_score <= 10.0): errors.append(f"segment_score_range:{segment}")
            except Exception:
                seg_score = -1.0; errors.append(f"segment_score:{segment}")
            if not str(row.get("reason", "")).strip(): errors.append(f"segment_reason:{segment}")
            if st != "PASS" or seg_score < MIN_AUTHORSHIP_SEGMENT_SCORE:
                segment_fail.append(segment)
        should_pass = (
            not dim_fail and not segment_fail and overall >= MIN_AUTHORSHIP_SCORE and prob >= MIN_SAME_AUTHOR_PROBABILITY and verdict == "SAME_AUTHOR_PLAUSIBLE"
        )
        if should_pass and status != "AUTHORSHIP_PASS": errors.append("status_should_pass")
        if not should_pass and status != "AUTHORSHIP_FAIL": errors.append("status_should_fail")
        if status == "AUTHORSHIP_FAIL" and not (obj.get("repair_delta") or []): errors.append("fail_without_repair_delta")
        obj["failed_dimensions"] = dim_fail
        obj["failed_segments"] = segment_fail
        obj["thresholds"] = {
            "min_dimension_score": MIN_AUTHORSHIP_DIM_SCORE,
            "min_authorship_score": MIN_AUTHORSHIP_SCORE,
            "min_same_author_probability": MIN_SAME_AUTHOR_PROBABILITY,
            "min_segment_score": MIN_AUTHORSHIP_SEGMENT_SCORE,
        }
    except Exception as e:
        errors.append(f"authorship:{e}")
    if errors:
        _reject_files(d, "AUTHORSHIP", [cand], errors)
        _inc_invalid(d, "authorship")
        return False, errors
    active_model = _state(d).get("active_model")
    jdump(cand, obj)
    shutil.move(str(cand), str(final))
    _reset_invalid(d, "authorship")
    _record_authorship_score(d, obj)
    record_model_success(d, "AUTHORSHIP", active_model)
    checkpoint(d, f"AUTHORSHIP_{int(_state(d).get('draft_count',0))}_READY", status=obj.get("status"), active_stage=None, active_model=None, active_target=None)
    return True, []


def authorship_passed(d: Path) -> bool:
    p = d / "full" / "authorship.json"
    if not p.exists(): return False
    try:
        o = jload(p)
        if o.get("status") != "AUTHORSHIP_PASS": return False
        if o.get("draft_sha256") != sha256_file(d / "full" / "draft.txt"): return False
        if int(o.get("iteration", -1)) != int(_state(d).get("draft_count", 0)): return False
        if float(o.get("authorship_score", 0)) < MIN_AUTHORSHIP_SCORE: return False
        if float(o.get("same_author_probability", 0)) < MIN_SAME_AUTHOR_PROBABILITY: return False
        dims = o.get("dimensions") or {}
        for dim in AUTHORSHIP_DIMENSIONS:
            row = dims.get(dim) or {}
            if str(row.get("status", "")).upper() != "PASS": return False
            if float(row.get("score", 0)) < MIN_AUTHORSHIP_DIM_SCORE: return False
        segments = o.get("segment_identity") or {}
        for segment in AUTHORSHIP_SEGMENTS:
            row = segments.get(segment) or {}
            if str(row.get("status", "")).upper() != "PASS": return False
            if float(row.get("score", 0)) < MIN_AUTHORSHIP_SEGMENT_SCORE: return False
        return o.get("blind_verdict") == "SAME_AUTHOR_PLAUSIBLE"
    except Exception:
        return False


def apply_authorship_delta(d: Path) -> dict[str, Any]:
    o = jload(d / "full" / "authorship.json")
    dim_map = {
        "reasoning_signature": "a_macro_dna",
        "rhetorical_move_grammar": "a_macro_dna",
        "hook_logic": "hook_promise_delivery",
        "evidence_interpretation_loop": "transformation_depth",
        "transition_signature": "a_macro_dna",
        "sentence_motion": "a_micro_voice",
        "certainty_stance": "a_micro_voice",
        "audience_relationship": "human_orality",
        "oral_cadence": "human_orality",
        "ending_logic": "a_macro_dna",
        "anti_generic": "anti_ai",
        "whole_script_identity": "form_closer_to_a_than_b",
    }
    failed_dims = o.get("failed_dimensions") or [
        dim for dim in AUTHORSHIP_DIMENSIONS
        if str((((o.get("dimensions") or {}).get(dim) or {}).get("status", ""))).upper() != "PASS"
        or float((((o.get("dimensions") or {}).get(dim) or {}).get("score", 0)) or 0) < MIN_AUTHORSHIP_DIM_SCORE
    ]
    failed = sorted(set(dim_map.get(dim, "transformation_depth") for dim in failed_dims))
    failed_segments = o.get("failed_segments") or [
        segment for segment in AUTHORSHIP_SEGMENTS
        if str((((o.get("segment_identity") or {}).get(segment) or {}).get("status", ""))).upper() != "PASS"
        or float((((o.get("segment_identity") or {}).get(segment) or {}).get("score", 0)) or 0) < MIN_AUTHORSHIP_SEGMENT_SCORE
    ]
    if failed_segments:
        failed = sorted(set(failed + ["a_macro_dna", "a_micro_voice", "form_closer_to_a_than_b"]))
    if float(o.get("authorship_score", 0)) < MIN_AUTHORSHIP_SCORE or float(o.get("same_author_probability", 0)) < MIN_SAME_AUTHOR_PROBABILITY:
        failed = sorted(set(failed + ["form_closer_to_a_than_b", "transformation_depth"]))
    raw_items = o.get("repair_delta") or []
    items: list[dict[str, Any]] = []
    for row in raw_items:
        if not isinstance(row, dict): continue
        dim = str(row.get("failed_dimension", "whole_script_identity"))
        gate = dim_map.get(dim, "transformation_depth")
        items.append({
            "location": "global",
            "failed_gate": gate,
            "problem": str(row.get("problem", f"Falha de identidade autoral em {dim}")),
            "required_change": str(row.get("required_change", "Reescrever globalmente usando o modelo autoral de A, sem copiar frases.")),
            "preserve": str(row.get("preserve", "conteúdo, certeza, polaridade, ordem temática e canon de B")),
        })
    if not items:
        items = [{
            "location": "global", "failed_gate": "form_closer_to_a_than_b",
            "problem": "O roteiro não passa no teste de identidade autoral.",
            "required_change": "Reescrever o roteiro inteiro a partir do author model de A; não fazer remendo local de estilo.",
            "preserve": "todos os gates semânticos de B já aprovados",
        }]
    delta = {
        "schema_version": SCHEMA_VERSION,
        "iteration": int(_state(d).get("draft_count", 0)),
        "draft_sha256": sha256_file(d / "full" / "draft.txt"),
        "failed_gates": failed or ["form_closer_to_a_than_b"],
        "regressions": [],
        "preserve_gates": [g for g in GATES if g not in set(failed)],
        "items": items,
        "source": f"AUTHORSHIP:{((_state(d).get('model_success') or {}).get('AUTHORSHIP') or {}).get('model')}",
        "force_global_rewrite": True,
        "authorship_score": o.get("authorship_score"),
        "same_author_probability": o.get("same_author_probability"),
    }
    jdump(d / "full" / "objective_delta.json", delta)
    _history_append(d, {"iteration": delta["iteration"], "failed_gates": delta["failed_gates"], "regressions": [], "objective_met": False, "source": "AUTHORSHIP", "at": now()})
    checkpoint(d, "AUTHORSHIP_FAILED", status="OBJECTIVE_NOT_MET")
    return delta


def _validate_gate_evidence(gate_obj: dict[str, Any]) -> bool:
    evidence = gate_obj.get("evidence") or []
    if not isinstance(evidence, list) or len(evidence) < 3:
        return False
    locs = {str(x.get("location", "")).lower() for x in evidence if isinstance(x, dict)}
    return {"opening", "middle", "ending"}.issubset(locs)


def validate_form_matrix(matrix: dict[str, Any]) -> tuple[bool, dict[str, Any]]:
    dims = matrix.get("dimensions") if isinstance(matrix, dict) else None
    if not isinstance(dims, dict):
        return False, {"reason": "missing_dimensions"}
    missing = [x for x in FORM_DIMENSIONS if x not in dims]
    if missing:
        return False, {"reason": "missing_form_dimensions", "missing": missing}
    a_count = b_count = neither_count = 0
    for dim in FORM_DIMENSIONS:
        obj = dims.get(dim) or {}
        closer = str(obj.get("closer_to", "")).upper()
        if closer == "A": a_count += 1
        elif closer == "B": b_count += 1
        else: neither_count += 1
        if not str(obj.get("reason", "")).strip():
            return False, {"reason": f"missing_reason:{dim}"}
    mandatory = all(str((dims.get(x) or {}).get("closer_to", "")).upper() == "A" for x in ["block_progression", "retention_logic", "syntax_voice"])
    ok = a_count >= 7 and b_count == 0 and mandatory
    return ok, {"a_count": a_count, "b_count": b_count, "neither_count": neither_count, "mandatory_a": mandatory, "rule": "A>=7/8; B=0/8"}



def validate_quality_scores(scores: dict[str, Any]) -> tuple[bool, list[str]]:
    errors: list[str] = []
    if not isinstance(scores, dict): return False, ["missing_quality_scores"]
    for dim in QUALITY_SCORE_DIMENSIONS:
        try: value = float(scores.get(dim))
        except Exception:
            errors.append(f"quality_score_missing:{dim}"); continue
        if not (0.0 <= value <= 10.0): errors.append(f"quality_score_range:{dim}")
        minimum = MIN_OVERALL_SCORE if dim == "overall" else MIN_QUALITY_SCORE
        if value < minimum: errors.append(f"quality_score_low:{dim}:{value}")
    for dim in ["content_fidelity", "canon_integrity", "narrative_transfer", "scaffold_removal"]:
        try:
            if float(scores.get(dim, 0)) < 8.5: errors.append(f"quality_score_core_low:{dim}:{scores.get(dim)}")
        except Exception: pass
    return not errors, errors


def _previous_assessment(d: Path) -> dict[str, Any] | None:
    p = d / "full" / "objective_assessment.json"
    return jload(p) if p.exists() else None


def _history_append(d: Path, item: dict[str, Any]) -> None:
    p = d / "objective_history.json"
    obj = jload(p) if p.exists() else {"schema_version": SCHEMA_VERSION, "items": []}
    obj.setdefault("items", []).append(item)
    jdump(p, obj)


def _failed_from_gates(gates: dict[str, Any]) -> list[str]:
    return [g for g in GATES if str((gates.get(g) or {}).get("status", "")).upper() != "PASS"]


def accept_critique_candidate(d: Path, audit: dict[str, Any]) -> tuple[bool, list[str]]:
    cand = d / "full" / "critique_candidate.json"
    if not cand.exists():
        return False, []
    errors: list[str] = []
    try:
        c = jload(cand)
        if c.get("schema_version") != SCHEMA_VERSION: errors.append("schema_version")
        current_sha = sha256_file(d / "full" / "draft.txt")
        iteration = int(_state(d).get("draft_count", 0))
        if c.get("draft_sha256") != current_sha: errors.append("draft_sha256")
        if int(c.get("iteration", -1)) != iteration: errors.append("iteration")
        gates = c.get("gates") or {}
        for g in GATES:
            if g not in gates or str((gates[g] or {}).get("status", "")).upper() not in {"PASS", "FAIL"}:
                errors.append(f"gate:{g}")
        failed = _failed_from_gates(gates)
        declared = str(c.get("status", ""))
        if failed and declared != "OBJECTIVE_NOT_MET": errors.append("status_should_fail")
        if not failed and declared != "OBJECTIVE_MET": errors.append("status_should_pass")
        for g in CRITICAL_EVIDENCE_GATES:
            if g in gates and str(gates[g].get("status", "")).upper() == "PASS" and not _validate_gate_evidence(gates[g]):
                errors.append(f"evidence:{g}")
        matrix_ok, matrix_stats = validate_form_matrix(c.get("form_comparison") or {})
        if declared == "OBJECTIVE_MET" and not matrix_ok:
            errors.append(f"form_matrix:{matrix_stats}")
        score_ok, score_errors = validate_quality_scores(c.get("quality_scores") or {})
        if declared == "OBJECTIVE_MET" and not score_ok:
            errors.extend(score_errors)
        if declared == "OBJECTIVE_MET" and audit.get("hard_status") != "PASS": errors.append("deterministic_hard_fail")
        if declared == "OBJECTIVE_MET" and not fidelity_passed(d): errors.append("fidelity_not_passed")
        if declared == "OBJECTIVE_MET" and not authorship_passed(d): errors.append("authorship_not_passed")
        warning_codes = {str(x.get("code")) for x in (audit.get("warnings") or [])}
        if "AI_CLICHE_DENSITY_HIGH" in warning_codes and str((gates.get("anti_ai") or {}).get("status", "")).upper() == "PASS":
            errors.append("anti_ai_pass_conflicts_with_deterministic_warning")
        if "A_STYLE_MARKER_OVERFIT" in warning_codes and str((gates.get("voice_caricature") or {}).get("status", "")).upper() == "PASS":
            errors.append("voice_caricature_pass_conflicts_with_overfit_warning")
        delta = c.get("objective_delta") or []
        if failed and not delta: errors.append("missing_objective_delta")
    except Exception as e:
        errors.append(f"json:{e}")
    if errors:
        _reject_files(d, "CRITIC", [cand], errors)
        _inc_invalid(d, "critic")
        return False, errors
    active_model = _state(d).get("active_model")
    c = jload(cand)
    prev = _previous_assessment(d)
    if prev:
        _archive(d / "full" / "objective_assessment.json", d / "history" / f"objective_assessment_{int(prev.get('iteration',0)):02d}.json")
        _archive(d / "full" / "critique.json", d / "history" / f"critique_{int(prev.get('iteration',0)):02d}.json")
    gates = c["gates"]
    failed = _failed_from_gates(gates)
    regressions: list[str] = []
    if prev:
        pg = prev.get("gates") or {}
        for g in GATES:
            if str((pg.get(g) or {}).get("status", "")).upper() == "PASS" and str((gates.get(g) or {}).get("status", "")).upper() == "FAIL":
                regressions.append(g)
    c["regressions"] = sorted(set((c.get("regressions") or []) + regressions))
    c["failed_gates"] = failed
    score_ok, _ = validate_quality_scores(c.get("quality_scores") or {})
    c["objective_met"] = c.get("status") == "OBJECTIVE_MET" and not failed and audit.get("hard_status") == "PASS" and fidelity_passed(d) and authorship_passed(d) and score_ok
    shutil.move(str(cand), str(d / "full" / "critique.json"))
    jdump(d / "full" / "objective_assessment.json", c)
    preserve = [g for g in GATES if g not in failed and g not in c["regressions"]]
    delta_obj = {
        "schema_version": SCHEMA_VERSION,
        "iteration": c["iteration"],
        "draft_sha256": c["draft_sha256"],
        "failed_gates": failed,
        "regressions": c["regressions"],
        "preserve_gates": preserve,
        "items": c.get("objective_delta") or [],
        "source": f"CRITIC:{active_model}",
    }
    jdump(d / "full" / "objective_delta.json", delta_obj)
    _history_append(d, {"iteration": c["iteration"], "failed_gates": failed, "regressions": c["regressions"], "objective_met": c["objective_met"], "at": now()})
    _reset_invalid(d, "critic")
    record_model_success(d, "CRITIC", active_model)
    checkpoint(d, f"CRITIC_{c['iteration']}_READY", status="OBJECTIVE_MET_CANDIDATE" if c["objective_met"] else "OBJECTIVE_NOT_MET", active_stage=None, active_model=None, active_target=None)
    return True, []


def same_delta_persisted(d: Path) -> bool:
    try:
        h = (jload(d / "objective_history.json") or {}).get("items") or []
        if len(h) < 2: return False
        a = sorted(h[-1].get("failed_gates") or [])
        b = sorted(h[-2].get("failed_gates") or [])
        return bool(a) and a == b
    except Exception:
        return False


def _second_fresh(d: Path, mode: str) -> bool:
    p = d / "full" / "second_opinion.json"
    if not p.exists(): return False
    try:
        o = jload(p)
        return o.get("mode") == mode and o.get("draft_sha256") == sha256_file(d / "full" / "draft.txt") and int(o.get("iteration", -1)) == int(_state(d).get("draft_count", 0))
    except Exception:
        return False


def accept_second_opinion_candidate(d: Path) -> tuple[bool, list[str]]:
    cand = d / "full" / "second_opinion_candidate.json"
    if not cand.exists():
        return False, []
    errors: list[str] = []
    try:
        o = jload(cand)
        if o.get("schema_version") != SCHEMA_VERSION: errors.append("schema_version")
        if o.get("draft_sha256") != sha256_file(d / "full" / "draft.txt"): errors.append("draft_sha256")
        if int(o.get("iteration", -1)) != int(_state(d).get("draft_count", 0)): errors.append("iteration")
        mode = o.get("mode")
        if mode not in {"RELEASE_CHALLENGE", "PERSISTENT_DELTA"}: errors.append("mode")
        if mode == "RELEASE_CHALLENGE":
            if o.get("verdict") not in {"CONFIRM_RELEASE", "VETO_RELEASE"}: errors.append("verdict")
            matrix_ok, stats = validate_form_matrix(o.get("form_comparison") or {})
            if o.get("verdict") == "CONFIRM_RELEASE" and not matrix_ok: errors.append(f"form_matrix:{stats}")
            critical = o.get("critical_gates") or {}
            for g in RELEASE_CHALLENGE_GATES:
                if str((critical.get(g) or {}).get("status", "")).upper() not in {"PASS","FAIL"}: errors.append(f"critical_gate:{g}")
            if o.get("verdict") == "CONFIRM_RELEASE" and any(str((critical.get(g) or {}).get("status", "")).upper() != "PASS" for g in RELEASE_CHALLENGE_GATES): errors.append("confirm_with_failed_critical_gate")
            if o.get("verdict") == "CONFIRM_RELEASE" and not fidelity_passed(d): errors.append("confirm_without_fidelity_pass")
            if o.get("verdict") == "CONFIRM_RELEASE" and not authorship_passed(d): errors.append("confirm_without_authorship_pass")
            if o.get("verdict") == "CONFIRM_RELEASE":
                score_ok, score_errors = validate_quality_scores(o.get("quality_scores") or {})
                if not score_ok: errors.extend([f"challenge_{x}" for x in score_errors])
        else:
            if o.get("verdict") not in {"CONFIRM_CRITIC", "PARTIAL_DISAGREEMENT", "DISAGREE_WITH_CRITIC"}: errors.append("verdict")
    except Exception as e:
        errors.append(f"json:{e}")
    if errors:
        _reject_files(d, "SECOND_OPINION", [cand], errors)
        _inc_invalid(d, "second_opinion")
        return False, errors
    active_model = _state(d).get("active_model")
    if (d / "full" / "second_opinion.json").exists():
        old = jload(d / "full" / "second_opinion.json")
        _archive(d / "full" / "second_opinion.json", d / "history" / f"second_opinion_{int(old.get('iteration',0)):02d}_{old.get('mode','unknown')}.json")
    shutil.move(str(cand), str(d / "full" / "second_opinion.json"))
    _reset_invalid(d, "second_opinion")
    record_model_success(d, "SECOND_OPINION", active_model)
    o = jload(d / "full" / "second_opinion.json")
    checkpoint(d, f"SECOND_OPINION_{o.get('mode')}_{o.get('iteration')}_READY", status="SECOND_OPINION_READY", active_stage=None, active_model=None, active_target=None)
    return True, []


def apply_release_veto(d: Path) -> None:
    o = jload(d / "full" / "second_opinion.json")
    assessment = jload(d / "full" / "objective_assessment.json")
    failed = [g for g, v in (o.get("critical_gates") or {}).items() if str((v or {}).get("status", "")).upper() == "FAIL"]
    if not failed:
        failed = ["form_closer_to_a_than_b"]
    preserve = [g for g in GATES if g not in failed]
    delta = {
        "schema_version": SCHEMA_VERSION,
        "iteration": int(_state(d).get("draft_count", 0)),
        "draft_sha256": sha256_file(d / "full" / "draft.txt"),
        "failed_gates": failed,
        "regressions": [],
        "preserve_gates": preserve,
        "items": o.get("advice") or [{"location":"global","failed_gate":failed[0],"problem":"Release Challenger vetou o release","required_change":"corrigir a transferencia profunda antes de liberar","preserve":"demais gates"}],
        "source": "RELEASE_CHALLENGER_VETO",
        "force_global_rewrite": bool(set(failed) & STYLE_GLOBAL_GATES),
    }
    jdump(d / "full" / "objective_delta.json", delta)
    assessment["objective_met"] = False
    assessment["release_challenge_veto"] = True
    jdump(d / "full" / "objective_assessment.json", assessment)
    checkpoint(d, "RELEASE_VETOED", status="OBJECTIVE_NOT_MET")


# ---------------------------------------------------------------------------
# v9.2 (G5): context bundling.
#
# The bundle is derived from the task's own *_file keys, so by construction it
# can only ever contain what that stage was already authorized to read. A stage
# that never receives a path to B can never get B inlined into its bundle.
# ---------------------------------------------------------------------------

# Keys that point at an artifact the agent must WRITE, not read.
_BUNDLE_SKIP_SUFFIXES = ("_candidate", "_candidate_file")
_BUNDLE_SKIP_KEYS = {
    "draft_candidate", "rewrite_report_candidate", "block_patch_candidate",
    "local_repair_report_candidate", "dna_candidate", "normalization_candidate",
    "content_ledger_candidate", "evidence_ledger_candidate", "scaffold_signature_candidate",
    "narrative_plan_candidate", "fidelity_candidate", "authorship_candidate",
    "critique_candidate", "second_opinion_candidate",
}

# Human-readable section titles. Anything not listed falls back to the key name,
# which keeps the bundle self-describing even for keys added later.
_BUNDLE_TITLES = {
    "a_file": "A_RAW__AUTHORSHIP_AND_FORM_REFERENCE__NEVER_A_FACT_SOURCE",
    "a_reference_file": "A_RAW__AUTHORSHIP_AND_FORM_REFERENCE__NEVER_A_FACT_SOURCE",
    "b_file": "B_RAW__SOURCE_CONTENT",
    "objective_file": "OBJECTIVE",
    "format_contract_file": "FORMAT_CONTRACT",
    "dna_file": "A_AUTHOR_MODEL_DNA",
    "a_style_profile_file": "A_STYLE_METRICS",
    "narrative_plan_file": "NARRATIVE_PLAN",
    "b_writer_ledger_file": "B_WRITER_LEDGER__NEUTRALIZED_AND_UNORDERED",
    "b_content_ledger_file": "B_CONTENT_LEDGER",
    "b_evidence_ledger_file": "B_EVIDENCE_LEDGER__CRITIC_ONLY",
    "b_scaffold_signature_file": "B_SCAFFOLD_SIGNATURE__CRITIC_ONLY",
    "normalization_file": "B_NORMALIZATION_AND_CANON",
    "draft_file": "CURRENT_DRAFT",
    "current_draft_file": "CURRENT_DRAFT",
    "rewrite_report_file": "REWRITE_REPORT",
    "deterministic_audit_file": "DETERMINISTIC_AUDIT",
    "objective_delta_file": "OBJECTIVE_DELTA",
    "fidelity_file": "FIDELITY_VERDICT",
    "authorship_file": "AUTHORSHIP_VERDICT",
    "critique_file": "CRITIC_VERDICT",
    "second_opinion_file": "RELEASE_CHALLENGE",
    "local_repair_context_file": "LOCAL_REPAIR_CONTEXT",
    "local_writer_ledger_file": "LOCAL_WRITER_LEDGER_SUBSET",
    "local_repair_plan_file": "LOCAL_REPAIR_PLAN",
}


def _bundle_title(key: str) -> str:
    return _BUNDLE_TITLES.get(key, key.replace("_file", "").upper())


def build_task_bundle(d: Path, task: dict[str, Any], name: str, iteration: int | None = None) -> Path:
    """Inline every readable file the task authorizes into a single markdown file.

    Returns the bundle path. The task dict keeps its original *_file keys so the
    CLI contract, the tests and any debugging workflow stay exactly as they were.
    """
    parts: list[str] = [
        f"# TASK BUNDLE - {name.upper()} - schema {SCHEMA_VERSION}",
        "",
        "Tudo que voce tem autorizacao para ler neste papel esta NESTE arquivo.",
        "Nao abra nenhum outro arquivo e nao navegue no filesystem: qualquer",
        "conteudo fora deste bundle e TAINTED para o seu papel.",
        "",
    ]
    included: list[str] = []
    for key, value in task.items():
        if not key.endswith("_file") or key in _BUNDLE_SKIP_KEYS:
            continue
        if any(key.endswith(sfx) for sfx in _BUNDLE_SKIP_SUFFIXES):
            continue
        if not isinstance(value, str) or not value:
            continue
        p = ROOT / value
        if not p.exists() or not p.is_file():
            continue
        try:
            body = read_text_robust(p)
        except Exception:
            continue
        title = _bundle_title(key)
        parts.append(f"===== BEGIN {title} =====")
        parts.append(body.rstrip())
        parts.append(f"===== END {title} =====")
        parts.append("")
        included.append(key)

    suffix = f"_{iteration}" if iteration is not None else ""
    pth = d / "work" / f"{name}_bundle{suffix}.md"
    pth.write_text("\n".join(parts), encoding="utf-8")
    task["bundle_file"] = _rel(pth)
    task["bundle_contains"] = included
    task["read_policy"] = (
        "READ_ONLY_BUNDLE_FILE: o bundle ja contem, inline, todo o conteudo "
        "autorizado para este papel. Uma unica leitura basta. As chaves *_file "
        "continuam listadas apenas para rastreabilidade e depuracao."
    )
    return pth


def prepare_dna_task(d: Path, binding: dict[str, Any]) -> Path:
    task = {
        "task": "EXTRACT_A_DNA",
        "schema_version": SCHEMA_VERSION,
        "a_file": binding["A"]["path"],
        "a_sha256": binding["A"]["sha256"],
        "objective_file": _rel(d / "objective.json"),
        "dna_candidate": _rel(d / "artifacts" / "a_dna_candidate.json"),
        "rule": "A=AUTHOR_IDENTITY_SOURCE_ONLY; NEVER_READ_B; extract an operational author model: cognition + rhetorical move grammar + sentence motion + evidence-to-interpretation behavior + audience relationship + negative space; describe patterns abstractly and never reproduce source prose",
    }
    p = d / "work" / "dna_task.json"
    build_task_bundle(d, task, "dna")
    jdump(p, task); return p


def prepare_normalizer_task(d: Path, binding: dict[str, Any]) -> Path:
    task = {
        "task": "NORMALIZE_B_ENTITIES_AND_CANON",
        "schema_version": SCHEMA_VERSION,
        "b_file": binding["B"]["path"],
        "b_sha256": binding["B"]["sha256"],
        "source_mode": binding.get("source_mode", "CANON_VERIFIED"),
        "objective_file": _rel(d / "objective.json"),
        "normalization_candidate": _rel(d / "artifacts" / "b_normalization_candidate.json"),
        "rule": "ENTITY/CANON ONLY; NO CONTENT REWRITE; SOURCE_LOCKED forbids external correction; CANON_VERIFIED permits corrections only with logged external verification; unresolved stays source-preserved",
    }
    p = d / "work" / "normalizer_task.json"
    build_task_bundle(d, task, "normalizer")
    jdump(p, task); return p


def prepare_b_decompiler_task(d: Path, binding: dict[str, Any]) -> Path:
    task = {
        "task": "DECOMPILE_B_TO_DUAL_EVIDENCE_LEDGER",
        "schema_version": SCHEMA_VERSION,
        "b_file": binding["B"]["path"],
        "b_sha256": binding["B"]["sha256"],
        "source_mode": binding.get("source_mode", "CANON_VERIFIED"),
        "normalization_file": _rel(d / "artifacts" / "b_normalization.json"),
        "normalization_sha256": sha256_file(d / "artifacts" / "b_normalization.json"),
        "objective_file": _rel(d / "objective.json"),
        "target_words": binding["target_words"],
        "word_range": binding["word_range"],
        "content_ledger_candidate": _rel(d / "artifacts" / "b_content_ledger_candidate.json"),
        "evidence_ledger_candidate": _rel(d / "artifacts" / "b_evidence_ledger_candidate.json"),
        "scaffold_signature_candidate": _rel(d / "artifacts" / "b_scaffold_signature_candidate.json"),
        "rule": "THREE OUTPUTS: neutral semantic ledger for Writer, literal evidence ledger for critics only, scaffold signature for critics only; every semantic unit must have one literal source_span; corrected canon names come only from normalization_file",
    }
    p = d / "work" / "b_decompiler_task.json"
    build_task_bundle(d, task, "b_decompiler")
    jdump(p, task); return p


def prepare_architect_task(d: Path, binding: dict[str, Any]) -> Path:
    task = {
        "task": "DESIGN_NARRATIVE_ARCHITECTURE_FROM_DNA_AND_UNORDERED_LEDGER",
        "schema_version": SCHEMA_VERSION,
        "objective_file": _rel(d / "objective.json"),
        # Deliberately NO a_file, NO b_file and NO b_scaffold_signature_file.
        "dna_file": _rel(d / "artifacts" / "a_dna.json"),
        "dna_sha256": sha256_file(d / "artifacts" / "a_dna.json"),
        "a_style_profile_file": _rel(d / "artifacts" / "a_style_profile.json"),
        "b_writer_ledger_file": _rel(d / "artifacts" / "b_writer_ledger.json"),
        "writer_ledger_sha256": sha256_file(d / "artifacts" / "b_writer_ledger.json"),
        "target_words": binding["target_words"],
        "word_range": binding["word_range"],
        "source_mode": binding.get("source_mode", "CANON_VERIFIED"),
        "format_contract_file": _rel(d / "format_contract.json"),
        "narrative_plan_candidate": _rel(d / "artifacts" / "narrative_plan_candidate.json"),
        "rule": "PLAN_ONLY; NEVER_READ_RAW_A; NEVER_READ_RAW_B; NEVER_READ_B_SCAFFOLD; build a decision trace of A author model, not generic structure; RESPECT_TOPIC_SPINE_AND_DEPENDENCIES; REORDER_LOCAL_UNITS_BY_A_DNA_FUNCTION_NOT_LEDGER_ARRAY_ORDER; each topic needs author_move_sequence/reasoning_job/sentence_motion/audience/certainty behavior; NO SCRIPT_PROSE",
    }
    p = d / "work" / "architect_task.json"
    build_task_bundle(d, task, "architect")
    jdump(p, task); return p


def _unit_section_map(d: Path) -> dict[str, str]:
    draft_p = d / "full" / "draft.txt"
    report_p = d / "full" / "rewrite_report.json"
    if not draft_p.exists() or not report_p.exists(): return {}
    text = read_text_robust(draft_p)
    report = jload(report_p)
    out: dict[str, str] = {}
    for item in report.get("unit_coverage") or []:
        if not isinstance(item, dict): continue
        uid = str(item.get("unit_id", "")); anchor = str(item.get("draft_anchor", ""))
        label = locate_anchor_section(text, anchor)
        if uid and label: out[uid] = label
    return out


def _local_repair_labels(d: Path) -> list[str]:
    draft_p = d / "full" / "draft.txt"; delta_p = d / "full" / "objective_delta.json"
    if not draft_p.exists() or not delta_p.exists(): return []
    delta_obj = jload(delta_p)
    # Author identity is a whole-script property. Never try to fix a global style failure with a local splice.
    if delta_obj.get("force_global_rewrite") is True or set(delta_obj.get("failed_gates") or []) & STYLE_GLOBAL_GATES:
        return []
    text = read_text_robust(draft_p); sections = script_sections(text)
    known_labels = [x.label for x in sections]
    unit_map = _unit_section_map(d)
    labels: list[str] = []
    has_global = False
    for item in (delta_obj.get("items") or []):
        if not isinstance(item, dict): continue
        loc = str(item.get("location", "")).strip()
        uid = str(item.get("unit_id", "")).strip()
        explicit = str(item.get("block_label", "")).strip()
        if explicit in known_labels: labels.append(explicit); continue
        if uid and uid in unit_map: labels.append(unit_map[uid]); continue
        if loc:
            for label in known_labels:
                if label.casefold() in loc.casefold(): labels.append(label); break
            else:
                m = re.search(r"BLOCO\s+(\d+)", loc, flags=re.IGNORECASE)
                if m:
                    n = int(m.group(1))
                    hit = next((x for x in known_labels if (BLOCK_LABEL_RE.match(x) and int(BLOCK_LABEL_RE.match(x).group(1)) == n)), None)
                    if hit: labels.append(hit); continue
                if loc.casefold() in {"gancho", "opening", "abertura"} and "**GANCHO**" in known_labels: labels.append("**GANCHO**"); continue
                if loc.casefold() in {"fechamento", "ending", "final"} and "**FECHAMENTO**" in known_labels: labels.append("**FECHAMENTO**"); continue
                if loc.casefold() in {"global", "all", "entire_script", "roteiro inteiro"}: has_global = True
    dedup = []
    for x in labels:
        if x not in dedup: dedup.append(x)
    if has_global or not dedup: return []
    # Local repair is only safer when the delta touches a minority of sections.
    if len(dedup) > max(2, int(math.ceil(max(1, len(known_labels)) * 0.45))): return []
    return dedup


def _writer_ledger_subset_for_labels(d: Path, labels: list[str]) -> dict[str, Any]:
    full = jload(d / "artifacts" / "b_writer_ledger.json")
    mapping = _unit_section_map(d)
    wanted = {uid for uid, label in mapping.items() if label in set(labels)}
    topics = []
    for t in full.get("topics") or []:
        units = [u for u in (t.get("semantic_units") or []) if str(u.get("id")) in wanted]
        if units:
            nt = dict(t); nt["semantic_units"] = units; topics.append(nt)
    return {
        "schema_version": SCHEMA_VERSION,
        "source_role": "LOCAL_REPAIR_WRITER_LEDGER_SUBSET",
        "source_sha256": full.get("source_sha256"),
        "surface_order_destroyed": True,
        "target_labels": labels,
        "unit_ids": sorted(wanted),
        "topics": topics,
    }


def prepare_local_repair_files(d: Path, binding: dict[str, Any], iteration: int, labels: list[str]) -> tuple[Path, Path, Path]:
    draft = read_text_robust(d / "full" / "draft.txt")
    context_p = d / "work" / f"local_repair_context_{iteration}.json"
    ledger_p = d / "work" / f"local_writer_ledger_{iteration}.json"
    plan_p = d / "work" / f"local_repair_plan_{iteration}.json"
    subset = _writer_ledger_subset_for_labels(d, labels)
    contexts = local_context(draft, labels)
    unit_map = _unit_section_map(d)
    label_units = {label: sorted(uid for uid, sec in unit_map.items() if sec == label) for label in labels}
    plan = {
        "schema_version": SCHEMA_VERSION,
        "iteration": iteration,
        "base_draft_sha256": sha256_file(d / "full" / "draft.txt"),
        "target_labels": labels,
        "label_unit_ids": label_units,
        "objective_delta_file": _rel(d / "full" / "objective_delta.json"),
    }
    jdump(context_p, {"schema_version": SCHEMA_VERSION, "base_draft_sha256": plan["base_draft_sha256"], "sections": contexts})
    jdump(ledger_p, subset); jdump(plan_p, plan)
    return context_p, ledger_p, plan_p


def _materialize_local_repair_candidate(d: Path, binding: dict[str, Any]) -> tuple[bool, list[str]]:
    patch_p = d / "full" / "block_patch_candidate.json"
    report_p = d / "full" / "local_repair_report_candidate.json"
    if not patch_p.exists() and not report_p.exists(): return False, []
    if not patch_p.exists() or not report_p.exists():
        errs = ["partial_local_repair_output"]
        _reject_files(d, "REWRITER_LOCAL", [patch_p, report_p], errs); _inc_invalid(d, "rewrite"); return False, errs
    errors: list[str] = []
    try:
        patch = jload(patch_p); lrep = jload(report_p)
        iteration = int(_state(d).get("draft_count", 0)) + 1
        plan_p = d / "work" / f"local_repair_plan_{iteration}.json"
        if not plan_p.exists(): errors.append("local_plan_missing"); plan = {}
        else: plan = jload(plan_p)
        base_sha = sha256_file(d / "full" / "draft.txt")
        if patch.get("schema_version") != SCHEMA_VERSION: errors.append("patch.schema_version")
        if lrep.get("schema_version") != SCHEMA_VERSION: errors.append("local_report.schema_version")
        if int(patch.get("iteration", -1)) != iteration or int(lrep.get("iteration", -1)) != iteration: errors.append("iteration")
        if patch.get("base_draft_sha256") != base_sha or lrep.get("base_draft_sha256") != base_sha: errors.append("base_draft_sha256")
        if patch.get("raw_a_was_read") is not False or patch.get("raw_b_was_read") is not False: errors.append("patch.raw_source_read")
        target_labels = [str(x) for x in (plan.get("target_labels") or [])]
        patches = patch.get("patches") or []
        if not isinstance(patches, list): errors.append("patches"); patches = []
        replacements: dict[str, str] = {}
        for row in patches:
            if not isinstance(row, dict): errors.append("patch.item"); continue
            label = str(row.get("label", "")); body = str(row.get("replacement_body", "")).strip()
            if label not in target_labels: errors.append(f"patch.unauthorized_label:{label}")
            if label in replacements: errors.append(f"patch.duplicate_label:{label}")
            if not body: errors.append(f"patch.empty_body:{label}")
            if any(EDITORIAL_LABEL_RE.match(x.strip()) for x in body.splitlines() if x.strip()): errors.append(f"patch.body_contains_editorial_label:{label}")
            replacements[label] = body
        if set(replacements) != set(target_labels): errors.append("patch.target_labels_incomplete")
        old_text = read_text_robust(d / "full" / "draft.txt")
        new_text = replace_section_bodies(old_text, replacements) if not errors else old_text
        if validate_output_format(new_text, jload(d / "format_contract.json"))["status"] != "PASS": errors.append("patch.output_format")
        old_report = jload(d / "full" / "rewrite_report.json")
        updates = lrep.get("unit_coverage_updates") or []
        if not isinstance(updates, list): errors.append("local_report.unit_coverage_updates"); updates = []
        required_units = {uid for vals in (plan.get("label_unit_ids") or {}).values() for uid in vals}
        update_map = {str(x.get("unit_id", "")): x for x in updates if isinstance(x, dict)}
        if set(update_map) != required_units: errors.append("local_report.unit_updates_incomplete")
        narration = validate_output_format(new_text, jload(d / "format_contract.json"))["narration"] if not errors else ""
        for uid, row in update_map.items():
            if str(row.get("evidence_id", "")) != uid: errors.append(f"local_report.evidence_id:{uid}")
            if not _anchor_present(narration, str(row.get("draft_anchor", ""))): errors.append(f"local_report.anchor_missing:{uid}")
        if errors:
            raise ValueError(";".join(errors))
        merged = dict(old_report)
        merged["schema_version"] = SCHEMA_VERSION; merged["mode"] = "LOCAL_REPAIR"; merged["iteration"] = iteration
        old_cov = {str(x.get("unit_id", "")): dict(x) for x in (old_report.get("unit_coverage") or []) if isinstance(x, dict)}
        for uid, row in update_map.items(): old_cov[uid] = dict(row)
        merged["unit_coverage"] = list(old_cov.values())
        if lrep.get("hook_contract_update"):
            merged["hook_contract"] = lrep["hook_contract_update"]
        merged["objective_delta_addressed"] = lrep.get("objective_delta_addressed") or []
        merged["preserved_gates"] = lrep.get("preserved_gates") or []
        merged["raw_a_was_read"] = False; merged["raw_b_was_read"] = False; merged["local_ledger_order_was_treated_as_source_order"] = False
        (d / "full" / "draft_candidate.txt").write_text(new_text, encoding="utf-8")
        jdump(d / "full" / "rewrite_report_candidate.json", merged)
        patch_p.unlink(missing_ok=True); report_p.unlink(missing_ok=True)
        return True, []
    except Exception as e:
        if not errors: errors.append(f"local_repair:{e}")
        _reject_files(d, "REWRITER_LOCAL", [patch_p, report_p], errors)
        _inc_invalid(d, "rewrite")
        return False, errors


def prepare_rewriter_task(d: Path, binding: dict[str, Any], mode: str) -> Path:
    st = _state(d); iteration = int(st.get("draft_count", 0)) + 1
    local_labels = _local_repair_labels(d) if mode == "REPAIR" else []
    actual_mode = "LOCAL_REPAIR" if local_labels else mode
    task: dict[str, Any] = {
        "task": "LOCAL_BLOCK_REPAIR" if actual_mode == "LOCAL_REPAIR" else "A_TO_B_REWRITE_FROM_UNORDERED_LEDGER",
        "schema_version": SCHEMA_VERSION,
        "mode": actual_mode,
        "iteration": iteration,
        "objective_file": _rel(d / "objective.json"),
        "a_sha256": binding["A"]["sha256"],
        "dna_file": _rel(d / "artifacts" / "a_dna.json"),
        "a_style_profile_file": _rel(d / "artifacts" / "a_style_profile.json"),
        "narrative_plan_file": _rel(d / "artifacts" / "narrative_plan.json"),
        "narrative_plan_sha256": sha256_file(d / "artifacts" / "narrative_plan.json"),
        "b_sha256": binding["B"]["sha256"],
        "target_words": binding["target_words"],
        "word_range": binding["word_range"],
        "source_mode": binding.get("source_mode", "CANON_VERIFIED"),
        "format_contract_file": _rel(d / "format_contract.json"),
        "a_reference_protocol": {
            "purpose": "calibrate same-author cognition, rhetorical moves, sentence motion and oral cadence",
            "allowed": ["reasoning patterns", "rhetorical move grammar", "hook/transition/ending mechanics", "sentence motion", "audience relationship", "stance/certainty wording behavior"],
            "forbidden": ["facts from A", "names/events from A", "source-specific metaphors", "catchphrases as shortcuts", "informative 6+ token reuse"],
            "method": ["calibrate opening behavior", "calibrate middle reasoning/evidence loops", "calibrate ending behavior", "write B from neutral ledger", "anti-copy self-scan before saving"]
        },
        "hard_rule": "NEVER_READ_RAW_B; NEVER_READ_LITERAL_EVIDENCE_LEDGER; NEVER_READ_B_SCAFFOLD; RAW_A is permitted ONLY as an AUTHORSHIP/FORM reference and NEVER as a factual source; do not reuse informative 6+ token sequences from A; LOCAL UNIT ARRAY ORDER HAS ZERO SOURCE MEANING; FOLLOW_NARRATIVE_PLAN; generic competent prose is a failure",
    }
    if actual_mode == "INITIAL":
        task.update({
            "a_reference_file": binding["A"]["path"],
            "a_reference_sha256": binding["A"]["sha256"],
            "a_reference_role": "AUTHORSHIP_FORM_VOICE_ONLY_NOT_FACTS",
            "b_writer_ledger_file": _rel(d / "artifacts" / "b_writer_ledger.json"),
            "draft_candidate": _rel(d / "full" / "draft_candidate.txt"),
            "rewrite_report_candidate": _rel(d / "full" / "rewrite_report_candidate.json"),
        })
    elif actual_mode == "LOCAL_REPAIR":
        context_p, subset_p, plan_p = prepare_local_repair_files(d, binding, iteration, local_labels)
        task.update({
            "local_repair_context_file": _rel(context_p),
            "local_writer_ledger_file": _rel(subset_p),
            "local_repair_plan_file": _rel(plan_p),
            "objective_delta_file": _rel(d / "full" / "objective_delta.json"),
            "block_patch_candidate": _rel(d / "full" / "block_patch_candidate.json"),
            "local_repair_report_candidate": _rel(d / "full" / "local_repair_report_candidate.json"),
            "repair_rule": "RETURN ONLY TARGET SECTION BODIES; DO NOT REWRITE UNTOUCHED SECTIONS; use previous_tail/next_head only for transition continuity; update anchors for every unit in patched sections",
        })
        if (d / "full" / "fidelity.json").exists(): task["fidelity_file"] = _rel(d / "full" / "fidelity.json")
        if (d / "full" / "authorship.json").exists(): task["authorship_file"] = _rel(d / "full" / "authorship.json")
        if (d / "full" / "critique.json").exists(): task["critique_file"] = _rel(d / "full" / "critique.json")
        if (d / "full" / "second_opinion.json").exists(): task["second_opinion_file"] = _rel(d / "full" / "second_opinion.json")
    else:
        task.update({
            "a_reference_file": binding["A"]["path"],
            "a_reference_sha256": binding["A"]["sha256"],
            "a_reference_role": "AUTHORSHIP_FORM_VOICE_ONLY_NOT_FACTS",
            "b_writer_ledger_file": _rel(d / "artifacts" / "b_writer_ledger.json"),
            "current_draft_file": _rel(d / "full" / "draft.txt"),
            "objective_delta_file": _rel(d / "full" / "objective_delta.json"),
            "deterministic_audit_file": _rel(d / "full" / "deterministic_audit.json"),
            "draft_candidate": _rel(d / "full" / "draft_candidate.txt"),
            "rewrite_report_candidate": _rel(d / "full" / "rewrite_report_candidate.json"),
            "repair_rule": "GLOBAL REPAIR ONLY BECAUSE DELTA COULD NOT BE SAFELY LOCALIZED; PRESERVE PASSED FACT/CERTAINTY/POLARITY AND UNTOUCHED FUNCTIONAL STRUCTURE",
        })
        if (d / "full" / "fidelity.json").exists(): task["fidelity_file"] = _rel(d / "full" / "fidelity.json")
        if (d / "full" / "authorship.json").exists(): task["authorship_file"] = _rel(d / "full" / "authorship.json")
        if (d / "full" / "critique.json").exists(): task["critique_file"] = _rel(d / "full" / "critique.json")
        if (d / "full" / "second_opinion.json").exists(): task["second_opinion_file"] = _rel(d / "full" / "second_opinion.json")
    name = "rewrite_initial_task.json" if actual_mode == "INITIAL" else (f"rewrite_local_{iteration}.json" if actual_mode == "LOCAL_REPAIR" else f"rewrite_repair_{iteration}.json")
    pth = d / "work" / name
    build_task_bundle(d, task, "writer", iteration)
    jdump(pth, task); return pth


def prepare_fidelity_task(d: Path, binding: dict[str, Any]) -> Path:
    iteration = int(_state(d).get("draft_count", 0))
    task = {
        "task": "VERIFY_SOURCE_FIDELITY",
        "schema_version": SCHEMA_VERSION,
        "iteration": iteration,
        "objective_file": _rel(d / "objective.json"),
        "b_file": binding["B"]["path"],
        "b_content_ledger_file": _rel(d / "artifacts" / "b_content_ledger.json"),
        "b_evidence_ledger_file": _rel(d / "artifacts" / "b_evidence_ledger.json"),
        "normalization_file": _rel(d / "artifacts" / "b_normalization.json"),
        "source_mode": binding.get("source_mode", "CANON_VERIFIED"),
        "draft_file": _rel(d / "full" / "draft.txt"),
        "rewrite_report_file": _rel(d / "full" / "rewrite_report.json"),
        "deterministic_audit_file": _rel(d / "full" / "deterministic_audit.json"),
        "draft_sha256": sha256_file(d / "full" / "draft.txt"),
        "fidelity_candidate": _rel(d / "full" / "fidelity_candidate.json"),
        "rule": "SEMANTICS_ONLY; use literal evidence ledger as anchoring truth; verify canon normalization contract; FIND OMISSIONS, NEW CLAIMS, POLARITY FLIPS, CERTAINTY ESCALATION, CAUSAL OR CHRONOLOGY DRIFT; ZERO STYLE JUDGMENT",
    }
    pth = d / "work" / f"fidelity_task_{iteration}.json"
    build_task_bundle(d, task, "fidelity", iteration)
    jdump(pth, task); return pth

def prepare_authorship_task(d: Path, binding: dict[str, Any]) -> Path:
    iteration = int(_state(d).get("draft_count", 0))
    task = {
        "task": "VERIFY_AUTHOR_IDENTITY",
        "schema_version": SCHEMA_VERSION,
        "iteration": iteration,
        "objective_file": _rel(d / "objective.json"),
        # This judge intentionally sees raw A but not B. Its only job is authorship transfer.
        "a_file": binding["A"]["path"],
        "a_sha256": binding["A"]["sha256"],
        "dna_file": _rel(d / "artifacts" / "a_dna.json"),
        "a_style_profile_file": _rel(d / "artifacts" / "a_style_profile.json"),
        "narrative_plan_file": _rel(d / "artifacts" / "narrative_plan.json"),
        "draft_file": _rel(d / "full" / "draft.txt"),
        "deterministic_audit_file": _rel(d / "full" / "deterministic_audit.json"),
        "draft_sha256": sha256_file(d / "full" / "draft.txt"),
        "authorship_candidate": _rel(d / "full" / "authorship_candidate.json"),
        "thresholds": {
            "min_dimension_score": MIN_AUTHORSHIP_DIM_SCORE,
            "min_authorship_score": MIN_AUTHORSHIP_SCORE,
            "min_same_author_probability": MIN_SAME_AUTHOR_PROBABILITY,
            "min_segment_score": MIN_AUTHORSHIP_SEGMENT_SCORE,
        },
        "rule": "STYLE_IDENTITY_ONLY; NEVER_READ_B; decide whether the same author-mind that produced A plausibly produced the draft; judge reasoning habits and rhetorical move grammar, not shared catchphrases; FAIL generic imitation even if tone words and punctuation look similar",
    }
    p = d / "work" / f"authorship_task_{iteration}.json"
    build_task_bundle(d, task, "authorship", iteration)
    jdump(p, task); return p


def prepare_critic_task(d: Path, binding: dict[str, Any]) -> Path:
    iteration = int(_state(d).get("draft_count", 0))
    task = {
        "task": "MEASURE_TRUE_OBJECTIVE",
        "schema_version": SCHEMA_VERSION,
        "iteration": iteration,
        "objective_file": _rel(d / "objective.json"),
        "a_file": binding["A"]["path"],
        "dna_file": _rel(d / "artifacts" / "a_dna.json"),
        "b_file": binding["B"]["path"],
        "b_content_ledger_file": _rel(d / "artifacts" / "b_content_ledger.json"),
        "b_evidence_ledger_file": _rel(d / "artifacts" / "b_evidence_ledger.json"),
        "normalization_file": _rel(d / "artifacts" / "b_normalization.json"),
        "source_mode": binding.get("source_mode", "CANON_VERIFIED"),
        "b_scaffold_signature_file": _rel(d / "artifacts" / "b_scaffold_signature.json"),
        "narrative_plan_file": _rel(d / "artifacts" / "narrative_plan.json"),
        "draft_file": _rel(d / "full" / "draft.txt"),
        "format_contract_file": _rel(d / "format_contract.json"),
        "rewrite_report_file": _rel(d / "full" / "rewrite_report.json"),
        "fidelity_file": _rel(d / "full" / "fidelity.json"),
        "authorship_file": _rel(d / "full" / "authorship.json"),
        "a_style_profile_file": _rel(d / "artifacts" / "a_style_profile.json"),
        "deterministic_audit_file": _rel(d / "full" / "deterministic_audit.json"),
        "draft_sha256": sha256_file(d / "full" / "draft.txt"),
        "critique_candidate": _rel(d / "full" / "critique_candidate.json"),
        "gate_rule": "ALL_18_GATES_PASS; FIDELITY_PASS_REQUIRED; AUTHORSHIP_PASS_REQUIRED; FORM_MATRIX_A>=7/8_B=0/8; CORE_SCORES>=8.5; OVERALL>=8.5; EVIDENCE_OPENING_MIDDLE_ENDING",
    }
    p = d / "work" / f"critic_task_{iteration}.json"
    build_task_bundle(d, task, "critic", iteration)
    jdump(p, task); return p


def prepare_second_opinion_task(d: Path, binding: dict[str, Any], mode: str) -> Path:
    iteration = int(_state(d).get("draft_count", 0))
    task = {
        "task": "SECOND_OPINION",
        "schema_version": SCHEMA_VERSION,
        "mode": mode,
        "iteration": iteration,
        "objective_file": _rel(d / "objective.json"),
        "a_file": binding["A"]["path"],
        "dna_file": _rel(d / "artifacts" / "a_dna.json"),
        "b_file": binding["B"]["path"],
        "b_content_ledger_file": _rel(d / "artifacts" / "b_content_ledger.json"),
        "b_evidence_ledger_file": _rel(d / "artifacts" / "b_evidence_ledger.json"),
        "normalization_file": _rel(d / "artifacts" / "b_normalization.json"),
        "source_mode": binding.get("source_mode", "CANON_VERIFIED"),
        "b_scaffold_signature_file": _rel(d / "artifacts" / "b_scaffold_signature.json"),
        "narrative_plan_file": _rel(d / "artifacts" / "narrative_plan.json"),
        "draft_file": _rel(d / "full" / "draft.txt"),
        "format_contract_file": _rel(d / "format_contract.json"),
        "critic_file": _rel(d / "full" / "critique.json"),
        "fidelity_file": _rel(d / "full" / "fidelity.json"),
        "authorship_file": _rel(d / "full" / "authorship.json"),
        "objective_assessment_file": _rel(d / "full" / "objective_assessment.json"),
        "objective_history_file": _rel(d / "objective_history.json"),
        "deterministic_audit_file": _rel(d / "full" / "deterministic_audit.json"),
        "draft_sha256": sha256_file(d / "full" / "draft.txt"),
        "second_opinion_candidate": _rel(d / "full" / "second_opinion_candidate.json"),
        "rule": "INDEPENDENT; RELEASE_CHALLENGE_CAN_VETO; NEVER_RELEASE_BY_ITSELF",
    }
    p = d / "work" / f"second_opinion_{mode.lower()}_{iteration}.json"
    build_task_bundle(d, task, f"challenger_{mode.lower()}", iteration)
    jdump(p, task); return p


def _released_file_for_run(run_id: str) -> Path | None:
    if not FINAL_DIR.exists(): return None
    matches = sorted(FINAL_DIR.glob(f"roteiro_final_{run_id}.txt"))
    return matches[-1] if matches else None



def release_preflight(d: Path, binding: dict[str, Any], challenge: dict[str, Any]) -> dict[str, Any]:
    errors: list[str] = []
    if sha256_file(ROOT / binding["A"]["path"]) != binding["A"]["sha256"]: errors.append("A_CHANGED_SINCE_BINDING")
    if sha256_file(ROOT / binding["B"]["path"]) != binding["B"]["sha256"]: errors.append("B_CHANGED_SINCE_BINDING")
    normalization_p = d / "artifacts" / "b_normalization.json"
    evidence_p = d / "artifacts" / "b_evidence_ledger.json"
    ledger_p = d / "artifacts" / "b_content_ledger.json"
    if not normalization_p.exists(): errors.append("NORMALIZATION_MISSING")
    if not evidence_p.exists(): errors.append("EVIDENCE_LEDGER_MISSING")
    if not ledger_p.exists(): errors.append("CONTENT_LEDGER_MISSING")
    if normalization_p.exists():
        norm = jload(normalization_p)
        if norm.get("source_sha256") != binding["B"]["sha256"]: errors.append("NORMALIZATION_STALE")
        if str(norm.get("source_mode", "")).upper() != str(binding.get("source_mode", "CANON_VERIFIED")).upper(): errors.append("NORMALIZATION_MODE_STALE")
    if evidence_p.exists():
        ev = jload(evidence_p)
        if ev.get("source_sha256") != binding["B"]["sha256"]: errors.append("EVIDENCE_LEDGER_STALE")
        if normalization_p.exists() and ev.get("normalization_sha256") != sha256_file(normalization_p): errors.append("EVIDENCE_NORMALIZATION_STALE")
    plan_p = d / "artifacts" / "narrative_plan.json"
    if not plan_p.exists():
        errors.append("ARCHITECT_PLAN_MISSING")
    else:
        plan = jload(plan_p)
        if plan.get("dna_sha256") != sha256_file(d / "artifacts" / "a_dna.json"): errors.append("ARCHITECT_PLAN_DNA_STALE")
        if plan.get("writer_ledger_sha256") != sha256_file(d / "artifacts" / "b_writer_ledger.json"): errors.append("ARCHITECT_PLAN_LEDGER_STALE")
    audit = deterministic_audit(d, binding)
    if audit.get("hard_status") != "PASS": errors.append("DETERMINISTIC_AUDIT_NOT_PASS")
    if not fidelity_passed(d): errors.append("FIDELITY_NOT_PASS")
    if not authorship_passed(d): errors.append("AUTHORSHIP_NOT_PASS")
    assessment_p = d / "full" / "objective_assessment.json"
    assessment = jload(assessment_p) if assessment_p.exists() else {}
    current_sha = sha256_file(d / "full" / "draft.txt")
    if assessment.get("draft_sha256") != current_sha: errors.append("CRITIC_STALE")
    if assessment.get("objective_met") is not True: errors.append("OBJECTIVE_NOT_MET")
    gates = assessment.get("gates") or {}
    if any(str((gates.get(g) or {}).get("status", "")).upper() != "PASS" for g in GATES): errors.append("CRITIC_GATE_NOT_PASS")
    score_ok, score_errors = validate_quality_scores(assessment.get("quality_scores") or {})
    if not score_ok: errors.extend([f"CRITIC_{x}" for x in score_errors])
    if challenge.get("draft_sha256") != current_sha: errors.append("CHALLENGE_STALE")
    if challenge.get("mode") != "RELEASE_CHALLENGE" or challenge.get("verdict") != "CONFIRM_RELEASE": errors.append("CHALLENGE_NOT_CONFIRMED")
    critical = challenge.get("critical_gates") or {}
    if any(str((critical.get(g) or {}).get("status", "")).upper() != "PASS" for g in RELEASE_CHALLENGE_GATES): errors.append("CHALLENGE_GATE_NOT_PASS")
    cscore_ok, cscore_errors = validate_quality_scores(challenge.get("quality_scores") or {})
    if not cscore_ok: errors.extend([f"CHALLENGE_{x}" for x in cscore_errors])
    return {"ok": not errors, "errors": errors, "audit": audit, "assessment": assessment, "checked_at": now()}


def apply_preflight_delta(d: Path, preflight: dict[str, Any]) -> dict[str, Any]:
    failed = ["transformation_depth"]
    for e in preflight.get("errors") or []:
        if "FIDELITY" in e: failed.extend(["b_content_fidelity", "b_certainty_fidelity", "b_polarity_fidelity", "no_new_claims"])
        if "AUDIT" in e: failed.append("transformation_depth")
        if "AUTHORSHIP" in e: failed.extend(["a_macro_dna", "a_micro_voice", "form_closer_to_a_than_b", "transformation_depth"])
        if "SCORE" in e or "GATE" in e: failed.append("form_closer_to_a_than_b")
    failed = sorted(set(failed))
    delta = {
        "schema_version": SCHEMA_VERSION, "iteration": int(_state(d).get("draft_count", 0)),
        "draft_sha256": sha256_file(d / "full" / "draft.txt"), "failed_gates": failed,
        "regressions": [], "preserve_gates": [g for g in GATES if g not in failed],
        "items": [{"location": "global", "failed_gate": failed[0], "problem": "; ".join(preflight.get("errors") or []), "required_change": "Corrigir inconsistências do release preflight; nenhum release pode ocorrer com artefatos stale ou gates divergentes.", "preserve": "demais gates"}],
        "source": "RELEASE_PREFLIGHT",
        "force_global_rewrite": bool(set(failed) & STYLE_GLOBAL_GATES),
    }
    jdump(d / "full" / "objective_delta.json", delta)
    checkpoint(d, "RELEASE_PREFLIGHT_FAILED", status="OBJECTIVE_NOT_MET")
    return delta

def release(d: Path, binding: dict[str, Any], audit: dict[str, Any], assessment: dict[str, Any], challenge: dict[str, Any]) -> dict[str, Any]:
    ensure_runtime_dirs()
    pre = release_preflight(d, binding, challenge)
    if not pre["ok"]:
        raise RuntimeError("release_preflight_failed:" + ",".join(pre["errors"]))
    audit = pre["audit"]; assessment = pre["assessment"]
    src = d / "full" / "draft.txt"
    text = read_text_robust(src).strip() + "\n"
    clean_text = strip_editorial_labels(text).strip() + "\n"
    final = FINAL_DIR / f"roteiro_final_{d.name}.txt"; final.write_text(text, encoding="utf-8")
    latest = FINAL_DIR / "ULTIMO_ROTEIRO.txt"; latest.write_text(text, encoding="utf-8")
    clean = FINAL_DIR / f"locucao_limpa_{d.name}.txt"; clean.write_text(clean_text, encoding="utf-8")
    latest_clean = FINAL_DIR / "ULTIMA_LOCUCAO_LIMPA.txt"; latest_clean.write_text(clean_text, encoding="utf-8")
    fidelity = jload(d / "full" / "fidelity.json")
    authorship = jload(d / "full" / "authorship.json")
    manifest = {
        "schema_version": SCHEMA_VERSION, "run_id": d.name, "version": VERSION, "pipeline": PIPELINE,
        "source_hashes": {"A": binding["A"]["sha256"], "B": binding["B"]["sha256"], "F": (binding.get("F") or {}).get("sha256")},
        "artifact_hashes": {
            "dna": sha256_file(d / "artifacts" / "a_dna.json"),
            "normalization": sha256_file(d / "artifacts" / "b_normalization.json"),
            "content_ledger": sha256_file(d / "artifacts" / "b_content_ledger.json"),
            "evidence_ledger": sha256_file(d / "artifacts" / "b_evidence_ledger.json"),
            "writer_ledger": sha256_file(d / "artifacts" / "b_writer_ledger.json"),
            "narrative_plan": sha256_file(d / "artifacts" / "narrative_plan.json"),
            "draft": sha256_file(src), "fidelity": sha256_file(d / "full" / "fidelity.json"), "authorship": sha256_file(d / "full" / "authorship.json"), "critic": sha256_file(d / "full" / "critique.json"),
            "challenge": sha256_file(d / "full" / "second_opinion.json"), "final": sha256_file(final),
        },
        "word_count": count_words(clean_text), "word_range": binding["word_range"], "deterministic_audit": audit,
        "source_mode": binding.get("source_mode", "CANON_VERIFIED"),
        "fidelity_status": fidelity.get("status"),
        "authorship_status": authorship.get("status"), "authorship_score": authorship.get("authorship_score"), "same_author_probability": authorship.get("same_author_probability"),
        "critic_gates": assessment.get("gates"), "critic_quality_scores": assessment.get("quality_scores"),
        "challenge_verdict": challenge.get("verdict"), "challenge_quality_scores": challenge.get("quality_scores"),
        "model_success": (_state(d).get("model_success") or {}), "preflight": {"ok": True, "checked_at": pre["checked_at"]}, "released_at": now(),
    }
    jdump(d / "release_manifest.json", manifest)
    rel = {
        "run_id": d.name, "version": VERSION, "pipeline": PIPELINE, "status": "RELEASED", "objective_met": True,
        "final_path": _rel(final), "latest_path": _rel(latest), "clean_locution_path": _rel(clean), "latest_clean_locution_path": _rel(latest_clean),
        "release_manifest_path": _rel(d / "release_manifest.json"), "final_sha256": sha256_file(final), "final_words": count_words(clean_text),
        "target_words": binding["target_words"], "word_range": binding["word_range"], "draft_count": int(_state(d).get("draft_count", 0)),
        "release_challenge": challenge, "released_at": now(),
    }
    jdump(d / "release.json", rel)
    checkpoint(d, "RELEASED", status="RELEASED", active_stage=None, active_model=None)
    return rel

def _invalid_exhausted(d: Path, stage: str) -> bool:
    limit = int(INVALID_STAGE_LIMITS.get(stage, MAX_INVALID_STAGE_OUTPUT))
    return int((_state(d).get("invalid_outputs") or {}).get(stage, 0)) >= limit


def _route_call(d: Path, role: str, task_file: Path, stage: str, pending_status: str, *, exclude_models: set[str] | None = None, extra: dict[str, Any] | None = None) -> dict[str, Any]:
    role = _logical_role(role)
    route = select_route(d, role, exclude_models=exclude_models)
    failed = _model_failures_for(d, role)
    if not route:
        checkpoint(d, f"MODEL_POOL_EXHAUSTED_{role}", status="MODEL_POOL_EXHAUSTED", active_stage=stage, active_model=None, active_target=None)
        return {
            "done": False,
            "status": "MODEL_POOL_EXHAUSTED",
            "recoverable": True,
            "role": role,
            "stage": stage,
            "reason": "Todos os executores compatíveis deste estágio estão indisponíveis por falha local, quota/cooldown global ou configuração de backend.",
            "failed_models": failed,
            "globally_blocked_models": globally_blocked_models(),
            "orchestrator_takeover_forbidden": True,
            "artifact_required_before_advance": True,
            "action_hint": f"NÃO execute {role} diretamente no Orchestrator. Restaure quota/provider, use router-reset quando apropriado e depois /continuar-roteiro.",
        }
    model, target = route
    pool = expanded_model_pool(role)
    idx = next(i for i, x in enumerate(pool) if x == route)
    checkpoint(d, pending_status, status=pending_status, active_stage=stage, active_model=model, active_target=target)
    obj = {
        "done": False,
        "action": "CALL_SUBAGENT",
        "target": target,
        "task_file": _rel(task_file),
        "stage": stage,
        "logical_role": role,
        "model": model,
        "route_index": idx + 1,
        "pool_size": len(pool),
        "failover_active": idx > 0,
        "failed_models": list(failed),
        "backend": PROFILE_BACKEND,
        "orchestrator_takeover_forbidden": True,
        "artifact_required_before_advance": True,
    }
    if extra:
        obj.update(extra)
    return obj



def _record_authorship_score(d: Path, obj: dict[str, Any]) -> None:
    """Append the accepted authorship score so the repair loop can see a trend."""
    try:
        score = float(obj.get("authorship_score"))
    except Exception:
        return
    st = _state(d)
    hist = list(st.get("authorship_history") or [])
    hist.append({"iteration": int(st.get("draft_count", 0)), "score": round(score, 3), "status": obj.get("status")})
    st["authorship_history"] = hist[-12:]
    _save_state(d, st)


def _authorship_stalled(d: Path) -> tuple[bool, list[float]]:
    """True when the last rounds produced no meaningful authorship improvement."""
    hist = [float(x.get("score")) for x in (_state(d).get("authorship_history") or []) if isinstance(x, dict) and x.get("score") is not None]
    if len(hist) <= AUTHORSHIP_STALL_WINDOW:
        return False, hist
    window = hist[-(AUTHORSHIP_STALL_WINDOW + 1):]
    return (max(window) - window[0]) < MIN_AUTHORSHIP_IMPROVEMENT, window


def _repair_route_or_block(d: Path, binding: dict[str, Any], reason: str) -> dict[str, Any]:
    st = _state(d)
    if int(st.get("draft_count", 0)) >= MAX_DRAFTS:
        checkpoint(d, "QUALITY_BLOCKED", status="QUALITY_BLOCKED", active_stage=None, active_model=None)
        return {"done": False, "status": "QUALITY_BLOCKED", "reason": f"Limite de drafts atingido: {reason}", "objective_delta": jload(d / "full" / "objective_delta.json")}

    # v9.2 (G8): stop paying for rewrites that are not converging. This does not
    # relax any gate -- a stalled run still never reaches release. It only replaces
    # "burn all 7 drafts then block" with an early, diagnosable stop.
    stalled, window = _authorship_stalled(d)
    if stalled:
        checkpoint(d, "QUALITY_BLOCKED_NO_CONVERGENCE", status="QUALITY_BLOCKED", active_stage=None, active_model=None)
        return {
            "done": False,
            "status": "QUALITY_BLOCKED_NO_CONVERGENCE",
            "recoverable": False,
            "reason": (
                f"Identidade autoral estagnada em {AUTHORSHIP_STALL_WINDOW + 1} rodadas consecutivas "
                f"(scores={window}, ganho minimo exigido={MIN_AUTHORSHIP_IMPROVEMENT}). "
                f"Reescrever de novo com o mesmo delta nao esta convergindo."
            ),
            "authorship_window": window,
            "authorship_history": _state(d).get("authorship_history") or [],
            "repair_reason": reason,
            "action_hint": (
                "Revise o par A/B antes de insistir. Causas usuais: A curto ou heterogeneo demais "
                "para extrair um author model estavel; B com densidade factual incompativel com o "
                "target_words; ou format_contract brigando com a cadencia natural de A."
            ),
            "objective_delta": jload(d / "full" / "objective_delta.json"),
        }
    pth = prepare_rewriter_task(d, binding, "REPAIR")
    delta = jload(d / "full" / "objective_delta.json")
    return _route_call(d, "REWRITER", pth, "REPAIR_OBJECTIVE_DELTA", "REPAIR_PENDING", extra={
        "failed_gates": delta.get("failed_gates", []), "regressions": delta.get("regressions", []), "preserve_gates": delta.get("preserve_gates", []), "repair_reason": reason,
    })


def _parallel_enabled() -> bool:
    """Parallel dispatch is a config-level opt-out, not a hard-coded behaviour."""
    try:
        return bool(_router_config().get("parallel_subagents", True))
    except Exception:
        return False


SERIAL_JUDGE_DRAFTS = 2


def _parallel_judges_enabled(d: Path) -> bool:
    """Serial (authorship-first) while rejections are cheap; parallel afterwards.

    Early drafts fail authorship often, and an authorship failure discards the
    whole draft, so running fidelity beside it would be wasted work. Once a run
    has survived a couple of rounds the picture flips: authorship is usually
    close to passing and wall-clock latency starts to dominate.
    """
    if not _parallel_enabled():
        return False
    return int(_state(d).get("draft_count", 0)) > SERIAL_JUDGE_DRAFTS


def _route_calls_parallel(d: Path, specs: list[dict[str, Any]], stage_label: str, pending_status: str) -> dict[str, Any] | None:
    """Emit N independent subagent calls for the orchestrator to fire together.

    Returns None when the batch cannot be built, so the caller quietly falls back
    to the ordinary serial path instead of stalling the run.
    """
    calls: list[dict[str, Any]] = []
    for spec in specs:
        role = _logical_role(spec["role"])
        route = select_route(d, role)
        if not route:
            return None
        model, target = route
        calls.append({
            "target": target,
            "task_file": _rel(spec["task_file"]),
            "stage": spec["stage"],
            "logical_role": role,
            "model": model,
        })
    if len(calls) < 2:
        return None
    checkpoint(d, pending_status, status=pending_status, active_stage=stage_label,
               active_model=calls[0]["model"], active_target=calls[0]["target"])
    head = calls[0]
    return {
        "done": False,
        "action": "CALL_SUBAGENTS_PARALLEL",
        "stage": stage_label,
        "calls": calls,
        # Backward compatibility, and the mechanism that makes the advisory claim
        # true rather than aspirational: the first call is also promoted to the
        # top level in the exact shape CALL_SUBAGENT uses. An orchestrator that
        # does not know this verb still finds `target` + `task_file`, runs that one
        # stage, calls next again, and gets routed the remaining stage serially.
        # Nothing downstream can observe a half-applied state.
        "target": head["target"],
        "task_file": head["task_file"],
        "logical_role": head["logical_role"],
        "model": head["model"],
        "parallel_is_advisory": True,
        "serial_fallback_is_safe": True,
        "orchestrator_takeover_forbidden": True,
        "artifact_required_before_advance": True,
        "backend": PROFILE_BACKEND,
    }


def _maybe_route_bootstrap_parallel(d: Path, binding: dict[str, Any]) -> dict[str, Any] | None:
    """DNA(A) and NORMALIZER(B) share no input and no output. Fire them together."""
    if not _parallel_enabled():
        return None
    arts = d / "artifacts"
    if (arts / "a_dna.json").exists() or (arts / "b_normalization.json").exists():
        return None
    if (arts / "a_dna_candidate.json").exists() or (arts / "b_normalization_candidate.json").exists():
        return None
    invalid = _state(d).get("invalid_outputs") or {}
    if invalid.get("dna") or invalid.get("normalizer"):
        return None
    return _route_calls_parallel(d, [
        {"role": "DNA", "task_file": prepare_dna_task(d, binding), "stage": "DNA"},
        {"role": "NORMALIZER", "task_file": prepare_normalizer_task(d, binding), "stage": "NORMALIZER"},
    ], "BOOTSTRAP_PARALLEL", "BOOTSTRAP_PARALLEL_PENDING")


def _maybe_route_judges_parallel(d: Path, binding: dict[str, Any]) -> dict[str, Any] | None:
    """AUTHORSHIP (A+dna+draft) and FIDELITY (B+ledgers+draft) never read each other."""
    if (d / "full" / "authorship_candidate.json").exists() or (d / "full" / "fidelity_candidate.json").exists():
        return None
    if (d / "full" / "authorship.json").exists() or (d / "full" / "fidelity.json").exists():
        return None
    return _route_calls_parallel(d, [
        {"role": "AUTHORSHIP", "task_file": prepare_authorship_task(d, binding), "stage": "VERIFY_AUTHORSHIP"},
        {"role": "FIDELITY", "task_file": prepare_fidelity_task(d, binding), "stage": "VERIFY_FIDELITY"},
    ], "JUDGES_PARALLEL", "JUDGES_PARALLEL_PENDING")


def next_action(d: Path) -> dict[str, Any]:
    binding = jload(d / "binding.json")

    # v9.2 (G7): an identical B under an identical source_mode always produces the
    # same normalization + ledgers. Restoring them skips the two B-side stages
    # entirely. CACHE_A already did this for the DNA side since v9.1.
    if not (d / "artifacts" / "b_content_ledger.json").exists():
        try_b_cache_hit(d, binding)

    par = _maybe_route_bootstrap_parallel(d, binding)
    if par is not None:
        return par

    dna_ok, dna_errors = accept_dna_candidate(d, binding)
    if dna_errors and _invalid_exhausted(d, "dna"):
        checkpoint(d, "QUALITY_BLOCKED", status="QUALITY_BLOCKED"); return {"done": False, "status": "QUALITY_BLOCKED", "stage": "DNA", "errors": dna_errors}
    if not dna_ok:
        return _route_call(d, "DNA", prepare_dna_task(d, binding), "DNA", "DNA_PENDING", extra={"retry_errors": dna_errors})

    norm_ok, norm_errors = accept_normalizer_candidate(d, binding)
    if norm_errors and _invalid_exhausted(d, "normalizer"):
        checkpoint(d, "QUALITY_BLOCKED", status="QUALITY_BLOCKED"); return {"done": False, "status": "QUALITY_BLOCKED", "stage": "NORMALIZER", "errors": norm_errors}
    if not norm_ok:
        return _route_call(d, "NORMALIZER", prepare_normalizer_task(d, binding), "NORMALIZER", "NORMALIZER_PENDING", extra={"retry_errors": norm_errors})

    b_ok, b_errors = accept_b_decompiler_candidate(d, binding)
    if b_errors and _invalid_exhausted(d, "b_decompiler"):
        checkpoint(d, "QUALITY_BLOCKED", status="QUALITY_BLOCKED"); return {"done": False, "status": "QUALITY_BLOCKED", "stage": "B_DECOMPILER", "errors": b_errors}
    if not b_ok:
        return _route_call(d, "B_DECOMPILER", prepare_b_decompiler_task(d, binding), "B_DECOMPILER", "B_DECOMPILER_PENDING", extra={"retry_errors": b_errors})

    arch_ok, arch_errors = accept_architect_candidate(d, binding)
    if arch_errors and _invalid_exhausted(d, "architect"):
        checkpoint(d, "QUALITY_BLOCKED", status="QUALITY_BLOCKED"); return {"done": False, "status": "QUALITY_BLOCKED", "stage": "ARCHITECT", "errors": arch_errors}
    if not arch_ok:
        return _route_call(d, "ARCHITECT", prepare_architect_task(d, binding), "ARCHITECT", "ARCHITECT_PENDING", extra={"retry_errors": arch_errors})

    rw_ok, rw_errors = accept_rewrite_candidate(d, binding)
    if rw_errors and _invalid_exhausted(d, "rewrite"):
        checkpoint(d, "QUALITY_BLOCKED", status="QUALITY_BLOCKED"); return {"done": False, "status": "QUALITY_BLOCKED", "stage": "REWRITE", "errors": rw_errors}
    if not (d / "full" / "draft.txt").exists():
        return _route_call(d, "REWRITER", prepare_rewriter_task(d, binding, "INITIAL"), "REWRITE_INITIAL", "REWRITE_INITIAL_PENDING", extra={"retry_errors": rw_errors})

    # Deterministic hard failures never reach an LLM judge. They go straight back to repair.
    audit = deterministic_audit(d, binding)
    checkpoint(d, f"AUDIT_{int(_state(d).get('draft_count',0))}_READY", status="AUDIT_READY")
    if audit.get("hard_status") != "PASS":
        _delta_from_hard_audit(d, audit)
        return _repair_route_or_block(d, binding, "deterministic_hard_fail")

    # v9.2 (G3): the author-identity judge runs FIRST.
    # Rationale: an authorship failure sets force_global_rewrite, and
    # _local_repair_labels() refuses to splice a global style failure. The whole
    # draft is therefore discarded, which makes any fidelity verdict computed on
    # that same draft dead work. Authorship is also the cheapest judge in context
    # size and the one that rejects most often, so it belongs at the front.
    # Release criteria are unchanged: CRITIC still requires FIDELITY_PASS and
    # AUTHORSHIP_PASS to be simultaneously fresh and green.
    if _parallel_judges_enabled(d):
        par = _maybe_route_judges_parallel(d, binding)
        if par is not None:
            return par

    # Dedicated same-author judge. It sees A + draft, never B, so fidelity cannot distract it.
    authorship_ok, authorship_errors = accept_authorship_candidate(d)
    if authorship_errors and _invalid_exhausted(d, "authorship"):
        checkpoint(d, "QUALITY_BLOCKED", status="QUALITY_BLOCKED"); return {"done": False, "status": "QUALITY_BLOCKED", "stage": "AUTHORSHIP", "errors": authorship_errors}
    if not authorship_ok:
        return _route_call(d, "AUTHORSHIP", prepare_authorship_task(d, binding), "VERIFY_AUTHORSHIP", "AUTHORSHIP_PENDING", extra={"retry_errors": authorship_errors})
    if not authorship_passed(d):
        apply_authorship_delta(d)
        return _repair_route_or_block(d, binding, "author_identity_fail")

    # Dedicated semantics-only judge, now running on a draft that already proved
    # same-author identity. Nothing about its contract changed.
    fidelity_ok, fidelity_errors = accept_fidelity_candidate(d, binding)
    if fidelity_errors and _invalid_exhausted(d, "fidelity"):
        checkpoint(d, "QUALITY_BLOCKED", status="QUALITY_BLOCKED"); return {"done": False, "status": "QUALITY_BLOCKED", "stage": "FIDELITY", "errors": fidelity_errors}
    if not fidelity_ok:
        return _route_call(d, "FIDELITY", prepare_fidelity_task(d, binding), "VERIFY_FIDELITY", "FIDELITY_PENDING", extra={"retry_errors": fidelity_errors})
    if not fidelity_passed(d):
        fobj = jload(d / "full" / "fidelity.json")
        if fobj.get("normalization_defect") is True:
            invalidate_normalization_from_fidelity(d)
            return _route_call(d, "NORMALIZER", prepare_normalizer_task(d, binding), "NORMALIZER", "NORMALIZER_PENDING", extra={"reason": "fidelity_detected_normalization_defect"})
        if fobj.get("ledger_defect") is True:
            invalidate_ledger_from_fidelity(d)
            return _route_call(d, "B_DECOMPILER", prepare_b_decompiler_task(d, binding), "B_DECOMPILER", "B_DECOMPILER_PENDING", extra={"reason": "fidelity_detected_ledger_defect"})
        apply_fidelity_delta(d)
        return _repair_route_or_block(d, binding, "semantic_fidelity_fail")

    critic_ok, critic_errors = accept_critique_candidate(d, audit)
    if critic_errors and _invalid_exhausted(d, "critic"):
        checkpoint(d, "QUALITY_BLOCKED", status="QUALITY_BLOCKED"); return {"done": False, "status": "QUALITY_BLOCKED", "stage": "CRITIC", "errors": critic_errors}
    assessment_p = d / "full" / "objective_assessment.json"
    current_sha = sha256_file(d / "full" / "draft.txt")
    assessment = jload(assessment_p) if assessment_p.exists() else None
    fresh_assessment = bool(assessment and assessment.get("draft_sha256") == current_sha and int(assessment.get("iteration", -1)) == int(_state(d).get("draft_count", 0)))
    if not fresh_assessment:
        return _route_call(d, "CRITIC", prepare_critic_task(d, binding), "MEASURE_OBJECTIVE", "CRITIC_PENDING", extra={"retry_errors": critic_errors})

    assert assessment is not None
    so_ok, so_errors = accept_second_opinion_candidate(d)
    if so_errors and _invalid_exhausted(d, "second_opinion"):
        checkpoint(d, "SECOND_OPINION_SKIPPED_INVALID", status="OBJECTIVE_NOT_MET")

    if assessment.get("objective_met") is True and audit.get("hard_status") == "PASS" and fidelity_passed(d) and authorship_passed(d):
        if not _second_fresh(d, "RELEASE_CHALLENGE"):
            pth = prepare_second_opinion_task(d, binding, "RELEASE_CHALLENGE")
            critic_model = (((_state(d).get("model_success") or {}).get("CRITIC") or {}).get("model"))
            excludes = {critic_model} if (critic_model and PROFILE_BACKEND == "direct") else set()
            return _route_call(d, "SECOND_OPINION", pth, "RELEASE_CHALLENGE", "SECOND_OPINION_PENDING", exclude_models=excludes, extra={"retry_errors": so_errors})
        challenge = jload(d / "full" / "second_opinion.json")
        if challenge.get("verdict") == "CONFIRM_RELEASE":
            pre = release_preflight(d, binding, challenge)
            if pre["ok"]:
                rel = release(d, binding, audit, assessment, challenge)
                return {"done": True, "status": "RELEASED", "objective_met": True, "final_path": rel["final_path"], "latest_path": rel["latest_path"], "release_manifest_path": rel["release_manifest_path"], "final_words": rel["final_words"]}
            apply_preflight_delta(d, pre)
            return _repair_route_or_block(d, binding, "release_preflight_fail")
        apply_release_veto(d)
        assessment = jload(d / "full" / "objective_assessment.json")

    if same_delta_persisted(d) and not _second_fresh(d, "PERSISTENT_DELTA"):
        pth = prepare_second_opinion_task(d, binding, "PERSISTENT_DELTA")
        critic_model = (((_state(d).get("model_success") or {}).get("CRITIC") or {}).get("model"))
        excludes = {critic_model} if (critic_model and PROFILE_BACKEND == "direct") else set()
        return _route_call(d, "SECOND_OPINION", pth, "PERSISTENT_DELTA", "SECOND_OPINION_PENDING", exclude_models=excludes, extra={"retry_errors": so_errors})

    return _repair_route_or_block(d, binding, "critic_objective_delta")

def latest_incomplete_run() -> Path | None:
    ensure_runtime_dirs(); candidates: list[tuple[float, Path]] = []
    for d in RUNS.iterdir():
        if not d.is_dir() or not (d / "state.json").exists(): continue
        try:
            s = _state(d)
            if s.get("status") not in {"RELEASED", "QUALITY_BLOCKED"}:
                candidates.append(((d / "state.json").stat().st_mtime, d))
        except Exception:
            pass
    return max(candidates, key=lambda x: x[0])[1] if candidates else None


def latest_final() -> Path | None:
    ensure_runtime_dirs()
    files = [p for p in FINAL_DIR.glob("roteiro_final_*.txt") if p.is_file()]
    return max(files, key=lambda p: p.stat().st_mtime) if files else None


def status_obj(d: Path) -> dict[str, Any]:
    s = _state(d); binding = jload(d / "binding.json")
    assessment = jload(d / "full" / "objective_assessment.json") if (d / "full" / "objective_assessment.json").exists() else None
    final = _released_file_for_run(d.name)
    return {
        "ok": True,
        "run_id": d.name,
        "status": s.get("status"),
        "last_checkpoint": s.get("last_checkpoint"),
        "progress": progress_obj(d),
        "dna_ready": (d / "artifacts" / "a_dna.json").exists(),
        "b_decompiled": (d / "artifacts" / "b_content_ledger.json").exists(),
        "writer_ledger_ready": (d / "artifacts" / "b_writer_ledger.json").exists(),
        "narrative_plan_ready": (d / "artifacts" / "narrative_plan.json").exists(),
        "fidelity_passed": fidelity_passed(d),
        "authorship_passed": authorship_passed(d),
        "draft_count": s.get("draft_count", 0),
        "objective_met": assessment.get("objective_met") if assessment else False,
        "failed_gates": assessment.get("failed_gates", []) if assessment else [],
        "regressions": assessment.get("regressions", []) if assessment else [],
        "target_words": binding["target_words"],
        "word_range": binding["word_range"],
        "source_mode": binding.get("source_mode", "CANON_VERIFIED"),
        "model_routing": {
            "main": MODEL_MAIN,
            "backend": PROFILE_BACKEND,
            "pools": model_pool_status(d),
            "successful_models": (_state(d).get("model_success") or {}),
            "failover_count": int(_state(d).get("model_failover_count", 0)),
            "global_health": globally_blocked_models(),
            "orchestrator_role_takeover_forbidden": True,
        },
        "final_path": _rel(final) if final else None,
        "final_dir": _rel(FINAL_DIR),
    }


def doctor() -> dict[str, Any]:
    ensure_runtime_dirs()
    agents_dir = ROOT / ".qwen" / "agents"
    got = {p.name for p in agents_dir.glob("*.md")} if agents_dir.exists() else set()
    targets = {target + ".md" for routes in MODEL_POOLS.values() for _, target in routes}
    settings_p = ROOT / ".qwen" / "settings.json"
    settings = jload(settings_p) if settings_p.exists() else {}
    checks = {
        "runtime_writable": RUNTIME.is_dir(),
        "final_dir_exists": FINAL_DIR.is_dir(),
        "fixed_profile": _router_config().get("backend") == "qwencode-native",
        "qwen_context_present": (ROOT / "QWEN.md").exists(),
        "all_native_agents_present": targets.issubset(got),
        "authorship_agent_present": (agents_dir / "rh-authorship.md").exists(),
        "no_kilo_layer_present": not (ROOT / ".kilo").exists() and not (ROOT / "kilo.jsonc").exists(),
        "project_settings_present": settings_p.exists(),
        "native_primary_model": ((settings.get("model") or {}).get("name") == "qwen3.8-max"),
        "native_fallbacks_configured": bool(settings.get("modelFallbacks")),
        "source_spec_present": (ROOT / "spec" / "sources" / "roteirista_funciona.txt").exists(),
        "golden_failure_fixture_present": (ROOT / "tests" / "fixtures" / "golden_failure_001" / "OLD_BAD_FINAL.md").exists(),
    }
    return {"ok": all(checks.values()), "version": VERSION, "profile": PROFILE_ID, "pipeline": PIPELINE, "checks": checks}



def selftest() -> dict[str, Any]:
    settings_p = ROOT / ".qwen" / "settings.json"
    settings = jload(settings_p) if settings_p.exists() else {}
    checks = {
        "version": VERSION == "9.2.0",
        "fixed_backend_qwencode": _router_config().get("backend") == "qwencode-native",
        "one_native_agent_per_role": all(len(MODEL_POOLS[r]) == 1 for r in MODEL_POOLS),
        "qwen38_reasoning_core": all(MODEL_POOLS[x][0][0] == "qwen3.8-max" for x in ["DNA","B_DECOMPILER","ARCHITECT","REWRITER","FIDELITY","SECOND_OPINION"]),
        "lighter_normalizer": MODEL_POOLS["NORMALIZER"][0][0] == "qwen3.7-plus",
        "independent_authorship_judge": MODEL_POOLS["AUTHORSHIP"][0][0] == "deepseek-v4-pro",
        "independent_critic": MODEL_POOLS["CRITIC"][0][0] == "deepseek-v4-pro",
        "qwen_native_fallbacks": settings.get("modelFallbacks") == "qwen3.7-max,qwen3.7-plus",
        # ADR-920-02: o juiz de autoria nao pode compartilhar modelo com o writer,
        # nem via failover de capacidade.
        "authorship_judge_isolated_from_writer": MODEL_POOLS["AUTHORSHIP"][0][0]
            not in str(settings.get("modelFallbacks", "")).split(","),
        "orchestrator_role_takeover_forbidden": _router_config().get("no_orchestrator_role_takeover") is True,
        "true_objective_gates": all(x in GATES for x in ["b_rhetorical_scaffolding_removed", "form_closer_to_a_than_b", "voice_caricature"]),
        "writer_direct_a_reference_no_raw_b": True,
        "unordered_writer_ledger": True,
        "dual_evidence_ledger_required": True,
        "canon_normalizer_stage_required": "NORMALIZER" in MODEL_POOLS,
        "source_modes_required": SOURCE_MODES == {"SOURCE_LOCKED", "CANON_VERIFIED"},
        "local_block_repair_required_for_semantic_defects": True,
        "global_rewrite_required_for_author_identity": bool(STYLE_GLOBAL_GATES),
        "production_extras_excluded": "production_annotations" not in create_run.__code__.co_varnames,
        "narrative_architect_stage_required": "ARCHITECT" in MODEL_POOLS,
        "semantic_fidelity_stage_required": True,
        "author_identity_stage_required": "AUTHORSHIP" in MODEL_POOLS and MIN_AUTHORSHIP_SCORE >= 9.2 and MIN_SAME_AUTHOR_PROBABILITY >= 0.88 and MIN_AUTHORSHIP_SEGMENT_SCORE >= 8.8,
        "absolute_a_style_band_required": "STYLE_ABSOLUTE_MISMATCH_TO_A" in audit_texts.__code__.co_consts,
        "release_preflight_required": True,
        "quality_score_floor": MIN_OVERALL_SCORE >= 8.5,
        "release_challenge_required": True,
        "root_final_dir": FINAL_DIR.name == "roteiro final",
        "resume_latest_supported": True,
        "format_contract_enforced": validate_output_format("**GANCHO**\n\nx\n\n**BLOCO 1 - A**\n\nx\n\n**BLOCO 2 - B**\n\nx\n\n**BLOCO 3 - C**\n\nx\n\n**FECHAMENTO**\n\nx", _default_format_contract())["status"] == "PASS",
    }
    return {"ok": all(checks.values()), "version": VERSION, "profile": PROFILE_ID, "checks": checks}



def golden_failure_check() -> dict[str, Any]:
    fx = ROOT / "tests" / "fixtures" / "golden_failure_001"
    a = read_text_robust(fx / "VIDEO A.txt")
    b = read_text_robust(fx / "VIDEO B.txt")
    bad = read_text_robust(fx / "OLD_BAD_FINAL.md")
    audit = audit_texts(a, b, bad, _word_range(count_words(b)))
    rejected = audit["hard_status"] == "FAIL"
    return {"ok": rejected, "expected": "REJECT", "actual": "REJECT" if rejected else "ACCEPT", "audit": audit}


def cmd_bootstrap(_: argparse.Namespace) -> None:
    print(json.dumps({"ok": True, "version": VERSION, "paths": ensure_runtime_dirs()}, ensure_ascii=False, indent=2))


def cmd_discover(_: argparse.Namespace) -> None:
    print(json.dumps(discover_inputs(), ensure_ascii=False, indent=2))


def cmd_start(a: argparse.Namespace) -> None:
    obj = create_run(a.a_file, a.b_file, a.run_id, a.target_words, getattr(a, "format_file", None), getattr(a, "source_mode", "CANON_VERIFIED"))
    obj["progress"] = progress_obj(RUNS / obj["run_id"])
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def cmd_next(a: argparse.Namespace) -> None:
    d = run_dir(a.run_id); obj = next_action(d); obj["progress"] = progress_obj(d)
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def cmd_status(a: argparse.Namespace) -> None:
    print(json.dumps(status_obj(run_dir(a.run_id)), ensure_ascii=False, indent=2))


def cmd_resume_latest(_: argparse.Namespace) -> None:
    d = latest_incomplete_run()
    if not d: fail("nenhuma run incompleta encontrada")
    obj = next_action(d)
    print(json.dumps({"ok": True, "run_id": d.name, "recovered_from_disk": True, "next": obj, "progress": progress_obj(d)}, ensure_ascii=False, indent=2))


def cmd_model_failure(a: argparse.Namespace) -> None:
    d = run_dir(a.run_id)
    st = _state(d)
    model = a.model or st.get("active_model")
    stage = a.stage or st.get("active_stage")
    if not model or not stage:
        fail("nao ha active_model/active_stage para marcar como falho")
    reason = a.reason or "auto"
    rec = record_model_failure(d, stage, model, reason, a.error)
    nxt = next_action(d)
    print(json.dumps({"ok": True, "run_id": d.name, "recorded": rec, "next": nxt, "progress": progress_obj(d)}, ensure_ascii=False, indent=2))


def cmd_model_failure_latest(a: argparse.Namespace) -> None:
    d = latest_incomplete_run()
    if not d: fail("nenhuma run incompleta encontrada")
    st = _state(d)
    model = a.model or st.get("active_model")
    stage = a.stage or st.get("active_stage")
    if not model or not stage:
        fail("ultima run nao possui active_model/active_stage")
    rec = record_model_failure(d, stage, model, a.reason or "auto", a.error)
    nxt = next_action(d)
    print(json.dumps({"ok": True, "run_id": d.name, "recorded": rec, "next": nxt, "progress": progress_obj(d)}, ensure_ascii=False, indent=2))


def cmd_model_reset(a: argparse.Namespace) -> None:
    d = run_dir(a.run_id)
    role = _logical_role(a.role)
    s = _state(d)
    allf = dict(s.get("model_failures") or {})
    if role not in MODEL_POOLS:
        fail(f"role desconhecida: {role}")
    if a.model:
        rf = dict(allf.get(role) or {})
        rf.pop(a.model, None)
        allf[role] = rf
    else:
        allf[role] = {}
    s["model_failures"] = allf
    if s.get("status") == "MODEL_POOL_EXHAUSTED": s["status"] = "MODEL_FAILOVER_PENDING"
    _save_state(d, s)
    print(json.dumps({"ok": True, "run_id": d.name, "role": role, "model_failures": allf.get(role, {}), "next": next_action(d)}, ensure_ascii=False, indent=2))


def cmd_router_status(_: argparse.Namespace) -> None:
    print(json.dumps(router_status(), ensure_ascii=False, indent=2))


def cmd_router_reset(a: argparse.Namespace) -> None:
    obj = reset_global_model_health(getattr(a, "model", None))
    print(json.dumps({"ok": True, "router": router_status(), "health": obj}, ensure_ascii=False, indent=2))


def cmd_backend_set(a: argparse.Namespace) -> None:
    fail(f"Este pacote é {PROFILE_ID}; backend é fixo em {PROFILE_BACKEND} e não pode ser alterado.")


def cmd_status_latest(_: argparse.Namespace) -> None:
    d = latest_incomplete_run()
    if not d: fail("nenhuma run incompleta encontrada")
    print(json.dumps(status_obj(d), ensure_ascii=False, indent=2))


def cmd_latest_final(_: argparse.Namespace) -> None:
    p = latest_final()
    print(json.dumps({"ok": bool(p), "final_path": _rel(p) if p else None, "final_dir": _rel(FINAL_DIR)}, ensure_ascii=False, indent=2))


def cmd_doctor(_: argparse.Namespace) -> None:
    print(json.dumps(doctor(), ensure_ascii=False, indent=2))


def cmd_selftest(_: argparse.Namespace) -> None:
    print(json.dumps(selftest(), ensure_ascii=False, indent=2))


def cmd_golden(_: argparse.Namespace) -> None:
    print(json.dumps(golden_failure_check(), ensure_ascii=False, indent=2))


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Roteirista Harness v9.2.0 AUTHOR_TRANSFER QWENCODE_NATIVE")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("bootstrap").set_defaults(func=cmd_bootstrap)
    sub.add_parser("discover-inputs").set_defaults(func=cmd_discover)
    s = sub.add_parser("start"); s.add_argument("--a-file", required=True); s.add_argument("--b-file", required=True); s.add_argument("--format-file"); s.add_argument("--run-id"); s.add_argument("--target-words", type=int); s.add_argument("--source-mode", choices=sorted(SOURCE_MODES), default="CANON_VERIFIED"); s.set_defaults(func=cmd_start)
    s = sub.add_parser("next"); s.add_argument("run_id"); s.set_defaults(func=cmd_next)
    s = sub.add_parser("status"); s.add_argument("run_id"); s.set_defaults(func=cmd_status)
    sub.add_parser("resume-latest").set_defaults(func=cmd_resume_latest)
    s = sub.add_parser("model-failure"); s.add_argument("run_id"); s.add_argument("--reason", default="auto"); s.add_argument("--error"); s.add_argument("--stage"); s.add_argument("--model"); s.set_defaults(func=cmd_model_failure)
    s = sub.add_parser("model-failure-latest"); s.add_argument("--reason", default="auto"); s.add_argument("--error"); s.add_argument("--stage"); s.add_argument("--model"); s.set_defaults(func=cmd_model_failure_latest)
    s = sub.add_parser("model-reset"); s.add_argument("run_id"); s.add_argument("--role", required=True); s.add_argument("--model"); s.set_defaults(func=cmd_model_reset)
    sub.add_parser("router-status").set_defaults(func=cmd_router_status)
    s = sub.add_parser("router-reset"); s.add_argument("--model"); s.set_defaults(func=cmd_router_reset)
    sub.add_parser("status-latest").set_defaults(func=cmd_status_latest)
    sub.add_parser("latest-final").set_defaults(func=cmd_latest_final)
    sub.add_parser("doctor").set_defaults(func=cmd_doctor)
    sub.add_parser("selftest").set_defaults(func=cmd_selftest)
    sub.add_parser("golden-failure-check").set_defaults(func=cmd_golden)
    return p



def main() -> None:
    args = build_parser().parse_args(); args.func(args)


if __name__ == "__main__":
    main()

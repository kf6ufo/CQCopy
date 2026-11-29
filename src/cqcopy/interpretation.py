"""Conservative, deterministic interpretation; no station identity or directory lookup.

All candidates require operator review. Structural plausibility is not allocation
validation, and exact phonetic interpretation does not prove the ASR heard correctly.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, replace
from difflib import SequenceMatcher
from functools import cache

NATO = dict(
    zip(
        "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
        "alpha bravo charlie delta echo foxtrot golf hotel india juliett kilo lima mike "
        "november oscar papa quebec romeo sierra tango uniform victor whiskey "
        "xray yankee zulu".split(),
        strict=True,
    )
)
STANDARD = {word: char for char, word in NATO.items()}
STANDARD.update(alfa="A", juliet="J", whisky="W")
NUMBERS = dict(
    zip("zero one two three four five six seven eight nine".split(), "0123456789", strict=True)
)
NUMBERS["niner"] = "9"
VARIANTS = {
    "america": "A",
    "american": "A",
    "boston": "B",
    "canada": "C",
    "denmark": "D",
    "england": "E",
    "florida": "F",
    "fox": "F",
    "germany": "G",
    "honolulu": "H",
    "italy": "I",
    "japan": "J",
    "kilowatt": "K",
    "london": "L",
    "mexico": "M",
    "nancy": "N",
    "norway": "N",
    "ocean": "O",
    "ontario": "O",
    "oskar": "O",
    "portugal": "P",
    "queen": "Q",
    "radio": "R",
    "sugar": "S",
    "tokyo": "T",
    "union": "U",
    "united": "U",
    "victoria": "V",
    "washington": "W",
    "yokohama": "Y",
    "zanzibar": "Z",
}
AMBIGUOUS = {"oh": "0", "to": "2", "too": "2", "for": "4", "ate": "8", "tree": "3", "fife": "5"}
STOP = set(
    "cq qrz qsl qso rst ssb usb lsb fm am the this is my call sign callsign from de "
    "you your are and roger over into in at on of it can was we be now good thanks "
    "thank yes no all out but with have has had an as or me us so do not".split()
)
BASE = re.compile(r"(?:[A-Z]{1,2}|[0-9][A-Z]{1,2})[0-9]{1,4}[A-Z]{1,5}\Z")
TOKEN = re.compile(r"x[ -]ray|[^\W_]+(?:/[^\W_]+)*|/", re.IGNORECASE)
FUSED_PART = re.compile("|".join(sorted((*STANDARD, *NUMBERS), key=len, reverse=True)) + r"|[0-9]+")


def plausible_callsign(value: str) -> bool:
    """Cover common international and portable forms, without checking allocations."""
    parts = value.upper().split("/")
    if len(parts) > 3 or any(not part for part in parts):
        return False
    bases = [i for i, part in enumerate(parts) if 3 <= len(part) <= 10 and BASE.fullmatch(part)]
    if len(bases) != 1:
        return False
    base_index = bases[0]
    for i, part in enumerate(parts):
        if i == base_index:
            continue
        if i < base_index:
            if not re.fullmatch(r"[A-Z0-9]{1,4}", part) or not re.search("[A-Z]", part):
                return False
        elif part not in {"P", "M", "MM", "AM", "QRP"} and not part.isdigit():
            return False
    return True


@dataclass(frozen=True)
class Mapping:
    token: str
    characters: str
    strategy: str
    matched_word: str | None
    start: int
    end: int


@dataclass(frozen=True)
class Candidate:
    callsign: str
    start: int
    end: int
    mapping: tuple[Mapping, ...]
    evidence: str
    reasons: tuple[str, ...]
    review_required: bool = True


def _normal(value: str) -> str:
    return (
        "".join(
            c for c in unicodedata.normalize("NFKD", value.lower()) if not unicodedata.combining(c)
        )
        .replace("-", "")
        .replace(" ", "")
    )


def _map(match: re.Match, fuzzy: bool) -> Mapping | None:
    token = match.group()
    word = _normal(token)
    value, strategy, matched_word = None, "", None
    if word in STANDARD:
        value, strategy = STANDARD[word], "standard"
    elif word in NUMBERS:
        value, strategy = NUMBERS[word], "number"
    elif word in VARIANTS:
        value, strategy = VARIANTS[word], "variant"
    elif word in AMBIGUOUS:
        value, strategy = AMBIGUOUS[word], "ambiguous"
    elif word in {"/", "slash", "stroke"}:
        value, strategy = "/", "separator"
    elif word in STOP:
        return None
    elif (parts := FUSED_PART.findall(word)) and len(parts) > 1 and "".join(parts) == word:
        # ASR may join 'Delta2' or 'KiloFoxtrot'. Preserve every digit rather
        # than fuzzy-matching the entire token to a word and losing a numeral.
        value = "".join(STANDARD.get(p, NUMBERS.get(p, p)) for p in parts)
        strategy, matched_word = "standard", " ".join(parts)
    elif plausible_callsign(token):
        value, strategy = token.upper(), "compact"
    elif len(word) == 1 and word.isascii() and word.isalnum():
        value, strategy = word.upper(), "letter" if word.isalpha() else "number"
    elif word.isascii() and word.isdigit() and len(word) <= 4:
        value, strategy = word, "number"
    elif re.fullmatch(r"[A-Z0-9]{2,4}", token) and (
        token.isupper() or any(c.isdigit() for c in token)
    ):
        value, strategy = token, "fragment"
    elif fuzzy and len(word) >= 4 and word.isalpha():
        scores = sorted(
            (
                (SequenceMatcher(None, word, name).ratio(), name, char)
                for name, char in STANDARD.items()
            ),
            reverse=True,
        )
        best_score, best_word, best_char = scores[0]
        # Compare against the next *different character*, not alternate spellings.
        runner_up = next(score for score, _, char in scores if char != best_char)
        if best_score >= 0.86 and best_score - runner_up >= 0.07:
            value, strategy, matched_word = best_char, "fuzzy", best_word
    if value is None:
        return None
    return Mapping(token, value, strategy, matched_word, match.start(), match.end())


def _candidate(items: tuple[Mapping, ...], text: str) -> Candidate | None:
    value = "".join(item.characters for item in items)
    if not plausible_callsign(value):
        return None
    standard_count = sum(item.strategy == "standard" for item in items)
    weak = [item for item in items if item.strategy in {"variant", "ambiguous", "fuzzy"}]
    context = text[max(0, items[0].start - 45) : items[0].start].lower()
    explicit = bool(re.search(r"\b(?:cq|qrz|callsign|call sign|this is|de)\b", context))
    if weak and not (standard_count >= 2 or explicit):
        return None
    if sum(item.strategy == "fuzzy" for item in items) > 1:
        return None
    if sum(item.strategy == "ambiguous" for item in items) > 1:
        return None
    reason_names = {
        "variant": "nonstandard phonetic",
        "ambiguous": "ambiguous spoken number",
        "fuzzy": "approximate phonetic match",
        "fragment": "joined text fragments",
        "letter": "spelled letters",
    }
    reasons = tuple(
        sorted({reason_names[item.strategy] for item in items if item.strategy in reason_names})
    )
    return Candidate(
        value, items[0].start, items[-1].end, items, "tentative" if weak else "exact", reasons
    )


def _partition(items: tuple[Mapping, ...], text: str) -> list[Candidate]:
    """Require complete runs; never extract a plausible substring from a bad call."""

    def rank(sequence: tuple[Candidate, ...]) -> tuple:
        # Prefer common short prefixes, while retaining other possible boundaries.
        prefix_lengths = []
        for candidate in sequence:
            base = next(p for p in candidate.callsign.split("/") if BASE.fullmatch(p))
            prefix_lengths.append(re.search(r"[0-9]+[A-Z]+$", base).start())
        return len(sequence), sum(prefix_lengths), tuple(-len(c.callsign) for c in sequence)

    @cache
    def visit(start: int) -> tuple[tuple[Candidate, ...], ...]:
        if start == len(items):
            return ((),)
        choices = []
        for end in range(start + 1, min(len(items), start + 16) + 1):
            candidate = _candidate(items[start:end], text)
            if candidate is not None:
                choices.extend((candidate, *tail) for tail in visit(end))
        return tuple(sorted(choices, key=rank)[:8])

    choices = visit(0)
    if not choices:
        return []
    best = choices[0]
    alternatives = [
        " ".join(c.callsign for c in choice) for choice in choices[1:] if len(choice) == len(best)
    ]
    if alternatives:
        reason = "ambiguous callsign boundary; alternatives: " + " | ".join(alternatives)
        best = tuple(replace(c, evidence="tentative", reasons=(*c.reasons, reason)) for c in best)
    return list(best)


def interpret(text: str, *, fuzzy: bool = True) -> list[Candidate]:
    """Return ordered unique candidates with the original token evidence intact."""
    candidates: list[Candidate] = []
    run: list[Mapping] = []

    def flush() -> None:
        if run:
            candidates.extend(_partition(tuple(run), text))
            run.clear()

    for match in TOKEN.finditer(text):
        if run and re.search(r"[.!?;]", text[run[-1].end : match.start()]):
            flush()
        mapped = _map(match, fuzzy)
        if mapped is None:
            flush()
            continue
        # Retain an explicit compact call even if surrounding prose has short
        # uppercase words that happen to map to letter fragments.
        if mapped.strategy == "compact":
            candidate = _candidate((mapped,), text)
            if candidate:
                candidates.append(candidate)
        run.append(mapped)
        if len(run) > 64:  # Bound pathological transcripts and recursive work.
            flush()
    flush()
    # A reconstructed portable call supersedes the contained compact base.
    candidates = [
        c
        for c in candidates
        if not any(
            other.start <= c.start
            and other.end >= c.end
            and other.callsign != c.callsign
            and c.callsign in other.callsign.split("/")
            for other in candidates
        )
    ]
    unique: dict[str, Candidate] = {}
    for candidate in sorted(candidates, key=lambda c: c.start):
        unique.setdefault(candidate.callsign, candidate)
    return list(unique.values())

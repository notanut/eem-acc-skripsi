"""S3.5 spec section 8: mechanism checks (not endpoints), from fields the loop already writes.

Ground truth comes from the drift catalogue (`apisuite.drift.get_pair`), not the scrub audit (review M5): a note's
`truth` is the error truth that created or last updated it ({"kind": "drift" | "silent_drift", "pair_ids": [...]})."""
from __future__ import annotations

import json
import re
from collections import defaultdict

from ..apisuite.drift import effective, get_pair
from ..apisuite.leakcheck import JSON_KIND, render_items
from .data import UnitData
from .secondary import active_pairs, op_pairs

DRIFT_KINDS = ("drift", "silent_drift")
EEM_CONDITIONS = ("C2", "C3", "C2-OU", "AN", "A2", "A1")
REFLECTION_CONDITIONS = ("C1", "F")
RETRIEVING = ("C1", "C2", "C3", "A1", "A2", "C2-OU", "F", "AN")


def _last(path: str | None) -> str | None:
    if not path:
        return None
    parts = [p for p in re.split(r"[.\[\]]+", path) if p]
    return parts[-1] if parts else None


def _pair(pid: str):
    p = get_pair(pid)
    return effective(p) if p.type == "silent" else p


def kind_words(new_kind: str) -> list[str]:
    """Words a note may use for a catalogue kind: the kind itself, its JSON kind, and the API errors' word for arrays
    ("list", parser.TYPE_WORD) (code review H2)."""
    words = [new_kind]
    j = JSON_KIND.get(new_kind)
    if j and j not in words:
        words.append(j)
    if j == "array":
        words.append("list")
    if new_kind == "int01":                       # a 0/1 integer is often said as "1 or 0" (fixes review L1)
        words += ["0 or 1", "1 or 0", "0/1", "1/0"]
    return words


def truth_tokens(pid: str) -> list[list[str]]:
    """What a note must name for drift pair `pid`: a list of alternatives, each a list of tokens that must all appear.
    rename / sp: the new key name; type: the field and its new kind; enum: any new value; new_required: the new
    field's name; moved: the new operation id."""
    p = _pair(pid)
    if p.type in ("rename", "sp1", "sp2") or p.new_name:
        return [[p.new_name]]
    if p.type == "type":
        # the API's errors and the notes' items state JSON kinds ("qty" -> string), the catalogue a finer kind
        # ("digits"): either names the new type
        return [[_last(p.path), k] for k in kind_words(p.new_kind)]
    if p.type == "enum":
        return [[new] for _, new in p.mapping]
    if p.type == "new_required":
        return [[p.new_field.name if p.new_field else _last(p.path)]]
    if p.type == "moved":
        return [[p.new_op]]
    raise ValueError(f"unknown pair type {p.type} ({pid})")


def _has(text: str, tok: str) -> bool:
    return re.search(r"(?<![A-Za-z0-9_])" + re.escape(str(tok)) + r"(?![A-Za-z0-9_])", text) is not None


LOOSE_GAP = 4          # D209: at most this many words between the field and the kind, in one clause
CLAUSE_END = ".;!?:\u2026"   # clause separators inside the gap (with newlines); ':' too ("field: kind" is strict)
SUBCLAUSE_START = ",;.:!?\u2026\n"   # the negation scan starts after the last of these before the field
NEGATION = re.compile(r"(?<![A-Za-z])(?:not|no|nor|never|longer|cannot|avoid|stop|[A-Za-z]+n['\u2019]t)(?![A-Za-z-])",
                      re.IGNORECASE)                   # "no-auth" is not a negation (review L5)


def _loose_type(text: str, field: str, words: list[str]) -> bool:
    """D209 loose rule: the field, then at most LOOSE_GAP words in the same clause, then the kind ('query must be a
    list', '`query`: list', 'Send public as 1 or 0'). Kind words are case-insensitive ('a JSON Array'). Rejected if a
    negation appears anywhere from the start of the field's sub-clause up to the kind: 'Do not send query as a list',
    'tags (not query) must be a list', "query isn't a list" (fixes review M1). The gap is lazy, so the nearest kind
    counts ('Send amount as a string not decimal' -> string). Stated limits (the pilot check counts the first):
    the field must come first ('Use a list for query' is not matched); a comma opens a new sub-clause, so 'Do not,
    under any circumstances, send query as a list' matches and 'We did not know that query must be a list' does
    not; a field that is also an ordinary word ('public') can match ordinary prose."""
    w = r"[^\s" + re.escape(CLAUSE_END) + r"]+"
    # the field: its first letter in either case ("Query must be a list" opens a sentence; review M2), bounded by
    # anything but word characters (Unicode) and hyphens ("sub-query" is not the field; review L4). No quote prefix
    # here: quotes are not sub-clause starts, so `sub` is unchanged, and a prefix rescans (review M1, backtracking)
    head = re.escape(field)
    if field[:1].isalpha():
        head = "[" + field[0].upper() + field[0].lower() + "]" + re.escape(field[1:])
    f = re.compile(r"(?<![\w-])" + head + r"(?![\w-])")
    # one optional colon after the field: "[ \t]*:?[ \t]*" split runs of spaces many ways (quadratic; review M1)
    tail = re.compile(r"""[`'"*)]*[ \t]*(?::[ \t]*)?((?:""" + w + r"[ \t]+){0," + str(LOOSE_GAP) + r"""}?)[`'"(*]*(?i:(?<![\w-])(?:"""
                      + "|".join(re.escape(x) for x in words) + r"))(?![\w-]|\.\d)")
    for m in f.finditer(text):
        t = tail.match(text, m.end())
        if t is None:
            continue
        sub = max((text.rfind(c, 0, m.start()) for c in SUBCLAUSE_START), default=-1) + 1
        if not NEGATION.search(text[sub:t.end()]):
            return True
    return False


def names_truth(text: str, pid: str, items: list | None = None, loose: bool = False) -> bool:
    """Whether a note's text (or structured items) names drift pair `pid`. A type pair needs the field and its new kind
    together: an item {"kind": "type", key: field, type: kind}, or "field: kind" / "'field' is now kind" in the text
    (code review H2: the field and a kind word anywhere in the note are not enough)."""
    p = _pair(pid)
    if p.type == "type":
        field, words = _last(p.path), kind_words(p.new_kind)
        if any(it.get("kind") == "type" and _last(it.get("key")) == field and it.get("type") in words
               for it in (items or [])):
            return True
        pat = (r"(?<![A-Za-z0-9_])" + re.escape(field) + r"""['"]?\s*(?::|is now|->|=)\s*['"]?(?:"""
               + "|".join(re.escape(w) for w in words) + r")(?![A-Za-z0-9_])")
        if re.search(pat, text) is not None:
            return True
        return loose and _loose_type(text, field, words)
    return any(all(_has(text, t) for t in alt) for alt in truth_tokens(pid))


def note_text(note: dict) -> str:
    """What a note states: its rendered line and items, k_t's expected part and error keys, reflection and (A1) raw
    text; for C1/F the reflection text. k_t's `received` (what the agent SENT) is left out (code review H2)."""
    kt = note.get("kt") or {}
    items = note.get("items") or []
    try:
        rendered = render_items(items) or ""
    except (KeyError, ValueError, TypeError):          # a malformed item: its raw form, never a crash
        rendered = json.dumps(items, ensure_ascii=False)
    parts = [note.get("line") or "", note.get("line_display") or "", rendered,
             str(kt.get("expected") or ""),
             " ".join(map(str, kt.get("error_keys") or [])), note.get("reflection") or "", note.get("text_raw") or "",
             note.get("text") or ""]
    return "\n".join(parts)


def note_names_truth(note: dict, loose: bool = False) -> bool | None:
    """True if the note names every drift pair of its truth; None for a note not caused by drift. `loose` (D209)
    also accepts natural phrasing of a type drift."""
    tr = note.get("truth") or {}
    if tr.get("kind") not in DRIFT_KINDS or not tr.get("pair_ids"):
        return None
    text = note_text(note)
    return all(names_truth(text, pid, note.get("items"), loose) for pid in tr["pair_ids"])


def item_belongs(item: dict, pid: str) -> bool:
    """Whether one "Last working change" item states (part of) drift pair `pid`. Items carry full paths
    ("items[].quantity"), so the last segment is compared (code review H1); a new required field may come out as
    "added" or as "value" (leakcheck case D)."""
    p = _pair(pid)
    k = item.get("kind")
    if p.type in ("rename", "sp1", "sp2") or (p.new_name and p.type not in ("type", "enum")):
        return k == "rename" and _last(item.get("new")) == p.new_name
    if p.type == "type":
        return k == "type" and _last(item.get("key")) == _last(p.path) and item.get("type") in kind_words(p.new_kind)
    if p.type == "enum":
        new = {n for _, n in p.mapping}
        return k in ("value", "remap") and _last(item.get("key")) == _last(p.path) and item.get("value") in new
    if p.type == "new_required":
        name = p.new_field.name if p.new_field else _last(p.path)
        return k in ("added", "value") and _last(item.get("key")) == name
    if p.type == "moved":
        return k == "moved" and item.get("op") == p.new_op
    return False


def _units(units, condition, phases):
    """The same population rule as the secondary analyses: C0-C3 on the complete streams only (review L2)."""
    from .secondary import population
    return population(units, condition, phases)


def repeat_exposure(units: list[UnitData], conditions, phases=("s35-T", "s35-S")) -> dict:
    """Among exposures to a drifted operation after its first exposure in the stream, where the operation was called
    (a `first_call` entry exists), the share whose first call failed with the drift error."""
    out = {}
    for c in conditions:
        fail = n = 0
        for u in _units(units, c, phases):
            if not u.spec:
                continue
            seen: set[str] = set()
            for t in sorted(u.tasks, key=lambda t: t["pos"]):
                drifted = op_pairs(u.spec, t["pos"])
                for op, kind in (t.get("first_call") or {}).items():
                    if op not in drifted:
                        continue
                    if op in seen:
                        n += 1
                        fail += kind in DRIFT_KINDS
                    seen.add(op)
        out[c] = {"repeat_exposures": n, "drift_error_rate": (fail / n) if n else None}
    return out


ALL_KIND_WORDS = ("string", "integer", "number", "boolean", "list", "array", "object", "decimal", "digits", "int01",
                  "array_str", "float", "bool", "int")


def llm_text(note: dict) -> str:
    """The part of a note the LLM wrote (D211): EEM's instruction line (`reflection`), A1's raw text (`text_raw`), or
    C1/F's reflection (`text`). Not the parsed error (k_t) nor the recorded working change (`line`, items)."""
    return "\n".join(x for x in (note.get("reflection"), note.get("text_raw"), note.get("text")) if x)


def contradicts(text: str, pid: str) -> bool:
    """D211: the LLM's text gives a type pair's field a different kind ("public is a boolean" when it is now an
    integer). Only type pairs; uses the loose rule with the other kind words."""
    p = _pair(pid)
    if p.type != "type":
        return False
    own = {w.lower() for w in kind_words(p.new_kind)}
    others = [w for w in ALL_KIND_WORDS if w not in own]
    return _loose_type(text, _last(p.path), others)


def _stage(e: dict) -> str | None:
    """D211: before the outcome update, split by whether the snapshot already carries an earlier outcome line (a
    merge keeps the items of earlier closes, memory.py); after the update (close). `mark` and `recheck` events (a
    later success pruning a note marked as possibly outdated) count in no stage."""
    ev = e.get("event")
    if ev == "close":
        return "after_update"
    if ev in ("create", "merge"):
        return "before_with_outcome" if e.get("line") or e.get("items") else "before_no_outcome"
    return None


def note_correctness(units: list[UnitData], conditions, phases=("s35-T", "s35-S")) -> dict:
    """Share of drift-caused notes that name their ground truth, per stage (D211):
    `before_no_outcome` (create/merge, no outcome line yet), `before_with_outcome` (create/merge already carrying an
    earlier outcome line), `before_update` (the two together), `after_update` (close) and `final` (final notes).
    Per stage: `names_truth` / `names_truth_loose` on the note as shown (its parsed error, recorded working change
    and the LLM's line); `llm_line_strict` / `llm_line_loose` on the LLM's own text only; `contradictions`, notes whose
    LLM text gives the truth's field another kind. C1/F are scored on their reflection only (it is all they have), so
    their whole-note and line-only rates coincide and they compare with EEM's line-only rate. C1/F's final state has
    no `truth`; it is taken from their create events by id (code review L2)."""
    out = {}
    for c in conditions:
        acc = defaultdict(lambda: defaultdict(int))
        for u in _units(units, c, phases):
            created = {e.get("id"): e.get("truth") for e in u.raw.get("note_events", []) if e.get("event") == "create"}
            items = [( _stage(e), e) for e in u.raw.get("note_events", [])]
            for nt in u.raw.get("final_notes", []):
                if "truth" not in nt and nt.get("id") in created:
                    nt = {**nt, "truth": created[nt["id"]]}
                items.append(("final", nt))
            for stage, e in items:
                if stage is None:
                    continue
                v = note_names_truth(e)
                if v is None:
                    continue
                pids = (e.get("truth") or {}).get("pair_ids", [])
                lt = llm_text(e)
                stages = (stage, "before_update") if stage.startswith("before_") else (stage,)
                for st in stages:
                    a = acc[st]
                    a["n"] += 1
                    a["whole"] += v
                    a["whole_loose"] += note_names_truth(e, loose=True)
                    a["line"] += all(names_truth(lt, pid) for pid in pids)
                    a["line_loose"] += all(names_truth(lt, pid, loose=True) for pid in pids)
                    a["contra"] += any(contradicts(lt, pid) for pid in pids)
        out[c] = {"kind": "reflection" if c in REFLECTION_CONDITIONS else "note",
                  **{k: {"n": a["n"], "names_truth": a["whole"] / a["n"], "names_truth_loose": a["whole_loose"] / a["n"],
                         "llm_line_strict": a["line"] / a["n"], "llm_line_loose": a["line_loose"] / a["n"],
                         "contradictions": a["contra"]}
                     for k, a in sorted(acc.items())}}
    return out


def note_precision(units: list[UnitData], conditions=("C2", "C3", "AN", "A2"), phases=("s35-T", "s35-S")) -> dict:
    """Share of the items in final notes' "Last working change" lines that are correct (D204, both reported):
    - headline `precision_op`: the item belongs to any drift pair active on the note's operation at the stream's last
      task (an operation can carry two pairs, and a note's truth lists only the one that created it);
    - `precision_own_truth`: the item belongs to a pair of the note's own truth."""
    out = {}
    for c in conditions:
        own = op_level = tot = 0
        for u in _units(units, c, phases):
            last = max((t["pos"] for t in u.tasks), default=0)
            active = [pid for pid in (active_pairs(u.spec, last) if u.spec else [])]
            for nt in u.raw.get("final_notes", []):
                tr = nt.get("truth") or {}
                if tr.get("kind") not in DRIFT_KINDS:
                    continue
                on_op = [pid for pid in active if pid.partition(":")[0] == nt.get("suite_op")]
                for it in nt.get("items", []):
                    tot += 1
                    own += any(item_belongs(it, pid) for pid in tr.get("pair_ids", []))
                    op_level += any(item_belongs(it, pid) for pid in (on_op or tr.get("pair_ids", [])))
        out[c] = {"items": tot, "precision_op": (op_level / tot) if tot else None,
                  "precision_own_truth": (own / tot) if tot else None}
    return out


def c1_duplicate_crowding(units: list[UnitData], phases=("s35-T", "s35-S"), condition: str = "C1") -> dict:
    """Design section 7 (code review M1): how often duplicate reflections fill C1's top-k. Per retrieval with at
    least two notes: whether two retrieved reflections have identical text, and the share of slots taken by
    duplicates (slots beyond the first copy of each text)."""
    with_dup = n = 0
    dup_share = []
    for u in _units(units, condition, phases):
        text = {e.get("id"): e.get("text") for e in u.raw.get("note_events", []) if e.get("event") == "create"}
        for s in u.raw.get("steps", []):
            ids = s.get("retrieved") or []
            if len(ids) < 2:
                continue
            texts = [text.get(i) for i in ids]
            n += 1
            extra = len(texts) - len(set(texts))
            with_dup += extra > 0
            dup_share.append(extra / len(texts))
    return {"retrievals": n, "share_with_duplicates": (with_dup / n) if n else None,
            "mean_duplicate_slot_share": (sum(dup_share) / n) if n else None}


def retrieval_recall(units: list[UnitData], conditions=RETRIEVING, phases=("s35-T", "s35-S")) -> dict:
    """When an operation with an existing note is called (`notes_on_op` non-empty), the share of calls whose retrieved
    notes (`retrieved`, same step) include one of them; `visible` is checked as the denominator (every note on the
    operation must have been visible). F: "among the last k"; AN shows every note."""
    out = {}
    for c in conditions:
        hit = n = invisible = 0
        for u in _units(units, c, phases):
            for s in u.raw.get("steps", []):
                on = s.get("notes_on_op") or []
                if not on or "k" not in s:
                    continue
                vis = {v[0] if isinstance(v, (list, tuple)) else v for v in (s.get("visible") or [])}
                pre = [i for i in on if i in vis]          # notes that existed (were visible) when retrieval ran
                invisible += len(on) - len(pre)
                if not pre:
                    continue
                n += 1
                hit += any(i in set(s.get("retrieved") or []) for i in pre)
        out[c] = {"calls": n, "recall": (hit / n) if n else None, "notes_not_yet_visible": invisible,
                  "meaning": "among the last k" if c == "F" else ("all shown" if c == "AN" else "top-k retrieval")}
    return out

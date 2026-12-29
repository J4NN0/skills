#!/usr/bin/env python3
"""Validate a whiteboard model (JSON) and render it into the HTML template.

Usage: build.py MODEL.json OUT.html [--template PATH]
Exits non-zero and lists every problem if the model is invalid.
Prints warnings, which do not stop the build, for things worth a second look.
"""
import argparse
import html
import json
import re
import sys
from pathlib import Path

STATUS_KEYS = {"agreed", "proposed", "open", "gap"}
INSTRUMENTS = {"code", "table", "state", "compare", "note", "switch"}
NODE_KINDS = {None, "external", "zone", "problem"}
ID_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_-]*$")
# Must match the geometry constants in template.html (const G=...).
COL_W, ROW_H, NODE_W, NODE_H, X0, Y0 = 250, 180, 160, 64, 20, 90
# Estimated average character widths in px.
LABEL_CHAR_W, TAG_CHAR_W = 7, 7.2
MAX_BOXES = 7
KNOWN = {
    "top": {"title", "problem", "thesis", "illustrative", "items", "views", "scenarios", "sources",
            "sourcesLabel", "statusLabels", "start", "startStep"},
    "item": {"label", "what", "why", "addresses", "tag", "kind", "status", "details", "src", "contains", "opens"},
    "view": {"id", "track", "name", "intro", "caption", "nodes", "edges", "groups", "board", "show"},
    "node": {"id", "col", "row", "span", "kind"},
    "edge": {"id", "from", "to", "label", "back", "dashed", "link"},
    "group": {"id", "members"},
    "scenario": {"id", "name", "view", "track", "intro", "example", "open", "steps"},
    "step": {"title", "focus", "text", "show", "status", "details", "hand", "whatif"},
    "whatif": {"label", "to", "step"},
    "source": {"who", "text"},
    "row": {"cells", "state", "tag"},
    "stateitem": {"k", "from", "to", "tone"},
    "side": {"title", "text", "tone"},
    "option": {"label", "text", "show"},
}
INSTRUMENT_KEYS = {"code": {"text"}, "table": {"cols", "rows"}, "state": {"items"}, "compare": {"sides"},
                   "note": {"text"}, "switch": {"label", "options"}}
INSTRUMENT_FIELDS = {"code": ["text"], "table": ["cols", "rows"], "state": ["items"],
                     "compare": ["sides"], "note": ["text"], "switch": ["label", "options"]}


def box(n):
    sp = n.get("span", 1)
    return (X0 + n["col"] * COL_W, Y0 + n["row"] * ROW_H, sp * NODE_W + (sp - 1) * (COL_W - NODE_W), NODE_H)


def segments(e, B):
    """Approximate the straight segments the renderer draws for a node-to-node edge."""
    ax, ay, aw, ah = B[e["from"]]
    bx, by, bw, bh = B[e["to"]]
    acx, acy, bcx, bcy = ax + aw / 2, ay + ah / 2, bx + bw / 2, by + bh / 2
    if e.get("back"):
        return []
    if abs(acy - bcy) < 1:
        return [((ax + aw if bcx > acx else ax), acy, (bx if bcx > acx else bx + bw), acy)]
    if abs(acx - bcx) < 1:
        return [(acx, (ay + ah if bcy > acy else ay), acx, (by if bcy > acy else by + bh))]
    sx = ax + aw if bcx > acx else ax
    ty = by + bh if bcy < acy else by
    return [(sx, acy, bcx, acy), (bcx, acy, bcx, ty)]


def crosses(seg, b):
    x1, y1, x2, y2 = seg
    bx, by, bw, bh = b
    if y1 == y2:
        return by < y1 < by + bh and max(min(x1, x2), bx) < min(max(x1, x2), bx + bw)
    return bx < x1 < bx + bw and max(min(y1, y2), by) < min(max(y1, y2), by + bh)


def overlap(a, b):
    """True if two rectangles (x1, y1, x2, y2) overlap."""
    return a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]


def rect(b):
    return (b[0], b[1], b[0] + b[2], b[1] + b[3])


def same_line(s, t):
    """True if two segments run on top of each other for more than a few pixels."""
    if s[1] == s[3] == t[1] == t[3]:
        i = 0
    elif s[0] == s[2] == t[0] == t[2]:
        i = 1
    else:
        return False
    return min(max(s[i], s[i + 2]), max(t[i], t[i + 2])) - max(min(s[i], s[i + 2]), min(t[i], t[i + 2])) > 8


def back_curve(e, B):
    """Points on the curve that the renderer draws for a 'back' edge."""
    ax, ay, aw, _ = B[e["from"]]
    bx, by, bw, _ = B[e["to"]]
    sx, tx, top = ax + aw * 0.3, bx + bw * 0.7, min(ay, by) - 58
    pts = []
    for i in range(2, 39):
        t = i / 40
        u = 1 - t
        pts.append((u**3 * sx + 3 * u * u * t * sx + 3 * u * t * t * tx + t**3 * tx,
                    u**3 * ay + 3 * u * u * t * top + 3 * u * t * t * top + t**3 * (by - 3)))
    return pts


def label_rect(e, B):
    """Estimated rectangle of an arrow's label. Mirrors route() in template.html."""
    labels = [e["label"]] if isinstance(e.get("label"), str) else e.get("label", [])
    if not any(labels):
        return None
    w, extra = max(len(x) for x in labels) * LABEL_CHAR_W, (len(labels) - 1) * 16
    ax, ay, aw, ah = B[e["from"]]
    bx, by, bw, bh = B[e["to"]]
    if e.get("back"):
        cx, last = (ax + aw * 0.3 + bx + bw * 0.7) / 2, min(ay, by) - 50
        return (cx - w / 2, last - extra - 11, cx + w / 2, last + 4)
    seg = segments(e, B)
    x1, y1, x2, y2 = seg[0]
    if len(seg) == 2:
        cx, first = (x1 + x2) / 2, y1 + 20
        return (cx - w / 2, first - 11, cx + w / 2, first + extra + 4)
    if y1 == y2:
        cx, last = (x1 + x2) / 2, y1 - 9
        return (cx - w / 2, last - extra - 11, cx + w / 2, last + 4)
    first = (y1 + y2) / 2 - 4
    return (x1 + 10, first - 11, x1 + 10 + w, first + extra + 4)


# ---- type checks: run first, so later checks can rely on the shapes ----
STR, INT, BOOL = "string", "integer", "true/false"
STRS = ("list", STR)
LABEL = "string or list of strings"
STATUS = ("map", STR)
TONES = {"good", "bad", "neutral"}
ROW_STATES = {"new", "changed", "rejected", "muted"}
SHAPES = {
    "top": {"title": STR, "problem": STR, "thesis": STR, "illustrative": STR, "sourcesLabel": STR,
            "statusLabels": STATUS, "start": STR, "startStep": INT, "items": ("map", "item"),
            "views": ("list", "view"), "scenarios": ("list", "scenario"), "sources": ("map", "source")},
    "source": {"who": STR, "text": STR},
    "item": {"label": STR, "what": STR, "why": STR, "addresses": STR, "tag": STR, "kind": STR,
             "status": STATUS, "details": STRS, "src": STRS, "contains": STRS, "opens": STR},
    "view": {"id": STR, "track": STR, "name": STR, "intro": STR, "caption": STR, "board": BOOL,
             "nodes": ("list", "node"), "edges": ("list", "edge"), "groups": ("list", "group"),
             "show": ("list", "inst")},
    "node": {"id": STR, "col": INT, "row": INT, "span": INT, "kind": STR},
    "edge": {"id": STR, "from": STR, "to": STR, "label": LABEL, "back": BOOL, "dashed": BOOL, "link": BOOL},
    "group": {"id": STR, "members": STRS},
    "scenario": {"id": STR, "name": STR, "view": STR, "track": STR, "intro": STR, "example": BOOL,
                 "open": BOOL, "steps": ("list", "step")},
    "step": {"title": STR, "focus": STRS, "text": STR, "show": ("list", "inst"), "status": STATUS,
             "details": STRS, "hand": STR, "whatif": ("list", "whatif")},
    "whatif": {"label": STR, "to": STR, "step": INT},
    "inst": {"type": STR, "caption": STR, "example": BOOL, "text": STR, "cols": STRS, "rows": ("list", "row"),
             "items": ("list", "stateitem"), "sides": ("list", "side"), "label": STR, "options": ("list", "option")},
    "row": {"cells": STRS, "state": STR, "tag": STR},
    "stateitem": {"k": STR, "from": STR, "to": STR, "tone": STR},
    "side": {"title": STR, "text": STR, "tone": STR},
    "option": {"label": STR, "text": STR, "show": ("list", "inst")},
}
ENUMS = {("row", "state"): ROW_STATES, ("stateitem", "tone"): TONES, ("side", "tone"): TONES}


def check_value(v, spec, where, err):
    if spec == STR:
        ok = isinstance(v, str)
    elif spec == INT:
        ok = isinstance(v, int) and not isinstance(v, bool)
    elif spec == BOOL:
        ok = isinstance(v, bool)
    elif spec == LABEL:
        ok = isinstance(v, str) or (isinstance(v, list) and all(isinstance(x, str) for x in v))
    elif isinstance(spec, tuple):
        kind, inner = spec
        if kind == "list" and isinstance(v, list):
            for i, x in enumerate(v):
                check_value(x, inner, f"{where}[{i}]", err)
            return
        if kind == "map" and isinstance(v, dict):
            for k, x in v.items():
                check_value(x, inner, f"{where}.{k}", err)
            return
        ok = False
        spec = f"{kind} of {inner}"
    else:  # a named object shape
        if not isinstance(v, dict):
            err(f"{where}: expected an object")
            return
        for k, x in v.items():
            if k in SHAPES[spec]:
                check_value(x, SHAPES[spec][k], f"{where}.{k}", err)
                allowed = ENUMS.get((spec, k))
                if allowed and isinstance(x, str) and x not in allowed:
                    err(f"{where}.{k}: '{x}' is not one of {sorted(allowed)}")
        return
    if not ok:
        err(f"{where}: expected {spec}, got {type(v).__name__}")


def check_types(m):
    errs = []
    check_value(m, "top", "model", errs.append)
    return errs


# ---- label fit: mirrors wrap() in template.html ----
def wrap(text, width, px):
    mx = max(8, (width - 16) // px)
    if len(text) <= mx:
        return [text]
    mid = len(text) / 2
    best = -1
    for i, c in enumerate(text):
        if c == " " and (best < 0 or abs(i - mid) < abs(best - mid)):
            best = i
    return [text] if best < 0 else [text[:best], text[best + 1:]]


def fits(text, width, px):
    mx = max(8, (width - 16) // px)
    return all(len(line) <= mx for line in wrap(text, width, px))


def unknown(obj, kind, where, err, known=None):
    if not isinstance(obj, dict):
        err(f"{where}: expected an object, got {type(obj).__name__}")
        return
    extra = set(obj) - (known if known is not None else KNOWN[kind])
    if extra:
        err(f"{where}: unknown field(s) {sorted(extra)} (misspelled?)")


def validate(m, warnings=None):
    """Return the list of errors. Append warnings to `warnings` if it is given."""
    warn = (warnings if warnings is not None else []).append
    errs = check_types(m)
    if errs:
        return errs
    err = errs.append
    unknown(m, "top", "model", err)
    for sid, s in m.get("sources", {}).items():
        if not ID_RE.match(sid):
            err(f"source id '{sid}': use letters, digits, '_' or '-', starting with a letter")
        unknown(s, "source", f"source '{sid}'", err)
    items = m.get("items", {})
    sources = m.get("sources", {})
    for k in ("title", "items", "views"):
        if k not in m:
            err(f"missing top-level '{k}'")
    if not m.get("views"):
        err("at least one view is required")

    for iid, it in items.items():
        if not ID_RE.match(iid):
            err(f"item id '{iid}': use letters, digits, '_' or '-', starting with a letter")
        unknown(it, "item", f"item '{iid}'", err)
        if not it.get("label"):
            err(f"item '{iid}': missing label")
        if not it.get("what"):
            err(f"item '{iid}': missing 'what'")
        for s in it.get("src", []):
            if s not in sources:
                err(f"item '{iid}': source '{s}' not in sources")
        bad = set(it.get("status", {})) - STATUS_KEYS
        if bad:
            err(f"item '{iid}': unknown status keys {sorted(bad)}")
        for c in it.get("contains", []):
            if c not in items:
                err(f"item '{iid}': contains unknown item '{c}'")

    bad = set(m.get("statusLabels", {})) - STATUS_KEYS
    if bad:
        err(f"statusLabels: unknown status keys {sorted(bad)}")
    all_views = {v.get("id") for v in m.get("views", [])}
    for iid, it in items.items():
        if "opens" in it and it["opens"] not in all_views:
            err(f"item '{iid}': opens unknown view '{it['opens']}'")

    view_ids = set()
    view_members = {}
    for v in m.get("views", []):
        vid = v.get("id")
        unknown(v, "view", f"view '{vid}'", err)
        if not vid or vid in view_ids:
            err(f"view id missing or duplicated: {vid!r}")
        view_ids.add(vid)
        for k in ("track", "name", "nodes", "edges"):
            if k not in v:
                err(f"view '{vid}': missing '{k}'")
        if "nodes" in v and not v["nodes"]:
            err(f"view '{vid}': needs at least one node")
        boxes = sum(n.get("kind") != "problem" for n in v.get("nodes", []))
        if boxes > MAX_BOXES:
            warn(f"view '{vid}' has {boxes} boxes; about {MAX_BOXES} is the most a reader takes in at once. "
                 "Move the inside of one box to its own view")
        check_instruments(v.get("show", []), f"view '{vid}'", err)
        nids, cells = set(), {}
        for n in v.get("nodes", []):
            nid = n.get("id")
            unknown(n, "node", f"view '{vid}' node '{nid}'", err)
            if nid not in items:
                err(f"view '{vid}': node '{nid}' has no entry in items")
            if nid in nids:
                err(f"view '{vid}': duplicate node '{nid}'")
            nids.add(nid)
            if not isinstance(n.get("col"), int) or not isinstance(n.get("row"), int):
                err(f"view '{vid}': node '{nid}' needs integer col and row")
                continue
            if n["col"] < 0 or n["row"] < 0:
                err(f"view '{vid}': node '{nid}' needs col and row of 0 or more")
            if nid in items and not fits(items[nid]["label"], box(dict(n, span=n.get("span", 1) if n.get("span", 1) >= 1 else 1))[2], 10):
                err(f"view '{vid}': label of node '{nid}' does not fit in its box (at most two lines of about "
                    f"{(box(dict(n, span=max(1, n.get('span', 1))))[2] - 16) // 10} characters, split at one space); shorten it or widen the box with span")
            tag = items.get(nid, {}).get("tag", "")
            tag_max = int((box(dict(n, span=max(1, n.get("span", 1))))[2] - 12) // TAG_CHAR_W)
            if n.get("kind") not in ("zone", "problem") and len(tag) > tag_max:
                err(f"view '{vid}': tag of node '{nid}' has {len(tag)} characters and its box has room for {tag_max}; shorten it")
            if not isinstance(n.get("span", 1), int) or n.get("span", 1) < 1:
                err(f"view '{vid}': node '{nid}' span must be a positive integer")
                n = dict(n, span=1)
            if n.get("kind") not in NODE_KINDS:
                err(f"view '{vid}': node '{nid}' has unknown kind {n.get('kind')!r}")
            for c in range(n["col"], n["col"] + n.get("span", 1)):
                if (c, n["row"]) in cells:
                    err(f"view '{vid}': nodes '{cells[(c, n['row'])]}' and '{nid}' overlap at col {c}, row {n['row']}")
                cells[(c, n["row"])] = nid
        eids = set()
        for e in v.get("edges", []):
            eid = e.get("id")
            unknown(e, "edge", f"view '{vid}' edge '{eid}'", err)
            if not eid:
                err(f"view '{vid}': every edge needs an 'id', link edges too")
            elif not ID_RE.match(eid):
                err(f"view '{vid}': edge id '{eid}': use letters, digits, '_' or '-', starting with a letter")
            labels = [e["label"]] if isinstance(e.get("label"), str) else e.get("label", [])
            if e.get("back") and len(labels) > 2:
                err(f"view '{vid}': edge '{eid}': a 'back' label can have at most two lines")
            nodes_by_id = {n.get("id"): n for n in v.get("nodes", [])}
            fa, ta = nodes_by_id.get(e.get("from")), nodes_by_id.get(e.get("to"))
            if (fa and ta and not e.get("back") and fa.get("row") == ta.get("row")
                    and isinstance(fa.get("col"), int) and isinstance(ta.get("col"), int)):
                left, right = sorted((fa, ta), key=lambda n: n["col"])
                if right["col"] - (left["col"] + left.get("span", 1)) == 0 and any(len(x) > 10 for x in labels):
                    err(f"view '{vid}': edge '{eid}': between neighboring columns each label line must be 10 characters or fewer; split it into lines")
            if len(labels) > 3:
                err(f"view '{vid}': edge '{eid}': use at most three label lines")
            if eid and eid in eids:
                err(f"view '{vid}': duplicate edge '{eid}'")
            eids.add(eid)
            if not e.get("link") and eid not in items:
                err(f"view '{vid}': edge '{eid}' has no entry in items (only link edges may skip it)")
            if e.get("from") not in nids:
                err(f"view '{vid}': edge '{eid}' starts at unknown node '{e.get('from')}'")
            to = e.get("to")
            target_edge = next((x for x in v["edges"] if x.get("id") == to), None) if e.get("link") else None
            if to not in nids and target_edge is None:
                err(f"view '{vid}': edge '{eid}' ends at unknown node '{to}'")
            if target_edge is not None and (target_edge.get("link") or target_edge.get("to") not in nids):
                err(f"view '{vid}': link edge '{eid}' must point to an edge between two nodes, not to another link")
        for g in v.get("groups", []):
            unknown(g, "group", f"view '{vid}' group '{g.get('id')}'", err)
            if g.get("id") not in items:
                err(f"view '{vid}': group '{g.get('id')}' has no entry in items")
            if not g.get("members"):
                err(f"view '{vid}': group '{g.get('id')}' needs a non-empty 'members' list")
            for mbr in g.get("members", []):
                if mbr not in nids:
                    err(f"view '{vid}': group '{g.get('id')}' member '{mbr}' is not a node in this view")
        B = {n["id"]: box(dict(n, span=n.get("span", 1) if isinstance(n.get("span", 1), int) and n.get("span", 1) >= 1 else 1))
             for n in v.get("nodes", []) if isinstance(n.get("col"), int) and isinstance(n.get("row"), int)}
        back_pairs = set()
        lines, labels_at = [], []
        for e in v.get("edges", []):
            if e.get("from") not in B or e.get("to") not in B:
                continue
            if e.get("back"):
                pair = frozenset((e["from"], e["to"]))
                if pair in back_pairs:
                    err(f"view '{vid}': two 'back' edges between the same nodes would draw on top of each other")
                back_pairs.add(pair)
            if e["from"] == e["to"]:
                err(f"view '{vid}': edge '{e['id']}' starts and ends at the same node; describe that in the item's text")
                continue
            segs = segments(e, B)
            for other, osegs in lines:
                # Arrows may split from one start or merge into one end. Any other shared line is unreadable.
                if (other["from"] == e["from"]) == (other["to"] == e["to"]) and any(same_line(s, t) for s in segs for t in osegs):
                    err(f"view '{vid}': edges '{other['id']}' and '{e['id']}' would draw on top of each other; "
                        "on one row, set 'back' on the reply; otherwise combine them into one arrow or move a node")
            lines.append((e, segs))
            if e.get("back"):
                for nid, b in B.items():
                    if any(b[0] < x < b[0] + b[2] and b[1] < y < b[1] + b[3] for x, y in back_curve(e, B)):
                        err(f"view '{vid}': the curve of back edge '{e['id']}' would pass through node '{nid}'; "
                            "put both ends of a 'back' edge on the same row")
            r = label_rect(e, B)
            if r:
                for nid, b in B.items():
                    if overlap(r, rect(b)):
                        err(f"view '{vid}': label of edge '{e['id']}' would cover node '{nid}'; shorten it or split it into lines")
                for oid, o in labels_at:
                    if overlap(r, o):
                        err(f"view '{vid}': labels of edges '{oid}' and '{e['id']}' would overlap; shorten one or move a node")
                labels_at.append((e["id"], r))
            hit = {nid for seg in segs for nid, b in B.items()
                   if nid not in (e["from"], e["to"]) and crosses(seg, b)}
            for nid in sorted(hit):
                err(f"view '{vid}': edge '{e['id']}' would pass through node '{nid}'; move one of them "
                    "(an elbow runs along the start node's row first, then along the end node's column)")
        for lid, r in labels_at:
            for o, osegs in lines:
                if o["id"] != lid and any(overlap(r, (min(s[0], s[2]) - 1, min(s[1], s[3]) - 1, max(s[0], s[2]) + 1,
                                                      max(s[1], s[3]) + 1)) for s in osegs):
                    warn(f"view '{vid}': arrow '{o['id']}' may run through the label of edge '{lid}'; check the rendered map")
        # group bands are the bounding box of their members, padded by 14px
        bands = {}
        for g in v.get("groups", []):
            bs = [B[x] for x in g.get("members", []) if x in B]
            if not bs:
                continue
            bx, by = min(b[0] for b in bs) - 14, min(b[1] for b in bs) - 14
            bx2, by2 = max(b[0] + b[2] for b in bs) + 14, max(b[1] + b[3] for b in bs) + 14
            bands[g["id"]] = (bx, by, bx2, by2)
            for nid, b in B.items():
                if nid not in g["members"] and b[0] < bx2 and b[0] + b[2] > bx and b[1] < by2 and b[1] + b[3] > by:
                    err(f"view '{vid}': group '{g['id']}' is drawn as a box around its members, and that box also "
                        f"covers node '{nid}'; place the members of a group in one block of cells")
            lab = items.get(g["id"], {}).get("label", "")
            if not fits(lab.upper(), bx2 - bx, 10.5):
                err(f"view '{vid}': group label '{lab}' is too long for its band; shorten it")
        ids = list(bands)
        for i, a in enumerate(ids):
            for b_ in ids[i + 1:]:
                A, Bb = bands[a], bands[b_]
                if A[0] < Bb[2] and A[2] > Bb[0] and A[1] < Bb[3] + 40 and A[3] + 40 > Bb[1]:
                    err(f"view '{vid}': groups '{a}' and '{b_}' overlap or their labels collide; leave a free row or column between them")
        view_members[vid] = nids | eids | {g.get("id") for g in v.get("groups", [])}

    scen_list = [s.get("id") for s in m.get("scenarios", [])]
    scen_ids = set(scen_list)
    for sid in scen_ids:
        if scen_list.count(sid) > 1:
            err(f"scenario id '{sid}' is used more than once")
        if sid in view_ids:
            err(f"scenario id '{sid}' clashes with a view id")
        if not isinstance(sid, str) or not ID_RE.match(sid):
            err(f"scenario id {sid!r}: use letters, digits, '_' or '-', starting with a letter")
    for vid in view_ids:
        if not isinstance(vid, str) or not ID_RE.match(vid):
            err(f"view id {vid!r}: use letters, digits, '_' or '-', starting with a letter")
    for s in m.get("scenarios", []):
        sid = s.get("id")
        unknown(s, "scenario", f"scenario '{sid}'", err)
        if s.get("view") not in view_ids:
            err(f"scenario '{sid}': unknown view '{s.get('view')}'")
            continue
        members = view_members[s["view"]]
        if not s.get("steps"):
            err(f"scenario '{sid}': no steps")
        for i, st in enumerate(s.get("steps", []), 1):
            where = f"scenario '{sid}' step {i}"
            unknown(st, "step", where, err)
            if not st.get("title"):
                err(f"{where}: missing title")
            for f in st.get("focus", []):
                if f not in members:
                    err(f"{where}: focus '{f}' is not a node, edge or group in view '{s['view']}'")
            bad = set(st.get("status", {})) - STATUS_KEYS
            if bad:
                err(f"{where}: unknown status keys {sorted(bad)}")
            for w in st.get("whatif", []):
                unknown(w, "whatif", where + " what-if", err)
                if w.get("to") not in scen_ids:
                    err(f"{where}: what-if points to unknown scenario '{w.get('to')}'")
                else:
                    target = next(x for x in m["scenarios"] if x["id"] == w["to"])
                    if not 0 <= w.get("step", 0) < len(target.get("steps", [])):
                        err(f"{where}: what-if step {w.get('step')} is past the end of '{w['to']}'")
            check_instruments(st.get("show", []), where, err)
    shown = set().union(*view_members.values()) if view_members else set()
    for iid in items:
        if iid not in shown:
            warn(f"item '{iid}' is not drawn in any view, so readers can only reach it through a list")
    if m.get("start") and m["start"] not in view_ids | scen_ids:
        err(f"start '{m['start']}' is not a view or scenario id")
    if "startStep" in m:
        sc = next((x for x in m.get("scenarios", []) if x.get("id") == m.get("start")), None)
        if sc is None or not isinstance(m["startStep"], int) or not 0 <= m["startStep"] < len(sc.get("steps", [])):
            err("startStep needs 'start' to be a scenario and must be a valid zero-based step index")
    return errs


def check_instruments(show, where, err):
    for x in show:
        t = x.get("type")
        if t not in INSTRUMENTS:
            err(f"{where}: unknown visual type {t!r}")
            continue
        unknown(x, "", f"{where}: '{t}' visual", err, INSTRUMENT_KEYS[t] | {"type", "caption", "example"})
        for f in INSTRUMENT_FIELDS[t]:
            if not x.get(f):
                err(f"{where}: '{t}' visual needs '{f}'")
        if t == "compare":
            for sd in x.get("sides", []):
                unknown(sd, "side", where + " compare side", err)
                if not sd.get("title") or not sd.get("text"):
                    err(f"{where}: each compare side needs title and text")
        if t == "state":
            for it in x.get("items", []):
                unknown(it, "stateitem", where + " state item", err)
                if "k" not in it or "to" not in it:
                    err(f"{where}: each state item needs 'k' and 'to'")
        elif t == "table":
            n = len(x.get("cols", []))
            for r in x.get("rows", []):
                unknown(r, "row", where + " table row", err)
                if len(r.get("cells", [])) != n:
                    err(f"{where}: table row {r.get('cells')} has {len(r.get('cells', []))} cells, expected {n}")
        elif t == "switch":
            if not x.get("options"):
                err(f"{where}: switch without options")
            for o in x.get("options", []):
                unknown(o, "option", where + " switch option", err)
                if not o.get("label"):
                    err(f"{where}: switch option without label")
                check_instruments(o.get("show", []), where + " (switch)", err)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("out")
    ap.add_argument("--template", default=str(Path(__file__).resolve().parent.parent / "assets" / "template.html"))
    a = ap.parse_args()
    m = json.loads(Path(a.model).read_text(encoding="utf-8"))
    warnings = []
    errs = validate(m, warnings)
    for w in warnings:
        print(f"Warning: {w}", file=sys.stderr)
    if errs:
        print(f"Model has {len(errs)} problem(s):", file=sys.stderr)
        for e in errs:
            print(f"  - {e}", file=sys.stderr)
        sys.exit(1)
    tpl = Path(a.template).read_text(encoding="utf-8")
    # Escape every "<": text such as "</script>" or "<!-- <script>" would otherwise break the page.
    data = json.dumps(m, ensure_ascii=False).replace("<", "\\u003c")
    parts = {"__TITLE__": html.escape(m["title"]), "__MODEL__": data,
             "__SEARCH__": html.escape(" ".join(["Interactive whiteboard page with maps of boxes and arrows.", m["title"] + ".",
                                                m.get("problem", ""), m.get("thesis", "")]).strip()[:590])}
    out = re.sub("__TITLE__|__SEARCH__|__MODEL__", lambda x: parts[x.group(0)], tpl, count=3)
    Path(a.out).write_text(out, encoding="utf-8")
    print(f"Wrote {a.out}")


if __name__ == "__main__":
    main()

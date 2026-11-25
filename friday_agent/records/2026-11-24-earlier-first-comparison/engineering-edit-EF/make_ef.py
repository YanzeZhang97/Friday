"""Agent B (operator), 2026-11-24, HOST SIDE: the engineering variant "earlier-candidates-first" of what actor session 0025 handed over
(the frozen round 18), for the four-case comparison before a round 19 is chosen (PROJECT.md D66; the user's instruction of
2026-11-24: "Earlier-candidates-first checks the eligible earlier placements in their original order under one predefined shortlist
rule, then falls back to Round 18 regeneration if needed"; "Please do not open a new actor session").

usage: make_ef.py SRC_ACTOR_OUT DST_ACTOR_OUT TIER
  TIER 0: the registered policy: the earlier placements of the actual pre-pickup state only.
  TIER 1: the supplementary arm, reported apart: after those, the placements generated for the same bottle in hypothetical later
          states of the same searches (kept as a separate tier), before the fallback.

Everything of the hand-over is copied to the byte, except three files of the shared package:
  package/bottle_relocation.py   the code below is APPENDED after its last line; no line above it is changed
  package/skill_model.json       two function names (the candidates of relocate_bottle and of place_held_bottle) and one declared
                                 parameter of place_held_bottle (`earlier_rank`)
  package/package.json           the names of the appended functions; a note
  package/README.md              one section appended
The two tasks' programs, declarations, monitors and monitor specifications, and the actor's four records, are not touched.
Prints what was edited as JSON. No model is called.
"""
import hashlib
import json
import shutil
import sys
from pathlib import Path

src, dst, tier = Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3])
assert tier in (0, 1)
if dst.exists():
    sys.exit(f"{dst} exists")
shutil.copytree(src, dst)

CODE = '''

# ---------------------------------------------------------------- ENGINEERING EF (operator, 2026-11-24, framework 0.27.0; not written by an actor)
# The comparison before round 19 (the user's instruction of 2026-11-24, PROJECT.md D66): "Earlier-candidates-first checks the eligible
# earlier placements in their original order under one predefined shortlist rule, then falls back to Round 18 regeneration if needed."
# Nothing above this line is changed. Two entry points, named by the skill model in place of relocate_candidates and held_candidates:
#   relocate_candidates_remembered   relocate_candidates as it is, and a memory of what it returned (STATE["ef_memory"]): for each call
#                                    the observation's number, whether the facts were the observed ones (the actual state) or a
#                                    predicted later state of a sequence under search, and the placements it listed, in its order
#   held_candidates_earlier_first    with a bottle in the hand: the earlier placements of that bottle from the LAST call on the actual
#                                    state that listed it (the actual pre-pickup state), in their original order, less the places this
#                                    episode's record shows as failed (the original destination among them); at most EF_SHORTLIST_MAX;
#                                    each is checked with the skill's own required conditions on the facts of now (in_hand, place_clear,
#                                    place_observed with the held bottle's cells left out, reachable by the solver), in that order, and
#                                    the FIRST for which all hold is offered, alone. When none holds: held_candidates of round 18,
#                                    unchanged. The motions are asked of the checking planner by held_execute, as in round 18.
# EF_HYPOTHETICAL_TIER (False in the registered policy): when True, after the placements of the actual state, the placements listed for
# the same bottle on predicted later states are checked the same way, as a tier of their own, before the fallback.
EF_SHORTLIST_MAX = 6
EF_HYPOTHETICAL_TIER = __TIER__
EF_SAME_ORIGIN = 0.02
EF_SAME_PLACE = 0.015


def relocate_candidates_remembered(facts, limit, history):
    out = relocate_candidates(facts, limit, history)
    try:
        listed = []
        for c in out:
            if item_of(c, "rejected") is not None:
                continue
            listed.append([float(par(c, "x")), float(par(c, "y")), float(par(c, "place_x")), float(par(c, "place_y")), str(par(c, "place_class"))])
        if len(listed) > 0:
            # the facts are a predicted later state when a relocation of the sequence was predicted before this call (`moved` predicted),
            # or when the hand holds a bottle now (a relocation is then offered only after a predicted set-down). Reads no fact that
            # relocate_candidates did not read
            actual = STATE.get("holding_bottle") is None
            if actual:
                try:
                    if facts.source("moved") == "predicted":
                        actual = False
                except Exception:
                    actual = True
            memory = item_of(STATE, "ef_memory", [])
            memory.append({"obs": STATE["observations"], "actual": actual, "listed": listed})
            STATE["ef_memory"] = memory[-60:]
    except Exception as error:
        STATE["ef_memory_error"] = str(error)[:200]
    return out


def ef_failed_places(history):
    # the places this episode's own record shows as failed for a set-down: relocations that went wrong (place_failures: the original
    # destination), set-downs from the hand that went wrong (the planner's history of place_held_bottle), and held_execute's own list
    out = []
    for p in place_failures(history):
        out.append([float(p[0]), float(p[1])])
    for item in past(history, "place_held_bottle"):
        if not item["bad"] or item["params"] is None:
            continue
        try:
            out.append([float(item["params"]["place_x"]), float(item["params"]["place_y"])])
        except Exception:
            continue
    for p in item_of(STATE, "held_failed_places", []):
        try:
            out.append([float(p[0]), float(p[1])])
        except Exception:
            continue
    return out


def ef_earlier_places(origin):
    # (tier 1, tier 2, the observation of tier 1): the placements remembered for the bottle taken at `origin`. Tier 1: the last call on
    # the actual state that listed the bottle, in its order (the original ranking; each [x, y, class, rank in that call's list]). Tier
    # 2: every placement listed for it on a predicted later state, in the order of the calls and then of their lists, less tier 1
    memory = item_of(STATE, "ef_memory", [])
    first = []
    obs = None
    for entry in memory:
        if not entry["actual"]:
            continue
        mine = []
        k = 0
        for row in entry["listed"]:
            if horizontal((row[0], row[1]), origin) <= EF_SAME_ORIGIN and not near_any((row[2], row[3]), mine, EF_SAME_PLACE):
                mine.append([row[2], row[3], row[4], k])
            k = k + 1
        if len(mine) > 0:
            first = mine
            obs = entry["obs"]
    second = []
    for entry in memory:
        if entry["actual"]:
            continue
        k = 0
        for row in entry["listed"]:
            if (horizontal((row[0], row[1]), origin) <= EF_SAME_ORIGIN and not near_any((row[2], row[3]), first, EF_SAME_PLACE)
                    and not near_any((row[2], row[3]), second, EF_SAME_PLACE)):
                second.append([row[2], row[3], row[4], k])
            k = k + 1
    return first, second, obs


def ef_check(facts, hb, b, spec, frame, failed, place):
    # one earlier placement on the facts of now: (binding or None, why not). The checks are the skill's own, in the order of its model
    px = float(place[0])
    py = float(place[1])
    hand = hb["hand"]
    ev = place_eval(frame, px, py)
    why = place_verdict(ev, spec)
    if why is not None:
        return None, "place_observed: " + str(why)[:160]
    where = {"x": px, "y": py, "surface_z": item_of(spec, "surface_z")}
    sdz = surface_dz_of(b, where)
    cls, n_seed, ctext = place_class(ev, px, py, b, spec, failed)
    lift, blockers = carry_plan(facts, (hand[0], hand[1]), (px, py), hb["bottom"], sdz)
    zc = max(hand[2], hb["z_meas"] + max(BOTTLE_CARRY_LIFT, float(lift)))
    carry = round(horizontal((hand[0], hand[1]), (px, py)), 4)
    binding = {
        "roles": {"bottle": {"fact": "held", "origin": rounded(hb["origin"])}, "place": {"surface": str(item_of(spec, "surface", "table")), "x": px, "y": py, "class": cls}},
        "parameters": {"x": round(hb["origin"][0], 4), "y": round(hb["origin"][1], 4), "top": round(hb["top"], 4), "bottom": round(hb["bottom"], 4),
                       "place_x": round(px, 4), "place_y": round(py, 4), "surface_dz": round(float(sdz), 4),
                       "yaw": hb["yaw"], "lift": round(float(lift), 4), "grip_dz": round(hb["above"], 4), "in_hand": True,
                       "place_class": cls, "gap_cell": ev["gap_cell"], "gap_bottle": ev["gap_disk"], "inset": ev["inset"],
                       "support": ev["support"], "unknown_ring": ev["unknown_ring"], "carry": carry},
    }
    for name, check in (("in_hand", held_in_hand), ("place_clear", relocate_place_clear), ("place_observed", held_place_observed), ("reachable", held_reachable)):
        said = None
        try:
            said = check(facts, binding)
        except Exception as error:
            return None, name + ": raised " + str(error)[:120]
        if item_of(said, "status") != "holds":
            return None, name + " " + str(item_of(said, "status")) + ": " + str(item_of(said, "evidence"))[:160]
    binding["cost_steps"] = int(round(HELD_COST_BASE + 400.0 * carry))
    binding["zc"] = round(zc, 4)
    binding["ctext"] = ctext
    return binding, None


def held_candidates_earlier_first(facts, limit, history):
    STATE["held_none"] = None
    STATE["ef_last"] = None
    if facts_say_released(facts):
        return []
    hb = held_bottle_now()
    if hb is None:
        return held_candidates(facts, limit, history)
    told = {"obs": STATE["observations"], "origin": rounded(hb["origin"]), "tier": None, "reached": None, "checked": [], "fallback": None}
    turned = []
    offered = None
    try:
        first, second, obs = ef_earlier_places(hb["origin"])
        failed = ef_failed_places(history)
        told["earlier"] = [rounded((p[0], p[1])) for p in first]
        told["earlier_obs"] = obs
        told["failed_places"] = rounded_list(failed)
        tiers = [["actual", first]]
        if EF_HYPOTHETICAL_TIER:
            tiers.append(["hypothetical", second])
            told["hypothetical"] = [rounded((p[0], p[1])) for p in second]
        hand = hb["hand"]
        b = {"x": hb["origin"][0], "y": hb["origin"][1], "top": hb["top"], "bottom": hb["bottom"], "standing": True, "held_at": [hand[0], hand[1]]}
        spec = task_place_spec(facts, b)
        frame = None
        if spec is not None:
            frame, info = place_frame(facts, b, spec)
        if frame is None:
            told["fallback"] = "no frame or no place region: no earlier placement can be checked"
        else:
            for tier in tiers:
                eligible = []
                for p in tier[1]:
                    if near_any((p[0], p[1]), failed, EF_SAME_PLACE):
                        told["checked"].append([tier[0], rounded((p[0], p[1])), "skipped: this episode's record shows a set-down at this place failed"])
                        continue
                    eligible.append(p)
                eligible = eligible[:EF_SHORTLIST_MAX]
                n = 0
                for p in eligible:
                    n = n + 1
                    binding, why = ef_check(facts, hb, b, spec, frame, failed, p)
                    if binding is None:
                        told["checked"].append([tier[0], rounded((p[0], p[1])), why])
                        turned.append({"roles": {"bottle": {"fact": "held", "origin": rounded(hb["origin"])}, "place": {"surface": str(item_of(spec, "surface", "table")), "x": p[0], "y": p[1]}},
                                       "parameters": {"x": round(hb["origin"][0], 4), "y": round(hb["origin"][1], 4), "place_x": round(float(p[0]), 4), "place_y": round(float(p[1]), 4), "in_hand": True},
                                       "rejected": ("earlier placement " + str(n) + " of " + str(len(eligible)) + " eligible (" + tier[0] + " state, rank " + str(p[3]) + " in its list): " + str(why))[:300]})
                        continue
                    told["tier"] = tier[0]
                    told["reached"] = n
                    told["eligible"] = len(eligible)
                    told["checked"].append([tier[0], rounded((p[0], p[1])), "holds"])
                    zc = binding.pop("zc")
                    ctext = binding.pop("ctext")
                    binding["parameters"]["earlier_rank"] = n
                    binding["evidence"] = ("EARLIER PLACEMENT " + str(n) + " of " + str(len(eligible)) + " eligible (" + tier[0] + " state, observation " + str(obs) + ", rank " + str(p[3])
                                           + " in its list); " + str(len(told["checked"]) - 1) + " checked or skipped before it; bottle in the hand (taken at " + str(rounded(hb["origin"]))
                                           + ", hand at " + str(rounded(hand)) + "); place " + str([p[0], p[1]]) + " class " + str(binding["parameters"]["place_class"]) + " (" + str(ctext)[:120]
                                           + "); carry " + str(binding["parameters"]["carry"]) + " m at z " + str(zc))
                    offered = binding
                    break
                if offered is not None:
                    break
            if offered is None:
                told["fallback"] = "no eligible earlier placement holds on the facts of now"
    except Exception as error:
        offered = None
        told["fallback"] = "the check of the earlier placements raised " + str(error)[:160]
    STATE["ef_last"] = told
    STATE["ef_calls"] = (item_of(STATE, "ef_calls", []) + [told])[-8:]
    note("earlier_first " + str(told)[:1200])
    if offered is not None:
        STATE["held_pool"] = {"hand": rounded(hb["hand"]), "origin": rounded(hb["origin"]), "offered": [[offered["parameters"]["place_x"], offered["parameters"]["place_y"]]],
                              "turned": [[c[1], c[2]] for c in told["checked"] if c[2] != "holds"][:6], "failed_places": told.get("failed_places", [])}
        return [offered] + turned[:REJECT_LOG + 6]
    return held_candidates(facts, limit, history) + turned[:REJECT_LOG + 6]
'''.replace("__TIER__", "True" if tier == 1 else "False")

edits = {}
module = dst / "package" / "bottle_relocation.py"
before = module.read_text(encoding="utf-8")
assert before.endswith("\n")
module.write_text(before.rstrip("\n") + "\n" + CODE, encoding="utf-8")
edits["package/bottle_relocation.py"] = {"appended_lines": CODE.count("\n"), "lines_before": before.count("\n"), "changed_above": 0}

model_path = dst / "package" / "skill_model.json"
text = model_path.read_text(encoding="utf-8")
for old, new in (('"candidates": "relocate_candidates"', '"candidates": "relocate_candidates_remembered"'),
                 ('"candidates": "held_candidates"', '"candidates": "held_candidates_earlier_first"')):
    assert text.count(old) == 1, old
    text = text.replace(old, new)
old = '"carry": "horizontal distance (m) from the hand to the place"'
assert text.count(old) == 1
text = text.replace(old, old + ',\n    "earlier_rank": "ENGINEERING EF (operator, 2026-11-24): set only when the place is an earlier placement of this bottle that is offered again: its number among the eligible earlier placements, in their original order; absent on a place of the regeneration"')
json.loads(text)
model_path.write_text(text, encoding="utf-8")
edits["package/skill_model.json"] = ["relocate_bottle.candidates: relocate_candidates -> relocate_candidates_remembered",
                                     "place_held_bottle.candidates: held_candidates -> held_candidates_earlier_first",
                                     "place_held_bottle.parameters: + earlier_rank"]

manifest_path = dst / "package" / "package.json"
manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
added = ["relocate_candidates_remembered", "ef_failed_places", "ef_earlier_places", "ef_check", "held_candidates_earlier_first"]
for entry in manifest["files"]:
    if entry["path"] == "bottle_relocation.py":
        entry["functions"] = list(entry["functions"]) + added
manifest["notes"] = (str(manifest.get("notes", "")) + " ENGINEERING EF (operator, 2026-11-24, not written by an actor; the comparison before round 19): two entry points appended, "
                     "relocate_candidates_remembered and held_candidates_earlier_first (README, last section); tier of predicted states " + ("on" if tier == 1 else "off") + ".")
manifest_path.write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
edits["package/package.json"] = {"functions_added": added}

readme = dst / "package" / "README.md"
readme.write_text(readme.read_text(encoding="utf-8").rstrip("\n") + '''

## Engineering edit EF (operator, 2026-11-24; framework 0.27.0; not written by an actor)

For the comparison before round 19 the operator appended two entry points to `bottle_relocation.py`; no line above them is changed.
`relocate_candidates_remembered` is `relocate_candidates` with a memory of what it returned (the observation's number, whether the
facts were the observed ones or a predicted later state, the placements in their order). `held_candidates_earlier_first` offers,
for a bottle in the hand, the first of that bottle's earlier placements (the last call on the observed state that listed it, in its
order, less the places this episode's record shows as failed, at most 6) for which the skill's own required conditions hold on the
facts of now, and is `held_candidates` as handed over by session 0025 when none does. The tier of placements from predicted later
states is ''' + ("ON in this package (the supplementary arm)" if tier == 1 else "OFF in this package (the registered policy)") + '''.
''', encoding="utf-8")
edits["package/README.md"] = "one section appended"

digests = {}
for path in sorted(dst.rglob("*")):
    if path.is_file():
        rel = str(path.relative_to(dst))
        same = (src / rel).exists() and (src / rel).read_bytes() == path.read_bytes()
        digests[rel] = {"sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "identical_to_the_source": same}
print(json.dumps({"tier": tier, "edits": edits, "files": digests, "changed_files": sorted(k for k, v in digests.items() if not v["identical_to_the_source"])}, indent=1))

"""Agent A (operator), 2026-11-19: verification V5 of round 13 (contracts), read from the sources by their syntax trees.
Registered: 'by the syntax trees, the functions that send control steps in the shared relocation (the grasp with its
gate, the carry, the set-down, the handling of a cancel) and the two monitors are unchanged, or every change is listed
and read; the binding the first search chooses carries every parameter the execution reads; the declaration still names
the conditions, effects, checks and cancel reasons of round 12, or every removal is listed'.

usage: v5_contracts.py EARLIER_ACTOR_OUT REVISED_ACTOR_OUT [--show NAME ...]
  prints, for the shared package, each task's program and each task's monitor: the functions that are identical,
  changed, new and removed; which of them send a control step (directly, or through a function they call); the
  statements at the top level that differ; for the declarations: what is removed, added and changed, skill by skill.
  --show NAME: the unified difference of the named functions (to read a change)."""
import ast, difflib, json, sys
from pathlib import Path

CONTROL = {'close_gripper', 'execute_trajectory', 'go_home', 'move_synchronized', 'move_to_joints', 'move_to_pose', 'open_gripper', 'set_gripper', 'set_grippers', 'step'}
PERCEPTION = {'segment_text', 'segment_points', 'localize_object', 'generate_grasps'}
SOLVER = {'solve_ik', 'plan_motion', 'plan_synchronized_motion'}


def functions(path):
    source = Path(path).read_text(encoding='utf-8')
    tree = ast.parse(source)
    found, other = {}, []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            found[node.name] = node
        else:
            other.append(node)
    return source, found, other


def calls(node):
    """(the names a function calls, the names it mentions): a call `x.step(...)` or `step(...)` is a call of `step`; a
    variable that happens to be named like a tool is only a mention."""
    called, mentioned = set(), set()
    for sub in ast.walk(node):
        if isinstance(sub, ast.Call):
            f = sub.func
            called.add(f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else None)
        elif isinstance(sub, ast.Name):
            mentioned.add(sub.id)
    called.discard(None)
    return called, mentioned


def reaching(found, targets, extra=frozenset()):
    """The functions that call one of `targets` themselves, or call or hand on a function of `found` (or of `extra`)
    that does."""
    direct = {name: calls(node) for name, node in found.items()}
    hit = {name for name, (called, mentioned) in direct.items() if called & set(targets) or (called | mentioned) & set(extra)}
    grew = True
    while grew:
        grew = False
        for name, (called, mentioned) in direct.items():
            if name not in hit and (called | mentioned) & hit:
                hit.add(name); grew = True
    return hit


def loops(node):
    """Every loop of a function: (line, kind, what bounds it as written)."""
    out = []
    for sub in ast.walk(node):
        if isinstance(sub, ast.For):
            out.append((sub.lineno, 'for', ast.unparse(sub.iter)[:90]))
        elif isinstance(sub, ast.While):
            out.append((sub.lineno, 'while', ast.unparse(sub.test)[:90]))
        elif isinstance(sub, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            out.append((sub.lineno, 'comprehension', '; '.join(ast.unparse(g.iter)[:60] for g in sub.generators)))
    return sorted(out)


def compare(earlier, revised, label, control_extra=frozenset(), show=()):
    e_src, e_fun, e_other = functions(earlier)
    r_src, r_fun, r_other = functions(revised)
    same = sorted(n for n in e_fun if n in r_fun and ast.dump(e_fun[n]) == ast.dump(r_fun[n]))
    changed = sorted(n for n in e_fun if n in r_fun and ast.dump(e_fun[n]) != ast.dump(r_fun[n]))
    new = sorted(n for n in r_fun if n not in e_fun)
    removed = sorted(n for n in e_fun if n not in r_fun)
    control_e, control_r = reaching(e_fun, CONTROL, control_extra), reaching(r_fun, CONTROL, control_extra)
    print(f'\n== {label}: functions {len(e_fun)} -> {len(r_fun)}; identical {len(same)}, changed {len(changed)}, new {len(new)}, removed {len(removed)}')
    print(f'   send a control step (themselves or through a call): earlier {len(control_e)}, revised {len(control_r)}')
    print(f'   of those, identical: {sorted(set(same) & control_r)}')
    print(f'   of those, CHANGED: {sorted(set(changed) & (control_r | control_e))}')
    print(f'   of those, NEW: {sorted(set(new) & control_r)}')
    print(f'   of those, REMOVED: {sorted(set(removed) & control_e)}')
    print(f'   changed, sending no control step: {sorted(set(changed) - control_r - control_e)}')
    print(f'   new, sending no control step: {sorted(set(new) - control_r)}')
    print(f'   removed, sending no control step: {sorted(set(removed) - control_e)}')
    e_top = {ast.dump(n): n for n in e_other}; r_top = {ast.dump(n): n for n in r_other}
    gone = [ast.unparse(n)[:160].replace('\n', ' ') for k, n in e_top.items() if k not in r_top]
    come = [ast.unparse(n)[:160].replace('\n', ' ') for k, n in r_top.items() if k not in e_top]
    print(f'   statements at the top level: in both {len(set(e_top) & set(r_top))}; only earlier {len(gone)}; only revised {len(come)}')
    for text in gone:
        print(f'      - {text}')
    for text in come:
        print(f'      + {text}')
    for name in changed:
        a = ast.get_source_segment(e_src, e_fun[name]).splitlines(); b = ast.get_source_segment(r_src, r_fun[name]).splitlines()
        diff = [l for l in difflib.unified_diff(a, b, lineterm='', n=0) if l[:1] in '+-' and l[:3] not in ('+++', '---')]
        print(f"   changed {name}: lines {len(a)} -> {len(b)}; removed {sum(l[0] == '-' for l in diff)}, added {sum(l[0] == '+' for l in diff)}{'  [sends a control step]' if name in control_r | control_e else ''}")
        if name in show or '*' in show:
            for l in difflib.unified_diff(a, b, lineterm='', n=2):
                print('        ' + l)
    return {'identical': same, 'changed': changed, 'new': new, 'removed': removed, 'control': sorted(control_r), 'functions': r_fun, 'source': r_src}


def names(items, key='name'):
    if isinstance(items, dict):
        return dict(items)
    out = {}
    for item in items or []:
        if isinstance(item, dict):
            out[str(item.get(key) or item.get('fact') or item.get('reason') or json.dumps(item, sort_keys=True)[:60])] = item
        else:
            out[str(item)] = item
    return out


def declaration(earlier, revised, label):
    e, r = json.loads(Path(earlier).read_text()), json.loads(Path(revised).read_text())
    print(f'\n== {label}')
    for key in sorted(set(e) | set(r)):
        if key == 'skills':
            continue
        if e.get(key) != r.get(key):
            print(f'   {key}: differs' + ('' if key in e else ' (new)') + ('' if key in r else ' (REMOVED)'))
            if isinstance(e.get(key), (list, dict)) and isinstance(r.get(key), (list, dict)):
                en, rn = names(e.get(key)), names(r.get(key))
                print(f'      removed {sorted(set(en) - set(rn))}; added {sorted(set(rn) - set(en))}; changed {sorted(k for k in set(en) & set(rn) if en[k] != rn[k])}')
    es = {s.get('name') or 'shared:' + str(s.get('shared')): s for s in e.get('skills', [])}
    rs = {s.get('name') or 'shared:' + str(s.get('shared')): s for s in r.get('skills', [])}
    print(f'   skills removed {sorted(set(es) - set(rs))}; added {sorted(set(rs) - set(es))}')
    for name in sorted(set(es) & set(rs)):
        a, b = es[name], rs[name]
        if a == b:
            print(f'   skill {name}: identical'); continue
        print(f'   skill {name}: differs in {sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))}')
        for key in ('parameters', 'roles', 'conditions', 'effects', 'cancel_reasons', 'deviations'):
            if a.get(key) != b.get(key):
                an, bn = names(a.get(key)), names(b.get(key))
                print(f'      {key}: removed {sorted(set(an) - set(bn))}; added {sorted(set(bn) - set(an))}; changed {sorted(k for k in set(an) & set(bn) if an[k] != bn[k])}')
                for k in sorted(k for k in set(an) & set(bn) if an[k] != bn[k]):
                    print(f'         {k}: {json.dumps(an[k])[:200]}'); print(f'         {" " * len(k)}  -> {json.dumps(bn[k])[:300]}')
                for k in sorted(set(bn) - set(an)):
                    print(f'         + {k}: {json.dumps(bn[k])[:400]}')
        if a.get('checks') != b.get('checks'):
            ac, bc = a.get('checks') or {}, b.get('checks') or {}
            for part in sorted(set(ac) | set(bc)):
                x = [json.dumps(i, sort_keys=True) for i in (ac.get(part) or [])] if isinstance(ac.get(part), list) else [json.dumps(ac.get(part), sort_keys=True)]
                y = [json.dumps(i, sort_keys=True) for i in (bc.get(part) or [])] if isinstance(bc.get(part), list) else [json.dumps(bc.get(part), sort_keys=True)]
                if x != y:
                    print(f'      checks.{part}: earlier {len(x)}, revised {len(y)}; removed {len([i for i in x if i not in y])}, added {len([i for i in y if i not in x])}')
                    for i in x:
                        if i not in y: print(f'         - {i[:330]}')
                    for i in y:
                        if i not in x: print(f'         + {i[:330]}')
        for key in ('pool', 'cost_steps', 'candidates', 'execute', 'does'):
            if a.get(key) != b.get(key):
                print(f'      {key}: {json.dumps(a.get(key))[:120]} -> {json.dumps(b.get(key))[:700]}')


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    show = set(sys.argv[sys.argv.index('--show') + 1:]) if '--show' in sys.argv else set()
    if '--show' in sys.argv:
        args = [a for a in sys.argv[1:sys.argv.index('--show')] if not a.startswith('--')]
    E, R = Path(args[0]), Path(args[1])
    package_files = sorted(p.name for p in (R / 'package').glob('*.py'))
    shared = {}
    for name in package_files:
        if (E / 'package' / name).exists():
            shared[name] = compare(E / 'package' / name, R / 'package' / name, f'shared package: {name}', show=show)
        else:
            print(f'\n== shared package: {name} is NEW (no earlier file)')
            src, fun, _other = functions(R / 'package' / name)
            shared[name] = {'control': sorted(reaching(fun, CONTROL)), 'functions': fun, 'source': src, 'changed': [], 'new': sorted(fun), 'identical': [], 'removed': []}
            print(f"   functions {len(fun)}; send a control step: {shared[name]['control']}")
    for name in sorted(p.name for p in (E / 'package').glob('*.py')):
        if name not in package_files:
            print(f'\n== shared package: {name} was REMOVED')
    shared_control = {n for told in shared.values() for n in told['control']}
    for task in ('drawer', 'bottle'):
        compare(E / 'tasks' / task / 'program.py', R / 'tasks' / task / 'program.py', f'{task}: program.py (the task\'s own part)', control_extra=shared_control, show=show)
        compare(E / 'tasks' / task / 'monitor.py', R / 'tasks' / task / 'monitor.py', f'{task}: monitor.py', show=show)
        a, b = (E / 'tasks' / task / 'monitor_spec.json').read_text(), (R / 'tasks' / task / 'monitor_spec.json').read_text()
        print(f"\n== {task}: monitor_spec.json {'identical' if a == b else 'DIFFERS'}")
        if a != b:
            x, y = json.loads(a), json.loads(b)
            for key in sorted(set(x) | set(y)):
                if x.get(key) != y.get(key):
                    print(f'   {key}: {json.dumps(x.get(key))[:300]}\n      -> {json.dumps(y.get(key))[:300]}')
    declaration(E / 'package' / 'skill_model.json', R / 'package' / 'skill_model.json', 'declaration of the shared package')
    for task in ('drawer', 'bottle'):
        declaration(E / 'tasks' / task / 'skill_model.json', R / 'tasks' / task / 'skill_model.json', f'declaration of the task: {task}')
    # V4, first clause: every loop of the functions that make candidates, check geometry or ask the solver, as written
    print('\n== loops of the functions that are new or changed and reach a solver, a perception tool or the point-cloud tools (for V4: an explicit bound for every loop)')
    for name, told in shared.items():
        fun = told['functions']
        heavy = reaching(fun, SOLVER | PERCEPTION | {'mask_to_point_cloud', 'crop_point_cloud'})
        for f in sorted((set(told['changed']) | set(told['new'])) & set(fun)):
            found = loops(fun[f])
            if found:
                print(f"   {name}:{f}{' [reaches a solver, perception or cloud tool]' if f in heavy else ''}")
                for line, kind, bound in found:
                    print(f'        line {line}: {kind} over/while {bound}')

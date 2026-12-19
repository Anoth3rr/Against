"""One atomic round at a time. Only accepted policies enter the snapshot list."""
from collections import Counter, defaultdict
import re

from . import evaluation as ev
from .corpus import BUCKETS, RISKS, draw, signature
from .roles import FEATURES, Policy
from .scoring import improvement, plan, ratio, regressions

ROUNDS = 5


def new_run(seed=42):
    return {"seed": seed, "rounds": [], "active": "v1", "versions": [{"version": "v1", "round": 0, "cards": []}],
            "status": "ready", "final": None, "events": [], "human": {}, "error": None,
            "config": {"reviewer": "local-rules/1", "rubric": "synthetic/1", "rounds": ROUNDS, "groups": 24}}


def snapshot(run, version=None):
    for item in run["versions"]:
        if item["version"] == (version or run["active"]):
            return Policy(item["version"], tuple(item["cards"]))
    raise ValueError("找不到已验证的版本")


def rollback(run, version):
    target = snapshot(run, version)
    if version == run["active"]:
        raise ValueError("该版本已经启用")
    run["events"].append({"after": len(run["rounds"]), "from": run["active"], "to": version})
    run["active"] = target.version


def history(run):
    return [g for r in run["rounds"] for g in r["groups"]]


def find_sample(run, sample_id):
    for r in run["rounds"]:
        for group in r["groups"]:
            if any(s["id"] == sample_id for s in group["samples"]):
                cards = [v["gate"]["card"]["id"] for v in run["rounds"]
                         if v["gate"]["card"] and group["source"] in v["gate"]["card"]["sources"]]
                return {"round": r["number"], "policy": r["policy"], "cards": cards, **group}
    raise ValueError("未找到该样本")


def propose(groups, policy, rejected, number):
    """Cluster only observed mistakes. Support is counted once per source."""
    clusters = defaultdict(dict)
    active = {c["concept"]: c for c in policy.cards}
    for g in groups:
        if g["status"] != "valid":
            continue
        for s in g["samples"]:
            if s["expected"] == s["review"]["risk_type"]:
                continue
            for concept, feature in FEATURES.items():
                if feature.risk != g["bucket"][:2] or not re.search(feature.cue, s["review"]["normalized"]):
                    continue
                error = "误拦" if s["kind"] == "C" else "漏审"
                if concept in active and (error != "误拦" or active[concept]["strict"]):
                    continue
                clusters[concept, error][g["source"]] = (g, s)
    eligible = [(key, examples) for key, examples in clusters.items()
                if len(examples) >= 2 or any(s["human"] for _, s in examples.values())]
    if not eligible:
        return None
    (concept, error), examples = max(eligible, key=lambda pair: (len(pair[1]), pair[0]))
    feature = FEATURES[concept]
    strict = concept in rejected or error == "误拦"
    return {"id": f"C{number:02d}", "concept": concept, "risk": feature.risk, "error": error,
            "title": feature.title, "strict": strict, "scene": f"公开投顾内容 · {RISKS[feature.risk]}",
            "criterion": feature.criterion, "boundary": feature.boundary,
            "pattern": feature.pattern + ("，必须同时确认责任主体或执行指令" if strict else "，排除模拟与历史描述"),
            "sources": list(examples), "regression_refs": [[s["id"] for s in g["samples"]] for g, _ in examples.values()]}


def gate(run, groups, base, number):
    rejected = {r["gate"]["card"]["concept"] for r in run["rounds"] if r["gate"]["status"] == "rejected"}
    card = propose(groups, base, rejected, number)
    result = {"status": "idle", "card": card, "current": base.version, "next": base.version,
              "reasons": ["暂未积累足够的新错判来源"], "before": ev.evaluate("validation", base)}
    if not card:
        return result
    cards = tuple(c for c in base.cards if c["concept"] != card["concept"]) + (card,)
    candidate = Policy(f"v{len(run['versions'])+1}", cards)
    targets = [g for g in groups if g["source"] in card["sources"]]
    past = {source for c in base.cards for source in c["sources"]}
    regression = [g for g in groups if g["source"] in past]
    after = ev.evaluate("validation", candidate)
    problems = regressions(result["before"], after)
    missed = ev.replay(targets, candidate)
    broken = ev.replay(regression, candidate)
    core = ev.standard(candidate)
    if missed:
        problems.append("目标三联组未全部修复")
    if broken:
        problems.append("历史回归用例退化")
    if not core["passed"]:
        problems.append("基础回归用例未全部通过")
    result.update(status="rejected" if problems else "accepted", after=after, core=core["passed"],
                  targets=len(targets), regression=len(regression), failed=missed+broken,
                  reasons=problems or ["目标与历史回归通过，固定验证集改善且无退化"])
    if not problems:
        result["next"] = candidate.version
    return result


def _advance(run):
    number = len(run["rounds"]) + 1
    if number > ROUNDS:
        raise ValueError("本次演练已完成")
    policy = snapshot(run)
    quota = run["rounds"][-1]["next_quota"] if number > 1 else dict.fromkeys(BUCKETS, 3)
    past = history(run)
    offsets = Counter(g["bucket"] for g in past)
    batch = [g for k, n in quota.items() for g in draw(run["seed"], k, offsets[k], n)]
    groups = ev.blind_round(batch, policy, f"{run['seed']}/{number}", {g["source"] for g in past},
                            {signature(g["samples"][1]["text"]) for g in past}, run["human"])
    next_quota, wins = plan(groups, number)
    status = Counter(g["status"] for g in groups)
    decision = gate(run, past + groups, policy, number)
    record = {"number": number, "policy": policy.version, "quota": quota, "next_quota": next_quota, "wins": wins,
              "groups": groups, "metrics": ev.dynamic_metrics(groups), "gate": decision,
              "quality": {k: {"count": status[k], "rate": ratio(status[k],len(groups))}
                          for k in ("valid", "invalid", "pending", "duplicate")}}
    published = None
    if decision["status"] == "accepted":
        cards = [c for c in policy.cards if c["concept"] != decision["card"]["concept"]] + [decision["card"]]
        published = {"version": decision["next"], "round": number, "cards": cards}
    # Do not publish even the last candidate until all required checks complete.
    if number == ROUNDS:
        final_policy = Policy(published["version"], tuple(published["cards"])) if published else policy
        before = ev.evaluate("sealed", snapshot(run, "v1"))
        after = ev.evaluate("sealed", final_policy)
        run["final"] = {"before": before, "after": after, "version": final_policy.version,
                        "improved": improvement(before, after), "core": ev.standard(final_policy)}
    if published:
        run["versions"].append(published)
        run["active"] = published["version"]
    run["rounds"].append(record)
    run["error"] = None
    run["status"] = "complete" if number == ROUNDS else "running"


def advance(run, *, auto=False):
    if run["final"]:
        raise ValueError("本次演练已完成")
    while True:
        try:
            _advance(run)
        except ev.Incomplete as exc:
            run["status"], run["error"] = "incomplete", str(exc)
            return
        if not auto or run["final"]:
            return


def adjudicate(run, sample_id, risk, reason):
    """Fork and recompute, preserving the old history and its sealed report."""
    group = find_sample(run, sample_id)
    sample = next(s for s in group["samples"] if s["id"] == sample_id)
    if risk not in (*RISKS, "NONE") or not reason.strip():
        raise ValueError("请提供有效标签和人工复核理由")
    updated = new_run(run["seed"])
    updated["human"] = {**run["human"], sample_id: {**sample["judge"], "risk_type": risk, "reasoning": reason,
                                                   "natural": True, "judgable": True}}
    updated["revision"] = {"parent": run.get("id"), "sample": sample_id, "affected_cards": group["cards"],
                           "from_round": group["round"]}
    for _ in run["rounds"]:
        for event in run["events"]:
            if event["after"] == len(updated["rounds"]):
                rollback(updated, event["to"])
        advance(updated)
        if updated["error"]:
            break
    return updated

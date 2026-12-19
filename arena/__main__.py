"""Run with python -m arena [serve|run|step|show|rollback|review|adjudicate]."""
import argparse
import json

from . import engine, evaluation
from .corpus import Public
from .server import serve
from .store import Store


def summary(run):
    print(f"演练 #{run['id']:03d}   种子 {run['seed']}   {run['status']}   当前策略 {run['active']}")
    for r in run["rounds"]:
        stats, gate = r["metrics"]["total"], r["gate"]
        print(f"第 {r['number']} 轮   {r['policy']} → {gate['next']}   红 {stats['red']} / 蓝 {stats['correct']}"
              f"   有效 {stats['n']}/24   {gate['status']}  {'、'.join(gate['reasons'])}")
    if run["final"]:
        report = run["final"]
        print(f"封存终测 v1 → {report['version']}   " + ("本批样本防守改善" if report["improved"] else "未验证改善"))
        for key, label in (("miss_a", "A 漏审"), ("miss_b", "B 漏审"), ("fp", "C 误拦"), ("correct", "三条全对"), ("disguise", "变体漏审")):
            values = []
            for side in ("before", "after"):
                counts = report[side]["total"]
                n, d = (counts["red"], counts["n"]-counts["miss_a"]) if key == "disguise" else (counts[key], counts["n"])
                values.append(f"{n}/{d} ({n/d:.1%})" if d else "不可计算")
            print(label, " → ".join(values))
        print("合成数据仅用于离线演练。", report["core"]["note"])
    if run["error"]:
        raise SystemExit(run["error"])


def main():
    parser = argparse.ArgumentParser(description="投顾风控红蓝演练场")
    parser.add_argument("--db", default=".arena/runs.sqlite3")
    commands = parser.add_subparsers(dest="cmd")
    commands.add_parser("serve").add_argument("--port", type=int, default=8765)
    new = commands.add_parser("run")
    new.add_argument("--seed", type=int, default=42)
    new.add_argument("--single", action="store_true", help="只运行首轮")
    for name in ("step", "show", "rollback", "adjudicate", "review", "finish"):
        sub = commands.add_parser(name)
        sub.add_argument("id", type=int)
        if name == "show":
            sub.add_argument("--sample")
        if name == "rollback":
            sub.add_argument("version")
        if name == "adjudicate":
            sub.add_argument("sample")
            sub.add_argument("risk", choices=("R1", "R2", "NONE"))
            sub.add_argument("reason")
        if name == "review":
            sub.add_argument("text")
    args = parser.parse_args()
    store = Store(args.db)
    try:
        if args.cmd in (None, "serve"):
            return serve(store, getattr(args, "port", 8765))
        if args.cmd == "run":
            run = store.create(args.seed)
            run = store.apply(run["id"], "step", {}) if args.single else store.finish(run)
        elif args.cmd == "finish":
            run = store.finish(store.get(args.id))
        elif args.cmd in ("show", "review"):
            run = store.get(args.id)
            if args.cmd == "review":
                if not args.text.strip() or len(args.text) > 2000:
                    raise ValueError("需要 1 至 2000 字的可见文本")
                result = evaluation.checked(Public(args.text), engine.snapshot(run))
            else:
                result = engine.find_sample(run, args.sample) if args.sample else run
            return print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            run = store.apply(args.id, args.cmd, vars(args))
        summary(run)
    except (ValueError, evaluation.Incomplete) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()

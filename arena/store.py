"""Local persistence. A version counter prevents replaying stale UI actions."""
from contextlib import contextmanager
from datetime import datetime
import json
from pathlib import Path
import sqlite3

from . import engine


class Store:
    def __init__(self, path=".arena/runs.sqlite3"):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.transaction() as db:
            db.execute("CREATE TABLE IF NOT EXISTS runs(id INTEGER PRIMARY KEY, created TEXT, state TEXT)")

    @contextmanager
    def transaction(self, write=False):
        db = sqlite3.connect(self.path, timeout=10)
        try:
            with db:
                if write:
                    db.execute("BEGIN IMMEDIATE")
                yield db
        finally:
            db.close()

    def list(self):
        with self.transaction() as db:
            return [{"id": k, "created": created} for k, created in db.execute("SELECT id,created FROM runs ORDER BY id DESC")]

    @staticmethod
    def _load(db, run_id):
        row = db.execute("SELECT state FROM runs WHERE id = ?", (run_id,)).fetchone()
        if not row:
            raise ValueError("演练编号不存在")
        return json.loads(row[0])

    def get(self, run_id):
        with self.transaction() as db:
            return self._load(db, run_id)

    @staticmethod
    def _save(db, run):
        if "id" not in run:
            run["created"] = datetime.now().astimezone().isoformat(timespec="seconds")
            run["id"] = db.execute("INSERT INTO runs(created) VALUES(?)", (run["created"],)).lastrowid
        run["revision_id"] = run.get("revision_id", 0) + 1
        db.execute("UPDATE runs SET state=? WHERE id=?", (json.dumps(run, ensure_ascii=False, separators=(",", ":")), run["id"]))
        return run

    def create(self, seed=42):
        if type(seed) is not int or not 0 <= seed <= 2**31-1:
            raise ValueError("种子应为 0 至 2147483647 的整数")
        with self.transaction(True) as db:
            return self._save(db, engine.new_run(seed))

    def apply(self, run_id, action, data):
        with self.transaction(True) as db:
            run = self._load(db, run_id)
            if data.get("revision_id", run["revision_id"]) != run["revision_id"]:
                raise ValueError("演练已更新，请刷新后重试")
            if action == "step":
                engine.advance(run)
            elif action == "rollback":
                engine.rollback(run, data["version"])
            elif action == "adjudicate":
                run = engine.adjudicate(run, data["sample"], data["risk"], data["reason"])
            else:
                raise ValueError("不支持的操作")
            return self._save(db, run)

    def finish(self, run):
        while not run["final"]:
            run = self.apply(run["id"], "step", {"revision_id": run["revision_id"]})
            if run["error"]:
                break
        return run

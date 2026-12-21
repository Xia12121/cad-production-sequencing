"""Per-run evidence store with searchable observations and durable event history."""

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def save(path, obj):
    path.write_text(
        json.dumps(obj, ensure_ascii=False, allow_nan=False, indent=2) + "\n", encoding="utf-8"
    )


class Memory:
    def __init__(self, folder: Path):
        self.folder = folder
        self.db = sqlite3.connect(folder / "memory.sqlite")
        self.db.executescript("""
        CREATE TABLE events (seq INTEGER PRIMARY KEY, utc TEXT, action TEXT, data TEXT);
        CREATE TABLE models (id TEXT, stage TEXT, recipe TEXT, measurement TEXT, PRIMARY KEY(id,stage));
        CREATE TABLE families (stage TEXT, role TEXT, level TEXT, data TEXT);
        CREATE TABLE decisions (id TEXT PRIMARY KEY, outcome TEXT, data TEXT);
        """)

    def record(self, action, data):
        stamp = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
        with self.db:
            self.db.execute(
                "INSERT INTO events(utc,action,data) VALUES (?,?,?)", (stamp, action, encode(data))
            )
        with (self.folder / "trace.jsonl").open("a", encoding="utf-8") as f:
            f.write(encode(dict(utc=stamp, action=action, data=data)) + "\n")
        print(f"[{stamp[11:19]}] {action}", data.get("id", ""), flush=True)

    def model(self, stage, product, measurement):
        with self.db:
            self.db.execute(
                "INSERT INTO models VALUES (?,?,?,?)",
                (product["id"], stage, encode(product), encode(measurement)),
            )

    def library(self, stage, groups):
        with self.db:
            self.db.executemany(
                "INSERT INTO families VALUES (?,?,?,?)",
                [(stage, g["role"], g["level"], encode(g)) for g in groups],
            )
        save(self.folder / f"families_{stage}.json", groups)

    def decide(self, pid, outcome, data):
        with self.db:
            self.db.execute("INSERT INTO decisions VALUES (?,?,?)", (pid, outcome, encode(data)))

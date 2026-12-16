# -*- coding: utf-8 -*-
"""Общие утилиты: пути, конфиг, логи, атомарная запись."""
import contextlib
import json
import os
import sys
import threading
from datetime import datetime
from pathlib import Path

def _root_dir():
    """Папка проекта с data/ и config.json. Для onefile-exe - ищем рядом с exe."""
    if getattr(sys, "frozen", False):
        env = os.environ.get("CLIENTHUNTER_HOME")
        if env and (Path(env) / "data" / "leads.jsonl").exists():
            return Path(env)
        here = Path(sys.executable).resolve().parent
        for cand in (here, here.parent, here.parent.parent):
            if (cand / "data" / "leads.jsonl").exists():
                return cand
        try:
            marker = here / "data_root.txt"
            p = Path(marker.read_text(encoding="utf-8-sig").strip())
            if (p / "data" / "leads.jsonl").exists():
                return p
        except Exception:
            pass
        return here
    return Path(__file__).resolve().parent.parent


ROOT = _root_dir()
DATA = ROOT / "data"
LOGS = ROOT / "logs"
CONFIG_PATH = ROOT / "config.json"

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

DEFAULT_CONFIG = {
    "target_file": str(DATA / "клиенты.txt"),
    "audit_report": str(DATA / "клиенты_аудит.txt"),
    "population_min": 20000,
    "population_max": 200000,
    "radius_m": 7000,
    "max_new_per_run": 12,
    "max_leads": 300,
    "hunter_interval_min": 30,
    "audit_interval_min": 10,
}

_log_lock = threading.Lock()


def load_config():
    cfg = dict(DEFAULT_CONFIG)
    try:
        raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8-sig"))
        cfg.update(raw)
    except Exception:
        pass
    for _key in ("target_file", "audit_report"):
        _p = Path(cfg[_key]).expanduser()
        if not _p.is_absolute():
            _p = ROOT / _p
        cfg[_key] = str(_p)
    return cfg


CFG = load_config()


def now_local():
    return datetime.now().astimezone()


def ts():
    return now_local().strftime("%Y-%m-%d %H:%M:%S")


def short_ts():
    return now_local().strftime("%d.%m %H:%M")


def log(msg, level="INFO"):
    DATA.mkdir(parents=True, exist_ok=True)
    LOGS.mkdir(parents=True, exist_ok=True)
    line = "[" + ts() + "] " + level + " " + str(msg)
    with _log_lock:
        try:
            with open(LOGS / "agent.log", "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except Exception:
            pass
    try:
        print(line, flush=True)
    except Exception:
        pass


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except Exception:
        return default


def write_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def read_jsonl(path):
    out = []
    try:
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                try:
                    out.append(json.loads(line))
                except Exception:
                    continue
    except FileNotFoundError:
        pass
    return out


def write_jsonl(path, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    os.replace(tmp, path)

@contextlib.contextmanager
def work_lock(timeout=900, poll=1.0):
    """Межпроцессный lock на запись данных: msvcrt.locking(data/work.lock).

    Использовать как context manager вокруг любого цикла, который меняет
    leads.jsonl / state.json / клиенты.txt.
    """
    import time as _time

    DATA.mkdir(parents=True, exist_ok=True)
    f = open(DATA / "work.lock", "a+")
    start = _time.time()
    while True:
        try:
            f.seek(0)
            import msvcrt
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            break
        except OSError:
            if _time.time() - start > timeout:
                f.close()
                raise TimeoutError("work.lock занят дольше " + str(timeout) + " сек")
            _time.sleep(poll)
    try:
        yield
    finally:
        try:
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        except Exception:
            pass
        f.close()
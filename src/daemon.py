# -*- coding: utf-8 -*-
"""Демон: охотник по расписанию (30 мин) + аудитор по расписанию (10 мин)."""
import os
import time
import traceback
from datetime import datetime, timedelta

from common import CFG, DATA, log, read_json, write_json, ts, now_local, work_lock

LOCK_PATH = DATA / "daemon.lock"
HEARTBEAT_PATH = DATA / "heartbeat.json"


def acquire_lock():
    DATA.mkdir(parents=True, exist_ok=True)
    f = open(LOCK_PATH, "a+")
    try:
        import msvcrt
        f.seek(0)
        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        return f
    except Exception:
        f.close()
        return None


def write_heartbeat(info):
    info = dict(info)
    info["ts"] = ts()
    write_json(HEARTBEAT_PATH, info)


def main():
    lock = acquire_lock()
    if lock is None:
        log("демон уже запущен, выходим", "WARN")
        return
    log("демон запущен, pid " + str(os.getpid()))
    from hunter import run_cycle
    from auditor import audit_cycle

    hmin = int(CFG["hunter_interval_min"])
    amin = int(CFG["audit_interval_min"])
    state = read_json(DATA / "state.json") or {}

    now = now_local()
    next_audit = now
    next_hunter = now
    try:
        last_a = datetime.strptime(state.get("last_audit", ""), "%Y-%m-%d %H:%M:%S").astimezone()
        next_audit = max(now, last_a + timedelta(minutes=amin))
    except Exception:
        pass
    try:
        last_h = datetime.strptime(state.get("last_hunter", ""), "%Y-%m-%d %H:%M:%S").astimezone()
        next_hunter = max(now, last_h + timedelta(minutes=hmin))
    except Exception:
        pass

    last_hb = 0
    while True:
        cur = now_local()
        did_work = False
        if cur >= next_audit:
            try:
                with work_lock(timeout=900):
                    audit_cycle()
            except Exception:
                log("аудит упал: " + traceback.format_exc()[:1500], "ERROR")
            next_audit = now_local() + timedelta(minutes=amin)
            did_work = True
            last_hb = 0
        if cur >= next_hunter:
            try:
                with work_lock(timeout=900):
                    run_cycle()
            except Exception:
                log("охотник упал: " + traceback.format_exc()[:1500], "ERROR")
            next_hunter = now_local() + timedelta(minutes=hmin)
            did_work = True
            last_hb = 0
        if did_work or time.time() - last_hb > 30:
            write_heartbeat({"pid": os.getpid(), "next_audit": next_audit.strftime("%Y-%m-%d %H:%M:%S"),
                             "next_hunter": next_hunter.strftime("%Y-%m-%d %H:%M:%S"),
                             "hunter_interval_min": hmin, "audit_interval_min": amin})
            last_hb = time.time()
        time.sleep(2)


if __name__ == "__main__":
    main()
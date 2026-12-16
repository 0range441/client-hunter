# -*- coding: utf-8 -*-
"""Агент-аудитор: раз в 10 минут перепроверяет записи клиенты.txt по свежим данным OSM."""
import argparse
import re
import time
from collections import Counter

from common import CFG, DATA, log, write_json, ts, short_ts
import osm
import leadsfile
from hunter import (load_state, save_state, load_leads, save_leads,
                    phone_candidates, build_contacts, haversine)

REPORT_HEADER = "АУДИТ ЗАПИСЕЙ КЛИЕНТЫ.TXT"


def norm_name(s):
    s = (s or "").lower().replace("ё", "е")
    s = re.sub(r"[«»\"'.,!?():;\-–—]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def compare(lead, el, all_phones):
    """Вернуть (status, reasons). status: подтверждено / подозрение / опровергнуто."""
    critical = []
    soft = []
    if el is None:
        return "опровергнуто", ["объект не найден в OSM: id " + str(lead.get("source"))]
    tags = el.get("tags") or {}

    if norm_name(tags.get("name")) != norm_name(lead.get("name")):
        critical.append("название в OSM не совпадает: «" + str(tags.get("name")) + "»")
    phones = phone_candidates(tags)
    if lead.get("phone") not in phones:
        critical.append("телефон не найден в тегах OSM (сейчас: " + (", ".join(phones) or "нет") + ")")
    site = tags.get("website") or tags.get("contact:website") or tags.get("url") or tags.get("contact:url")
    if site:
        critical.append("в OSM появился сайт: " + str(site))
    try:
        if int(lead.get("price") or 0) > 10000:
            soft.append("цена выше потолка 10 000 руб.")
    except Exception:
        soft.append("цена не число")
    _, fresh_contacts = build_contacts(tags)
    if fresh_contacts != lead.get("contacts_line"):
        soft.append("соцсети в OSM изменились")
    lat, lon = (el.get("lat"), el.get("lon"))
    if lat is None:
        c = el.get("center") or {}
        lat, lon = c.get("lat"), c.get("lon")
    if lat is not None and lead.get("coords"):
        d = haversine(lat, lon, lead["coords"][0], lead["coords"][1])
        if d > CFG["radius_m"] + 1500:
            soft.append("координаты разошлись на " + str(int(d)) + " м")
    if not lead.get("city"):
        soft.append("не указан город")
    if not lead.get("income_est") or lead.get("income_est") == "—":
        soft.append("нет оценки дохода")
    if all_phones.get(lead.get("phone"), 0) > 1:
        soft.append("телефон встречается в таблице несколько раз")

    if critical:
        return "опровергнуто", critical + soft
    if soft:
        return "подозрение", soft
    return "подтверждено", []


def audit_cycle():
    leads = load_leads()
    state = load_state()
    if not leads:
        log("аудитор: записей пока нет")
        state["last_audit"] = ts()
        save_state(state)
        return {"checked": 0}

    ids = [(l.get("osm_type"), l.get("osm_id")) for l in leads if l.get("osm_type") and l.get("osm_id")]
    fresh = {}
    try:
        for i in range(0, len(ids), 40):
            chunk = ids[i:i + 40]
            fresh.update(osm.fetch_by_ids(chunk))
            time.sleep(1.5)
    except Exception as e:
        log("аудитор: Overpass недоступен, прогон отменён: " + repr(e)[:200], "ERROR")
        state["last_audit_error"] = ts()
        save_state(state)
        return {"error": "overpass"}

    phone_count = Counter(l.get("phone") for l in leads)
    now = short_ts()
    stats = Counter()
    lines_confirmed = []
    lines_problem = []

    for lead in leads:
        key = str(lead.get("osm_type")) + "/" + str(lead.get("osm_id"))
        el = fresh.get(key)
        status, reasons = compare(lead, el, phone_count)
        lead.setdefault("audit", {})
        lead["audit"]["status"] = status
        lead["audit"]["checked_at"] = ts()
        lead["audit"]["reasons"] = reasons
        if status == "подтверждено":
            lead["audit"]["label"] = "подтверждено " + now
            lines_confirmed.append("  " + lead.get("name", "") + " (" + lead.get("label", "") + ") | " +
                                   lead.get("city", "") + " | " + lead.get("phone", ""))
        else:
            label = status + " " + now
            if reasons:
                label += ": " + reasons[0][:90]
            lead["audit"]["label"] = label
            block = ["  [" + status.upper() + "] " + lead.get("name", "") + " (" + lead.get("label", "") + ") | " +
                     lead.get("city", "") + " | " + lead.get("phone", "") + " | " + lead.get("source", "")]
            for r in reasons:
                block.append("      причина: " + r)
            lines_problem.append("\n".join(block))
        stats[status] += 1

    save_leads(leads)
    leadsfile.write_clients_file(leads)

    total = len(leads)
    report = []
    report.append(REPORT_HEADER)
    report.append("обновлено: " + ts() + " (аудитор запускается каждые " + str(CFG["audit_interval_min"]) + " мин)")
    report.append("")
    report.append("ИТОГО: проверено " + str(total) + " | подтверждено " + str(stats.get("подтверждено", 0)) +
                  " | подозрения " + str(stats.get("подозрение", 0)) +
                  " | опровергнуто " + str(stats.get("опровергнуто", 0)))
    report.append("")
    report.append("ЧТО ПРОВЕРЯЕТСЯ ПО СВЕЖИМ ДАННЫМ OPENSTREETMAP")
    report.append("- объект OSM с тем же id существует")
    report.append("- название и телефон в OSM совпадают с записью в клиенты.txt")
    report.append("- в тегах OSM нет website / contact:website / url")
    report.append("- соцсети совпадают с тегами OSM")
    report.append("- координаты не уехали, город указан, цена не выше 10 000 руб., телефон не дублируется")
    report.append("")
    report.append("ЧЕГО АУДИТ НЕ ЗНАЕТ")
    report.append("- отсутствие сайта: проверяется только отсутствие тега website в OSM. Живой поиск Google/Яндекс")
    report.append("  закрыт капчей, поэтому сайт, не внесённый в OSM, аудит не увидит")
    report.append("- ФИО: берётся из тегов OSM, чаще всего не найдено; в реестры аудит не ходит")
    report.append("- доход и цена: это оценка по формуле, а не факт. Формула в README.md")
    report.append("")
    report.append("ПРОБЛЕМЫ: " + str(len(lines_problem)))
    if lines_problem:
        report.extend(lines_problem)
    else:
        report.append("  нет")
    report.append("")
    report.append("ПОДТВЕРЖДЕНО: " + str(len(lines_confirmed)))
    report.extend(lines_confirmed if lines_confirmed else ["  нет"])
    report.append("")
    report.append("Записи-пример из задания и строки без источника аудит не трогает.")
    report_text = "\n".join(report) + "\n"
    try:
        with open(CFG["audit_report"], "w", encoding="utf-8-sig", newline="") as f:
            f.write(report_text)
        with open(DATA / "audit_report.txt", "w", encoding="utf-8", newline="") as f:
            f.write(report_text)
    except Exception as e:
        log("аудитор: не удалось записать отчёт: " + repr(e)[:200], "ERROR")

    state["last_audit"] = ts()
    state["audit_stats"] = dict(stats)
    state["audit_total"] = total
    save_state(state)
    log("аудитор: проверено " + str(total) + ", подтверждено " + str(stats.get("подтверждено", 0)) +
        ", подозрений " + str(stats.get("подозрение", 0)) + ", опровергнуто " + str(stats.get("опровергнуто", 0)))
    return {"checked": total, "stats": dict(stats)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--loop", action="store_true")
    a = ap.parse_args()
    if a.loop:
        while True:
            audit_cycle()
            time.sleep(CFG["audit_interval_min"] * 60)
    else:
        audit_cycle()


if __name__ == "__main__":
    main()

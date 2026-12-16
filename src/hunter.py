# -*- coding: utf-8 -*-
"""Агент-охотник: ищет малый бизнес в малых городах РФ без тега сайта в OSM."""
import argparse
import math
import random
import re
import time
from datetime import datetime
from pathlib import Path

from common import CFG, DATA, log, read_json, read_jsonl, write_json, write_jsonl, ts, now_local
import osm
import classify
import leadsfile

STATE_PATH = DATA / "state.json"
CITIES_PATH = DATA / "cities.json"
LEADS_PATH = DATA / "leads.jsonl"


# ---------- телефоны ----------
def norm_phone(raw):
    """Российский номер -> +7XXXXXXXXXX или None."""
    if not raw:
        return None
    digits = re.sub(r"\D", "", str(raw))
    if len(digits) == 11 and digits[0] in ("7", "8"):
        digits = "7" + digits[1:]
    elif len(digits) == 10:
        digits = "7" + digits
    else:
        return None
    if digits[1] == "0":
        return None
    # 800 - федеральные горячие линии, 495/499 - московские колл-центры: не лид
    if digits.startswith("7800") or digits.startswith("7495") or digits.startswith("7499"):
        return None
    return "+" + digits


def phone_candidates(tags):
    raw = tags.get("phone") or tags.get("contact:phone") or ""
    out = []
    for part in re.split(r"[;,]", raw):
        p = norm_phone(part)
        if p and p not in out:
            out.append(p)
    return out


def pick_phone(tags):
    c = phone_candidates(tags)
    return c[0] if c else None


# ---------- соцсети ----------
def _first(v):
    if not v:
        return None
    v = str(v).split(";")[0].strip()
    return v or None


def social_handle(value, kind):
    v = _first(value)
    if not v:
        return None
    if v.startswith("http://") or v.startswith("https://"):
        s = re.sub(r"^https?://", "", v)
        s = s.split("?")[0].split("#")[0].rstrip("/")
        if s.startswith("www."):
            s = s[4:]
        if kind == "tg":
            for pref in ("t.me/", "telegram.me/", "telegram.org/"):
                if s.startswith(pref):
                    h = s[len(pref):]
                    if h.startswith("s/"):
                        h = h[2:]
                    if h.startswith("+") or h.startswith("joinchat"):
                        return "t.me/" + h
                    return "@" + h.split("/")[0]
            return s
        if kind == "inst":
            for pref in ("instagram.com/", "instagr.am/"):
                if s.startswith(pref):
                    return "@" + s[len(pref):].split("/")[0]
            return s
        if kind == "tw":
            for pref in ("twitter.com/", "x.com/"):
                if s.startswith(pref):
                    return "@" + s[len(pref):].split("/")[0]
            return s
        return s
    v = v.strip()
    if kind in ("tg", "inst", "tw"):
        return v if v.startswith("@") else "@" + v
    return v


def build_contacts(tags):
    src = {
        "tg": ("contact:telegram", "telegram"),
        "inst": ("contact:instagram", "instagram"),
        "tw": ("contact:twitter", "twitter"),
        "vk": ("contact:vk", "vk"),
        "ok": ("contact:ok", "ok"),
        "fb": ("contact:facebook", "facebook"),
    }
    res = {}
    for kind, keys in src.items():
        val = None
        for k in keys:
            if tags.get(k):
                val = tags.get(k)
                break
        if val:
            h = social_handle(val, kind)
            if h:
                res[kind] = h
    parts = ["tg:" + (res.get("tg") or "—"), "inst:" + (res.get("inst") or "—"),
             "tw:" + (res.get("tw") or "—")]
    for k in ("vk", "ok", "fb"):
        if res.get(k):
            parts.append(k + ":" + res[k])
    return res, " ".join(parts)


def fio_from_tags(tags, name):
    op = (tags.get("operator") or "").strip()
    if op and re.fullmatch(r"[А-ЯЁ][а-яё]+(?:-[А-ЯЁ][а-яё]+)? [А-ЯЁ][а-яё]+ [А-ЯЁ][а-яё]+", op):
        return op
    # "ИП Иванов Иван Иванович" в названии
    m = re.search(r"ИП\s+([А-ЯЁ][а-яё]+\s+[А-ЯЁ][а-яё]+(?:\s+[А-ЯЁ][а-яё]+)?)", name or "")
    if m:
        return m.group(1).strip() + " (из названия)"
    # "Нотариус Квашнина Н.А." / "Врач Иванов И.И." в названии
    m = re.search(r"(?:Нотариус|Адвокат|Врач|Стоматолог|Психолог|Фотограф|Мастер)\s+([А-ЯЁ][а-яё]+)\s+([А-ЯЁ]\.\s?[А-ЯЁ]\.?)", name or "")
    if m:
        return (m.group(1) + " " + m.group(2).replace(" ", "")).strip() + " (из названия)"
    return "не найдено"


def haversine(lat1, lon1, lat2, lon2):
    r = 6371000.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def elem_coords(e):
    if e.get("lat") is not None:
        return e.get("lat"), e.get("lon")
    c = e.get("center") or {}
    return c.get("lat"), c.get("lon")


def load_state():
    st = read_json(STATE_PATH)
    if not isinstance(st, dict):
        st = {}
    st.setdefault("city_runs", {})
    st.setdefault("created_at", ts())
    return st


def save_state(st):
    st["updated_at"] = ts()
    write_json(STATE_PATH, st)


def load_leads():
    return read_jsonl(LEADS_PATH)


def save_leads(leads):
    write_jsonl(LEADS_PATH, leads)


def get_cities(refresh=False):
    cities = read_json(CITIES_PATH)
    if cities and not refresh:
        return cities
    log("загружаю список городов РФ из OSM")
    cities = osm.fetch_cities(CFG["population_min"], CFG["population_max"])
    write_json(CITIES_PATH, cities)
    log("городов в очереди: " + str(len(cities)))
    return cities


def pick_city(state, cities, name=None):
    runs = state.get("city_runs", {})
    if name:
        for c in cities:
            if c["name"].lower() == name.lower():
                return c
        return None
    fresh = [c for c in cities if c["key"] not in runs]
    if fresh:
        return random.choice(fresh)
    # все обойдены - берём тот, что дольше всех не проверялся
    return min(cities, key=lambda c: runs.get(c["key"], {}).get("last_run", ""))


def build_lead(e, city, cl, phone):
    tags = e.get("tags") or {}
    name = (tags.get("name") or "").strip()
    lat, lon = elem_coords(e)
    contacts, contacts_line = build_contacts(tags)
    income, price, basis = classify.assess(cl["group"], cl["label"], city["pop"])
    etype = e.get("type")
    eid = e.get("id")
    lead = {
        "id": "osm:" + str(etype) + "/" + str(eid),
        "osm_type": etype,
        "osm_id": eid,
        "name": name,
        "label": cl["label"],
        "group": cl["group"],
        "business": name + " (" + cl["label"] + ")",
        "purpose": cl["purpose"],
        "phone": phone,
        "fio": fio_from_tags(tags, name),
        "contacts": contacts,
        "contacts_line": contacts_line,
        "city": city["name"],
        "city_pop": city["pop"],
        "income_est": income,
        "price": price,
        "price_basis": basis,
        "source": "OSM " + str(etype) + "/" + str(eid),
        "source_url": "https://www.openstreetmap.org/" + str(etype) + "/" + str(eid),
        "coords": [lat, lon],
        "tags_snapshot": dict(tags),
        "status": "открыто",
        "created_at": ts(),
        "audit": {"status": "ожидает", "label": "ожидает проверки",
                  "checked_at": None, "reasons": []},
    }
    return lead


def next_client_no(leads):
    mx = 1
    for l in leads:
        v = l.get("client_no")
        if isinstance(v, int) and v > mx:
            mx = v
    return mx + 1


def run_city(city, state, leads, max_new=None):
    """Собрать лиды по одному городу. Возвращает число добавленных."""
    max_new = CFG["max_new_per_run"] if max_new is None else max_new
    if len(leads) >= CFG["max_leads"]:
        log("потолок лидов достигнут: " + str(len(leads)), "WARN")
        return 0
    log("охотник: город " + city["name"] + " (население " + str(city["pop"]) + ")")
    try:
        els = osm.fetch_pois(city["lat"], city["lon"], CFG["radius_m"])
    except Exception as e:
        log("не удалось получить POI " + city["name"] + ": " + str(e)[:200], "ERROR")
        state["city_runs"].setdefault(city["key"], {})["last_error"] = ts()
        return 0

    known_phones = set(l.get("phone") for l in leads)
    known_ids = set(l.get("id") for l in leads)
    next_no = next_client_no(leads)
    cands = []
    for e in els:
        tags = e.get("tags") or {}
        cl = classify.classify(tags)
        if not cl:
            continue
        if any(tags.get(k) for k in ("website", "contact:website", "url", "contact:url")):
            continue
        phone = pick_phone(tags)
        if not phone:
            continue
        if phone in known_phones:
            continue
        lid = "osm:" + str(e.get("type")) + "/" + str(e.get("id"))
        if lid in known_ids:
            continue
        lat, lon = elem_coords(e)
        if lat is None:
            continue
        if haversine(city["lat"], city["lon"], lat, lon) > CFG["radius_m"] + 1000:
            continue
        lead = build_lead(e, city, cl, phone)
        cands.append(lead)

    # сначала самые дорогие (клиники, автосервисы), потом остальные
    cands.sort(key=lambda x: (-x["price"], x["name"]))
    added = 0
    for lead in cands:
        if added >= max_new:
            break
        if lead["phone"] in known_phones or lead["id"] in known_ids:
            continue
        lead["client_no"] = next_no
        next_no += 1
        leads.append(lead)
        known_phones.add(lead["phone"])
        known_ids.add(lead["id"])
        added += 1

    st = state["city_runs"].setdefault(city["key"], {})
    st.update({"last_run": ts(), "found": len(els), "candidates": len(cands), "added": added,
               "name": city["name"], "pop": city["pop"]})
    state["last_hunter"] = ts()
    save_leads(leads)
    leadsfile.write_clients_file(leads)
    save_state(state)
    log("охотник: " + city["name"] + ": объектов " + str(len(els)) + ", кандидатов " +
        str(len(cands)) + ", добавлено " + str(added) + ", всего " + str(len(leads)))
    return added


def run_cycle(only_city=None, force=False):
    state = load_state()
    leads = load_leads()
    cities = get_cities()
    if not cities:
        log("список городов пуст", "ERROR")
        return 0
    city = pick_city(state, cities, only_city)
    if city is None:
        log("город не найден: " + str(only_city), "ERROR")
        return 0
    return run_city(city, state, leads)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--city", default=None)
    ap.add_argument("--cycles", type=int, default=1)
    ap.add_argument("--refresh-cities", action="store_true")
    a = ap.parse_args()
    if a.refresh_cities:
        get_cities(refresh=True)
    for i in range(max(1, a.cycles)):
        try:
            n = run_cycle(a.city)
        except Exception as e:
            log("охотник упал: " + repr(e)[:300], "ERROR")
            n = 0
        if a.cycles > 1:
            time.sleep(3)
    leads = load_leads()
    print("лидов в базе: " + str(len(leads)))


if __name__ == "__main__":
    main()
# -*- coding: utf-8 -*-
"""Клиент OpenStreetMap: Overpass API и API элементов."""
import re
import time

import requests

from common import log

OVERPASS = "https://overpass-api.de/api/interpreter"
UA = "client-hunter-local/1.0 (personal small-business lead research)"

_session = requests.Session()
_session.headers.update({"User-Agent": UA})


def overpass(query, timeout=200, tries=5):
    """POST в Overpass с ретраями. Возвращает dict."""
    last = ""
    for i in range(tries):
        try:
            r = _session.post(OVERPASS, data={"data": query}, timeout=timeout)
            if r.status_code == 200:
                try:
                    return r.json()
                except Exception:
                    last = "не JSON"
            else:
                last = "HTTP " + str(r.status_code)
                log("overpass " + last + ", попытка " + str(i + 1) + "/" + str(tries), "WARN")
        except Exception as e:
            last = repr(e)[:200]
            log("overpass error " + last + ", попытка " + str(i + 1) + "/" + str(tries), "WARN")
        time.sleep(min(30, 5 * (i + 1)))
    raise RuntimeError("overpass не ответил: " + last)


def fetch_cities(pmin, pmax, timeout=240):
    """Все города/пгт РФ с населением в диапазоне. Список словарей."""
    q = ('[out:json][timeout:180];'
         'area["ISO3166-1"="RU"]->.ru;'
         'node["place"~"^(city|town)$"]["population"](area.ru);'
         'out tags center;')
    data = overpass(q, timeout=timeout)
    out = []
    seen = set()
    for e in data.get("elements", []):
        t = e.get("tags", {}) or {}
        name = (t.get("name") or "").strip()
        pop = int(re.sub(r"\D", "", t.get("population", "") or "") or 0)
        lat = e.get("lat")
        lon = e.get("lon")
        if not name or not pop or lat is None or lon is None:
            continue
        if pop < pmin or pop > pmax:
            continue
        key = name + "|" + ("%.2f" % lat) + "|" + ("%.2f" % lon)
        if key in seen:
            continue
        seen.add(key)
        out.append({"key": key, "name": name, "pop": pop, "lat": lat, "lon": lon})
    out.sort(key=lambda x: -x["pop"])
    return out


def fetch_pois(lat, lon, radius):
    """Бизнесы с телефоном и без тега сайта в радиусе вокруг точки."""
    q = ('[out:json][timeout:150];'
         '('
         'nwr["phone"]["website"!~"."]["contact:website"!~"."](around:' + str(int(radius)) + ',' + str(lat) + ',' + str(lon) + ');'
         'nwr["contact:phone"]["website"!~"."]["contact:website"!~"."](around:' + str(int(radius)) + ',' + str(lat) + ',' + str(lon) + ');'
         ');'
         'out center tags;')
    data = overpass(q, timeout=240)
    return data.get("elements", [])


def fetch_by_ids(ids):
    """ids: список (type, id). Возвращает dict 'type/id' -> элемент."""
    parts = []
    for t, i in ids:
        if t in ("node", "way", "relation"):
            parts.append(t + "(id:" + str(int(i)) + ");")
    if not parts:
        return {}
    q = "[out:json][timeout:150];(" + "".join(parts) + ");out center tags;"
    data = overpass(q, timeout=240)
    out = {}
    for e in data.get("elements", []):
        out[str(e.get("type")) + "/" + str(e.get("id"))] = e
    return out

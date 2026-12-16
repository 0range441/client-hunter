# -*- coding: utf-8 -*-
"""Кнопка «Найти 10 клиентов»: добрать N новых лидов по очереди городов."""
from common import CFG, log, work_lock
from hunter import load_state, load_leads, get_cities, pick_city, run_city


def find_clients(n=10, progress=None, max_cities=15):
    """Ищет n новых лидов. progress(found, target, city_name, added) - callback из потока."""
    with work_lock(timeout=1200):
        state = load_state()
        leads = load_leads()
        cities = get_cities()
        start = len(leads)
        if start >= CFG["max_leads"]:
            return {"added": 0, "leads": [], "cities": [],
                    "message": "Достигнут лимит лидов: " + str(CFG["max_leads"])}

        target = min(n, CFG["max_leads"] - start)
        tried = []
        attempts = 0
        while len(leads) - start < target and attempts < max_cities:
            city = pick_city(state, cities)
            if city is None:
                break
            attempts += 1
            before = len(leads)
            try:
                run_city(city, state, leads, max_new=target - (len(leads) - start))
            except Exception as e:
                log("find_clients: ошибка на городе " + str(city.get("name")) + ": " + repr(e)[:200], "ERROR")
            added_now = len(leads) - before
            tried.append({"city": city.get("name"), "added": added_now})
            log("кнопка: " + str(city.get("name")) + " +" + str(added_now) +
                " (итого " + str(len(leads) - start) + "/" + str(target) + ")")
            if progress:
                try:
                    progress(len(leads) - start, target, city.get("name") or "", added_now)
                except Exception:
                    pass

        return {"added": len(leads) - start, "leads": leads[start:], "cities": tried}

# -*- coding: utf-8 -*-
"""Файл клиенты.txt: ровная таблица фиксированной ширины, обоснование цены отдельным блоком."""
import os
import re
import shutil
from pathlib import Path

from common import CFG, DATA, read_json, write_json, ts

# колонки таблицы (порядок как в примере задания + наши добавки)
HEADER = ["№", "Телефон", "ФИО", "Контакты", "Бизнес", "Цель сайта", "Цена",
          "Город", "Доход (оценка)", "Аудит", "Источник"]
CAPS = [3, 12, 24, 40, 40, 30, 9, 12, 18, 30, 22]
RIGHT_COLS = {0}

GOAL_SHORT = {
    "cafe": "меню, фото, бронь",
    "beauty": "прайс, портфолио, запись",
    "auto": "услуги, цены, заявка",
    "clinic": "услуги, врачи, запись",
    "fitness": "расписание, абонементы",
    "hotel": "номера, фото, бронь",
    "shop": "витрина, цены, заказ",
    "service": "услуги, кейсы, заявка",
    "leisure": "расписание, цены, запись",
    "office": "услуги, кейсы, заявка",
    "other": "услуги, контакты, заявка",
}

FALLBACK_EXAMPLE = [
    "+89545355454", "Абдул Мамут Алексеевич", "tg:@qweqwe inst:@qweqwe",
    "кофейня; шаурмичка", "сделать сайт как для крутой шаурмички",
    "5.000руб", "Всевастополь",
]


def ensure_example():
    """Сохранить оригинал в backup, вернуть 7 полей строки-примера."""
    target = Path(CFG["target_file"])
    backup = DATA / "clients_original_backup.txt"
    DATA.mkdir(parents=True, exist_ok=True)
    if not backup.exists() and target.exists():
        shutil.copyfile(target, backup)
    ex = read_json(DATA / "example_row.json")
    if not isinstance(ex, dict) or len(ex.get("row") or []) < 7:
        ex = {"row": list(FALLBACK_EXAMPLE)}
        write_json(DATA / "example_row.json", ex)
    return ex


def example_row():
    row = list((ensure_example().get("row") or [])[:7])
    while len(row) < 7:
        row.append("—")
    phone, fio, contacts, business, purpose, price, city = row
    return ["1", phone, fio, contacts, business, purpose, price, city, "—", "—", "—"]


def audit_label(lead):
    a = lead.get("audit") or {}
    return a.get("label") or "ожидает проверки"


def contacts_short(lead):
    """Компактно: только существующие соцсети. Нет соцсетей - прочерк."""
    c = lead.get("contacts") or {}
    parts = []
    for k in ("tg", "inst", "tw", "vk", "ok", "fb"):
        v = c.get(k)
        if not v:
            continue
        v = str(v).replace("https://", "").replace("http://", "")
        v = v.replace("vk.com/", "").replace("ok.ru/", "").replace("facebook.com/", "")
        parts.append(k + ":" + v)
    return " ".join(parts) if parts else "—"


def lead_cells(lead, number):
    """11 ячеек строки таблицы."""
    return [
        str(number),
        lead.get("phone", ""),
        lead.get("fio", "не найдено"),
        contacts_short(lead),
        lead.get("business", ""),
        GOAL_SHORT.get(lead.get("group", ""), lead.get("purpose", "")[:30]),
        str(lead.get("price", "")) + " ₽" if lead.get("price") is not None else "—",
        lead.get("city", ""),
        lead.get("income_est", ""),
        audit_label(lead),
        lead.get("source", ""),
    ]


# ---------- рендер ровной таблицы ----------

def _wrap(text, width):
    text = re.sub(r"\s+", " ", str(text)).strip() or "—"
    if len(text) <= width:
        return [text]
    words = text.split(" ")
    lines = []
    cur = ""
    for w in words:
        while len(w) > width:
            if cur:
                lines.append(cur)
                cur = ""
            lines.append(w[:width])
            w = w[width:]
        if not cur:
            cur = w
        elif len(cur) + 1 + len(w) <= width:
            cur += " " + w
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines or [""]


def _widths(rows):
    widths = []
    for i, h in enumerate(HEADER):
        m = max([len(h)] + [len(str(r[i])) for r in rows])
        widths.append(min(CAPS[i], max(m, 1)))
    return widths


def _render_row(cells, widths):
    wrapped = [_wrap(c, w) for c, w in zip(cells, widths)]
    height = max(len(w) for w in wrapped)
    out = []
    for k in range(height):
        parts = []
        for i, w in enumerate(widths):
            v = wrapped[i][k] if k < len(wrapped[i]) else ""
            parts.append(v.rjust(w) if i in RIGHT_COLS else v.ljust(w))
        out.append(" | ".join(parts).rstrip())
    return out


def _table(lines_rows, widths):
    out = [_render_row(HEADER, widths)[0]]
    out.append(" | ".join("-" * w for w in widths))
    for cells in lines_rows:
        out.extend(_render_row(cells, widths))
    return out


def write_clients_file(leads):
    """Полная перезапись клиенты.txt: шапка, ровная таблица, обоснование цены."""
    target = Path(CFG["target_file"])
    target.parent.mkdir(parents=True, exist_ok=True)

    ex = example_row()
    rows = [ex] + [lead_cells(l, l.get("client_no") or (i + 2)) for i, l in enumerate(leads)]
    widths = _widths(rows)

    out = []
    out.append("КЛИЕНТЫ НА САЙТЫ · лидов: " + str(len(leads)) + " · сформировано " + ts())
    out.append("Доход и цена — оценка агента по типу бизнеса и городу, не факт.")
    out.append("Аудит — дата последней сверки записи с OpenStreetMap. Строка №1 — пример из задания.")
    out.append("")
    out.extend(_table(rows, widths))
    out.append("")
    out.append("ПОДРОБНОСТИ И ОБОСНОВАНИЕ ЦЕНЫ")
    out.append("")
    for i, lead in enumerate(leads):
        n = lead.get("client_no") or (i + 2)
        out.append("  " + str(n) + ". " + str(lead.get("business") or lead.get("name") or "") +
                   " · " + str(lead.get("city") or ""))
        out.append("     Цель: " + str(lead.get("purpose") or ""))
        out.append("     Цена " + str(lead.get("price") or "") + " ₽. Основание: " +
                   str(lead.get("price_basis") or ""))
        if lead.get("contacts_line") and lead.get("contacts_line") != "tg:— inst:— tw:—":
            out.append("     Соцсети: " + str(lead.get("contacts_line")))
        if lead.get("status"):
            out.append("     Статус: " + str(lead.get("status")))
        elif lead.get("call_status") and lead.get("call_status") != "не звонил":
            out.append("     Статус звонка: " + str(lead.get("call_status")))
        if lead.get("note"):
            out.append("     Заметка: " + str(lead.get("note")))
        out.append("     Источник: " + str(lead.get("source_url") or lead.get("source") or ""))
        out.append("")
    out.append("Данные OpenStreetMap: © участники OpenStreetMap, ODbL.")
    out.append("Цена и доход — эвристика, не факт. Сайт проверялся только по тегу в OSM.")
    text = "\r\n".join(out) + "\r\n"

    tmp = target.with_name(target.name + ".tmp")
    tmp.write_text(text, encoding="utf-8-sig", newline="")
    os.replace(tmp, target)
    return len(leads)
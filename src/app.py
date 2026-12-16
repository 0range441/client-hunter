# -*- coding: utf-8 -*-
"""ClientHunter 2: сетка карточек-пузырей, карточка клиента, статусы, ПКМ-меню."""
import json
import sys
import threading
import traceback
import webbrowser
from pathlib import Path

import tkinter as tk
from tkinter import ttk, messagebox, font as tkfont

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import hunter
import leadsfile
from common import CFG, DATA, log, work_lock, ts
from finder import find_clients

FONT = "Segoe UI"
# тёмная неоновая тема
BG = "#050912"
CARD = "#0d1626"
TOPBAR = "#070d1b"
DARK = "#e8f1ff"
MUTED = "#7f93b3"
BLUE = "#38bdf8"
GREEN = "#22c55e"
NEON = "#22d3ee"
CARD_HOVER = "#13223a"

STATUSES = ["открыто", "уведомлено", "закрыто"]
STATUS_STYLE = {
    "открыто": {"border": "#22e07a", "bg": "#06301e", "fg": "#7dfac2"},
    "уведомлено": {"border": "#ffb020", "bg": "#3a2703", "fg": "#ffd166"},
    "закрыто": {"border": "#ff4d6d", "bg": "#3a0b18", "fg": "#ff9db0"},
}
STATUS_HOVER = {"открыто": "#5df2a4", "уведомлено": "#ffd166", "закрыто": "#ff7a90"}
GLOW_SPEC = [(14, 0.18), (10, 0.30), (6, 0.46)]


def blend(c1, c2, t):
    """Смешать цвета c1 и c2: t=0 -> c1, t=1 -> c2."""
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    m = [int(round(a[i] * (1 - t) + b[i] * t)) for i in range(3)]
    return "#%02x%02x%02x" % tuple(m)

CARD_H = 128
GAP = 16
PAD = 18
MIN_CARD_W = 320
DRAWER_W = 620

SOCIAL_LABELS = [("tg", "Telegram"), ("inst", "Instagram"), ("tw", "Twitter/X"),
                 ("vk", "VK"), ("ok", "OK"), ("fb", "Facebook")]


def get_status(lead):
    s = (lead.get("status") or "").strip().lower()
    if s in STATUS_STYLE:
        return s
    old = (lead.get("call_status") or "").strip().lower()
    if old in ("отказ", "клиент", "закрыто"):
        return "закрыто"
    if old in ("не дозвонился", "подумает", "уведомлено"):
        return "уведомлено"
    return "открыто"


def contact_url(kind, value):
    v = str(value or "").strip()
    if not v:
        return None
    if v.startswith("http://") or v.startswith("https://"):
        return v
    if kind == "tg":
        return ("https://t.me/" + v[1:]) if v.startswith("@") else ("https://" + v.lstrip("/"))
    if kind == "inst":
        return "https://instagram.com/" + v.lstrip("@")
    if kind == "tw":
        return "https://x.com/" + v.lstrip("@")
    if kind == "vk":
        return "https://" + (v if v.startswith("vk.com") else "vk.com/" + v)
    if kind == "ok":
        return "https://" + (v if v.startswith("ok.ru") else "ok.ru/" + v)
    if kind == "fb":
        return "https://" + (v if v.startswith("facebook.com") else "facebook.com/" + v)
    return None


def address_of(lead):
    t = lead.get("tags_snapshot") or {}
    if t.get("addr:full"):
        return t["addr:full"]
    parts = []
    if t.get("addr:street"):
        parts.append(t["addr:street"])
    if t.get("addr:housenumber"):
        parts.append(t["addr:housenumber"])
    if not parts:
        return "не указан в OSM (смотри точку на карте)"
    return ", ".join(parts)


def export_text(lead):
    """Текст для «Скопировать данные»."""
    t = lead.get("tags_snapshot") or {}
    rows = [
        "Клиент №" + str(lead.get("client_no") or "—") + " · " + (lead.get("name") or ""),
        "Телефон: " + str(lead.get("phone") or ""),
        "ФИО: " + str(lead.get("fio") or ""),
        "Бизнес: " + str(lead.get("business") or ""),
        "Цель сайта: " + str(lead.get("purpose") or ""),
        "Цена: " + str(lead.get("price") or "") + " ₽",
        "Город: " + str(lead.get("city") or ""),
        "Средний доход (оценка): " + str(lead.get("income_est") or ""),
        "Обоснование цены: " + str(lead.get("price_basis") or ""),
        "Контакты: " + str(lead.get("contacts_line") or ""),
    ]
    addr = address_of(lead)
    if "не указан" not in addr:
        rows.append("Адрес: " + addr)
    if t.get("opening_hours"):
        rows.append("Часы работы: " + str(t.get("opening_hours")))
    rows.append("Источник: " + str(lead.get("source_url") or lead.get("source") or ""))
    rows.append("Аудит: " + str((lead.get("audit") or {}).get("label") or ""))
    rows.append("Статус: " + get_status(lead))
    if lead.get("note"):
        rows.append("Заметка: " + str(lead.get("note")))
    return "\n".join(rows)


class ClientHunterApp:
    def __init__(self, root):
        self.root = root
        root.title("ClientHunter — клиенты на сайты")
        root.geometry("1520x920")
        root.minsize(1050, 640)
        root.configure(bg=BG)

        self.leads = hunter.load_leads()
        self.filtered = []
        self.current_id = None
        self.current_lead = None
        self.busy = False
        self.hover_tag = None
        self._tag_leads = {}
        self._bg_ids = {}
        self._glow_ids = {}
        self._font_cache = {}
        self.drawer_open = False
        self._slide_after = None

        self._style()
        self._build_ui()
        self.reload_leads(redraw=True)
        self.status_var.set("Готово. В базе: " + str(len(self.leads)) + ". Клик по карточке — подробности, ПКМ — меню.")

    # ---------- стили/шрифты ----------
    def _style(self):
        st = ttk.Style(self.root)
        try:
            st.theme_use("clam")
        except Exception:
            pass
        st.configure("TCombobox", padding=3, fieldbackground="#0b1526",
                     background="#1e293b", foreground=DARK, arrowcolor=NEON)
        st.map("TCombobox", fieldbackground=[("readonly", "#0b1526")],
               foreground=[("readonly", DARK)])
        try:
            st.configure("Vertical.TScrollbar", background="#1e293b", troughcolor=BG,
                         arrowcolor=NEON, bordercolor=BG)
        except Exception:
            pass

    def _f(self, spec):
        if spec not in self._font_cache:
            fam, size = spec[0], spec[1]
            weight = spec[2] if len(spec) > 2 else "normal"
            self._font_cache[spec] = tkfont.Font(family=fam, size=size, weight=weight)
        return self._font_cache[spec]

    def _clip(self, text, spec, maxw):
        text = str(text or "")
        f = self._f(spec)
        if f.measure(text) <= maxw:
            return text
        while len(text) > 1 and f.measure(text + "…") > maxw:
            text = text[:-1]
        return text + "…"

    # ---------- окно ----------
    def _build_ui(self):
        root = self.root

        top = tk.Frame(root, bg=TOPBAR, padx=20, pady=12)
        top.pack(fill="x")
        left = tk.Frame(top, bg=TOPBAR)
        left.pack(side="left")

        # неоновый заголовок: несколько смещённых теней + светлый текст
        self.title_canvas = tk.Canvas(left, bg=TOPBAR, highlightthickness=0, width=290, height=38)
        self.title_canvas.pack(anchor="w")
        tf = (FONT, 24, "bold")
        for ox, oy in ((-2, 0), (2, 0), (0, -2), (0, 2), (-1, 1), (1, 1), (-1, -1), (1, -1)):
            self.title_canvas.create_text(4 + ox, 19 + oy, text="ClientHunter", fill="#0e7490",
                                          font=tf, anchor="w")
        self.title_canvas.create_text(4, 19, text="ClientHunter", fill="#e0f7ff", font=tf, anchor="w")
        tk.Label(left, text="клиенты без сайта · OpenStreetMap · малые города России",
                 font=(FONT, 10), fg="#5f7a9c", bg=TOPBAR).pack(anchor="w")

        right = tk.Frame(top, bg=TOPBAR)
        right.pack(side="right")
        self.stats_label = tk.Label(right, text="", font=(FONT, 10), fg="#9fb3cc", bg=TOPBAR)
        self.stats_label.pack(side="left", padx=(0, 14))
        self.btn_find = tk.Button(right, text="Найти 10 клиентов", command=self.on_find_click,
                                  font=(FONT, 12, "bold"), bg="#16a34a", fg="#d1fae5",
                                  activebackground="#22c55e", activeforeground="#052e16",
                                  relief="flat", padx=16, pady=8, cursor="hand2")
        self.btn_find.pack(side="left")

        # неоновая линия под шапкой
        tk.Frame(root, bg=NEON, height=2).pack(fill="x")

        bar = tk.Frame(root, bg=BG, padx=16, pady=8)
        bar.pack(fill="x")
        tk.Label(bar, text="Поиск:", bg=BG, fg=DARK, font=(FONT, 10)).pack(side="left")
        self.search_var = tk.StringVar()
        self.search_entry = tk.Entry(bar, textvariable=self.search_var, font=(FONT, 11), width=30,
                                     relief="flat", bd=0, bg="#0b1526", fg=DARK,
                                     insertbackground=NEON, highlightthickness=1,
                                     highlightbackground="#1e3a5f", highlightcolor=NEON)
        self.search_entry.pack(side="left", padx=6, ipady=3)
        self.search_var.trace_add("write", lambda *a: self._apply_filter())

        tk.Label(bar, text="Статус:", bg=BG, fg=DARK, font=(FONT, 10)).pack(side="left", padx=(8, 4))
        self.status_filter = tk.StringVar(value="все")
        self.status_combo = ttk.Combobox(bar, values=["все"] + STATUSES, textvariable=self.status_filter,
                                          state="readonly", width=12)
        self.status_combo.pack(side="left")
        self.status_combo.bind("<<ComboboxSelected>>", lambda e: self._apply_filter())

        self.count_label = tk.Label(bar, text="", bg=BG, fg=MUTED, font=(FONT, 10))
        self.count_label.pack(side="left", padx=10)

        tk.Button(bar, text="Обновить", command=self.reload_leads,
                  font=(FONT, 9), relief="flat", bg="#1b2a41", fg="#cbd5e1",
                  activebackground="#2b4160", activeforeground="white",
                  cursor="hand2").pack(side="right")

        # легенда статусов
        leg = tk.Frame(bar, bg=BG)
        leg.pack(side="right", padx=10)
        for s in STATUSES:
            col = STATUS_STYLE[s]["border"]
            tk.Label(leg, text="● " + s, bg=BG, fg=col, font=(FONT, 10, "bold")).pack(side="left", padx=5)

        self.main = tk.Frame(root, bg=BG)
        self.main.pack(fill="both", expand=True, padx=16, pady=(0, 4))

        self.canvas = tk.Canvas(self.main, bg=BG, highlightthickness=0)
        sb = ttk.Scrollbar(self.main, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=sb.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self.canvas.bind("<Motion>", self._on_motion)
        self.canvas.bind("<MouseWheel>", self._on_wheel_grid)
        self.canvas.bind("<Button-1>", self._on_canvas_click_empty)

        self._build_drawer(self.main)

        self.status_var = tk.StringVar()
        bottom = tk.Label(root, textvariable=self.status_var, bg=BG, fg=MUTED,
                          font=(FONT, 10), anchor="w", padx=16, pady=5)
        bottom.pack(fill="x")
        self.root.bind("<Escape>", lambda e: self._close_drawer())
        self._last_w = 0

    def _build_drawer(self, parent):
        self.drawer = tk.Frame(parent, bg=CARD, width=DRAWER_W, highlightbackground="#1e4b66",
                                highlightthickness=1)
        head = tk.Frame(self.drawer, bg=CARD)
        head.pack(fill="x", padx=18, pady=(12, 0))
        tk.Label(head, text="КАРТОЧКА КЛИЕНТА", font=(FONT, 9, "bold"), fg=MUTED, bg=CARD).pack(side="left")
        tk.Button(head, text="✕ закрыть", command=self._close_drawer, font=(FONT, 9),
                  relief="flat", bg="#1b2a41", fg="#cbd5e1", activebackground="#2b4160",
                  activeforeground="white", cursor="hand2").pack(side="right")

        self.dcanvas = tk.Canvas(self.drawer, bg=CARD, highlightthickness=0)
        dscroll = ttk.Scrollbar(self.drawer, orient="vertical", command=self.dcanvas.yview)
        self.dcanvas.configure(yscrollcommand=dscroll.set)
        dscroll.pack(side="right", fill="y")
        self.dcanvas.pack(side="left", fill="both", expand=True)
        self.dframe = tk.Frame(self.dcanvas, bg=CARD)
        self.dwin = self.dcanvas.create_window((0, 0), window=self.dframe, anchor="nw")
        self.dframe.bind("<Configure>",
                         lambda e: self.dcanvas.configure(scrollregion=self.dcanvas.bbox("all")))
        self.dcanvas.bind("<Configure>",
                          lambda e: self.dcanvas.itemconfigure(self.dwin, width=e.width))
        self.dcanvas.bind("<MouseWheel>", lambda e: self.dcanvas.yview_scroll(int(-e.delta / 120), "units"))
        self._bind_wheel_children(self.dframe, self.dcanvas)

    def _bind_wheel_children(self, widget, canvas):
        for w in widget.winfo_children():
            w.bind("<MouseWheel>", lambda e, c=canvas: c.yview_scroll(int(-e.delta / 120), "units"))
            self._bind_wheel_children(w, canvas)

    # ---------- фильтр/перерисовка ----------
    def _apply_filter(self):
        q = self.search_var.get().strip().lower()
        sf = self.status_filter.get()
        out = []
        for lead in self.leads:
            if sf != "все" and get_status(lead) != sf:
                continue
            hay = " ".join([str(lead.get("name") or ""), str(lead.get("phone") or ""),
                            str(lead.get("city") or ""), str(lead.get("label") or ""),
                            str(lead.get("fio") or ""), str(lead.get("client_no") or "")]).lower()
            if q and q not in hay:
                continue
            out.append(lead)
        self.filtered = out
        self.redraw()

    def reload_leads(self, redraw=True):
        self.leads = hunter.load_leads()
        if self.current_id:
            found = next((l for l in self.leads if l.get("id") == self.current_id), None)
            self.current_lead = found
            if found is None and self.drawer_open:
                self._close_drawer()
            elif found is not None and self.drawer_open:
                self._show_details(found)
        if redraw:
            self._apply_filter()
            self._update_stats()

    def _update_stats(self):
        n = len(self.leads)
        c = {s: 0 for s in STATUSES}
        for l in self.leads:
            c[get_status(l)] += 1
        self.stats_label.config(text="В базе: " + str(n) + " · открыто " + str(c["открыто"]) +
                                    " · уведомлено " + str(c["уведомлено"]) +
                                    " · закрыто " + str(c["закрыто"]))
        self.count_label.config(text="показано " + str(len(self.filtered)) + " из " + str(n))

    def _on_canvas_configure(self, e):
        if abs(e.width - self._last_w) > 4:
            self._last_w = e.width
            self.root.after_idle(self.redraw)

    def _on_wheel_grid(self, e):
        self.canvas.yview_scroll(int(-e.delta / 120), "units")

    def redraw(self):
        c = self.canvas
        c.delete("all")
        self._tag_leads = {}
        self._bg_ids = {}
        self._glow_ids = {}
        self.hover_tag = None

        w = c.winfo_width()
        if w < 100:
            w = 1200
        cols = max(1, int((w - 2 * PAD + GAP) // (MIN_CARD_W + GAP)))
        card_w = (w - 2 * PAD - GAP * (cols - 1)) // cols

        for i, lead in enumerate(self.filtered):
            row, col = divmod(i, cols)
            x = PAD + col * (card_w + GAP)
            y = PAD + row * (CARD_H + GAP)
            tag = "card:" + str(i)
            self._tag_leads[tag] = lead
            self._draw_card(lead, x, y, card_w, tag)

        n = len(self.filtered)
        if n == 0:
            c.create_text(w // 2, 80, text="Ничего не найдено. Измени поиск или нажми «Найти 10 клиентов».",
                          fill=MUTED, font=(FONT, 12))
        rows = (n + cols - 1) // cols if n else 1
        total_h = PAD * 2 + rows * (CARD_H + GAP)
        c.configure(scrollregion=(0, 0, w, total_h))
        self._update_stats()

    def _rounded(self, x1, y1, x2, y2, r, **kw):
        pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
               x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
        return self.canvas.create_polygon(pts, smooth=True, **kw)

    def _draw_card(self, lead, x, y, w, tag):
        c = self.canvas
        st = get_status(lead)
        sty = STATUS_STYLE[st]
        h = CARD_H

        # неоновая аура: несколько расширенных контуров от яркого к фону
        self._glow_ids[tag] = []
        for gw, gt in GLOW_SPEC:
            gid = self._rounded(x, y, x + w, y + h, 18, fill="",
                                outline=blend(sty["border"], BG, gt), width=gw,
                                tags=(tag, "glow"))
            self._glow_ids[tag].append(gid)
        bg = self._rounded(x, y, x + w, y + h, 18, fill=CARD, outline=sty["border"], width=2,
                           tags=(tag, "bgcard"))
        self._bg_ids[tag] = bg

        # статус-пилюля
        btxt = "●  " + st.upper()
        bfont = (FONT, 8, "bold")
        bw = self._f(bfont).measure(btxt) + 22
        bx, by = x + 16, y + 12
        self._rounded(bx, by, bx + bw, by + 24, 12, fill=sty["bg"], outline="", tags=(tag,))
        c.create_text(bx + bw / 2, by + 12, text=btxt, fill=sty["fg"], font=bfont, tags=(tag,))
        c.create_text(x + w - 16, y + 12, text="№ " + str(lead.get("client_no") or "—"), anchor="ne",
                      fill=NEON, font=(FONT, 11, "bold"), tags=(tag,))

        # бизнес: название + специализация
        name = self._clip(lead.get("name") or "—", (FONT, 15, "bold"), w - 32)
        c.create_text(x + 16, y + 46, text=name, anchor="w", fill=DARK,
                      font=(FONT, 15, "bold"), tags=(tag,))
        spec = self._clip(lead.get("label") or "—", (FONT, 10), w - 32)
        c.create_text(x + 16, y + 69, text=spec, anchor="w", fill=MUTED,
                      font=(FONT, 10), tags=(tag,))

        # телефон + цена
        c.create_text(x + 16, y + h - 24, text=lead.get("phone") or "", anchor="w",
                      fill=DARK, font=("Consolas", 15, "bold"), tags=(tag,))
        price = lead.get("price")
        pr = (format(int(price), ",").replace(",", " ") + " ₽") if price is not None else "—"
        c.create_text(x + w - 16, y + h - 24, text=pr, anchor="e", fill=DARK,
                      font=(FONT, 15, "bold"), tags=(tag,))

        c.tag_bind(tag, "<Button-1>", lambda e, tg=tag: self._on_card_click(tg))
        c.tag_bind(tag, "<Button-3>", lambda e, tg=tag: self._show_context_menu(e, tg))

    def _on_card_click(self, tag):
        lead = self._tag_leads.get(tag)
        if lead:
            self.current_id = lead.get("id")
            self.current_lead = lead
            self._show_details(lead)
            self._open_drawer()

    def _on_canvas_click_empty(self, event):
        cur = self.canvas.find_withtag("current")
        if not cur:
            return
        # если кликнули по пустому месту вне карточки - ничего не делаем

    def _on_motion(self, event):
        cur = self.canvas.find_withtag("current")
        tag = None
        for it in cur:
            for t in self.canvas.gettags(it):
                if t.startswith("card:"):
                    tag = t
                    break
            if tag:
                break
        if tag == self.hover_tag:
            return
        if self.hover_tag and self.hover_tag in self._bg_ids:
            self._paint_card_state(self.hover_tag, False)
        self.hover_tag = tag
        if tag and tag in self._bg_ids:
            self._paint_card_state(tag, True)
            self.canvas.config(cursor="hand2")
        else:
            self.canvas.config(cursor="")

    def _paint_card_state(self, tag, hovered):
        lead = self._tag_leads.get(tag)
        if not lead:
            return
        st = get_status(lead)
        accent = STATUS_HOVER[st] if hovered else STATUS_STYLE[st]["border"]
        for gid, (gw, gt) in zip(self._glow_ids.get(tag, []), GLOW_SPEC):
            self.canvas.itemconfigure(gid, outline=blend(accent, BG, gt * (0.6 if hovered else 1.0)))
        self.canvas.itemconfigure(self._bg_ids[tag], width=4 if hovered else 2,
                                  fill=CARD_HOVER if hovered else CARD, outline=accent)

    # ---------- ПКМ-меню ----------
    def _show_context_menu(self, event, tag):
        lead = self._tag_leads.get(tag)
        if not lead:
            return
        lead_id = lead.get("id")
        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(label="№ " + str(lead.get("client_no") or "—") + " · " + (lead.get("name") or "Клиент"), state="disabled")
        menu.add_separator()
        for s in STATUSES:
            mark = "  ✓" if get_status(lead) == s else ""
            menu.add_command(label="Статус: " + s + mark,
                             command=lambda sid=lead_id, st=s: self._set_status(sid, st))
        menu.add_separator()
        menu.add_command(label="Скопировать данные", command=lambda lid=lead_id: self._copy_data(lid))
        menu.add_command(label="Скопировать телефон", command=lambda lid=lead_id: self._copy_phone_id(lid))
        menu.add_separator()
        menu.add_command(label="Удалить клиента", command=lambda lid=lead_id: self._delete_lead(lid))
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    # ---------- операции с лидом ----------
    def _find_lead(self, lead_id):
        return next((l for l in self.leads if l.get("id") == lead_id), None)

    def _set_status(self, lead_id, status):
        if status not in STATUSES:
            return
        try:
            with work_lock(timeout=240):
                leads = hunter.load_leads()
                for l in leads:
                    if l.get("id") == lead_id:
                        l["status"] = status
                        break
                hunter.save_leads(leads)
                leadsfile.write_clients_file(leads)
            self.reload_leads()
            self.status_var.set("Статус: " + status + " · " + str((self._find_lead(lead_id) or {}).get("name") or ""))
        except Exception as e:
            log("app: ошибка статуса: " + repr(e)[:200], "ERROR")
            self.status_var.set("Не поменялся статус: " + repr(e)[:150])

    def _copy_data(self, lead_id):
        lead = self._find_lead(lead_id)
        if not lead:
            return
        try:
            text = export_text(lead)
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
            self.root.update()
            self.status_var.set("Данные скопированы: " + str(lead.get("name") or ""))
        except Exception as e:
            self.status_var.set("Не скопировалось: " + repr(e)[:150])

    def _copy_phone_id(self, lead_id):
        lead = self._find_lead(lead_id)
        if not lead:
            return
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(lead.get("phone") or "")
            self.root.update()
            self.status_var.set("Скопировано в буфер: " + str(lead.get("phone") or ""))
        except Exception as e:
            self.status_var.set("Не скопировалось: " + repr(e)[:150])

    def _delete_lead(self, lead_id):
        lead = self._find_lead(lead_id)
        if not lead:
            return
        name = lead.get("name") or lead.get("phone") or "клиента"
        if not messagebox.askyesno("Удалить клиента",
                                    "Удалить «" + name + "» из базы и из клиенты.txt?\n"
                                    "Копия останется в data/deleted.jsonl."):
            return
        try:
            with work_lock(timeout=240):
                leads = hunter.load_leads()
                target = next((l for l in leads if l.get("id") == lead_id), None)
                if target is not None:
                    with open(DATA / "deleted.jsonl", "a", encoding="utf-8") as f:
                        f.write(json.dumps({"deleted_at": ts(), "lead": target}, ensure_ascii=False) + "\n")
                    leads = [l for l in leads if l.get("id") != lead_id]
                    hunter.save_leads(leads)
                    leadsfile.write_clients_file(leads)
            if self.current_id == lead_id:
                self.current_id = None
                self.current_lead = None
                self._close_drawer()
            self.reload_leads()
            self.status_var.set("Удалён: " + name)
        except Exception as e:
            log("app: ошибка удаления: " + repr(e)[:200], "ERROR")
            self.status_var.set("Не удалилось: " + repr(e)[:150])

    # ---------- карточка клиента ----------
    def _open_drawer(self):
        if self.drawer_open:
            return
        self.drawer_open = True
        self.drawer.place(relx=1.0, y=0, relheight=1.0, anchor="ne", width=DRAWER_W, x=DRAWER_W)
        self._slide(0)

    def _slide(self, step):
        total = 12
        if not self.drawer_open:
            return
        t = step / float(total)
        eased = 1 - (1 - t) * (1 - t)
        x = int(DRAWER_W * (1 - eased))
        self.drawer.place_configure(x=x)
        if step < total:
            self._slide_after = self.root.after(12, lambda: self._slide(step + 1))

    def _close_drawer(self):
        if not self.drawer_open:
            return
        self.drawer_open = False
        if self._slide_after:
            try:
                self.root.after_cancel(self._slide_after)
            except Exception:
                pass
        self.drawer.place_forget()
        self.current_id = None
        self.current_lead = None

    def _link(self, parent, text, url):
        lab = tk.Label(parent, text=text, font=(FONT, 10, "underline"), bg=CARD, fg=BLUE, cursor="hand2")
        lab.bind("<Button-1>", lambda e, u=url: webbrowser.open(u))
        return lab

    def _field(self, parent, label, value, width=17, wrap=380):
        row = tk.Frame(parent, bg=CARD)
        row.pack(fill="x", padx=20, pady=3)
        tk.Label(row, text=label, font=(FONT, 10), bg=CARD, fg=MUTED,
                 width=width, anchor="nw").pack(side="left", anchor="n")
        txt = str(value) if value not in (None, "") else "—"
        lbl = tk.Label(row, text=txt, font=(FONT, 10), bg=CARD, fg=DARK,
                       anchor="w", justify="left", wraplength=wrap)
        lbl.pack(side="left", fill="x", expand=True)
        return lbl

    def _show_details(self, lead):
        for w in self.dframe.winfo_children():
            w.destroy()
        f = self.dframe

        tk.Label(f, text=lead.get("name") or "", font=(FONT, 20, "bold"), bg=CARD, fg=DARK,
                 anchor="w", justify="left", wraplength=540).pack(fill="x", padx=20, pady=(10, 0))
        no = lead.get("client_no")
        sub = (("№ " + str(no) + " · ") if no else "") + (lead.get("label") or "") + " · " + (lead.get("city") or "") + " (" + \
              format(int(lead.get("city_pop") or 0), ",d").replace(",", " ") + " чел.)"
        tk.Label(f, text=sub, font=(FONT, 10), bg=CARD, fg=MUTED, anchor="w").pack(fill="x", padx=20)

        # статус-кнопки
        sf = tk.Frame(f, bg=CARD)
        sf.pack(fill="x", padx=20, pady=(10, 0))
        cur = get_status(lead)
        for s in STATUSES:
            sty = STATUS_STYLE[s]
            active = (s == cur)
            tk.Button(sf, text=s, font=(FONT, 9, "bold"), bg=sty["bg"], fg=sty["fg"],
                      relief="sunken" if active else "flat",
                      bd=2 if active else 0, padx=10, pady=4, cursor="hand2",
                      command=lambda st=s: self._set_status(self.current_id, st)).pack(side="left", padx=(0, 6))

        # телефон и кнопки
        prow = tk.Frame(f, bg=CARD)
        prow.pack(fill="x", padx=20, pady=(10, 2))
        tk.Label(prow, text=lead.get("phone") or "", font=("Consolas", 20, "bold"),
                 bg=CARD, fg=DARK).pack(side="left")
        for text, cmd, bcol in (
                ("Копировать", lambda: self._copy_phone_id(self.current_id), "#1b2a41"),
                ("На карте", self._open_map, "#0e3a4a"),
                ("Карточка OSM", self._open_source, "#1b2a41")):
            tk.Button(prow, text=text, command=cmd, font=(FONT, 9), relief="flat",
                      bg=bcol, fg="#dbeafe", activebackground="#2b4160",
                      activeforeground="white", cursor="hand2").pack(side="left", padx=6)

        ttk.Separator(f, orient="horizontal").pack(fill="x", padx=20, pady=8)

        self._field(f, "ФИО", lead.get("fio"))
        self._field(f, "Цель сайта", lead.get("purpose"))
        self._field(f, "Цена", str(lead.get("price", "")) + " ₽")
        self._field(f, "Доход (оценка)", lead.get("income_est"))
        self._field(f, "Основание цены", lead.get("price_basis"))
        self._field(f, "Адрес", address_of(lead))

        t = lead.get("tags_snapshot") or {}
        if t.get("opening_hours"):
            self._field(f, "Часы работы", t.get("opening_hours"))
        self._field(f, "Сайт", "в OSM не указан (тег website отсутствует)")

        coords = lead.get("coords") or [None, None]
        lat, lon = coords[0], coords[1]
        if lat is not None and lon is not None:
            self._field(f, "Координаты", format(float(lat), ".6f") + ", " + format(float(lon), ".6f"))

        crow = tk.Frame(f, bg=CARD)
        crow.pack(fill="x", padx=20, pady=3)
        tk.Label(crow, text="Соцсети", font=(FONT, 10), bg=CARD, fg=MUTED,
                 width=17, anchor="nw").pack(side="left", anchor="n")
        box = tk.Frame(crow, bg=CARD)
        box.pack(side="left", fill="x", expand=True)
        contacts = lead.get("contacts") or {}
        shown = 0
        for kind, title in SOCIAL_LABELS:
            val = contacts.get(kind)
            if not val:
                continue
            url = contact_url(kind, val)
            if not url:
                continue
            if shown:
                tk.Label(box, text="  ·  ", bg=CARD, fg=MUTED).pack(side="left")
            self._link(box, title + ": " + str(val), url).pack(side="left")
            shown += 1
        if not shown:
            tk.Label(box, text="— (в OSM не указаны)", font=(FONT, 10), bg=CARD, fg=DARK).pack(side="left")

        audit = lead.get("audit") or {}
        a_status = audit.get("status") or "ожидает"
        a_col = GREEN if a_status == "подтверждено" else ("#fbbf24" if a_status == "подозрение" else ("#f87171" if a_status == "опровергнуто" else MUTED))
        arow = tk.Frame(f, bg=CARD)
        arow.pack(fill="x", padx=20, pady=3)
        tk.Label(arow, text="Аудит", font=(FONT, 10), bg=CARD, fg=MUTED,
                 width=17, anchor="nw").pack(side="left", anchor="n")
        tk.Label(arow, text=audit.get("label") or "ожидает проверки", font=(FONT, 10, "bold"),
                 bg=CARD, fg=a_col, anchor="w", justify="left", wraplength=430).pack(side="left", fill="x", expand=True)
        if audit.get("reasons"):
            tk.Label(arow, text=" ; ".join(audit.get("reasons"))[:400], font=(FONT, 9),
                     bg=CARD, fg=MUTED).pack(side="left", padx=8)

        srow = tk.Frame(f, bg=CARD)
        srow.pack(fill="x", padx=20, pady=3)
        tk.Label(srow, text="Источник", font=(FONT, 10), bg=CARD, fg=MUTED,
                 width=17, anchor="nw").pack(side="left", anchor="n")
        self._link(srow, str(lead.get("source") or ""), lead.get("source_url") or "https://www.openstreetmap.org").pack(side="left")

        ttk.Separator(f, orient="horizontal").pack(fill="x", padx=20, pady=10)

        tk.Label(f, text="Заметка", font=(FONT, 11, "bold"), bg=CARD, fg=DARK, anchor="w").pack(fill="x", padx=20)
        self.note_text = tk.Text(f, height=4, font=(FONT, 10), wrap="word",
                                 relief="flat", bd=0, bg="#08111f", fg=DARK,
                                 insertbackground=NEON, highlightthickness=1,
                                 highlightbackground="#1e3a5f", highlightcolor=NEON)
        self.note_text.pack(fill="x", padx=20, pady=6)
        self.note_text.insert("1.0", lead.get("note") or "")
        nrow = tk.Frame(f, bg=CARD)
        nrow.pack(fill="x", padx=20, pady=(0, 18))
        tk.Button(nrow, text="Сохранить заметку", command=self._save_note,
                  font=(FONT, 10, "bold"), bg="#0e7490", fg="#e0f7ff",
                  activebackground="#22d3ee", activeforeground="#04263a",
                  relief="flat", padx=12, pady=4, cursor="hand2").pack(side="left")

        self._bind_wheel_children(self.dframe, self.dcanvas)
        self.dcanvas.yview_moveto(0)

    def _current_note(self):
        return self.note_text.get("1.0", "end-1c").strip() if hasattr(self, "note_text") else ""

    def _save_note(self):
        lead = self.current_lead
        if not lead:
            return
        note = self._current_note()
        try:
            with work_lock(timeout=240):
                leads = hunter.load_leads()
                for item in leads:
                    if item.get("id") == lead.get("id"):
                        item["note"] = note
                        break
                hunter.save_leads(leads)
                leadsfile.write_clients_file(leads)
            self.reload_leads()
            self.status_var.set("Заметка сохранена")
        except Exception as e:
            log("app: не сохранилась заметка: " + repr(e)[:200], "ERROR")
            self.status_var.set("Не сохранилось: " + repr(e)[:200])

    def _open_map(self):
        lead = self.current_lead
        if not lead:
            return
        coords = lead.get("coords") or [None, None]
        if coords[0] is None:
            self.status_var.set("У этого лида нет координат")
            return
        lat, lon = coords
        url = "https://www.openstreetmap.org/?mlat=" + str(lat) + "&mlon=" + str(lon) + \
              "#map=17/" + str(lat) + "/" + str(lon)
        webbrowser.open(url)

    def _open_source(self):
        lead = self.current_lead
        if not lead:
            return
        webbrowser.open(lead.get("source_url") or "https://www.openstreetmap.org")

    # ---------- поиск ----------
    def on_find_click(self):
        if self.busy:
            return
        self.busy = True
        self.btn_find.config(state="disabled", text="Ищу 10 клиентов...")
        self.status_var.set("Ищу 10 новых клиентов. Это может занять пару минут...")
        threading.Thread(target=self._find_worker, daemon=True).start()

    def _find_worker(self):
        try:
            res = find_clients(10, progress=self._on_progress_threadsafe)
            self.root.after(0, self._find_done, res)
        except Exception:
            err = traceback.format_exc()[-1200:]
            log("app: ошибка поиска: " + err, "ERROR")
            self.root.after(0, self._find_done, {"added": 0, "leads": [], "error": err})

    def _on_progress_threadsafe(self, found, target, city, added):
        txt = "Ищу... " + str(found) + " из " + str(target) + " · " + str(city) + ": +" + str(added)
        try:
            self.root.after(0, self.status_var.set, txt)
        except Exception:
            pass

    def _find_done(self, res):
        self.busy = False
        self.btn_find.config(state="normal", text="Найти 10 клиентов")
        self.reload_leads()
        if res.get("error"):
            last = str(res["error"]).strip().splitlines()[-1][:200]
            self.status_var.set("Поиск упал: " + last)
            return
        n = res.get("added", 0)
        if n:
            self.status_var.set("Готово: найдено " + str(n) + " новых клиентов. Всего в базе: " +
                                str(len(self.leads)))
        else:
            self.status_var.set("Новых клиентов не нашлось. Можно нажать ещё раз.")


def main():
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    root = tk.Tk()
    app = ClientHunterApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
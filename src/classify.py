# -*- coding: utf-8 -*-
"""Классификация бизнеса, цель сайта, оценка дохода и цены.

Важно: доход и цена - эвристика, не факт. Формула описана в README.
"""
import re

# ---------- названия категорий ----------
SHOP = {
    "beauty": "салон красоты", "hairdresser": "парикмахерская", "massage": "массажный салон",
    "tattoo": "тату-салон", "cosmetics": "магазин косметики", "perfumery": "парфюмерный магазин",
    "bakery": "пекарня", "pastry": "кондитерская", "confectionery": "кондитерская",
    "florist": "цветочный магазин", "garden_centre": "садовый центр", "pet": "зоомагазин",
    "pet_grooming": "груминг", "car_repair": "автосервис", "tyres": "шиномонтаж",
    "car_wash": "автомойка", "car_parts": "автозапчасти", "car": "автосалон",
    "car_rental": "прокат авто", "motorcycle_repair": "мотосервис",
    "clothes": "магазин одежды", "shoes": "обувной магазин", "bag": "магазин сумок",
    "fashion": "магазин одежды", "boutique": "бутик", "tailor": "ателье",
    "fabric": "магазин тканей", "sewing": "ателье", "jewelry": "ювелирный магазин",
    "watches": "часовой магазин", "optician": "оптика", "mobile_phone": "салон связи",
    "electronics": "электроника", "computer": "компьютерная техника",
    "furniture": "мебельный магазин", "interior_decoration": "салон интерьера",
    "houseware": "товары для дома", "kitchen": "кухни и мебель",
    "doityourself": "стройматериалы", "hardware": "хозтовары", "paint": "магазин красок",
    "garden_centre ": "садовый центр", "doors": "двери", "windows": "окна",
    "tiles": "плитка", "flooring": "напольные покрытия", "bathroom_furnishing": "сантехника",
    "trade": "стройматериалы", "sports": "спорттовары", "bicycle": "веломагазин",
    "outdoor": "туристические товары", "hunting": "охотничьи товары",
    "fishing": "рыболовные товары", "weapons": "оружейный магазин",
    "toys": "детские игрушки", "children": "детские товары", "baby_goods": "товары для малышей",
    "books": "книжный магазин", "stationery": "канцтовары", "news": "киоск печати",
    "photo": "фототовары", "art": "художественный магазин", "musical_instrument": "музыкальные инструменты",
    "music": "музыкальный магазин", "gift": "сувенирный магазин", "party": "праздничные товары",
    "variety_store": "магазин товаров", "general": "магазин", "department_store": "универмаг",
    "supermarket": "продуктовый магазин", "convenience": "продуктовый магазин",
    "greengrocer": "овощи и фрукты", "butcher": "мясной магазин", "seafood": "рыбный магазин",
    "dairy": "молочные продукты", "cheese": "сырный магазин", "deli": "гастрономия",
    "beverages": "напитки", "alcohol": "алкомаркет", "wine": "винный магазин",
    "tobacco": "табачный магазин", "e-cigarette": "вейп-шоп", "coffee": "кофейный магазин",
    "tea": "чайный магазин", "farm": "фермерские продукты", "food": "продуктовый магазин",
    "health_food": "здоровое питание", "medical_supply": "медтехника",
    "chemist": "аптека", "drugstore": "аптека", "swimming_pool": "прокат бассейнов",
    "ski": "прокат снаряжения", "dry_cleaning": "химчистка", "laundry": "прачечная",
    "copyshop": "копицентр", "printing": "типография", "travel_agency": "турагентство",
    "estate_agent": "агентство недвижимости", "insurance": "страховое агентство",
    "bookmaker": None, "lottery": None, "money_lender": None, "pawnbroker": "ломбард",
    "funeral": "ритуальные услуги", "storage_rental": "складские услуги",
    "rental": "прокат", "tool_rental": "прокат инструмента", "vacant": None, "no": None,
}

AMENITY = {
    "cafe": "кафе", "restaurant": "ресторан", "bar": "бар", "pub": "паб",
    "fast_food": "фастфуд", "ice_cream": "кафе-мороженое", "food_court": "фуд-корт",
    "nightclub": "ночной клуб", "biergarten": "пивной сад",
    "dentist": "стоматология", "clinic": "клиника", "doctors": "врачебный кабинет",
    "veterinary": "ветклиника", "pharmacy": "аптека",
    "driving_school": "автошкола", "language_school": "языковая школа",
    "music_school": "музыкальная школа", "dance_school": "танцевальная студия",
    "training": "учебный центр", "childcare": "частный детский сад",
    "kindergarten": None, "school": None, "library": None, "post_office": None,
    "police": None, "courthouse": None, "townhall": None, "fire_station": None,
    "university": None, "college": None, "hospital": None, "prison": None,
    "social_facility": None, "nursing_home": None, "atm": None, "bank": None,
    "bureau_de_change": None, "vending_machine": None, "toilets": None,
    "parking": None, "fuel": None, "car_wash": "автомойка", "car_rental": "прокат авто",
    "marketplace": None, "public_bath": "баня", "sauna": "баня",
}

OFFICE = {
    "company": "организация", "lawyer": "юридические услуги", "notary": "нотариус",
    "accountant": "бухгалтерские услуги", "estate_agent": "агентство недвижимости",
    "insurance": "страховое агентство", "it": "IT-компания",
    "consulting": "консалтинг", "advertising_agency": "рекламное агентство",
    "photographer": "фотостудия", "employment_agency": "кадровое агентство",
    "travel_agent": "турагентство", "tax_advisor": "налоговый консультант",
    "financial": "финансовая организация", "telecommunication": "связь",
    "educational_institution": "учебный центр", "research": "научная организация",
    "coworking": "коворкинг", "logistics": "грузоперевозки", "moving_company": "грузоперевозки",
    "architect": "архитектурное бюро", "engineer": "проектные работы",
    "graphic_design": "дизайн-студия", "security": "охранные услуги",
}

HEALTH = {
    "dentist": "стоматология", "clinic": "клиника", "doctor": "врачебный кабинет",
    "veterinary": "ветклиника", "physiotherapist": "физиотерапия", "psychotherapist": "психолог",
    "alternative": "альтернативная медицина", "optometrist": "оптика",
    "midwife": "акушерский кабинет", "podologist": "подология", "massage": "массаж",
    "laboratory": "медлаборатория", "pharmacy": "аптека",
    "hospital": None, "rehabilitation": "реабилитация",
}

CRAFT = {
    "carpenter": "столярная мастерская", "electronics_repair": "ремонт электроники",
    "shoemaker": "ремонт обуви", "tailor": "ателье", "photographer": "фотограф",
    "printer": "типография", "painter": "малярные работы", "plumber": "сантехнические работы",
    "electrician": "электромонтаж", "hvac": "монтаж кондиционеров",
    "roofer": "кровельные работы", "joiner": "столярные работы",
    "metal_construction": "металлоконструкции", "window_construction": "окна",
    "tiler": "плиточные работы", "glaziery": "остекление", "signmaker": "рекламные вывески",
    "jeweller": "ювелирная мастерская", "watchmaker": "ремонт часов",
    "upholsterer": "перетяжка мебели", "key_cutter": "изготовление ключей",
    "lock_smith": "вскрытие замков", "hairdresser": "парикмахерская",
}

LEISURE = {
    "fitness_centre": "фитнес-центр", "sports_centre": "спортивный центр",
    "dance": "танцевальная студия", "escape_game": "квест-комната",
    "bowling_alley": "боулинг", "miniature_golf": "мини-гольф",
    "amusement_arcade": "игровые автоматы", "trampoline_park": "батутный парк",
    "swimming_pool": "бассейн", "sauna": "баня", "spa": "спа-салон",
    "yoga": "йога-студия", "pilates": "пилатес-студия", "horse_riding": "конный клуб",
    "ice_rink": "ледовый каток", "playground": None, "park": None, "garden": None,
    "pitch": None, "fitness_station": None, "common": None,
}

TOURISM = {
    "hotel": "гостиница", "guest_house": "гостевой дом", "hostel": "хостел",
    "motel": "мотель", "museum": "музей", "gallery": "галерея",
    "apartment": "квартиры посуточно", "camp_site": "кемпинг", "resort": "база отдыха",
    "attraction": None, "viewpoint": None, "picnic_site": None, "information": None,
    "zoo": None, "theme_park": "парк развлечений",
}

CHAIN_WORDS = [
    "пятёрочка", "пятерочка", "магнит", "дикси", "л'этуаль", "летуаль", "dns",
    "мтс", "мегафон", "билайн", "теле2", "сбербанк", "втб", "почта россии",
    "kfc", "rostic", "ростикс", "вкусно", "burger king", "ozon", "wildberries",
    "fix price", "фикс прайс", "светофор", "красное&белое", "бристоль", "детский мир",
    "кари", "поликлиника", "библиотека", "детский сад", "администрация", "мфц",
    "т-банк", "тинькофф", "альфа-банк", "газпром", "лукойл", "роснефть",
    "татнефть", "хофф", "посуда центр", "табрис", "монетка", "золотое яблоко",
    "рив гош", "декатлон", "спортмастер", "республика", "библио-глобус",
    "самбери", "глобус", "лента", "окей", "ашан", "верный", "ярче", "бахетле",
]

# группы для цели сайта, дохода, цены
SHOP_GROUPS = {
    "beauty": "beauty", "hairdresser": "beauty", "massage": "beauty", "tattoo": "beauty",
    "car_repair": "auto", "tyres": "auto", "car_wash": "auto", "car_parts": "auto",
    "car": "auto", "car_rental": "auto", "motorcycle_repair": "auto",
    "bakery": "cafe", "pastry": "cafe", "confectionery": "cafe", "coffee": "cafe",
    "furniture": "shop", "interior_decoration": "shop", "kitchen": "shop",
    "doityourself": "shop", "hardware": "shop", "paint": "shop", "tiles": "shop",
    "flooring": "shop", "bathroom_furnishing": "shop", "doors": "shop", "windows": "shop",
    "jewelry": "shop", "watches": "shop", "optician": "clinic", "pharmacy": "shop",
    "chemist": "shop", "drugstore": "shop",
    "sports": "shop", "bicycle": "shop", "outdoor": "shop", "hunting": "shop",
    "fishing": "shop", "weapons": "shop", "toys": "shop", "children": "shop",
    "baby_goods": "shop", "books": "shop", "stationery": "shop", "gift": "shop",
    "party": "shop", "florist": "shop", "pet": "shop", "pet_grooming": "beauty",
    "travel_agency": "service", "estate_agent": "service", "insurance": "service",
    "dry_cleaning": "service", "laundry": "service", "copyshop": "service",
    "printing": "service", "tailor": "service", "sewing": "service", "funeral": "service",
}

GROUP_META = {
    "cafe":        {"purpose": "сайт с меню, фото зала и блюд, картой и кнопкой брони/заказа", "income": (60, 110), "price": 6000, "note": "меню, фото, бронь"},
    "beauty":      {"purpose": "сайт с прайсом, портфолио, онлайн-записью и картой", "income": (55, 100), "price": 6500, "note": "прайс, портфолио, запись"},
    "auto":        {"purpose": "сайт с перечнем услуг, ценами, формой заявки и картой", "income": (80, 160), "price": 8000, "note": "услуги, заявки, карта"},
    "clinic":      {"purpose": "сайт с услугами, специалистами, ценами и записью онлайн", "income": (100, 200), "price": 9000, "note": "услуги, врачи, запись"},
    "fitness":     {"purpose": "сайт с расписанием, абонементами, фото зала и записью", "income": (60, 110), "price": 7000, "note": "расписание, абонементы"},
    "hotel":       {"purpose": "сайт с номерами, фото, ценами и бронью", "income": (70, 140), "price": 8000, "note": "номера, фото, бронь"},
    "shop":        {"purpose": "сайт-витрина с товарами, ценами, картой и формой заказа", "income": (50, 100), "price": 5500, "note": "витрина, прайс, заявка"},
    "service":     {"purpose": "сайт-визитка: услуги, цены, примеры работ, контакты и заявка", "income": (60, 120), "price": 7000, "note": "услуги, кейсы, заявка"},
    "leisure":     {"purpose": "сайт с описанием, расписанием, ценами и записью", "income": (60, 110), "price": 6500, "note": "расписание, цены, запись"},
    "office":      {"purpose": "сайт-визитка: услуги, кейсы, команда, контакты и форма заявки", "income": (70, 140), "price": 7500, "note": "услуги, кейсы, заявка"},
    "other":       {"purpose": "сайт-визитка: услуги, цены, контакты, карта и форма заявки", "income": (50, 100), "price": 5500, "note": "визитка, контакты, заявка"},
}


def _norm(s):
    return re.sub(r"\s+", " ", (s or "").strip().lower().replace("ё", "е"))


def is_chain(tags, name):
    n = _norm(name)
    if any(w in n for w in CHAIN_WORDS):
        return True
    for k in ("brand", "brand:wikidata", "brand:wikipedia", "wikidata"):
        if tags.get(k):
            return True
    return False


def classify(tags):
    """Вернёт dict: label, group, purpose. None если это не подходящий бизнес."""
    name = (tags.get("name") or "").strip()
    if not name or is_chain(tags, name):
        return None

    candidates = []
    a = tags.get("amenity")
    if a:
        candidates.append(("amenity", a))
    s = tags.get("shop")
    if s:
        candidates.append(("shop", s))
    o = tags.get("office")
    if o:
        candidates.append(("office", o))
    h = tags.get("healthcare")
    if h:
        candidates.append(("healthcare", h))
    c = tags.get("craft")
    if c:
        candidates.append(("craft", c))
    l = tags.get("leisure")
    if l:
        candidates.append(("leisure", l))
    t = tags.get("tourism")
    if t:
        candidates.append(("tourism", t))

    if not candidates:
        return None

    for kind, val in candidates:
        label = None
        group = "other"
        if kind == "amenity":
            if val in AMENITY and AMENITY[val] is None:
                return None
            label = AMENITY.get(val)
            if val in ("cafe", "restaurant", "bar", "pub", "fast_food", "ice_cream", "food_court", "nightclub", "biergarten"):
                group = "cafe"
            elif val in ("dentist", "clinic", "doctors", "veterinary", "pharmacy"):
                group = "clinic" if val != "pharmacy" else "shop"
            elif val in ("driving_school", "language_school", "music_school", "dance_school", "training", "childcare"):
                group = "leisure" if val == "dance_school" else "service"
            elif val in ("public_bath", "sauna"):
                group = "leisure"
            elif val == "car_wash":
                group = "auto"
            elif val == "car_rental":
                group = "auto"
        elif kind == "shop":
            if val in SHOP and SHOP[val] is None:
                return None
            label = SHOP.get(val) or "магазин"
            group = SHOP_GROUPS.get(val, "shop")
        elif kind == "office":
            if val in OFFICE and OFFICE[val] is None:
                return None
            label = OFFICE.get(val)
            group = "office"
        elif kind == "healthcare":
            if val in HEALTH and HEALTH[val] is None:
                return None
            label = HEALTH.get(val)
            group = "clinic"
        elif kind == "craft":
            label = CRAFT.get(val)
            group = "service"
        elif kind == "leisure":
            if val in LEISURE and LEISURE[val] is None:
                return None
            label = LEISURE.get(val)
            group = "fitness" if val in ("fitness_centre", "sports_centre", "dance", "swimming_pool", "yoga", "pilates") else "leisure"
        elif kind == "tourism":
            if val in TOURISM and TOURISM[val] is None:
                return None
            label = TOURISM.get(val)
            group = "hotel" if val in ("hotel", "guest_house", "hostel", "motel", "apartment", "camp_site", "resort") else "leisure"

        if label:
            meta = GROUP_META.get(group, GROUP_META["other"])
            return {"label": label, "group": group, "purpose": meta["purpose"]}

    return None


def assess(group, label, pop):
    """Оценка дохода и цены. Возвращает (income, price, basis)."""
    meta = GROUP_META.get(group, GROUP_META["other"])
    lo, hi = meta["income"]
    price = meta["price"]
    if pop >= 150000:
        price += 1000
    elif pop < 50000:
        price -= 1000
    price = max(4000, min(10000, price))
    price = int(round(price / 500.0) * 500)
    income = str(lo) + "–" + str(hi) + " тыс. ₽/мес"
    basis = ("оценка дохода " + str(lo) + "–" + str(hi) + " тыс. ₽/мес, город " +
             format(pop, ",d").replace(",", " ") + " чел., потолок 10 000 ₽")
    return income, price, basis

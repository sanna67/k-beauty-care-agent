"""Определение назначения средств и построение схемы ухода на утро и вечер."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .knowledge import PRODUCTS


@dataclass(frozen=True)
class Item:
    name: str
    role: str
    source: str = ""


ROLES = {
    "first_cleanse": "снятие макияжа или стойкого SPF",
    "cleanser": "мягкое очищение",
    "toner": "тонер по желанию",
    "essence": "дополнительный уход",
    "moisturizer": "увлажнение",
    "sunscreen": "защита от солнца",
    "active": "активное средство",
    "unknown": "уточни полное название и назначение",
}
BASE = ("cleanser", "moisturizer", "sunscreen")
KEYWORDS = {
    "first_cleanse": ("гидрофил", "cleansing oil", "cleansing balm", "демакияж", "бальзам для снятия"),
    "sunscreen": ("spf", "санскрин", "солнцезащ", "sunscreen", "sun cream"),
    "cleanser": ("пенк", "умыван", "очищающий гель", "cleanser", "face wash"),
    "toner": ("тонер", "тоник", "toner"),
    "essence": ("эссенц", "сыворот", "серум", "ампул", "serum", "essence", "ampoule"),
    "moisturizer": ("крем", "увлажнитель", "moisturiz", "cream"),
}
ACTIVE = re.compile(r"\b(?:[abp]ha|ретинол|ретиналь|ретиноид|retin[ao]l|витамин\s*[сc]|vita\s*c|"
                    r"пилинг|салицил|гликолев|молочн\w* кислот|кислотн)", re.I)


def identify(name: str) -> Item:
    value = name.casefold()
    # Полное название из каталога надёжнее отдельного слова. Например, крем может быть солнцезащитным.
    for product in PRODUCTS.values():
        if product["name"].casefold() in value:
            role = "active" if ACTIVE.search(value) else product["group"]
            return Item(f"{product['brand']} {product['name']}", role, "каталог")
    if ACTIVE.search(value):
        return Item(name, "active", "по названию")
    for role, terms in KEYWORDS.items():
        if any(term in value for term in terms):
            return Item(name, role, "по названию")
    return Item(name, "unknown")


def parse_list(text: str) -> list[Item]:
    names = [name.strip(" •-\t") for name in re.split(r"[\n,;]+", text)]
    return [identify(name) for name in names if name]


def render(items: list[Item]) -> str:
    roles = {item.role for item in items}
    lines = ["📋 Средства и их роль"]
    for number, item in enumerate(items, start=1):
        source = f" ({item.source})" if item.source else ""
        lines.append(f"{number}. {item.name} — {ROLES[item.role]}{source}")
    missing = [ROLES[role] for role in BASE if role not in roles]
    lines.append("\nБаза • " + ("В списке не видно таких шагов — " + ", ".join(missing)
                              if missing else "Все три шага есть в списке."))

    # Номера связывают схему со списком. Несколько средств одной роли показываем как варианты.
    def step(role: str, label: str) -> str:
        matches = [f"№{n}" for n, item in enumerate(items, 1) if item.role == role]
        if matches:
            return f"{label} ({' или '.join(matches)})"
        return label + (" (добавить)" if role in BASE else "")

    steps = [step("cleanser", "умывание")]
    if "toner" in roles:
        steps.append(step("toner", "тонер"))
    if "essence" in roles:
        steps.append(step("essence", "сыворотка или эссенция"))
    steps.append(step("moisturizer", "увлажняющий крем"))
    evening = [step("first_cleanse", "снять макияж или стойкий SPF при необходимости"), *steps]
    lines.extend(["\n☀️ Утро • " + " → ".join([*steps, step("sunscreen", "SPF")]),
                  "🌙 Вечер • " + " → ".join(evening)])
    # Активы обсуждаем отдельно. Без инструкции производителя нельзя назначить им общую частоту.
    if "active" in roles:
        lines.append("\nАктивы • " + step("active", "Вводи по одному") + ". Для начала разделяй ретиноиды, "
                     "отшелушивающие кислоты и витамин C по разным дням. "
                     "Ретинол обычно используют вечером. Уточни схему на этикетке.")
    else:
        lines.append("\nВводи новинки по одной. По названию нельзя проверить совместимость всех активов.")
    lines.append("Сверь состав и способ применения на упаковке и в каталоге магазина.")
    return "\n".join(lines)

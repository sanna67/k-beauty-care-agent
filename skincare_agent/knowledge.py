"""Учебный каталог косметики, справочные ответы и признаки вопросов об уходе."""

from __future__ import annotations


ANALYZE = "📋 Анализировать мой уход"
MENU_LABELS = {
    "🧴 подобрать уход", "🔎 определить тип кожи", "🙋 позвать модератора",
    "🏠 меню", "🔄 заменить средство", "✨ добавить под задачу",
}
WELCOME = (
    "🌸 Привет! Я помогу собрать корейский уход на утро и вечер.\n\n"
    "Уже есть средства? Выбери /analyze и пришли список.\n"
    "Хочешь начать с нуля? Ответь на 4 вопроса в /skin.\n\n"
    "Можно просто спросить, например «Зачем нужен тонер?»"
)
MENU = (
    "🌸 Seoul Glow Care  ·  Главное меню\n\n"
    "🔎 /skin — узнать свой тип кожи\n"
    "🧴 /routine — подобрать уход на утро и вечер\n"
    "📋 /analyze — разобрать свои средства\n"
    "🔄 /replace — найти замену\n"
    "🙋 /moderator — позвать модератора\n\n"
    "Вопрос об уходе можно написать своими словами."
)
ANALYSIS_PROMPT = (
    "📋 Разберём твой уход\n\n"
    "Пришли до 10 названий одним сообщением. Раздели их запятыми или перенеси каждое на новую строку.\n\n"
    "Например, Round Lab 1025 Dokdo Cleanser, крем, COSRX BHA Blackhead Power Liquid.\n\n"
    "Покажу порядок нанесения утром и вечером и подскажу, чего не хватает. Выйти можно через /menu."
)

PRODUCTS = {
    "boj_cleanser": {
        "brand": "Beauty of Joseon",
        "name": "Green Plum Refreshing Cleanser",
        "step": "cleanser",
        "group": "cleanser",
        "summary": "Водный гель для мягкого умывания; производитель описывает его как pH-friendly средство для ежедневного очищения.",
        "url": "https://beautyofjoseon.com/products/green-plum-refreshing-cleanser",
    },
    "roundlab_oil": {
        "brand": "Round Lab",
        "name": "1025 Dokdo Cleansing Balm",
        "step": "first_cleanse",
        "group": "first_cleanse",
        "summary": "Бальзам для снятия макияжа и SPF; вечером после него используй водное очищение.",
        "url": "https://goldapple.ru/19000491567-round-lab-1025-dokdo-cleansing-balm",
    },
    "roundlab_toner": {
        "brand": "Round Lab",
        "name": "1025 Dokdo Toner",
        "step": "toner",
        "group": "toner",
        "summary": "Водный тонер; дополнительный шаг после очищения, который можно пропустить.",
        "url": "https://roundlab.com/products/1025-dokdo-toner",
    },
    "isntree_toner": {
        "brand": "Isntree",
        "name": "Green Tea Fresh Toner",
        "step": "toner",
        "group": "toner",
        "summary": "Тонер с зеленым чаем; в каталоге это дополнительный, необязательный шаг.",
        "url": "https://isntree.com/product/%EA%B7%B8%EB%A6%B0%ED%8B%B0-%ED%94%84%EB%A0%88%EC%89%AC-%ED%86%A0%EB%84%88-200ml/177/",
    },
    "cosrx_essence": {
        "brand": "COSRX",
        "name": "Advanced Snail 96 Mucin Power Essence",
        "step": "essence",
        "group": "essence",
        "summary": "Эссенция. По инструкции COSRX ее наносят после очищения и тонера, затем используют увлажняющий крем.",
        "url": "https://www.cosrx.com/collections/snail-mucin/products/advanced-snail-96-mucin-power-essence",
    },
    "purito_moisturizer": {
        "brand": "Purito Seoul",
        "name": "Oat In Calming Gel Cream",
        "step": "moisturizer_light",
        "group": "moisturizer",
        "summary": "Легкий гель-крем; производитель советует наносить после очищения, тонера и средств ухода.",
        "url": "https://purito.com/product/oat-in-calming-gel-cream/",
    },
    "roundlab_cream": {
        "brand": "Round Lab",
        "name": "1025 Dokdo Cream",
        "step": "moisturizer_rich",
        "group": "moisturizer",
        "summary": "Крем; производитель позиционирует его для сухой и очень сухой кожи и указывает наносить после сыворотки.",
        "url": "https://roundlab.com/products/1025-dokdo-cream",
    },
    "boj_sunscreen": {
        "brand": "Beauty of Joseon",
        "name": "Relief Sun Aqua-Fresh: Rice + B5 SPF50+ PA++++",
        "step": "sunscreen",
        "group": "sunscreen",
        "summary": "Пример дневного солнцезащитного средства SPF50+; следовать маркировке и инструкции на упаковке.",
        "url": "https://beautyofjoseon.com/products/relief-sun-aqua-fresh",
    },
    "isntree_sunscreen": {
        "brand": "Isntree",
        "name": "Hyaluronic Acid Watery Sun Gel SPF 50+",
        "step": "sunscreen",
        "group": "sunscreen",
        "summary": "Увлажняющий солнцезащитный гель SPF 50+; наноси по инструкции на упаковке.",
        "url": "https://goldapple.ru/brands/isntree",
    },
    "isntree_dry_cream": {
        "brand": "Isntree",
        "name": "Hyaluronic Acid Moist Cream",
        "step": "moisturizer",
        "group": "moisturizer",
        "summary": "Увлажняющий крем, который бренд позиционирует для сухой кожи.",
        "url": "https://goldapple.ru/brands/isntree",
    },
    "roundlab_cleanser": {
        "brand": "Round Lab",
        "name": "1025 Dokdo Cleanser",
        "step": "cleanser",
        "group": "cleanser",
        "summary": "Водное очищение; производитель указывает мягкую пену с pH 5.0–6.0.",
        "url": "https://roundlab.com/products/1025-dokdo-cleanser",
    },
    "cosrx_cleanser": {
        "brand": "COSRX",
        "name": "Low pH Good Morning Gel Cleanser",
        "step": "cleanser",
        "group": "cleanser",
        "summary": "Гель для ежедневного очищения; на официальной странице отмечены низкий pH и мягкое очищение.",
        "url": "https://www.cosrx.com/products/low-ph-good-morning-gel-cleanser",
    },
    "roundlab_birch_cleanser": {
        "brand": "Round Lab",
        "name": "Birch Moisturizing Cleanser",
        "step": "cleanser",
        "group": "cleanser",
        "summary": "Пенка для очищения; производитель описывает ее как увлажняющую.",
        "url": "https://roundlab.com/products/birch-moisturizing-cleanser",
    },
    "roundlab_mugwort_cleanser": {
        "brand": "Round Lab",
        "name": "Mugwort Calming Cleanser",
        "step": "cleanser",
        "group": "cleanser",
        "summary": "Мягкая пенка для очищения; производитель описывает ее как вариант с полынью.",
        "url": "https://roundlab.com/pages/find-the-round-lab-cleanser-for-you",
    },
    "cosrx_toner": {
        "brand": "COSRX",
        "name": "5 PDRN B5 Vital Soothing Toner",
        "step": "toner",
        "group": "toner",
        "summary": "Увлажняющий тонер с пантенолом; тонер — необязательный шаг.",
        "url": "https://www.cosrx.com/products/cosrx-5-pdrn-b5-vital-soothing-toner",
    },
    "purito_toner": {
        "brand": "Purito Seoul",
        "name": "Oat PDRN Gentle Refining Toner",
        "step": "toner",
        "group": "toner",
        "summary": "Тонер с овсом; производитель указывает наносить после очищения. Тонер — необязательный шаг.",
        "url": "https://purito.com/product/oat-pdrn-gentle-refining-toner/",
    },
    "cosrx_moisturizer": {
        "brand": "COSRX",
        "name": "The Ceramide Skin Barrier Moisturizer",
        "step": "moisturizer",
        "group": "moisturizer",
        "summary": "Крем с церамидами; производитель позиционирует его как увлажняющее средство для кожного барьера.",
        "url": "https://www.cosrx.com/collections/all/products/the-ceramide-skin-barrier-moisturizer-original",
    },
    "roundlab_birch_cream": {
        "brand": "Round Lab",
        "name": "Birch Moisturizing Cream",
        "step": "moisturizer",
        "group": "moisturizer",
        "summary": "Увлажняющий крем; производитель описывает его как средство для увлажнения и поддержки барьера кожи.",
        "url": "https://roundlab.com/products/birch-moisturizing-cream",
    },
    "roundlab_sunscreen": {
        "brand": "Round Lab",
        "name": "Birch Moisturizing Sunscreen UVLock SPF 50",
        "step": "sunscreen",
        "group": "sunscreen",
        "summary": "Солнцезащитное средство SPF 50; следуй инструкции на упаковке.",
        "url": "https://roundlab.com/collections/sun-care-collection",
    },
    "purito_sunscreen": {
        "brand": "Purito Seoul",
        "name": "Daily Soft Touch Sunscreen SPF50+ PA++++",
        "step": "sunscreen",
        "group": "sunscreen",
        "summary": "Солнцезащитное средство; на официальной странице указаны SPF50+ и PA++++.",
        "url": "https://purito.com/product/daily-soft-touch-sunscreen-spf50-pa/",
    },
    "purito_centella_sunscreen": {
        "brand": "Purito Seoul",
        "name": "Wonder Releaf Centella Daily Sun Lotion SPF50+ PA++++",
        "step": "sunscreen",
        "group": "sunscreen",
        "summary": "Солнцезащитный лосьон SPF50+ PA++++; следуй инструкции производителя.",
        "url": "https://purito.com/product/wonder-releaf-centella-daily-sun-lotion-spf50-pa/",
    },
    "boj_oil": {
        "brand": "Beauty of Joseon",
        "name": "Ginseng Cleansing Oil",
        "step": "first_cleanse",
        "group": "first_cleanse",
        "summary": "Масло для первого этапа очищения; производитель советует после него использовать водное очищение.",
        "url": "https://beautyofjoseon.com/products/ginseng-cleansing-oil",
    },
    "roundlab_birch_oil": {
        "brand": "Round Lab",
        "name": "Birch Juice Moisturizing Peeling Cleansing Oil",
        "step": "first_cleanse",
        "group": "first_cleanse",
        "summary": "Масло для первого этапа очищения; используй по инструкции производителя.",
        "url": "https://roundlab.com/products/birch-juice-moisturizing-peeling-cleansing-oil",
    },
    "roundlab_pine_oil": {
        "brand": "Round Lab",
        "name": "Pine Cica Deep Pore Cleansing Oil",
        "step": "first_cleanse",
        "group": "first_cleanse",
        "summary": "Масло для первого этапа очищения; проверь способ применения на упаковке.",
        "url": "https://roundlab.com/products/pine-cica-deep-pore-cleansing-oil-200ml",
    },
    "purito_serum": {
        "brand": "Purito Seoul",
        "name": "Wonder Releaf Centella Serum Unscented",
        "step": "essence",
        "group": "essence",
        "summary": "Сыворотка с центеллой; это дополнительный этап после очищения.",
        "url": "https://purito.com/product/wonder-releaf-centella-serum-unscented/",
    },
    "boj_vita_c_serum": {
        "brand": "Beauty of Joseon",
        "name": "Light On Serum: Centella + Vita C",
        "step": "essence",
        "group": "essence",
        "summary": "Лёгкая сыворотка с производным витамина C и центеллой; помогает сделать тон кожи визуально ровнее. Для чувствительной кожи сначала проверь переносимость; днём используй SPF. Не сочетай в одном уходе с кислотами.",
        "url": "https://beautyofjoseon.com/products/light-on-serum-centella-vita-c",
    },
    "cosrx_bha_liquid": {
        "brand": "COSRX",
        "name": "BHA Blackhead Power Liquid",
        "step": "essence",
        "group": "essence",
        "summary": "Отшелушивающий продукт с бетаин-салицилатом и ниацинамидом для ухода за забитыми порами. Производитель советует вводить постепенно; не сочетать в одном уходе с другими кислотами, ретинолом или витамином C.",
        "url": "https://www.cosrx.com/products/bha-blackhead-power-liquid",
    },
    "roundlab_ampoule": {
        "brand": "Round Lab",
        "name": "1025 Dokdo Ampoule",
        "step": "essence",
        "group": "essence",
        "summary": "Ампула для дополнительного увлажняющего шага.",
        "url": "https://roundlab.com/products/1025-dokdo-ampoule",
    },
    "cosrx_pdrn_serum": {
        "brand": "COSRX",
        "name": "5 PDRN Collagen Intense Vitalizing Serum",
        "step": "essence",
        "group": "essence",
        "summary": "Сыворотка для дополнительного шага после очищения; сверяй актуальный состав и инструкцию производителя.",
        "url": "https://www.cosrx.com/collections/pdrn",
    },
}


# Справочные ответы составлены заранее. Реальные вопросы участников опроса собираются отдельно.
FAQ = [
    {
        "id": "analyze",
        "category": "knowledge_question",
        "keywords": ("как разобрать уход", "как проверить уход", "как отправить фото", "как проанализировать"),
        "answer": f"Нажми «{ANALYZE}» или введи /analyze. Отправь названия одним сообщением. "
                  "Если доступен разбор фото, бот подскажет, как прислать снимок упаковок.",
    },
    {
        "id": "skin_type",
        "category": "knowledge_question",
        "keywords": ("тип кожи", "определить кожу", "узнать кожу", "сухая кожа", "жирная кожа", "комбинированная кожа"),
        "answer": "Для первичной бытовой оценки отметь ощущения после мягкого умывания и поведение кожи через несколько часов: сухость по всему лицу, блеск везде или блеск только в Т-зоне при более сухих щеках. Это ориентир для подбора текстуры, а не диагноз. Нажми «🔎 Определить тип кожи».",
    },
    {
        "id": "routine_order",
        "category": "knowledge_question",
        "keywords": ("порядок", "какой порядок", "что сначала", "утром и вечером", "распорядок"),
        "answer": "Базовый порядок: очищение → при желании тонер или сыворотка → увлажняющий крем. Утром в конце добавь солнцезащитное средство. Вечером масло для снятия макияжа/стойкого SPF нужно только при необходимости, затем водное очищение.",
    },
    {
        "id": "oil_cleanser",
        "category": "knowledge_question",
        "keywords": ("гидрофиль", "масло для умывания", "двойное очищение", "снять spf", "снять макияж"),
        "answer": "Масляное очищение можно использовать вечером, если нужно снять макияж или стойкое солнцезащитное средство; затем смыть его и умыться водным средством. Для обычного утра этот этап не обязателен.",
    },
    {
        "id": "toner_optional",
        "category": "knowledge_question",
        "keywords": ("нужен ли тонер", "нужен ли тоник", "обязателен тонер", "обязателен тоник"),
        "answer": "Тонер не обязателен: базовый уход может состоять из очищения, увлажнения и дневной защиты от солнца. Добавляй новый продукт по одному и прекращай использование, если он вызывает раздражение.",
    },
    {
        "id": "serum_optional",
        "category": "knowledge_question",
        "keywords": ("нужна ли сыворотка", "нужна сыворотка", "эссенция обязательна", "можно без сыворотки"),
        "answer": "Сыворотка или эссенция — необязательный дополнительный шаг. Сначала лучше подобрать простую переносимую базу и вводить новые средства по одному.",
    },
    {
        "id": "patch_test",
        "category": "knowledge_question",
        "keywords": ("патч-тест", "патч тест", "проверить средство", "тестировать средство"),
        "answer": "Американская академия дерматологии советует проверять новое средство на небольшом участке кожи дважды в день 7–10 дней, соблюдая способ применения с упаковки. При реакции средство нужно смыть и не использовать; выраженная или сохраняющаяся реакция — повод обратиться к дерматологу.",
    },
    {
        "id": "sunscreen",
        "category": "knowledge_question",
        "keywords": ("когда наносить spf", "куда наносить spf", "нужен ли spf", "защита от солнца", "когда наносить солнцезащит"),
        "answer": "В утреннем уходе солнцезащитное средство идет последним после увлажняющего крема. Выбирай продукт с маркировкой SPF, подходящий тебе, и следуй его инструкции; в каталоге есть пример Beauty of Joseon SPF50+.",
    },
    {
        "id": "sensitive_skin",
        "category": "knowledge_question",
        "keywords": ("чувствительная кожа", "реагирует на косметику", "краснеет от косметики"),
        "answer": "Если кожа часто реагирует, не начинай сразу несколько новых средств и не подбирай активное лечение по совету бота. Изменилась реакция или есть стойкое раздражение — передам обращение человеку и рекомендую обсудить уход с дерматологом.",
    },
    {
        "id": "first_routine",
        "category": "knowledge_question",
        "keywords": ("с чего начать", "базовый уход", "минимальный уход", "первый уход"),
        "answer": "Начни с простого: мягкое очищение, увлажняющий крем и утром солнцезащитное средство. Тонер, масло и сыворотка могут быть дополнительными шагами, а не обязательным набором.",
    },
    {
        "id": "introduce_products",
        "category": "knowledge_question",
        "keywords": ("все сразу", "сразу несколько", "новые средства", "вводить средства"),
        "answer": "Не добавляй сразу много новых средств: так труднее понять, какое из них вызвало реакцию. Вводи по одному, сначала проверь переносимость и соблюдай инструкцию производителя.",
    },
    {
        "id": "irritation",
        "category": "handoff",
        "keywords": ("жжет", "жжение", "сыпь", "отек", "отёк", "аллерг", "раздражение", "сыпется кожа"),
        "answer": "Передаю обращение человеку. Не наноси повторно средство, после которого возникла реакция. Я не могу оценить симптомы или поставить диагноз. При сильной реакции, отёке лица/горла или затрудненном дыхании обратись за срочной медицинской помощью.",
    },
    {
        "id": "diagnosis_request",
        "category": "handoff",
        "keywords": ("поставь диагноз", "лечить акне", "вылечить акне", "розацеа", "дерматит", "назначь лечение"),
        "answer": "Я не ставлю диагнозы и не назначаю лечение. Передаю вопрос человеку; с диагнозом, сильными или длительными симптомами лучше обратиться к дерматологу.",
    },
    {
        "id": "ingredients",
        "category": "knowledge_question",
        "keywords": ("проверить состав", "где посмотреть состав", "есть ли в составе"),
        "answer": "Сверь полный актуальный состав на упаковке и официальной странице товара: формулы могут меняться. Если у тебя уже была аллергическая реакция или ты не уверена в переносимости ингредиента, не полагайся на автоматическую рекомендацию — передам обращение человеку.",
    },
    {
        "id": "about_agent",
        "category": "knowledge_question",
        "keywords": ("ты кто", "что ты умеешь", "как ты работаешь", "почему вопросы"),
        "answer": "Помогаю подобрать базовый уход через /routine, разобрать средства через /analyze и найти замену через /replace. Команда /menu вернёт тебя в меню. Я не ставлю диагнозы. В журнале остаются только технические события.",
    },
    {
        "id": "unknown",
        "category": "uncertain",
        "keywords": (),
        "answer": "Не хочу угадывать. Попробуй кнопки меню: «🔎 Определить тип кожи», «🧴 Подобрать уход», «📋 Анализировать мой уход» или /replace.",
    },
]


def find_faq(text: str) -> dict | None:
    normalized = text.casefold()
    if normalized.strip(" ?!.") in {"spf", "санскрин", "солнцезащита"}:
        return next(entry for entry in FAQ if entry["id"] == "sunscreen")
    for entry in FAQ:
        if any(keyword in normalized for keyword in entry["keywords"]):
            return entry
    return None


def is_care_question(text: str) -> bool:
    """По ключевым словам отсеиваем посторонние темы и неизвестные команды перед вызовом Groq."""
    value = text.casefold()
    return not value.startswith("/") and any(word in value for word in (
        "spf", "солнцезащит", "ингредиент", "состав", "кож", "уход", "умыва", "крем", "тонер", "тоник", "пилинг", "лиц",
        "сыворот", "эссенц", "маск", "косметик", "макияж", "мицелляр",
        "очищени", "санскрин", "увлажн", "ретин", "кислот", "ниацинамид",
        "церамид", "пептид", "центелл", "муцин", "витамин с", "витамин c",
        "aha", "bha", "serum", "cleanser", "moisturizer", "cosrx", "isntree",
    ))

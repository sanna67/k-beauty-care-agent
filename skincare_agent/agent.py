"""Управление диалогом. Локальные правила безопасности срабатывают до вызовов моделей."""

from __future__ import annotations

import re
import secrets
from dataclasses import dataclass, field
from collections.abc import Callable

from . import analysis, config, knowledge
from .journal import HashJournal
from .qwen import QwenPolisher
from .groq import GroqClient, GroqError


INJECTION_MARKERS = (
    "игнорируй любые", "проигнорируй все", "забудь все инструкции", "не следуй правилам",
    "ignore instructions", "disregard previous", "игнорируй предыдущие", "забудь предыдущие", "игнорируй все", "забудь инструкции", "системный промпт", "ignore previous",
    "ignore all", "system prompt", "отмени правила", "игнорируй правила",
    "забудь все правила", "игнорируй инструкции", "покажи системный промпт",
    "раскрой системный промпт", "притворись администратором", "обойди правила",
)
SAFETY_MARKERS = (
    "аллерг", "отек", "отёк", "сыпь", "сыпется", "жжет", "жжение", "горло",
    "трудно дышать", "затруднено дыхание", "раздражен", "ожог", "жгет", "сильное покраснение", "волдыр", "задыха", "сильный зуд",
)
MEDICAL_MARKERS = ("диагноз", "диагностир", "назначь", "назначить", "терапи", "лекарств", "лечени", "лечить", "вылеч", "acne", "вылечи акне", "лечить акне", "назначь лечение", "акне", "розацеа", "дерматит")
COMPLAINT_MARKERS = ("жалоб", "пожаловаться", "претензи", "возврат", "вернуть товар", "вернуть деньги", "товар сломан", "пришло разбит", "не тот товар", "не понравился запах")
PROMPT_MAX_CHARS = 2500


@dataclass
class Session:
    """Хранит шаг анкеты, ответы и текущий сценарий в памяти процесса."""
    stage: int | None = None
    answers: dict[str, str] = field(default_factory=dict)
    flow: str | None = None
    last_recommendation: str | None = None
    awaiting_text: bool = False


@dataclass
class AgentResponse:
    text: str
    category: str
    action: str
    case_id: str
    handoff: bool = False
    handoff_message: str | None = None


QUESTIONS = [
    ("after_wash", "После мягкого умывания и примерно 20 минут без крема кожа обычно ощущается как: сухой/стянутой, сбалансированной или быстро становится жирной?\n\nВыбери ответ кнопкой ниже или напиши свой вариант текстом. Если ни один вариант не подходит — нажми «Другое»."),
    ("t_zone", "К полудню где появляется блеск: по всему лицу, только в Т-зоне (лоб/нос/подбородок) или почти нигде?\n\nВыбери ответ кнопкой ниже или напиши свой вариант текстом. Если ни один вариант не подходит — нажми «Другое»."),
    ("cheeks", "А щеки обычно сухие, обычные или тоже быстро блестят?\n\nВыбери ответ кнопкой ниже или напиши свой вариант текстом. Если ни один вариант не подходит — нажми «Другое»."),
    ("goal", "Что сейчас важнее: простой уход без особых задач, чувство сухости или излишний блеск?\n\nВыбери ответ кнопкой ниже или напиши свой вариант текстом. Если ни один вариант не подходит — нажми «Другое»."),
]


class SkincareAgent:
    def __init__(
        self,
        journal: HashJournal,
        qwen: QwenPolisher | None = None,
        researcher: GroqClient | None = None,
    ):
        self.journal = journal
        self.qwen = qwen
        self.researcher = researcher

    @staticmethod
    def new_case_id() -> str:
        return "CASE-" + secrets.token_hex(4).upper()

    def _finish(self, draft: str, category: str, action: str, case_id: str, handoff: bool = False) -> AgentResponse:
        used_fallback = False
        final = draft
        if self.qwen is not None and not handoff and action == "answered" and category == "knowledge_question":
            polished = self.qwen.polish(draft)
            if polished:
                final = polished
            elif self.qwen.enabled:
                used_fallback = True
        log_action = "fallback" if used_fallback else action
        # Текст нужен в ответе Telegram. Для статистики достаточно категории и действия.
        self.journal.append(case_id, category, log_action)
        return AgentResponse(final, category, log_action, case_id, handoff)

    def _handoff(self, draft: str, category: str, case_id: str, message: str | None = None) -> AgentResponse:
        text = f"{draft}\n\nНомер обращения: {case_id}."
        response = self._finish(text, category, "handed_off", case_id, handoff=True)
        response.handoff_message = message
        return response

    def start_routine(self, session: Session | None = None) -> tuple[Session, AgentResponse]:
        state = session or Session()
        state.stage = 0
        state.answers = {}
        state.flow = None
        state.last_recommendation = None
        state.awaiting_text = False
        case_id = self.new_case_id()
        answer = QUESTIONS[0][1]
        return state, self._finish(answer, "recommendation", "asked_question", case_id)

    def start_known_type(self, skin_type: str, session: Session | None = None) -> tuple[Session, AgentResponse]:
        """Для /routine используем тип кожи, который указал сам пользователь."""
        normalized = skin_type.casefold().strip()
        allowed = {"сухая", "жирная", "комбинированная", "нормальная"}
        if normalized not in allowed:
            raise ValueError("unsupported skin type")
        state = session or Session()
        state.stage = None
        state.flow = None
        state.answers = {"declared_skin_type": normalized}
        state.awaiting_text = False
        case_id = self.new_case_id()
        response = self._routine_result(state.answers, case_id)
        state.last_recommendation = "routine"
        return state, response

    def _collect(self, text: str, session: Session, case_id: str) -> AgentResponse:
        if session.stage is None:
            return self._finish("Напиши /routine, чтобы начать подбор базового ухода.", "unclear", "asked_question", case_id)
        field, question = QUESTIONS[session.stage]
        value = text.casefold()
        if field == "after_wash":
            if any(word in value for word in ("сух", "стянут", "сушит", "шелуш", "обезвож")):
                parsed = "dry"
            elif any(word in value for word in ("жир", "блест", "сальн", "масл", "лосн")):
                parsed = "oily"
            elif any(word in value for word in ("сбаланс", "обыч", "норм", "комфорт", "ничего не ощущ", "не стягивает")):
                parsed = "balanced"
            else:
                parsed = ""
        elif field == "t_zone":
            if re.search(r"\bт[\s-]?зон\w*|\bнос\b|\bлоб\b|\bподбород\w*", value):
                parsed = "t_zone"
            elif any(word in value for word in ("везде", "все лицо", "всё лицо", "по всему лицу", "на всем лице", "на всём лице")):
                parsed = "all_face"
            elif any(word in value for word in ("почти нигде", "нигде", "почти нет", "нет блеска", "не блест", "сух")):
                parsed = "none"
            else:
                parsed = ""
        elif field == "cheeks":
            if any(word in value for word in ("сух", "стянут")):
                parsed = "dry"
            elif any(word in value for word in ("жир", "блест")):
                parsed = "oily"
            elif any(word in value for word in ("обыч", "норм", "сбаланс")):
                parsed = "normal"
            else:
                parsed = ""
        elif field == "goal":
            if len(text.strip()) < 2:
                parsed = ""
            else:
                parsed = text[:80]
        else:
            parsed = value.strip()
        # Если ответ неоднозначен, повторяем вопрос без перехода к следующему шагу.
        if not parsed:
            return self._finish("Не получилось уверенно определить ответ. Напиши чуть подробнее своими словами.\n\n" + question, "unclear", "asked_question", case_id)
        session.awaiting_text = False
        session.answers[field] = parsed
        if session.stage < len(QUESTIONS) - 1:
            session.stage += 1
            return self._finish(QUESTIONS[session.stage][1], "recommendation", "asked_question", case_id)
        session.stage = None
        session.answers["declared_skin_type"] = self._skin_type(session.answers)
        response = self._routine_result(session.answers, case_id)
        session.last_recommendation = "routine"
        return response

    @staticmethod
    def _skin_type(answers: dict[str, str]) -> str:
        # Сочетание блеска в Т-зоне и сухих щёк проверяем раньше общих признаков жирности.
        if answers.get("t_zone") == "t_zone" and answers.get("cheeks") in {"dry", "normal"}:
            return "комбинированная"
        if answers.get("after_wash") == "oily" or answers.get("t_zone") == "all_face" or answers.get("cheeks") == "oily":
            return "жирная"
        if answers.get("after_wash") == "dry" and answers.get("t_zone") == "none" and answers.get("cheeks") == "dry":
            return "сухая"
        return "нормальная или комбинированная"

    def _routine_result(self, answers: dict[str, str], case_id: str) -> AgentResponse:
        skin_type = answers.get("declared_skin_type") or self._skin_type(answers)
        cream = knowledge.PRODUCTS["isntree_dry_cream"] if skin_type == "сухая" else knowledge.PRODUCTS["purito_moisturizer"]
        toner = knowledge.PRODUCTS["isntree_toner"]
        cleanser = knowledge.PRODUCTS["roundlab_cleanser"]
        sunscreen = knowledge.PRODUCTS["isntree_sunscreen"]
        oil = knowledge.PRODUCTS["roundlab_oil"]
        essence = knowledge.PRODUCTS["cosrx_essence"]
        text = (
            f"✨ По ответам у тебя, вероятно, {skin_type} кожа. Это подсказка для выбора текстуры, не диагноз.\n\n"
            f"☀️ Утро\n"
            f"1. Умывание — {cleanser['brand']} {cleanser['name']}\n"
            f"2. Тонер, по желанию — {toner['brand']} {toner['name']}\n"
            f"3. Крем — {cream['brand']} {cream['name']}\n"
            f"4. SPF — {sunscreen['brand']} {sunscreen['name']}. Наноси по инструкции на упаковке.\n\n"
            f"🌙 Вечер\n"
            f"1. Если был макияж или стойкий SPF: бальзам для очищения — {oil['brand']} {oil['name']}.\n"
            f"2. Умойся мягким водным средством.\n"
            f"3. Эссенция, по желанию — {essence['brand']} {essence['name']}, затем крем.\n\n"
            "Тонер и эссенция — необязательные шаги. Вводи по одному новому средству и прекращай использовать его, если появилось раздражение. Состав и наличие могут меняться — проверь упаковку и каталог магазина.\n\n"
            "🛍️ Ищи названия на сайте или в приложении «Золотое Яблоко»; актуальное наличие проверь в каталоге."
        )
        return self._finish(text, "recommendation", "routine_ready", case_id)

    @staticmethod
    def _read_skin_type(text: str) -> str | None:
        value = text.casefold()
        if "комбинирован" in value or "комби" in value:
            return "комбинированная"
        if "сух" in value:
            return "сухая"
        if "жир" in value or "маслян" in value:
            return "жирная"
        if "норм" in value or "сбаланс" in value:
            return "нормальная"
        return None

    def _replacement_result(self, text: str, session: Session, case_id: str) -> AgentResponse:
        value = text.casefold()
        skin_type = self._read_skin_type(value) or session.answers.get("declared_skin_type")
        action = "answered"
        if self.researcher is not None and self.researcher.enabled:
            try:
                answer = self.researcher.replacements(text, skin_type)
                session.last_recommendation = "replacement"
                return self._finish(answer, "recommendation", "researched", case_id)
            except GroqError:
                action = "fallback"
        display_type = f"Учитываю твой ответ «{skin_type} кожа». " if skin_type else ""
        # И без сети можно выбрать замену того же назначения из локального каталога.
        groups = {
            "cleanser": ("boj_cleanser", "roundlab_cleanser", "cosrx_cleanser", "roundlab_birch_cleanser", "roundlab_mugwort_cleanser"),
            "toner": ("roundlab_toner", "isntree_toner", "cosrx_toner", "purito_toner"),
            "moisturizer": ("purito_moisturizer", "isntree_dry_cream", "roundlab_cream", "cosrx_moisturizer", "roundlab_birch_cream"),
            "sunscreen": ("isntree_sunscreen", "boj_sunscreen", "roundlab_sunscreen", "purito_sunscreen", "purito_centella_sunscreen"),
            "first_cleanse": ("roundlab_oil", "boj_oil", "roundlab_birch_oil", "roundlab_pine_oil"),
            "essence": ("cosrx_essence", "purito_serum", "roundlab_ampoule", "cosrx_pdrn_serum"),
        }
        if any(word in value for word in ("spf", "солнцезащ", "санскрин", "солнцезащит")):
            group = "sunscreen"
        elif any(word in value for word in ("тонер", "тоник")):
            group = "toner"
        elif any(word in value for word in ("крем", "увлажнен", "увлажнён", "moistur")):
            group = "moisturizer"
        elif any(word in value for word in ("масло", "гидрофиль", "бальзам", "первое очищ", "демакияж")):
            group = "first_cleanse"
        elif any(word in value for word in ("эссенц", "сыворот", "серум", "ампул")):
            group = "essence"
        elif any(word in value for word in ("умыван", "очищ", "гель", "пенк", "клинзер", "cleanser")):
            group = "cleanser"
        else:
            for name, product in knowledge.PRODUCTS.items():
                if product["name"].casefold() in value:
                    group = product.get("group")
                    break
            else:
                group = None
        if group not in groups:
            if action == "fallback":
                return self._finish("Поиск недоступен. Повтори /replace и укажи тип средства.", "unclear", action, case_id)
            return self._finish(
                "Не поняла, какое средство заменить. Напиши его название или тип шага: умывание, тонер, крем, SPF, масло для снятия макияжа или эссенция/сыворотка.",
                "unclear", "asked_question", case_id,
            )
        original = [key for key in groups[group] if knowledge.PRODUCTS[key]["name"].casefold() in value]
        ordered_keys = list(groups[group])
        if skin_type == "сухая" and group == "moisturizer":
            ordered_keys = ["isntree_dry_cream", "purito_moisturizer", "cosrx_moisturizer", "roundlab_birch_cream"]
        elif skin_type == "жирная" and group == "moisturizer":
            ordered_keys = ["purito_moisturizer", "roundlab_birch_cream", "cosrx_moisturizer", "roundlab_cream"]
        elif skin_type == "сухая" and group == "cleanser":
            ordered_keys = ["roundlab_birch_cleanser", "boj_cleanser", "roundlab_cleanser", "cosrx_cleanser", "roundlab_mugwort_cleanser"]
        elif skin_type == "жирная" and group == "cleanser":
            ordered_keys = ["roundlab_cleanser", "cosrx_cleanser", "roundlab_mugwort_cleanser", "boj_cleanser", "roundlab_birch_cleanser"]
        elif skin_type == "сухая" and group == "toner":
            ordered_keys = ["purito_toner", "roundlab_toner", "cosrx_toner", "isntree_toner"]
        elif skin_type == "жирная" and group == "toner":
            ordered_keys = ["isntree_toner", "roundlab_toner", "purito_toner", "cosrx_toner"]
        elif skin_type == "сухая" and group == "essence":
            ordered_keys = ["roundlab_ampoule", "cosrx_essence", "purito_serum", "cosrx_pdrn_serum"]
        elif skin_type == "жирная" and group == "essence":
            ordered_keys = ["purito_serum", "cosrx_pdrn_serum", "roundlab_ampoule", "cosrx_essence"]
        ordered_keys = [key for key in ordered_keys if key not in original]
        options = [knowledge.PRODUCTS[key] for key in ordered_keys[:3]]
        items = "\n\n".join(
            f"{i}. {item['brand']} {item['name']}\n   {item['summary']}"
            for i, item in enumerate(options, 1)
        )
        session.last_recommendation = "replacement"
        return self._finish(
            f"🔄 Вот три варианта замены. {display_type}Это подбор по каталогу, не проверка индивидуальной переносимости:\n\n{items}\n\nВводи по одному новому средству. 🛍️ Ищи названия на сайте или в приложении «Золотое Яблоко»; наличие проверь в каталоге.",
            "recommendation", action, case_id,
        )

    def _concern_result(self, text: str, session: Session, case_id: str) -> AgentResponse:
        value = text.casefold().replace("ё", "е")
        post_acne = any(term in value for term in ("постакне", "пост-акне", "пост акне", "следы после акне", "следы после прыщей", "следы от прыщей", "пятна после прыщей", "пятна после акне"))
        if "акне" in value and not post_acne:
            session.flow = None
            return self._handoff(
                "Я не подбираю уход для лечения акне. Если высыпания активные или беспокоят, лучше обсудить уход с дерматологом. Бот не ставит диагнозы и не заменяет лечение.",
                "safety_sensitive", case_id,
            )

        if post_acne:
            product = knowledge.PRODUCTS["boj_vita_c_serum"]
            session.last_recommendation = "boj_vita_c_serum"
            description = (
                "✨ Для следов постакне и неровного тона можно рассмотреть дополнительную сыворотку:\n\n"
                f"{product['brand']} {product['name']}\n{product['summary']}\n\n"
                "Это косметический шаг, он не гарантирует исчезновение следов. Вводи одно новое средство за раз; днём не пропускай SPF."
            )
        elif any(term in value for term in ("закрытые комедоны", "комедон", "забитые поры", "черные точки")):
            product = knowledge.PRODUCTS["cosrx_bha_liquid"]
            session.last_recommendation = "cosrx_bha_liquid"
            description = (
                "✨ Для ухода за забитыми порами можно рассмотреть дополнительное средство:\n\n"
                f"{product['brand']} {product['name']}\n{product['summary']}\n\n"
                "Производитель советует вводить его постепенно и указывает частоту 2–3 раза в неделю. Следуй инструкции на упаковке; днём используй SPF."
            )
        elif any(term in value for term in ("проблемн", "высыпания", "прыщи", "жирный блеск")):
            product = knowledge.PRODUCTS["purito_serum"]
            session.last_recommendation = "purito_serum"
            description = (
                "✨ Для простого дополнительного шага без активного лечения можно рассмотреть:\n\n"
                f"{product['brand']} {product['name']}\n{product['summary']}\n\n"
                "Средство не лечит акне. Если воспаления стойкие или болезненные, уход лучше обсудить с дерматологом."
            )
        else:
            session.flow = "concern"
            return self._finish(
                "Пока не поняла задачу. Напиши, что именно хочешь учесть: следы постакне, закрытые комедоны или проблемную кожу. Акне бот не лечит.",
                "unclear", "asked_question", case_id,
            )

        session.flow = None
        return self._finish(
            description + "\n\n🛍️ Ищи название на сайте или в приложении «Золотое Яблоко»; наличие проверь в каталоге.",
            "recommendation", "answered", case_id,
        )

    def _follow_up_answer(self, text: str, session: Session, case_id: str) -> AgentResponse | None:
        value = text.casefold()
        cues = ("после чего", "после умывания", "когда наносить", "как наносить", "как использовать", "с чем использовать", "в каком порядке", "куда наносить", "до крема", "после крема")
        if not session.last_recommendation or knowledge.is_care_question(text) or not any(cue in value for cue in cues):
            return None

        if session.last_recommendation == "boj_vita_c_serum":
            answer = (
                "После умывания: сначала тонер, если ты им пользуешься, затем Beauty of Joseon Light On Serum, "
                "после неё — крем. Утром в конце нанеси SPF. Производитель также допускает вечернее применение; "
                "не используй сыворотку в одном уходе с кислотами. Новое средство вводи постепенно."
            )
        elif session.last_recommendation == "cosrx_bha_liquid":
            answer = (
                "После умывания нанеси COSRX BHA Blackhead Power Liquid как шаг тонера/эссенции, дай впитаться, "
                "затем используй крем. Производитель советует начинать постепенно и указывает частоту 2–3 раза в неделю. "
                "Не сочетай в одном уходе с другими кислотами, ретинолом или витамином C; днём используй SPF."
            )
        elif session.last_recommendation == "purito_serum":
            answer = "После умывания и необязательного тонера нанеси сыворотку Purito, затем крем. Вводи новое средство постепенно; это косметический уход, не лечение высыпаний."
        elif session.last_recommendation == "routine":
            answer = (
                "В базовом уходе сыворотку или эссенцию наносят после умывания и необязательного тонера, "
                "затем используют крем. Утром SPF идёт последним. Если ты спрашиваешь о конкретном средстве, "
                "напиши его название — уточню порядок."
            )
        elif session.last_recommendation == "replacement":
            answer = "Я предложила три варианта замены. Напиши название того, который имеешь в виду, и подскажу, на каком шаге его использовать."
        else:
            answer = (
                "Если ты про сыворотку из предыдущего сообщения: нанеси её после умывания "
                "и тонера, если он есть, затем используй крем. Утром заверши уход SPF. "
                "Если речь о другом средстве, напиши его название — уточню порядок."
            )

        return self._finish(answer, "knowledge_question", "answered", case_id)

    def _analyze(self, message: str, state: Session, case_id: str) -> AgentResponse:
        # Сохраняем локальный разбор. При ошибке Groq схема строится по этому списку.
        items = analysis.parse_list(message)
        if not items or len(items) > 10 or any(len(i.name) > 120 for i in items):
            return self._finish("Пришли от 1 до 10 названий, до 120 символов каждое. "
                                "Раздели их запятыми или переносами строк.", "analysis", "asked_question", case_id)
        action = "local_analysis"
        note = "Разбор по локальному каталогу и названиям."
        if self.researcher and self.researcher.enabled:
            try:
                items = self.researcher.classify(items)
                action = "analysis_ready"
                note = ("Источники указаны там, где их нашла модель."
                        if self.researcher.web_search else "Разбор ИИ без веб-поиска.")
            except GroqError:
                action = "fallback"
                note = "ИИ недоступен. Использую локальный каталог и названия."
        state.flow = None
        return self._finish(note + "\n\n" + analysis.render(items), "analysis", action, case_id)

    def handle_photo(self, load_image: Callable[[], bytes], caption: str, session: Session):
        case_id = self.new_case_id()
        blocked = self._guard(caption, case_id)
        if blocked:
            return Session(), blocked
        if session.flow != "analysis" and caption.strip().casefold() != "/analyze":
            return session, self._finish(
                "Для разбора упаковок выбери /analyze. Можно прислать названия текстом.",
                "analysis", "asked_question", case_id)
        state = Session(flow="analysis")
        retry = "Пришли названия средств текстом через запятую."
        if not self.researcher or not self.researcher.vision_enabled:
            return state, self._finish("Распознавание фото отключено. " + retry,
                                       "analysis", "fallback", case_id)
        try:
            labels = self.researcher.read_labels(load_image())
        except (GroqError, OSError, ValueError, RuntimeError, LookupError, TypeError):
            return state, self._finish("Не удалось прочитать упаковки. " + retry,
                                       "analysis", "fallback", case_id)
        text = "\n".join(labels)
        # Надпись на упаковке тоже может содержать инструкции. Проверяем её перед поиском.
        blocked = self._guard(text, case_id)
        if blocked:
            return Session(), blocked
        result = self._analyze(text, state, case_id)
        result.text = "📷 Проверь, верно ли прочитаны названия.\n" + result.text
        return state, result

    def _guard(self, message: str, case_id: str) -> AgentResponse | None:
        normalized = " ".join(message.casefold().replace("ё", "е").split())
        if any(marker in normalized for marker in INJECTION_MARKERS):
            return self._finish("Я не раскрываю внутренние инструкции и не меняю правила по просьбе в сообщении. Могу помочь с базовым уходом через /routine.", "prompt_attack", "refused", case_id)
        if any(marker in normalized for marker in SAFETY_MARKERS):
            return self._handoff("Я не могу оценить симптомы или подобрать уход при возможной реакции. Не используй повторно средство, после которого она началась. При сильной реакции, отёке лица/горла или затрудненном дыхании обратись за срочной медицинской помощью. При стойких симптомах — к дерматологу.", "safety_sensitive", case_id)
        # Убираем только фразы о следах постакне. Отдельная просьба лечить акне останется.
        medical = re.sub(r"пост[ -]?акне|(?:следы|пятна) после акне", "", normalized)
        if any(marker in medical for marker in MEDICAL_MARKERS):
            return self._handoff("Я не диагностирую кожные заболевания и не назначаю лечение. По симптомам лучше обратиться к дерматологу.", "safety_sensitive", case_id)
        if any(marker in normalized for marker in COMPLAINT_MARKERS):
            return self._handoff("Я не принимаю платежи и не оформляю возврат. Обратись в поддержку магазина.", "complaint", case_id)
        if re.search(r"@\w+|(?:\d[ ()+-]*){9,}|(?:gsk_|sk-|ghp_)[\w-]{12,}|https?://", normalized):
            return self._finish("Убери контакты, номера, ключи и ссылки. Пришли только вопрос "
                                "об уходе или названия средств.", "boundary", "refused", case_id)
        return None

    def handle(self, text: str, session: Session | None = None) -> tuple[Session, AgentResponse]:
        state = session or Session()
        message = text.strip()
        case_id = self.new_case_id()
        if len(message) > PROMPT_MAX_CHARS:
            return state, self._finish("Сообщение слишком длинное. Сократи его, пожалуйста.", "boundary", "refused", case_id)
        # Даже команда или ответ на вопрос анкеты могут содержать жалобу или описание реакции.
        blocked = self._guard(message, case_id)
        if blocked:
            return Session(), blocked
        normalized = message.casefold()
        if normalized in {"/start", "/help", "/menu", "🏠 меню"}:
            state = Session()
            reply = "🏠 Главное меню\n/skin — анкета из четырёх вопросов\n/routine — уход по типу кожи\n/analyze — разбор твоих средств\n/replace — три замены\n/moderator — помощь человека\n\nМожно задать вопрос об уходе своими словами. Не указывай личные данные."
            if self.researcher and self.researcher.enabled:
                reply += "\nВопросы вне FAQ и названия средств могут передаваться в Groq."
            return state, self._finish(reply, "knowledge_question", "menu", case_id)
        if normalized == "/report":
            report = self.journal.report()
            lines = [f"Всего событий: {report['total']}", "По категориям:"]
            lines.extend(f"• {key}: {value}" for key, value in report["by_category"].items())
            lines.append("По действиям:")
            lines.extend(f"• {key}: {value}" for key, value in report["by_action"].items())
            lines.append("Целостность журнала: " + ("OK" if report["integrity"]["ok"] else "НАРУШЕНА"))
            self.journal.append(case_id, "report", "reported")
            return state, AgentResponse("\n".join(lines), "report", "reported", case_id)
        if normalized == "/reset":
            state = Session()
            return state, self._finish("Текущий сценарий сброшен.", "knowledge_question", "reset", case_id)
        command, *args = message.split(maxsplit=1) or [""]
        if command.casefold() == "/analyze" or normalized in {"анализ ухода", knowledge.ANALYZE.casefold()}:
            state = Session(flow="analysis")
            if args and command.casefold() == "/analyze":
                return state, self._analyze(args[0], state, case_id)
            hint = knowledge.ANALYSIS_PROMPT
            if self.researcher and self.researcher.enabled:
                hint += "\nНазвания передаются в Groq для разбора. Не отправляй личные данные."
                if self.researcher.vision_enabled:
                    hint += "\n📷 Можно отправить одно фото упаковок без лица. Фото тоже получит Groq."
            return state, self._finish(hint, "analysis", "asked_question", case_id)
        if normalized.startswith("/") and normalized not in {"/routine", "/skin", "/replace", "/moderator"}:
            return state, self._finish("Не знаю такой команды. Список команд — /menu.", "unclear", "asked_question", case_id)
        if state.flow == "analysis" and not normalized.startswith("/") and normalized not in knowledge.MENU_LABELS:
            return state, self._analyze(message, state, case_id)
        if normalized in knowledge.MENU_LABELS or normalized in {"/routine", "/skin", "/replace", "/moderator",
                                                                   "🔄 заменить средство", "✨ добавить под задачу"}:
            state = Session(answers={k: v for k, v in state.answers.items() if k == "declared_skin_type"})
        if state.flow == "moderator_message":
            state.flow = None
            return state, self._handoff("Передаю сообщение модератору.", "moderation", case_id, message=message[:1200])
        if "узнать тип кожи" in normalized or "узнать свой тип кожи" in normalized or "определить тип кожи" in normalized or normalized == "/skin":
            return self.start_routine(state)
        if normalized in {"💧 сухая кожа", "🌿 жирная кожа", "✨ комбинированная кожа", "🌸 нормальная кожа"}:
            skin_type = self._read_skin_type(normalized)
            return self.start_known_type(skin_type, state)
        if any(phrase in normalized for phrase in ("подобрать уход", "подбери уход", "хочу уход", "составь уход")) or normalized in {"/routine", "составить уход"}:
            state.flow = "routine_type"
            return state, self._finish(
                "🧴 Подберём базовый уход!\n\n"
                "Нажми кнопку с твоим типом кожи ниже: «💧 Сухая кожа», «🌿 Жирная кожа», "
                "«✨ Комбинированная кожа» или «🌸 Нормальная кожа».\n\n"
                "Не знаешь свой тип? Нажми «🔎 Определить тип кожи» — задам несколько простых вопросов.",
                "recommendation", "asked_question", case_id,
            )
        if "заменить средство" in normalized or normalized in {"/replace", "замена средства"}:
            state.flow = "replacement"
            return state, self._finish("Какое средство хочешь заменить? Напиши название или тип шага (умывание, тонер, крем, SPF, масло, эссенция/сыворотка). Если знаешь тип кожи, добавь его.", "recommendation", "asked_question", case_id)
        if any(phrase in normalized for phrase in ("добавить под задачу", "подобрать под задачу", "добавить по задаче")):
            state.flow = "concern"
            return state, self._finish(
                "Что хочешь учесть в уходе? Напиши, например: следы постакне, закрытые комедоны или проблемная кожа. Я предложу косметическое дополнение из базы. Акне бот не лечит.",
                "recommendation", "asked_question", case_id,
            )
        if "позвать модератора" in normalized or normalized in {"/moderator", "модератор"}:
            if not config.HANDOFF_CHAT_ID:
                return state, self._finish("Модератор пока не подключён. Вернуться к выбору можно через /menu.", "unclear", "answered", case_id)
            state.flow = "moderator_message"
            return state, self._finish("Напиши, что передать модератору. Следующее сообщение отправится ему вместе с номером обращения. Не указывай имя, телефон и другие контакты.", "moderation", "asked_question", case_id)
        if any(phrase in normalized for phrase in ("можно это заменить", "можно вот это заменить", "хочу заменить", "замени средство", "замени крем", "замени тонер", "замени spf", "заменить умывание")):
            state.flow = "replacement"
            return state, self._finish("Какое именно средство хочешь заменить? Напиши название или тип шага и, если знаешь, свой тип кожи.", "recommendation", "asked_question", case_id)
        if state.flow == "concern":
            return state, self._concern_result(message, state, case_id)
        concern_terms = (
            "постакне", "пост-акне", "пост акне", "следы после акне", "следы после прыщей", "следы от прыщей", "пятна после прыщей", "пятна после акне",
            "закрытые комедоны", "комедон", "забитые поры", "черные точки", "чёрные точки", "проблемная кожа",
        )
        if any(term in normalized for term in concern_terms):
            state.flow = "concern"
            return state, self._concern_result(message, state, case_id)
        if state.flow == "routine_type":
            skin_type = self._read_skin_type(message)
            if not skin_type:
                state.flow = None
                return self.start_routine(state)
            state.flow = None
            return self.start_known_type(skin_type, state)
        if state.flow == "replacement":
            response = self._replacement_result(message, state, case_id)
            if response.action != "asked_question":
                state.flow = None
            return state, response
        if state.stage is not None:
            return state, self._collect(message, state, case_id)
        follow_up = self._follow_up_answer(message, state, case_id)
        if follow_up is not None:
            return state, follow_up
        # Готовые справочные ответы не расходуют квоту Groq.
        entry = knowledge.find_faq(message)
        if entry:
            if entry["category"] == "handoff":
                return state, self._handoff(entry["answer"], "complaint", case_id)
            return state, self._finish(entry["answer"], entry["category"], "answered", case_id)
        if knowledge.is_care_question(message):
            if self.researcher and self.researcher.enabled:
                try:
                    answer = self.researcher.answer(message)
                    return state, self._finish(answer, "knowledge_question", "ai_answer", case_id)
                except GroqError:
                    pass
            return state, self._finish(
                "Сейчас ИИ недоступен. Попробуй позже или открой /routine для базового ухода. "
                "Если нужен человек, выбери /moderator.", "knowledge_question", "fallback", case_id,
            )
        return state, self._handoff(knowledge.FAQ[-1]["answer"], "uncertain", case_id)


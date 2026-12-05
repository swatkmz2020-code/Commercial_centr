from __future__ import annotations

import math
import re


CATEGORY_LABELS = {
    'cat1': 'Металл, металлопрокат и решетчатый настил',
    'cat2': 'Пластик, фанера, клей, краска, облицовка, ППУ, доски, РТИ',
    'cat3': 'Крепеж, метизы и инструмент',
    'cat4': 'Электрика, мебель, хозтовары и пожарное оборудование',
    'cat5': 'Запчасти, бытовая техника, окна, двери и прочее',
}


# ---------------------------------------------------------------------------
# Ключевые слова
#
# MANAGER_KEYWORDS — ОСНОВЫ слов. Совпадение идёт с начала слова, поэтому
#   'труб' найдёт «труба», «трубы», «труб», «трубный».
#   Несколько слов через пробел = фраза, у каждого слова допускается любое окончание:
#   'сетк сварн' найдёт «сетка сварная», «сетки сварные».
#   Префикс 're:' — готовое регулярное выражение (для особых случаев).
#
# MANAGER_EXACT — КОРОТКИЕ слова/аббревиатуры: ищутся только как отдельное слово
#   (с типовыми окончаниями), чтобы «лист» не срабатывал на «листва»,
#   а «бур» — на «бурый».
#
# Текст перед поиском приводится к нижнему регистру, «ё» заменяется на «е».
# ---------------------------------------------------------------------------
MANAGER_KEYWORDS = {
    'cat1': (
        'металл', 'металлопрокат', 'настил', 'решетчат', 'труб',
        'листов', 'уголк', 'уголок', 'швеллер', 'балк', 'двутавр', 'арматур',
        'полосов', 'профил', 'профлист', 'профнастил',
        'сетк сварн', 'сетк рабиц', 'оцинк', 'нержав', 'стал', 'алюмин',
        'столб',
    ),
    'cat2': (
        'пластик', 'поликарбонат', 'полиэтилен', 'полипропилен',
        'фанер', 'клей', 'клеи', 'клеев', 'герметик', 'пен монтажн', 'жидк гвозд',
        'краск', 'эмал', 'грунт', 'растворител', 'колеровк',
        'облицовк', 'сайдинг', 'панел стенов', 'сэндвич',
        'пенополиуретан', 'утеплител', 'минват', 'пеноплэкс', 'пенопласт', 'изолон',
        'доск', 'брус', 'вагонк', 'рейк', 'реек', 'пиломатериал',
        'резин', 'уплотнител', 'техпластин', 'паронит', 'шланг', 'рукав резин',
    ),
    'cat3': (
        'болт', 'гайк', 'гаек', 'шайб', 'винт', 'саморез', 'шуруп', 'дюбел',
        'анкер', 'шпильк', 'шпилек', 'заклеп', 'гвозд', 'скоб', 'хомут',
        'крепеж', 'метиз', 'такелаж', 'трос', 'цепь', 'цепи', 'цепей', 'цепочк',
        'карабин', 'инструмент', 'сверл',
        'диск отрезн', 'диск алмазн', 'круг отрезн', 'круг зачистн',
        'отрезн', 'зачистн', 'электрод',
        'отверт', 'молот', 'пассатиж', 'плоскогуб', 'рулетк',
        'уровен', 'уровн', 'кист', 'валик',
    ),
    'cat4': (
        'кабел', 'провод', 'гофр', 'автомат', 'выключател', 'дифавтомат', 'контактор',
        'розетк', 'вилк', 'вилок', 'светильник', 'ламп', 'прожектор', 'щиток',
        're:(?<!\\w)электр(?!од)',  # «электрод» относится к cat3
        'клемм', 'изолент', 'стяжк нейлонов',
        'мебел', 'стул', 'кресл', 'шкаф', 'стеллаж', 'тумб', 'кроват',
        'матрас', 'подушк', 'одеял', 'постельн',
        'хозтовар', 'ведр', 'ведер', 'швабр', 'щетк', 'щеток', 'веник', 'совок', 'совк',
        'перчат', 'ветош', 'меш для мусор', 'мыл', 'моющ', 'бумаг туалетн',
        'пожар', 'огнетушител', 'рукав пожарн', 'гидрант', 'извещател', 'сирен',
    ),
    'cat5': (
        'запчаст', 'фонар', 'кронштейн', 're:(?<!\\w)(?:ось|оси|осей)(?!\\w)',
        'палец', 'пальц', 'стремянк', 'стопор',
        'подшипник', 'сальник', 'манжет', 'фильтр', 'ремень', 'ремн', 'натяжител',
        'подогревател', 'насос', 'клапан', 'кран шаров', 'фланец', 'фланц', 'фитинг',
        'холодильник', 'микроволнов', 'чайник', 'кондиционер',
        'обогревател', 'конвектор', 'тепловентилятор', 'бойлер', 'водонагревател',
        'окн', 'окон', 'профил оконн', 'стеклопакет', 'подоконник', 'отлив', 'москитн',
        'двер', 'замок', 'замк', 'ручк двер', 'петл', 'доводчик', 'фурнитур', 'колес',
        'камер', 'пружин', 'sorl',
    ),
}

MANAGER_EXACT = {
    'cat1': ('лист', 'круг', 'полос', 'квадрат'),
    'cat2': ('пвх', 'осб', 'osb', 'дсп', 'двп', 'мдф', 'ппу', 'рти', 'лак'),
    'cat3': ('бур', 'ключ', 'бит', 'рым'),
    'cat4': ('ввг', 'пвс', 'сип', 'шввп', 'узо', 'реле', 'щит', 'бокс', 'стол'),
    'cat5': ('свч', 'плит'),
}


HEADER_STOP_WORDS = {
    '№', 'п/п', 'n', 'наименование', 'наименование номенклатуры',
    'товар', 'номенклатура', 'позиция', 'кол-во', 'количество',
    'ед', 'ед. изм', 'ед.изм', 'единица', 'итого', 'всего',
}


# ---------------------------------------------------------------------------
# Классификация
# ---------------------------------------------------------------------------
_ENDINGS = r'(?:а|ы|и|у|е|ов|ей|ом|ой)?'


def _norm(text: str) -> str:
    return re.sub(r'\s+', ' ', str(text).lower().replace('ё', 'е')).strip()


def _compile(kw: str, exact: bool = False) -> re.Pattern:
    if kw.startswith('re:'):
        return re.compile(kw[3:])
    kw = _norm(kw)
    if exact:
        return re.compile(rf'(?<!\w){re.escape(kw)}{_ENDINGS}(?!\w)')
    tokens = [re.escape(t) for t in kw.split(' ')]
    return re.compile(r'(?<!\w)' + r'\w*\s+'.join(tokens))


def _build_patterns() -> dict[str, list[re.Pattern]]:
    patterns: dict[str, list[re.Pattern]] = {}
    for cat in set(MANAGER_KEYWORDS) | set(MANAGER_EXACT):
        pats = [_compile(k) for k in MANAGER_KEYWORDS.get(cat, ())]
        pats += [_compile(k, exact=True) for k in MANAGER_EXACT.get(cat, ())]
        patterns[cat] = pats
    return patterns


_PATTERNS = _build_patterns()

# Позиции, которые всегда относятся к запчастям (cat5)
_CAT5_FORCE = re.compile(
    r'(?<!\w)(кронштейн|запчаст|подшипник|сальник|фильтр|натяжител|решетк|дефлектор'
    r'|окн|окон|стеклопакет|подоконник)'
)

# При равном счёте побеждает категория, стоящая раньше в этом списке
_CAT_ORDER = ('cat3', 'cat4', 'cat2', 'cat1', 'cat5')


def classify_item_category(item_name: str) -> str:
    """Возвращает код категории (cat1..cat5)."""
    text = _norm(item_name)

    if _CAT5_FORCE.search(text):
        return 'cat5'

    best_cat = 'cat5'
    best_score = 0
    for cat_code in _CAT_ORDER:
        score = sum(1 for p in _PATTERNS[cat_code] if p.search(text))
        if score > best_score:
            best_cat = cat_code
            best_score = score

    return best_cat


# ---------------------------------------------------------------------------
# Разбор спецификации
# ---------------------------------------------------------------------------
_SKIP_STARTS = ('исп.', 'панели часть', 'двери часть', 'монтажный комплект', 'извещение №')


def parse_specification_rows(rows: list) -> dict[str, list[dict]]:
    """
    Разбирает лист спецификации (включая многосекционные файлы «Часть 1..5» и извещения),
    поддерживает колонки м/кг/шт/к-т и распределяет позиции по 5 категориям (cat1..cat5).
    """
    categorized: dict[str, list[dict]] = {
        'cat1': [],
        'cat2': [],
        'cat3': [],
        'cat4': [],
        'cat5': [],
    }

    has_sections = any(
        'исходные комплектующие' in ' '.join(str(c or '').lower() for c in row)
        for row in rows if row
    )

    in_components = not has_sections  # Если секций нет в файле, читаем сразу всё
    name_idx = None
    unit_cols: dict[int, str] = {}
    simple_qty_idx = None
    simple_unit_idx = None

    for row_idx, row in enumerate(rows):
        if not row:
            continue

        row_cells_lower = [str(c or '').strip().lower() for c in row]
        row_joined = ' '.join(c for c in row_cells_lower if c)

        # 1. Смена разделов внутри листа
        if 'выходные изделия' in row_joined or 'вывести из комплекта' in row_joined:
            in_components = False
            continue
        if 'исходные комплектующие' in row_joined or 'ввести в комплект' in row_joined:
            in_components = True
            continue

        # 2. Шапка колонок (может повторяться в каждой «Части» файла)
        found_name = None
        found_qty = None
        found_unit = None
        for idx, val in enumerate(row_cells_lower):
            # Ячейки шапки короткие; длинный текст — это название позиции, а не заголовок
            if not val or len(val) > 40:
                continue
            if any(k in val for k in ('номенклатур', 'наименован', 'товар', 'материал')):
                if found_name is None:
                    found_name = idx
            elif any(k in val for k in ('кол-во', 'количеств', 'кол.')):
                if found_qty is None:
                    found_qty = idx
            elif any(k in val for k in ('ед.', 'ед ', 'единиц')):
                if found_unit is None:
                    found_unit = idx

        if found_name is not None and found_qty is not None:
            name_idx = found_name
            simple_qty_idx = found_qty
            simple_unit_idx = found_unit
            unit_cols = {}

            # Следующая строка может содержать подзаголовки единиц (м, кг, шт, к-т)
            # (только если в ней пусто в колонке наименования — иначе это уже товарная строка)
            next_row = rows[row_idx + 1] if row_idx + 1 < len(rows) else None
            if next_row:
                next_name = str(next_row[found_name] or '').strip() if found_name < len(next_row) else ''
                if not next_name:
                    for idx, cell in enumerate(next_row):
                        sub_val = str(cell or '').strip().lower().rstrip('.')
                        if sub_val in ('кг', 'шт', 'м', 'к-т', 'компл', 'л', 'упак', 'пог.м', 'м2', 'м3'):
                            unit_cols[idx] = sub_val
            continue

        if not in_components or name_idx is None:
            continue

        # 3. Наименование и количество из товарной строки
        if name_idx >= len(row):
            continue
        name = re.sub(r'\s+', ' ', str(row[name_idx] or '')).strip()
        name_l = name.lower()

        if not name or len(name) < 2:
            continue
        if name_l.rstrip('.:') in HEADER_STOP_WORDS:
            continue
        if _parse_number(name) is not None:
            continue
        # Служебные строки («Панели часть 1», «извещение №...», подписи)
        if 'главный конструктор' in name_l or name_l.startswith(_SKIP_STARTS):
            continue

        qty = None
        unit = 'шт'

        if unit_cols:
            # Приоритет: шт, м, к-т перед кг (у крепежа берутся штуки, а не вес)
            preferred_order = sorted(
                unit_cols.items(),
                key=lambda item: 1 if item[1] == 'кг' else 0
            )
            for col_i, u_label in preferred_order:
                if col_i < len(row):
                    parsed_val = _parse_number(row[col_i])
                    if parsed_val is not None:
                        qty = parsed_val
                        unit = u_label
                        break
        elif simple_qty_idx is not None and simple_qty_idx < len(row):
            qty = _parse_number(row[simple_qty_idx])
            if simple_unit_idx is not None and simple_unit_idx < len(row) and row[simple_unit_idx]:
                raw_u = str(row[simple_unit_idx]).strip()
                if len(raw_u) <= 12 and not _parse_number(raw_u):
                    unit = raw_u

        if qty is None or qty <= 0:
            continue

        cat_code = classify_item_category(name)
        categorized[cat_code].append({
            'name': name,
            'total_qty': qty,
            'unit': unit,
        })

    return categorized


def _parse_number(value) -> float | None:
    """Преобразует ячейку с количеством в положительное число (иначе None)."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value) if math.isfinite(value) and value > 0 else None

    s = str(value).strip().replace('\xa0', '').replace(' ', '')
    if not s:
        return None

    # "1.234,5" -> 1234.5 ; "1,234.5" -> 1234.5 ; "1,5" -> 1.5
    if ',' in s and '.' in s:
        if s.rfind(',') > s.rfind('.'):
            s = s.replace('.', '').replace(',', '.')
        else:
            s = s.replace(',', '')
    else:
        s = s.replace(',', '.')

    try:
        num = float(s)
    except ValueError:
        return None
    return num if math.isfinite(num) and num > 0 else None



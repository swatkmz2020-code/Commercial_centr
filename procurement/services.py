import re


CATEGORY_LABELS = {
    'cat1': 'Металл, металлопрокат и решетчатый настил',
    'cat2': 'Пластик, фанера, клей, краска, облицовка, ППУ, доски, РТИ',
    'cat3': 'Крепеж, метизы и инструмент',
    'cat4': 'Электрика, мебель, хозтовары и пожарное оборудование',
    'cat5': 'Запчасти, бытовая техника, окна, двери и прочее',
}




# Словари ключевых слов для распределения по категориям (строго по правилам)
MANAGER_KEYWORDS = {
    'cat1': (
        'металл', 'металлопрокат', 'настил', 'решетчатый', 'труба', 'лист ',
        'листовой', 'уголок', 'швеллер', 'балка', 'двутавр', 'арматура',
        'круг ', 'полоса ', 'квадрат ', 'профиль', 'профлист', 'профнастил',
        'сетка сварная', 'сетка рабица', 'оцинк', 'нержав', 'сталь', 'алюмин',
    ),
    'cat2': (
        'пластик', 'пвх', 'поликарбонат', 'полиэтилен', 'полипропилен',
        'фанера', 'осб', 'osb', 'дсп', 'двп', 'мдф',
        'клей', 'герметик', 'пена монтажная', 'жидкие гвозди',
        'краска', 'эмаль', 'грунт', 'грунтовка', 'лак ', 'растворитель', 'колеровка',
        'облицовк', 'сайдинг', 'панель стеновая', 'сэндвич',
        'ппу', 'пенополиуретан', 'утеплитель', 'минвата', 'пеноплэкс', 'изолон',
        'доска', 'брус', 'брусок', 'вагонка', 'рейка', 'пиломатериал',
        'рти', 'резин', 'уплотнитель', 'техпластина', 'паронит', 'шланг', 'рукав резин',
    ),
    'cat3': (
        'болт', 'гайка', 'шайба', 'винт', 'саморез', 'шуруп', 'дюбель',
        'анкер', 'шпилька', 'заклепка', 'гвоздь', 'гвозди', 'скоба', 'хомут',
        'крепеж', 'метиз', 'такелаж', 'трос', 'цепь', 'карабин', 'рым',
        'инструмент', 'сверло', 'бур ', 'диск отрезной', 'диск алмазный',
        'электрод', 'круги зачистные', 'ключ ', 'отвертка', 'молоток',
        'пассатижи', 'плоскогубцы', 'бита', 'рулетка', 'уровень', 'кисть', 'валик',
    ),
    'cat4': (
        'кабель', 'провод', 'ввг', 'пвс', 'сип', 'шввп', 'гофра', 'кабель-канал',
        'автомат', 'выключатель', 'узо', 'дифавтомат', 'контактор', 'реле',
        'розетка', 'вилка', 'светильник', 'лампа', 'прожектор', 'щит ', 'бокс ',
        'электр', 'клемм', 'изолента', 'стяжка нейлоновая',
        'мебель', 'стол', 'стул', 'кресло', 'шкаф', 'стеллаж', 'тумба', 'кровать',
        'матрас', 'подушка', 'одеяло', 'постельн',
        'хозтовар', 'ведро', 'швабра', 'щетка', 'веник', 'совок', 'перчатки',
        'ветошь', 'мешок для мусора', 'мыло', 'моющее', 'бумага туалетная',
        'пожар', 'огнетушитель', 'рукав пожарный', 'гидрант', 'извещатель', 'сирена',
    ),
    'cat5': (
        'запчасти', 'фонарь', 'кронштейн', 'ось ', 'палец', 'стремянка', 'стопор',
        'подшипник', 'сальник', 'манжета', 'фильтр', 'ремень', 'натяжитель',
        'подогреватель', 'насос', 'клапан', 'кран шаровый', 'фланец', 'фитинг',
        'холодильник', 'микроволнов', 'свч', 'чайник', 'плита', 'кондиционер',
        'обогреватель', 'конвектор', 'тепловентилятор', 'бойлер', 'водонагреватель',
        'окно', 'окна', 'стеклопакет', 'подоконник', 'отлив', 'москитная сетка',
        'дверь', 'двери', 'замок', 'ручка дверная', 'петля', 'доводчик', 'фурнитура', 'колесо',
        'камера', 'пружина', 'sorl'
    ),
}


HEADER_STOP_WORDS = {
    '№', 'п/п', 'n', 'наименование', 'наименование номенклатуры',
    'товар', 'номенклатура', 'позиция', 'кол-во', 'количество',
    'ед', 'ед. изм', 'ед.изм', 'единица', 'итого', 'всего',
}


def classify_item_category(item_name: str) -> str:
    """Возвращает код менеджера (mgr1..mgr5) с проверкой по границам слов (без ложных срабатываний внутри слов)."""
    text = item_name.lower()

    # Жёсткие исключения для запчастей и фурнитуры
    if re.search(r'\b(кронштейн|запчаст|подшипник|сальник|фильтр|натяжитель|решетк|дефлектор)', text):
        return 'cat5'

    best_cat = 'cat5'
    best_score = 0

    for cat_code in ('cat3', 'cat4', 'cat2', 'cat1', 'cat5'):
        keywords = MANAGER_KEYWORDS[cat_code]
        score = 0
        for kw in keywords:
            kw_clean = kw.strip()
            # Ищем ключевое слово только с начала слова (\b), чтобы 'рти' не срабатывало в слове 'бортик'
            if re.search(rf'\b{re.escape(kw_clean)}', text):
                score += 1
        if score > best_score:
            best_score = score
            best_cat = cat_code

    return best_cat



def parse_specification_rows(rows: list) -> dict[str, list[dict]]:
    """
    Разбирает лист спецификации (включая многосекционные файлы «Часть 1..5» и извещения),
    поддерживает колонки м/кг/шт/к-т и распределяет позиции по 5 менеджерам (mgr1..mgr5).
    """
    categorized = {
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
    unit_cols = {}
    simple_qty_idx = None
    simple_unit_idx = None

    for row_idx, row in enumerate(rows):
        if not row:
            continue

        row_cells_lower = [str(c or '').strip().lower() for c in row]
        row_joined = ' '.join(c for c in row_cells_lower if c)

        # 1. Отслеживаем смену разделов внутри листа
        if 'выходные изделия' in row_joined or 'вывести из комплекта' in row_joined:
            in_components = False
            continue
        if 'исходные комплектующие' in row_joined or 'ввести в комплект' in row_joined:
            in_components = True
            continue

        # 2. Определяем шапку колонок (может повторяться в каждой «Части» файла)
        found_name = None
        found_qty = None
        found_unit = None
        for idx, val in enumerate(row_cells_lower):
            if not val:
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

            # Проверяем следующую строку на подзаголовки единиц измерения (м, кг, шт, к-т)
            if row_idx + 1 < len(rows) and rows[row_idx + 1]:
                for idx, cell in enumerate(rows[row_idx + 1]):
                    sub_val = str(cell or '').strip().lower().rstrip('.')
                    if sub_val in ('кг', 'шт', 'м', 'к-т', 'компл', 'л', 'упак', 'пог.м', 'м2', 'м3'):
                        unit_cols[idx] = sub_val
            continue

        if not in_components or name_idx is None:
            continue

        # 3. Извлекаем наименование и количество из текущей товарной строки
        if name_idx >= len(row):
            continue
        name = re.sub(r'\s+', ' ', str(row[name_idx] or '')).strip()

        if not name or len(name) < 2:
            continue
        if name.lower().rstrip('.:') in HEADER_STOP_WORDS:
            continue
        if _parse_number(name) is not None:
            continue
        # Пропускаем служебные строки («Панели часть 1», «Двери часть 3», «извещение №...», подписи)
        if any(skip in name.lower() for skip in ('главный конструктор', 'исп.', 'панели часть', 'двери часть', 'монтажный комплект', 'извещение №')):
            continue

        qty = None
        unit = 'шт'

        if unit_cols:
            # Приоритет: шт, м, к-т перед кг (чтобы у крепежа брались штуки, а не вес)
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
    """Преобразует ячейку с количеством в число."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value) if value > 0 else None

    cleaned = str(value).strip().replace(' ', '').replace('\xa0', '').replace(',', '.')
    if not cleaned:
        return None
    try:
        num = float(cleaned)
        return num if num > 0 else None
    except ValueError:
        return None



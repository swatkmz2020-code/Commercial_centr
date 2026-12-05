import csv
import io
import os
import re
import uuid
import openpyxl
import xlrd

from datetime import timedelta
from decimal import Decimal, InvalidOperation
from django.contrib import messages
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from django.contrib.auth import login, logout
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator



from .models import (
    CommercialProposal,
    Contractor,
    PriceAnalysis,
    Product,
    PurchaseRequest,
)
from .services import CATEGORY_LABELS, parse_specification_rows


def _process_uploaded_spec(request, uploaded_file):
    """Общая логика разбора спецификации и создания заявок по категориям."""
    try:
        filename = uploaded_file.name.lower()
        categorized_data = {}

        if filename.endswith('.xlsx'):
            wb = openpyxl.load_workbook(uploaded_file, data_only=True)
            for sheet in wb.worksheets:
                sheet_rows = list(sheet.iter_rows(values_only=True))
                parsed = parse_specification_rows(sheet_rows)
                if any(parsed.values()):
                    categorized_data = parsed
                    break

        elif filename.endswith('.xls'):
            wb = xlrd.open_workbook(file_contents=uploaded_file.read())
            for s_idx in range(wb.nsheets):
                sheet = wb.sheet_by_index(s_idx)
                sheet_rows = [sheet.row_values(r) for r in range(sheet.nrows)]
                parsed = parse_specification_rows(sheet_rows)
                if any(parsed.values()):
                    categorized_data = parsed
                    break

        elif filename.endswith('.csv'):
            raw_bytes = uploaded_file.read()
            try:
                decoded_file = raw_bytes.decode('utf-8-sig')
            except UnicodeDecodeError:
                decoded_file = raw_bytes.decode('cp1251')
            delimiter = ';' if ';' in decoded_file[:500] else ','
            rows = list(csv.reader(io.StringIO(decoded_file), delimiter=delimiter))
            categorized_data = parse_specification_rows(rows)

        else:
            messages.error(request, 'Поддерживаются только файлы Excel (.xlsx, .xls) или CSV (.csv)')
            return

        batch_id = uuid.uuid4().hex[:5].upper()
        file_base_name = os.path.splitext(uploaded_file.name)[0]
        created_count = 0

        for cat_code, items in categorized_data.items():
            if not items:
                continue

            aggregated = {}
            for item in items:
                key = (item['name'], item['unit'])
                aggregated[key] = aggregated.get(key, 0) + item['total_qty']

            final_lines = [
                f"• {name} — {int(qty) if float(qty).is_integer() else qty} {unit}"
                for (name, unit), qty in aggregated.items()
                if qty > 0
            ]
            if not final_lines:
                continue

            cat_title = CATEGORY_LABELS.get(cat_code, "Запчасти, бытовая техника, окна, двери и прочее")
            
            # Заполняем поле category, если оно есть в модели PurchaseRequest
            req_fields = {f.name for f in PurchaseRequest._meta.get_fields()}
            create_kwargs = {
                'number': f"ПКИ-{batch_id}-{cat_code.upper()}",
                'title': f"Спецификация ({file_base_name}): {cat_title}",
                'description': "\n".join(final_lines),
                'quantity': len(final_lines),
                'unit': "поз.",
                'required_date': timezone.now().date() + timedelta(days=14),
                'author': request.user if request.user.is_authenticated else None,
            }
            if 'category' in req_fields:
                create_kwargs['category'] = cat_code

            PurchaseRequest.objects.create(**create_kwargs)
            created_count += 1

        if created_count > 0:
            messages.success(request, f"Файл обработан! Сформировано заявок по категориям: {created_count}")
        else:
            messages.warning(request, "Не удалось распознать товарные строки в файле. Проверьте структуру колонок.")
    except Exception as e:
        messages.error(request, f"Ошибка при обработке файла: {e}")


@login_required
def index(request):
    """Главная страница: дашборд + загрузка спецификации и разбивка по категориям."""
    if request.method == 'POST':
        uploaded_file = request.FILES.get('spec_file') or request.FILES.get('file')
        if uploaded_file:
            _process_uploaded_spec(request, uploaded_file)
            return redirect('procurement:index')
    ...


    context = {
        'requests_count': PurchaseRequest.objects.count(),
        'contractors_count': Contractor.objects.count(),
        'proposals_count': CommercialProposal.objects.count(),
        'recent_requests': PurchaseRequest.objects.all()[:5],
    }
    return render(request, 'procurement/index.html', context)


@login_required
def orders_list(request):
    """Раздел «Заказы»: загрузка спецификации + список сформированных заявок."""
    if request.method == 'POST':
        uploaded_file = request.FILES.get('file') or request.FILES.get('spec_file')
        if uploaded_file:
            _process_uploaded_spec(request, uploaded_file)
            return redirect('procurement:orders')

    requests_qs = PurchaseRequest.objects.all().order_by('-created_at')
    order_items = []
    row_index = 1

    for req in requests_qs:
        if not req.description:
            continue
        cat_code = req.number.split('-')[-1].lower() if req.number else 'mgr5'
        category_label = CATEGORY_LABELS.get(cat_code, req.title)

        for line in req.description.splitlines():
            clean_line = re.sub(r'^[•\-\*\s]+', '', line).strip()
            if not clean_line:
                continue
            match = re.match(r'^(.*?)\s+[—\-–]\s+([\d.,]+)\s*(.*)$', clean_line)
            if match:
                name = match.group(1).strip()
                qty = f"{match.group(2).strip()} {match.group(3).strip()}".strip()
            else:
                name = clean_line
                qty = ''

            order_items.append({
                'index': row_index,
                'name': name,
                'quantity': qty,
                'order_number': req.number,
                'category': category_label,
                'order_id': req.pk,
            })
            row_index += 1

    return render(request, 'procurement/orders.html', {
        'requests': requests_qs,
        'order_items': order_items,
    })


@login_required
def export_order_excel(request, pk):
    """Формирует и скачивает Excel-файл (.xlsx) с колонками: № п/п, Наименование, Количество, № заказа."""
    order = get_object_or_404(PurchaseRequest, pk=pk)
    wb = openpyxl.Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "Заказ"

    headers = ['№ п/п', 'Наименование', 'Количество', '№ заказа']
    header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF")
    thin_border = Border(
        left=Side(style='thin'),
        right=Side(style='thin'),
        top=Side(style='thin'),
        bottom=Side(style='thin'),
    )

    ws.append(headers)
    for col_idx in range(1, 5):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = thin_border

    row_num = 1
    if order.description:
        for line in order.description.splitlines():
            clean_line = re.sub(r'^[•\-\*\s]+', '', line).strip()
            if not clean_line:
                continue
            match = re.match(r'^(.*?)\s+[—\-–]\s+([\d.,]+)\s*(.*)$', clean_line)
            if match:
                item_name = match.group(1).strip()
                qty_str = f"{match.group(2).strip()} {match.group(3).strip()}".strip()
            else:
                item_name = clean_line
                qty_str = ''

            ws.append([row_num, item_name, qty_str, order.number])
            current_row = ws.max_row
            for col_idx in range(1, 5):
                c = ws.cell(row=current_row, column=col_idx)
                c.border = thin_border
                if col_idx in (1, 3, 4):
                    c.alignment = Alignment(horizontal="center")
            row_num += 1

    ws.column_dimensions['A'].width = 10
    ws.column_dimensions['B'].width = 65
    ws.column_dimensions['C'].width = 18
    ws.column_dimensions['D'].width = 22

    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = f'attachment; filename="{order.number}.xlsx"'
    wb.save(response)
    return response


@login_required
def delete_order(request, pk):
    """Мгновенное удаление заявки через AJAX/JSON."""
    if request.method == 'POST':
        order = PurchaseRequest.objects.filter(pk=pk).first()
        if order:
            order.delete()
            return JsonResponse(
                {'status': 'ok', 'remaining_count': PurchaseRequest.objects.count()}
            )
        return JsonResponse(
            {'status': 'error', 'message': 'Заявка не найдена'}, status=404
        )
    return JsonResponse({'status': 'error'}, status=405)


@login_required
def product_search(request):
    """Раздел «Поиск»."""
    requests_list = PurchaseRequest.objects.all().order_by('-created_at')
    parsed_orders = []
    for req in requests_list:
        items = []
        if req.description:
            for line in req.description.splitlines():
                clean_name = re.sub(r'^[\*\-\•\s]+', '', line)
                clean_name = re.sub(r'\s+[\-\—]\s+\d+.*$', '', clean_name).strip()
                if clean_name:
                    items.append(clean_name)
        cat_code = req.number.split('-')[-1].lower() if req.number else 'cat5'
        parsed_orders.append({
            'id': req.pk,
            'number': req.number,
            'title': req.title,
            'category': CATEGORY_LABELS.get(cat_code, req.title),
            'items': items,
        })

    query = request.GET.get('q', '').strip()
    return render(request, 'procurement/search.html', {
        'parsed_orders': parsed_orders,
        'query': query,
        'results': [],
        'error': None,
    })


@login_required
def price_analysis(request):
    """Раздел «Анализ» (конкурентный лист и анализ цен)."""

    analyses = PriceAnalysis.objects.select_related(
        'purchase_request',
        'selected_proposal'
    ).prefetch_related(
        'purchase_request__proposals__contractor'
    ).all()

    for analysis in analyses:
        proposals = getattr(analysis.purchase_request, 'proposals')

    setattr(
        analysis,
        'sorted_proposals',
        sorted(
            proposals.all(),
            key=lambda proposal: proposal.landed_cost
        )
    )

    return render(
        request,
        'procurement/analysis.html',
        {'analyses': analyses}
    )

@login_required
def product_list(request):
    if request.method == "POST" and request.FILES.get("products_file"):
        _import_products_from_file(request.FILES["products_file"])
        return redirect("procurement:product_list")

    query = request.GET.get("q", "").strip()

    products_qs = Product.objects.only(
        "id", "name", "unit", "category"
    ).order_by("name")

    if query:
        products_qs = products_qs.filter(name__icontains=query)

    paginator = Paginator(products_qs, 50)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(request, "procurement/products.html", {
        "products": page_obj,
        "query": query,
    })


def _import_products_from_file(uploaded_file):
    """
    Массовый импорт позиций в справочник Product из Excel (.xlsx, .xls) или CSV.
    Записывает только название товара (name) и ед. измерения (unit).
    Уже существующие в базе позиции пропускаются.
    """
    filename = uploaded_file.name.lower()
    rows = []

    if filename.endswith('.xlsx'):
        wb = openpyxl.load_workbook(uploaded_file, data_only=True)
        for sheet in wb.worksheets:
            sheet_rows = list(sheet.iter_rows(values_only=True))
            if any(sheet_rows):
                rows = sheet_rows
                break
    elif filename.endswith('.xls'):
        wb = xlrd.open_workbook(file_contents=uploaded_file.read())
        for s_idx in range(wb.nsheets):
            sheet = wb.sheet_by_index(s_idx)
            if sheet.nrows > 0:
                rows = [sheet.row_values(r) for r in range(sheet.nrows)]
                break
    elif filename.endswith('.csv'):
        raw_bytes = uploaded_file.read()
        try:
            decoded = raw_bytes.decode('utf-8-sig')
        except UnicodeDecodeError:
            decoded = raw_bytes.decode('cp1251')
        delimiter = ';' if ';' in decoded[:500] else ','
        rows = list(csv.reader(io.StringIO(decoded), delimiter=delimiter))

    # 1. Пробуем разобрать файл тем же парсером, что используется для заказов
    parsed_spec = parse_specification_rows(rows)
    extracted_items = []

    if any(parsed_spec.values()):
        for items in parsed_spec.values():
            for item in items:
                extracted_items.append({
                    'name': item['name'],
                    'unit': item.get('unit') or 'шт',
                })
    else:
        # 2. Резервный разбор для простых списков (где нет колонки «Количество»)
        name_idx = 0
        unit_idx = None
        start_idx = 0

        for idx, row in enumerate(rows[:15]):
            if not row:
                continue
            cells = [str(c or '').strip().lower() for c in row]
            for c_i, val in enumerate(cells):
                if any(k in val for k in ('наименован', 'номенклатур', 'товар', 'материал')):
                    name_idx = c_i
                    start_idx = idx + 1
                elif any(k in val for k in ('ед.', 'ед ', 'единиц')):
                    unit_idx = c_i
            if start_idx > 0:
                break

        stop_words = {'№', 'п/п', 'наименование', 'номенклатура', 'товар', 'итого', 'всего'}
        for row in rows[start_idx:]:
            if not row or name_idx >= len(row):
                continue
            name = re.sub(r'\s+', ' ', str(row[name_idx] or '')).strip()
            if not name or len(name) < 2 or name.lower().rstrip('.:') in stop_words:
                continue
            try:
                float(name.replace(',', '.'))
                continue
            except ValueError:
                pass

            unit = 'шт'
            if unit_idx is not None and unit_idx < len(row) and row[unit_idx]:
                raw_u = str(row[unit_idx]).strip()
                if len(raw_u) <= 15:
                    unit = raw_u

            extracted_items.append({
                'name': name,
                'unit': unit,
            })

    # Загружаем уже существующие названия из базы (в нижнем регистре), чтобы не создавать дубли
    existing_names = {
        re.sub(r'\s+', ' ', n).strip().lower()
        for n in Product.objects.values_list('name', flat=True)
    }

    new_products = []
    skipped_count = 0

    for item in extracted_items:
        norm_name = re.sub(r'\s+', ' ', item['name']).strip()
        key = norm_name.lower()

        if key in existing_names:
            skipped_count += 1
            continue

        existing_names.add(key)
        new_products.append(
            Product(
                name=norm_name[:255],
                unit=(item['unit'] or 'шт')[:30],
            )
        )

    if new_products:
        Product.objects.bulk_create(new_products)


@login_required
def product_create(request):
    contractors = Contractor.objects.all().order_by("name")
    if request.method == "POST":
        if request.FILES.get("products_file"):
            try:
                _import_products_from_file(request.FILES["products_file"])

            except Exception as e:
                messages.error(request, f"Ошибка при обработке файла: {e}")
            return redirect("procurement:product_list")
        name = request.POST.get("name", "").strip()
        unit = request.POST.get("unit", "шт").strip() or "шт"
        category = request.POST.get("category", "").strip()
        description = request.POST.get("description", "").strip()
        manufacturer = request.POST.get("manufacturer", "").strip()
        country = request.POST.get("country", "").strip()
        price_raw = request.POST.get("last_purchase_price", "").replace(",", ".").strip()
        contractor_id = request.POST.get("contractor", "").strip()
        new_contractor_name = request.POST.get("new_contractor", "").strip()

        if not name:
            messages.error(request, "Укажите наименование товара.")
            return render(request, "procurement/product_form.html", {"contractors": contractors})

        if Product.objects.filter(name__iexact=name).exists():
            messages.warning(request, f"Товар «{name}» уже есть в справочнике.")
            return render(request, "procurement/product_form.html", {"contractors": contractors})

        last_price = None
        if price_raw:
            try:
                last_price = Decimal(price_raw)
            except InvalidOperation:
                messages.error(request, "Некорректный формат цены. Введите число, например: 1500.50")
                return render(request, "procurement/product_form.html", {"contractors": contractors})

        contractor_obj = None
        if new_contractor_name:
            contractor_obj, _ = Contractor.objects.get_or_create(name=new_contractor_name)
        elif contractor_id:
            contractor_obj = Contractor.objects.filter(pk=contractor_id).first()

        product = Product.objects.create(
            name=name,
            unit=unit,
            category=category,
            description=description,
            last_purchase_price=last_price,
            manufacturer=manufacturer,
            country=country,
            contractor=contractor_obj,
        )
        messages.success(request, f"Товар «{product.name}» успешно добавлен!")
        return redirect("procurement:product_list")

    return render(request, "procurement/product_form.html", {"contractors": contractors})


@login_required
def product_detail(request, pk):
    product = get_object_or_404(Product.objects.select_related("contractor"), pk=pk)
    return render(request, "procurement/product_detail.html", {"product": product})


@login_required
def product_edit(request, pk):
    product = get_object_or_404(Product, pk=pk)
    contractors = Contractor.objects.all().order_by("name")
    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        unit = request.POST.get("unit", "шт").strip() or "шт"
        category = request.POST.get("category", "").strip()
        description = request.POST.get("description", "").strip()
        manufacturer = request.POST.get("manufacturer", "").strip()
        country = request.POST.get("country", "").strip()
        price_raw = request.POST.get("last_purchase_price", "").replace(",", ".").strip()
        contractor_id = request.POST.get("contractor", "").strip()
        new_contractor_name = request.POST.get("new_contractor", "").strip()

        if not name:
            messages.error(request, "Укажите наименование товара.")
            return render(request, "procurement/product_form.html", {"product": product, "contractors": contractors})

        if Product.objects.filter(name__iexact=name).exclude(pk=product.pk).exists():
            messages.warning(request, f"Другой товар с названием «{name}» уже существует.")
            return render(request, "procurement/product_form.html", {"product": product, "contractors": contractors})

        last_price = None
        if price_raw:
            try:
                last_price = Decimal(price_raw)
            except InvalidOperation:
                messages.error(request, "Некорректный формат цены. Введите число, например: 1500.50")
                return render(request, "procurement/product_form.html", {"product": product, "contractors": contractors})

        contractor_obj = None
        if new_contractor_name:
            contractor_obj, _ = Contractor.objects.get_or_create(name=new_contractor_name)
        elif contractor_id:
            contractor_obj = Contractor.objects.filter(pk=contractor_id).first()

        product.name = name
        product.unit = unit
        product.category = category
        product.description = description
        product.last_purchase_price = last_price
        product.manufacturer = manufacturer
        product.country = country
        product.contractor = contractor_obj
        product.save()

        messages.success(request, "Изменения в карточке товара сохранены!")
        return redirect("procurement:product_detail", pk=product.pk)

    return render(request, "procurement/product_form.html", {"product": product, "contractors": contractors})


@login_required
def product_delete(request, pk):
    product = get_object_or_404(Product, pk=pk)
    if request.method == "POST":
        product_name = product.name
        product.delete()
        messages.success(request, f"Товар «{product_name}» удалён из справочника.")
        return redirect("procurement:product_list")
    return redirect("procurement:product_detail", pk=pk)


def user_login(request):
    """Страница входа пользователя."""
    if request.user.is_authenticated:
        return redirect('procurement:index')

    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, f"Добро пожаловать, {user.username}!")
            return redirect(request.GET.get('next') or 'procurement:index')
    else:
        form = AuthenticationForm()

    return render(request, 'procurement/login.html', {'form': form})


def user_register(request):
    """Страница регистрации нового пользователя."""
    if request.user.is_authenticated:
        return redirect('procurement:index')

    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, f"Аккаунт {user.username} успешно создан!")
            return redirect('procurement:index')
    else:
        form = UserCreationForm()

    return render(request, 'procurement/register.html', {'form': form})


def user_logout(request):
    """Выход из аккаунта."""
    if request.method == 'POST':
        logout(request)
        messages.info(request, "Вы вышли из системы.")
    return redirect('procurement:index')








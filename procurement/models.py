from django.db import models
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from decimal import Decimal
from django.contrib.auth import get_user_model

User = get_user_model()


class Contractor(models.Model):
    """Контрагенты (поставщики)."""
    class SupplierType(models.TextChoices):
        MANUFACTURER = "manufacturer", "Производитель"
        DISTRIBUTOR = "distributor", "Дистрибьютор"
        DEALER = "dealer", "Дилер"

    name = models.CharField(max_length=255, verbose_name="Наименование")
    inn = models.CharField(max_length=12, unique=True, verbose_name="ИНН")
    supplier_type = models.CharField(
        max_length=20,
        choices=SupplierType.choices,
        default=SupplierType.DEALER,
        verbose_name="Тип поставщика"
    )
    contact_person = models.CharField(max_length=255, blank=True, verbose_name="Контактное лицо")
    phone = models.CharField(max_length=50, blank=True, verbose_name="Телефон")
    email = models.EmailField(blank=True, verbose_name="Email")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата добавления")

    class Meta:
        verbose_name = "Контрагент"
        verbose_name_plural = "Контрагенты"
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} (ИНН: {self.inn})"


class PurchaseRequest(models.Model):
    """Заявка на закупку ПКИ/материалов."""
    class Status(models.TextChoices):
        DRAFT = "draft", "Черновик"
        SEARCH = "search", "Поиск предложений"
        ANALYSIS = "analysis", "Анализ цен"
        APPROVED = "approved", "Согласована"
        COMPLETED = "completed", "Завершена"

    order = models.ForeignKey("Order", on_delete=models.PROTECT, null=True, blank=True, related_name="items", verbose_name="Задание на заказ")
    product = models.ForeignKey("Product", on_delete=models.PROTECT, null=True, blank=True, related_name="purchase_requests", verbose_name="Номенклатура")
    number = models.CharField(max_length=50, unique=True, verbose_name="Номер заявки")
    title = models.CharField(max_length=255, verbose_name="Наименование ПКИ / материала")
    article = models.CharField(max_length=100, blank=True, verbose_name="Артикул / ГОСТ / ТУ")
    description = models.TextField(blank=True, verbose_name="Технические характеристики")
    quantity = models.DecimalField(max_digits=12, decimal_places=3, verbose_name="Количество")
    unit = models.CharField(max_length=20, default="шт.", verbose_name="Ед. измерения")
    required_date = models.DateField(verbose_name="Требуемый срок поставки")
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
        verbose_name="Статус заявки"
    )
    author = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name="purchase_requests",
        verbose_name="Инициатор"
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")

    class Meta:
        verbose_name = "Заявка на закупку"
        verbose_name_plural = "Заявки на закупку"
        ordering = ["-created_at"]

    def __str__(self):
        return f"Заявка №{self.number} — {self.title}"


class CommercialProposal(models.Model):
    """Коммерческое предложение (КП) от контрагента по заявке."""
    purchase_request = models.ForeignKey(
        PurchaseRequest,
        on_delete=models.CASCADE,
        related_name="proposals",
        verbose_name="Заявка на закупку"
    )
    contractor = models.ForeignKey(
        Contractor,
        on_delete=models.PROTECT,
        related_name="proposals",
        verbose_name="Контрагент"
    )
    price_per_unit = models.DecimalField(max_digits=12, decimal_places=2, verbose_name="Цена за единицу")
    total_price = models.DecimalField(max_digits=14, decimal_places=2, verbose_name="Общая стоимость")
    transport_cost = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"), validators=[MinValueValidator(Decimal("0"))], verbose_name="ТЗР, руб.")
    discount_amount = models.DecimalField(max_digits=14, decimal_places=2, default=Decimal("0.00"), validators=[MinValueValidator(Decimal("0"))], verbose_name="Скидка, руб.")
    payment_terms = models.TextField(blank=True, verbose_name="Условия оплаты")
    notes = models.TextField(blank=True, verbose_name="Примечание")
    vat_included = models.BooleanField(default=True, verbose_name="Включая НДС")
    delivery_days = models.PositiveIntegerField(verbose_name="Срок поставки (дней)")
    document = models.FileField(upload_to="proposals/%Y/%m/", blank=True, null=True, verbose_name="Файл КП (PDF/Excel)")
    is_selected = models.BooleanField(default=False, verbose_name="Выбрано победителем")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата получения КП")

    class Meta:
        verbose_name = "Коммерческое предложение"
        verbose_name_plural = "Коммерческие предложения"
        unique_together = ("purchase_request", "contractor")
        ordering = ["price_per_unit"]

    @property
    def material_cost(self):
        return self.total_price - self.discount_amount

    @property
    def landed_cost(self):
        return self.material_cost + self.transport_cost

    def clean(self):
        super().clean()

        if (
            self.discount_amount is not None
            and self.total_price is not None
            and self.discount_amount > self.total_price
        ):
            raise ValidationError({
                "discount_amount":
                    "Скидка не может превышать стоимость МТР."
            })

        request = getattr(self, "purchase_request", None)

        if self.is_selected and request is not None:
            others = type(self).objects.filter(
                purchase_request=request
            ).exclude(pk=self.pk)

            if others.filter(is_selected=True).exists():
                raise ValidationError({
                    "is_selected":
                        "У заявки уже есть выбранное КП."
                })

            if others.values("contractor_id").distinct().count() < 2:
                raise ValidationError({
                    "is_selected":
                        "Необходимо не менее трёх предложений разных контрагентов."
                })


    def __str__(self):
        return f"КП от {self.contractor.name} по заявке №{self.purchase_request.number}"


class PriceAnalysis(models.Model):
    """Анализ по цене товара (конкурентный лист)."""
    purchase_request = models.OneToOneField(
        PurchaseRequest,
        on_delete=models.CASCADE,
        related_name="price_analysis",
        verbose_name="Заявка на закупку"
    )
    selected_proposal = models.ForeignKey(
        CommercialProposal,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="Выбранное КП"
    )
    min_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True, verbose_name="Минимальная цена")
    avg_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True, verbose_name="Средняя цена")
    max_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True, verbose_name="Максимальная цена")
    justification = models.TextField(blank=True, verbose_name="Обоснование выбора")
    analyzed_at = models.DateTimeField(auto_now=True, verbose_name="Дата анализа")

    class Meta:
        verbose_name = "Анализ цены"
        verbose_name_plural = "Анализы цен"

    def clean(self):
        super().clean()

        proposal = self.selected_proposal
        request = getattr(self, "purchase_request", None)

        if proposal is None or request is None:
            return

        if proposal.purchase_request != request:
            raise ValidationError({
                "selected_proposal":
                    "КП относится к другой заявке."
            })

        proposals_count = (
            CommercialProposal.objects
            .filter(purchase_request=request)
            .values("contractor_id")
            .distinct()
            .count()
        )

        if proposals_count < 3:
            raise ValidationError({
                "selected_proposal":
                    "Необходимо не менее трёх предложений разных контрагентов."
            })

    def __str__(self):
        return f"Анализ цен по заявке №{self.purchase_request.number}"


class BrowserProductSearch(models.Model):
    """Отдельная таблица для результатов поиска товара в браузере."""
    purchase_request = models.ForeignKey(
        PurchaseRequest,
        on_delete=models.CASCADE,
        related_name="browser_searches",
        null=True,
        blank=True,
        verbose_name="Связанная заявка"
    )
    query_text = models.CharField(max_length=255, verbose_name="Поисковый запрос")
    found_title = models.CharField(max_length=255, verbose_name="Найденное наименование")
    source_url = models.URLField(max_length=500, verbose_name="Ссылка на страницу товара")
    seller_name = models.CharField(max_length=255, blank=True, verbose_name="Сайт / Продавец")
    found_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True, verbose_name="Найденная цена")
    in_stock = models.BooleanField(default=True, verbose_name="В наличии")
    searched_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата поиска")

    class Meta:
        verbose_name = "Поиск товара в браузере"
        verbose_name_plural = "Поиски товаров в браузере"
        ordering = ["-searched_at"]

    def __str__(self):
        return f"{self.query_text} — {self.seller_name or self.source_url}"


class Product(models.Model):
    name = models.CharField(max_length=255, unique=True, verbose_name="Наименование")
    unit = models.CharField(max_length=30, default="шт", verbose_name="Ед. изм.")
    category = models.CharField(max_length=100, blank=True, verbose_name="Категория")
    description = models.TextField(blank=True, verbose_name="Описание")
    last_purchase_price = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True, verbose_name="Цена последней закупки"
    )
    manufacturer = models.CharField(max_length=255, blank=True, verbose_name="Производитель")
    country = models.CharField(max_length=100, blank=True, verbose_name="Страна")
    contractor = models.ForeignKey(
        Contractor,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="products",
        verbose_name="Поставщик",
    )
    suppliers = models.ManyToManyField(Contractor, blank=True, related_name="supplied_products", verbose_name="Все поставщики")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата добавления")

    class Meta:
        verbose_name = "Товар"
        verbose_name_plural = "Товары"
        ordering = ["name"]

    def __str__(self):
        return self.name



class Order(models.Model):
    """Производственное задание; PurchaseRequest служит его позицией."""
    number = models.CharField(max_length=50, unique=True, verbose_name="Номер заказа")
    title = models.CharField(max_length=255, verbose_name="Наименование задания")
    required_date = models.DateField(null=True, blank=True, verbose_name="Срок исполнения")
    manager = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="assigned_orders", verbose_name="Ответственный")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Задание на заказ"
        verbose_name_plural = "Задания на заказ"

    def __str__(self):
        return f"Заказ №{self.number} — {self.title}"


class Negotiation(models.Model):
    proposal = models.ForeignKey(CommercialProposal, on_delete=models.PROTECT, related_name="negotiations", verbose_name="КП")
    author = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Исполнитель")
    message = models.TextField(verbose_name="Содержание переговоров")
    attachment = models.FileField(upload_to="negotiations/%Y/%m/", blank=True, verbose_name="Переписка / документ")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата записи")

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Переговоры"
        verbose_name_plural = "Переговоры"

    def __str__(self):
        return f"Переговоры: {self.proposal}"

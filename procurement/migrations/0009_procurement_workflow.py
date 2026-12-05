from decimal import Decimal
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import migrations, models
import django.db.models.deletion as deletion


def copy_suppliers(apps, schema_editor):
    Product = apps.get_model('procurement', 'Product')
    alias = schema_editor.connection.alias
    for product in Product.objects.using(alias).exclude(contractor_id=None).iterator():
        product.suppliers.add(product.contractor_id)


class Migration(migrations.Migration):
    dependencies = [('procurement', '0008_alter_product_options_and_more'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(name='Order', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('number', models.CharField(max_length=50, unique=True, verbose_name='Номер заказа')),
            ('title', models.CharField(max_length=255, verbose_name='Наименование задания')),
            ('required_date', models.DateField(null=True, blank=True, verbose_name='Срок исполнения')),
            ('created_at', models.DateTimeField(auto_now_add=True, verbose_name='Дата создания')),
            ('manager', models.ForeignKey(to=settings.AUTH_USER_MODEL, on_delete=deletion.SET_NULL, null=True, blank=True, related_name='assigned_orders', verbose_name='Ответственный')),
        ], options={'ordering':['-created_at'], 'verbose_name':'Задание на заказ', 'verbose_name_plural':'Задания на заказ'}),
        migrations.AddField('purchaserequest','order',models.ForeignKey(to='procurement.order',on_delete=deletion.PROTECT,null=True,blank=True,related_name='items',verbose_name='Задание на заказ')),
        migrations.AddField('purchaserequest','product',models.ForeignKey(to='procurement.product',on_delete=deletion.PROTECT,null=True,blank=True,related_name='purchase_requests',verbose_name='Номенклатура')),
        migrations.AddField('commercialproposal','transport_cost',models.DecimalField(max_digits=14,decimal_places=2,default=Decimal('0.00'),validators=[MinValueValidator(Decimal('0'))],verbose_name='ТЗР, руб.')),
        migrations.AddField('commercialproposal','discount_amount',models.DecimalField(max_digits=14,decimal_places=2,default=Decimal('0.00'),validators=[MinValueValidator(Decimal('0'))],verbose_name='Скидка, руб.')),
        migrations.AddField('commercialproposal','payment_terms',models.TextField(blank=True,verbose_name='Условия оплаты')),
        migrations.AddField('commercialproposal','notes',models.TextField(blank=True,verbose_name='Примечание')),
        migrations.AddField('product','suppliers',models.ManyToManyField(to='procurement.contractor',blank=True,related_name='supplied_products',verbose_name='Все поставщики')),
        migrations.RunPython(copy_suppliers, migrations.RunPython.noop),
        migrations.CreateModel(name='Negotiation',fields=[
            ('id',models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name='ID')),
            ('message',models.TextField(verbose_name='Содержание переговоров')),
            ('attachment',models.FileField(upload_to='negotiations/%Y/%m/',blank=True,verbose_name='Переписка / документ')),
            ('created_at',models.DateTimeField(auto_now_add=True,verbose_name='Дата записи')),
            ('author',models.ForeignKey(to=settings.AUTH_USER_MODEL,on_delete=deletion.SET_NULL,null=True,blank=True,verbose_name='Исполнитель')),
            ('proposal',models.ForeignKey(to='procurement.commercialproposal',on_delete=deletion.PROTECT,related_name='negotiations',verbose_name='КП')),
        ],options={'ordering':['-created_at'],'verbose_name':'Переговоры','verbose_name_plural':'Переговоры'}),
    ]

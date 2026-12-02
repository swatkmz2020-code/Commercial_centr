from django.urls import path
from . import views

app_name = 'procurement'

urlpatterns = [
    path('', views.index, name='index'),
    path('orders/', views.orders_list, name='orders'),
    path('orders/<int:pk>/delete/', views.delete_order, name='delete_order'),
    path('orders/<int:pk>/export-excel/', views.export_order_excel, name='export_order_excel'),
    path('search/', views.product_search, name='search'),
    path('analysis/', views.price_analysis, name='analysis'),
    path("products/", views.product_list, name="product_list"),
    path("products/add/", views.product_create, name="product_create"),
    path("products/<int:pk>/", views.product_detail, name="product_detail"),
    path("products/<int:pk>/edit/", views.product_edit, name="product_edit"),
    path("products/<int:pk>/delete/", views.product_delete, name="product_delete"), 
    path('login/', views.user_login, name='login'),
    path('register/', views.user_register, name='register'),
    path('logout/', views.user_logout, name='logout'),

]


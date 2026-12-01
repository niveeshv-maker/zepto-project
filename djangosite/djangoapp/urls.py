from django.urls import path

from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('feedback/', views.feedback, name='feedback'),

    # authentication
    path('signup/', views.signup_view, name='signup'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),

    # products (CRUD)
    path('products/', views.products, name='products'),
    path('products/add/', views.product_create, name='product_create'),
    path('products/<int:pk>/', views.product_detail, name='product_detail'),
    path('products/<int:pk>/edit/', views.product_update, name='product_update'),
    path('products/<int:pk>/delete/', views.product_delete, name='product_delete'),

    path('products/export/', views.products_export_csv, name='products_export_csv'),

    # documents (file upload / download)
    path('documents/', views.documents, name='documents'),
    path('documents/upload/', views.document_upload, name='document_upload'),
    path('documents/<int:pk>/download/', views.document_download, name='document_download'),
    path('documents/<int:pk>/delete/', views.document_delete, name='document_delete'),

    # admin-only role management
    path('manage-users/', views.manage_users, name='manage_users'),
    path('manage-users/<int:user_id>/role/', views.change_role, name='change_role'),
    path('manage-users/<int:user_id>/image/remove/', views.admin_remove_profile_image, name='admin_remove_profile_image'),


    # cart (session + fetch/AJAX)
    path('cart/', views.cart_view, name='cart'),
    path('cart/add/<int:pk>/', views.cart_add, name='cart_add'),
    path('cart/update/<int:pk>/', views.cart_update, name='cart_update'),

    # checkout and orders
    path('checkout/', views.checkout, name='checkout'),
    path('orders/', views.my_orders, name='my_orders'),
    path('orders/manage/', views.manage_orders, name='manage_orders'),
    path('orders/<int:pk>/', views.order_detail, name='order_detail'),
    path('orders/<int:pk>/status/', views.order_update_status, name='order_update_status'),
    path('orders/<int:pk>/status.json', views.order_status_api, name='order_status_api'),

    path('profile/', views.profile_view, name='profile'),
    path('profile/image/remove/', views.profile_image_remove, name='profile_image_remove'),

]

from django.urls import path

from . import views

urlpatterns = [
    path('health/', views.health_check, name='api-health'),
    # Authentication
    path('auth/register/', views.register_view, name='api-register'),
    path('auth/login/', views.login_view, name='api-login'),
    path('auth/logout/', views.logout_view, name='api-logout'),
    path('auth/me/', views.current_user_view, name='api-current-user'),
    # Catalog
    path('categories/', views.category_list_view, name='api-category-list'),
    path('products/', views.product_list_view, name='api-product-list'),
    path('products/<slug:slug>/', views.product_detail_view, name='api-product-detail'),
    # Shopping Cart
    path('cart/', views.cart_detail_view, name='api-cart-detail'),
    path('cart/add/', views.cart_add_view, name='api-cart-add'),
    path('cart/items/<int:item_id>/', views.cart_update_item_view, name='api-cart-update-item'),
    path('cart/items/<int:item_id>/remove/', views.cart_remove_item_view, name='api-cart-remove-item'),
    path('cart/clear/', views.cart_clear_view, name='api-cart-clear'),
    # Orders
    path('orders/', views.order_list_view, name='api-order-list'),
    path('orders/create/', views.order_create_view, name='api-order-create'),
    path('orders/<str:order_number>/pay/', views.order_payment_initiate_view, name='api-order-payment-initiate'),
    path('orders/<str:order_number>/payment/', views.order_payment_status_view, name='api-order-payment-status'),
    path('orders/<str:order_number>/', views.order_detail_view, name='api-order-detail'),
    # Safaricom sends this server-to-server callback; it does not use customer auth.
    path(
        'payments/mpesa/callback/<str:callback_token>/',
        views.mpesa_callback_view,
        name='api-mpesa-callback',
    ),
]

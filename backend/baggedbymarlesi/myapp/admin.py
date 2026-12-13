from django.contrib import admin
from django.contrib import messages
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render
from django.urls import path, reverse

from .forms import BulkProductUploadForm
from .models import Cart, CartItem, Category, Order, OrderItem, Payment, Product
from .product_import import ProductImportError, import_products

admin.site.site_header = 'Bagged by Marlesi Administration'
admin.site.site_title = 'Bagged by Marlesi Admin'
admin.site.index_title = 'Boutique Management Dashboard'


# Customize User admin so newly registered customers and registration dates are easy to view
admin.site.unregister(User)


@admin.register(User)
class CustomerUserAdmin(BaseUserAdmin):
    list_display = (
        'username',
        'email',
        'first_name',
        'last_name',
        'is_active',
        'is_staff',
        'date_joined',
    )
    list_filter = ('is_active', 'is_staff', 'date_joined')
    search_fields = ('username', 'email', 'first_name', 'last_name')
    ordering = ('-date_joined',)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'product_count', 'created_at')
    search_fields = ('name', 'description')
    prepopulated_fields = {'slug': ('name',)}
    readonly_fields = ('created_at',)

    def product_count(self, obj):
        return obj.products.count()

    product_count.short_description = 'Products'


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    change_list_template = 'admin/myapp/product/change_list.html'
    list_display = (
        'name',
        'category',
        'price',
        'stock',
        'is_best_seller',
        'is_featured',
        'is_active',
        'created_at',
    )
    list_filter = ('category', 'is_best_seller', 'is_featured', 'is_active', 'created_at')
    search_fields = ('name', 'description', 'category__name')
    prepopulated_fields = {'slug': ('name',)}
    readonly_fields = ('created_at', 'updated_at')

    def get_urls(self):
        custom_urls = [
            path(
                'bulk-upload/',
                self.admin_site.admin_view(self.bulk_upload_view),
                name='myapp_product_bulk_upload',
            ),
        ]
        return custom_urls + super().get_urls()

    def bulk_upload_view(self, request):
        if not self.has_add_permission(request):
            raise PermissionDenied

        form = BulkProductUploadForm(request.POST or None, request.FILES or None)
        if request.method == 'POST' and form.is_valid():
            try:
                result = import_products(
                    form.cleaned_data['csv_file'],
                    form.cleaned_data.get('images_zip'),
                    form.cleaned_data['create_categories'],
                )
            except ProductImportError as error:
                for message in error.errors:
                    form.add_error(None, message)
            else:
                category_count = result['categories_created']
                category_message = (
                    f'{category_count} new categor{"y" if category_count == 1 else "ies"}'
                    if category_count
                    else 'no new categories'
                )
                messages.success(
                    request,
                    (
                        f"Imported {result['products_created']} product(s); "
                        f"created {category_message}."
                    ),
                )
                return redirect(reverse('admin:myapp_product_changelist'))

        context = {
            **self.admin_site.each_context(request),
            'title': 'Bulk upload products',
            'opts': self.model._meta,
            'form': form,
        }
        return render(request, 'admin/myapp/product/bulk_upload.html', context)


class CartItemInline(admin.TabularInline):
    model = CartItem
    extra = 0


@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = ('user', 'total_items', 'total_amount', 'updated_at')
    search_fields = ('user__username', 'user__email')
    inlines = [CartItemInline]


@admin.register(CartItem)
class CartItemAdmin(admin.ModelAdmin):
    list_display = ('cart', 'product', 'quantity', 'subtotal')
    search_fields = ('cart__user__username', 'product__name')


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ('product', 'product_name', 'price', 'quantity', 'subtotal')


class PaymentInline(admin.TabularInline):
    model = Payment
    extra = 0
    readonly_fields = (
        'phone_number',
        'amount',
        'status',
        'mpesa_receipt_number',
        'result_code',
        'result_description',
        'created_at',
    )
    can_delete = False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        'order_number',
        'user',
        'full_name',
        'phone_number',
        'city',
        'total_amount',
        'status',
        'payment_status',
        'created_at',
    )
    list_filter = ('status', 'city', 'created_at')
    search_fields = (
        'order_number',
        'user__username',
        'user__email',
        'full_name',
        'email',
        'phone_number',
        'shipping_address',
    )
    readonly_fields = ('order_number', 'created_at', 'updated_at')
    fieldsets = (
        ('Order Summary', {
            'fields': ('order_number', 'user', 'status', 'total_amount'),
        }),
        ('Customer & Delivery Details', {
            'fields': ('full_name', 'email', 'phone_number', 'shipping_address', 'city'),
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
        }),
    )
    inlines = [OrderItemInline, PaymentInline]

    def payment_status(self, obj):
        latest = obj.payments.first()
        return latest.get_status_display() if latest else 'No payment yet'

    payment_status.short_description = 'Payment Status'


@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ('order', 'product_name', 'price', 'quantity', 'subtotal')
    list_filter = ('order__status',)
    search_fields = ('order__order_number', 'product_name')


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = (
        'order',
        'phone_number',
        'amount',
        'status',
        'mpesa_receipt_number',
        'result_code',
        'created_at',
    )
    list_filter = ('status', 'created_at')
    search_fields = (
        'order__order_number',
        'order__full_name',
        'phone_number',
        'mpesa_receipt_number',
        'checkout_request_id',
        'merchant_request_id',
    )
    readonly_fields = ('created_at', 'updated_at', 'raw_callback')

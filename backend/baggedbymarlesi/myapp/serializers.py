from django.contrib.auth.models import User
from rest_framework import serializers

from .models import Cart, CartItem, Category, Order, OrderItem, Payment, Product


def resolve_image_url(obj, request=None):
    """Return an absolute URL for an uploaded image, or fallback image_url."""
    if obj.image:
        url = obj.image.url
        return request.build_absolute_uri(url) if request else url
    return obj.image_url or ''


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ('id', 'username', 'email', 'first_name', 'last_name')


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=6)
    password_confirm = serializers.CharField(
        write_only=True,
        required=False,
        allow_blank=True,
    )

    class Meta:
        model = User
        fields = (
            'username',
            'email',
            'first_name',
            'last_name',
            'password',
            'password_confirm',
        )

    def validate_email(self, value):
        email = value.strip().lower()
        if not email:
            raise serializers.ValidationError('Email address is required.')
        if User.objects.filter(email__iexact=email).exists():
            raise serializers.ValidationError('An account with this email already exists.')
        return email

    def validate(self, attrs):
        password_confirm = attrs.get('password_confirm')
        if password_confirm and attrs['password'] != password_confirm:
            raise serializers.ValidationError({'password_confirm': 'Passwords do not match.'})
        return attrs

    def create(self, validated_data):
        validated_data.pop('password_confirm', None)
        user = User.objects.create_user(
            username=validated_data['username'],
            email=validated_data['email'],
            password=validated_data['password'],
            first_name=validated_data.get('first_name', ''),
            last_name=validated_data.get('last_name', ''),
        )
        Cart.objects.get_or_create(user=user)
        return user


class CategorySerializer(serializers.ModelSerializer):
    display_image = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = ('id', 'name', 'slug', 'description', 'display_image')

    def get_display_image(self, obj):
        return resolve_image_url(obj, self.context.get('request'))


class ProductSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True)
    category_slug = serializers.CharField(source='category.slug', read_only=True)
    display_image = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = (
            'id',
            'category',
            'category_name',
            'category_slug',
            'name',
            'slug',
            'description',
            'price',
            'stock',
            'display_image',
            'is_best_seller',
            'is_featured',
            'is_active',
            'created_at',
        )

    def get_display_image(self, obj):
        return resolve_image_url(obj, self.context.get('request'))


class CartItemSerializer(serializers.ModelSerializer):
    product = ProductSerializer(read_only=True)
    subtotal = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)

    class Meta:
        model = CartItem
        fields = ('id', 'product', 'quantity', 'subtotal')


class CartSerializer(serializers.ModelSerializer):
    items = CartItemSerializer(many=True, read_only=True)
    total_items = serializers.IntegerField(read_only=True)
    total_amount = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)

    class Meta:
        model = Cart
        fields = ('id', 'items', 'total_items', 'total_amount', 'updated_at')


class OrderItemSerializer(serializers.ModelSerializer):
    subtotal = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)

    class Meta:
        model = OrderItem
        fields = ('id', 'product', 'product_name', 'price', 'quantity', 'subtotal')


class PaymentSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = (
            'id',
            'phone_number',
            'amount',
            'status',
            'mpesa_receipt_number',
            'result_code',
            'result_description',
            'created_at',
        )


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    payments = PaymentSummarySerializer(many=True, read_only=True)

    class Meta:
        model = Order
        fields = (
            'id',
            'order_number',
            'full_name',
            'email',
            'phone_number',
            'shipping_address',
            'city',
            'total_amount',
            'status',
            'items',
            'payments',
            'created_at',
        )


class CheckoutOrderSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    phone_number = serializers.CharField(max_length=20)
    shipping_address = serializers.CharField(max_length=255)
    city = serializers.CharField(max_length=100, default='Nairobi')


class PaymentInitiationSerializer(serializers.Serializer):
    phone_number = serializers.CharField(max_length=20)

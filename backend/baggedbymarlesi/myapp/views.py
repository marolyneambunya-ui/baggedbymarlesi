import logging
from datetime import datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from .models import Cart, CartItem, Category, Order, OrderItem, Payment, Product
from .payments import (
    DarajaError,
    initiate_stk_push,
    is_valid_callback_token,
    normalize_mpesa_phone,
    payment_timeout_seconds,
    release_order_stock,
    reserve_order_stock,
)
from .serializers import (
    CartSerializer,
    CategorySerializer,
    CheckoutOrderSerializer,
    OrderSerializer,
    PaymentInitiationSerializer,
    PaymentSummarySerializer,
    ProductSerializer,
    RegisterSerializer,
    UserSerializer,
)

logger = logging.getLogger(__name__)


def _get_user_cart(user):
    cart, _ = Cart.objects.get_or_create(user=user)
    return cart


@api_view(['GET'])
@permission_classes([AllowAny])
def api_root(request):
    """Friendly root endpoint listing the main Bagged by Marlesi backend URLs."""
    return Response(
        {
            'message': 'Bagged by Marlesi backend is running.',
            'admin': request.build_absolute_uri('/admin/'),
            'health': request.build_absolute_uri('/api/health/'),
            'categories': request.build_absolute_uri('/api/categories/'),
            'products': request.build_absolute_uri('/api/products/'),
        }
    )


@api_view(['GET'])
@permission_classes([AllowAny])
def health_check(request):
    """Simple endpoint to verify the Django API is running."""
    return Response({'status': 'ok', 'service': 'Bagged by Marlesi API'})


@api_view(['POST'])
@permission_classes([AllowAny])
def register_view(request):
    """Register a new customer account and return an authentication token."""
    serializer = RegisterSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    user = serializer.save()
    token, _ = Token.objects.get_or_create(user=user)
    return Response(
        {
            'message': 'Account created successfully.',
            'token': token.key,
            'user': UserSerializer(user).data,
        },
        status=status.HTTP_201_CREATED,
    )


@api_view(['POST'])
@permission_classes([AllowAny])
def login_view(request):
    """Authenticate a user by username or email and return an API token."""
    identifier = (request.data.get('username') or request.data.get('email') or '').strip()
    password = request.data.get('password') or ''

    if not identifier or not password:
        return Response(
            {'detail': 'Username (or email) and password are required.'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    username = identifier
    if '@' in identifier:
        matched_user = User.objects.filter(email__iexact=identifier).first()
        if matched_user:
            username = matched_user.username

    user = authenticate(request, username=username, password=password)
    if user is None:
        return Response(
            {'detail': 'Invalid username/email or password.'},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    token, _ = Token.objects.get_or_create(user=user)
    _get_user_cart(user)
    return Response(
        {
            'message': 'Login successful.',
            'token': token.key,
            'user': UserSerializer(user).data,
        }
    )


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def logout_view(request):
    """Invalidate the current user's API token."""
    Token.objects.filter(user=request.user).delete()
    return Response({'message': 'Logged out successfully.'})


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def current_user_view(request):
    """Return the currently authenticated user's profile."""
    return Response(UserSerializer(request.user).data)


@api_view(['GET'])
@permission_classes([AllowAny])
def category_list_view(request):
    """List all product categories."""
    categories = Category.objects.all()
    serializer = CategorySerializer(categories, many=True, context={'request': request})
    return Response(serializer.data)


@api_view(['GET'])
@permission_classes([AllowAny])
def product_list_view(request):
    """List active products with optional category, search, and tag filters."""
    products = Product.objects.filter(is_active=True).select_related('category')

    category_slug = request.query_params.get('category')
    if category_slug and category_slug != 'all':
        products = products.filter(category__slug=category_slug)

    search = (request.query_params.get('search') or '').strip()
    if search:
        products = products.filter(
            Q(name__icontains=search)
            | Q(description__icontains=search)
            | Q(category__name__icontains=search)
        )

    if request.query_params.get('best_seller') == 'true':
        products = products.filter(is_best_seller=True)

    if request.query_params.get('featured') == 'true':
        products = products.filter(is_featured=True)

    serializer = ProductSerializer(products, many=True, context={'request': request})
    return Response(serializer.data)


@api_view(['GET'])
@permission_classes([AllowAny])
def product_detail_view(request, slug):
    """Return full details for a single active product."""
    product = get_object_or_404(
        Product.objects.select_related('category'),
        slug=slug,
        is_active=True,
    )
    serializer = ProductSerializer(product, context={'request': request})
    return Response(serializer.data)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def cart_detail_view(request):
    """Return the authenticated customer's shopping cart."""
    cart = _get_user_cart(request.user)
    serializer = CartSerializer(cart, context={'request': request})
    return Response(serializer.data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def cart_add_view(request):
    """Add a product to the authenticated customer's cart."""
    product_id = request.data.get('product_id')
    try:
        quantity = int(request.data.get('quantity', 1))
    except (TypeError, ValueError):
        return Response(
            {'detail': 'Quantity must be a valid whole number.'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if quantity < 1:
        return Response(
            {'detail': 'Quantity must be at least 1.'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    product = get_object_or_404(Product, id=product_id, is_active=True)
    if product.stock < 1:
        return Response(
            {'detail': f'{product.name} is currently out of stock.'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    cart = _get_user_cart(request.user)
    cart_item, created = CartItem.objects.get_or_create(
        cart=cart,
        product=product,
        defaults={'quantity': quantity},
    )

    new_quantity = quantity if created else cart_item.quantity + quantity
    if new_quantity > product.stock:
        if created:
            cart_item.delete()
        return Response(
            {'detail': f'Only {product.stock} unit(s) of {product.name} available.'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if not created:
        cart_item.quantity = new_quantity
        cart_item.save()

    serializer = CartSerializer(cart, context={'request': request})
    return Response(serializer.data, status=status.HTTP_200_OK)


@api_view(['PATCH'])
@permission_classes([IsAuthenticated])
def cart_update_item_view(request, item_id):
    """Update the quantity of a cart item, or delete it if quantity <= 0."""
    cart = _get_user_cart(request.user)
    cart_item = get_object_or_404(CartItem, id=item_id, cart=cart)

    try:
        quantity = int(request.data.get('quantity', 1))
    except (TypeError, ValueError):
        return Response(
            {'detail': 'Quantity must be a valid whole number.'},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if quantity <= 0:
        cart_item.delete()
    else:
        if quantity > cart_item.product.stock:
            return Response(
                {
                    'detail': (
                        f'Only {cart_item.product.stock} unit(s) of '
                        f'{cart_item.product.name} available.'
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        cart_item.quantity = quantity
        cart_item.save()

    serializer = CartSerializer(cart, context={'request': request})
    return Response(serializer.data)


@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def cart_remove_item_view(request, item_id):
    """Remove a single item from the customer's cart."""
    cart = _get_user_cart(request.user)
    cart_item = get_object_or_404(CartItem, id=item_id, cart=cart)
    cart_item.delete()
    serializer = CartSerializer(cart, context={'request': request})
    return Response(serializer.data)


@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def cart_clear_view(request):
    """Remove all items from the customer's cart."""
    cart = _get_user_cart(request.user)
    cart.items.all().delete()
    serializer = CartSerializer(cart, context={'request': request})
    return Response(serializer.data)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def order_list_view(request):
    """List all orders belonging to the authenticated customer."""
    orders = request.user.orders.prefetch_related('items', 'payments')
    serializer = OrderSerializer(orders, many=True)
    return Response(serializer.data)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def order_create_view(request):
    """Create a pending order from the customer's shopping cart."""
    serializer = CheckoutOrderSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    try:
        phone_number = normalize_mpesa_phone(serializer.validated_data['phone_number'])
    except ValueError as error:
        return Response(
            {'phone_number': [str(error)]},
            status=status.HTTP_400_BAD_REQUEST,
        )

    with transaction.atomic():
        _get_user_cart(request.user)
        cart = Cart.objects.select_for_update().get(user=request.user)
        cart_items = list(
            cart.items.select_for_update()
            .select_related('product')
            .order_by('product_id')
        )
        if not cart_items:
            return Response(
                {'detail': 'Your shopping cart is empty.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        product_ids = [item.product_id for item in cart_items]
        locked_products = {
            product.id: product
            for product in Product.objects.select_for_update()
            .filter(id__in=product_ids)
            .order_by('id')
        }

        total_amount = Decimal('0.00')
        for item in cart_items:
            product = locked_products.get(item.product_id)
            if not product or not product.is_active:
                return Response(
                    {'detail': f'{item.product.name} is no longer available.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if item.quantity > product.stock:
                return Response(
                    {'detail': f'Not enough stock for {product.name}.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            total_amount += product.price * item.quantity

        data = serializer.validated_data
        order = Order.objects.create(
            user=request.user,
            full_name=data['full_name'],
            email=data['email'],
            phone_number=phone_number,
            shipping_address=data['shipping_address'],
            city=data['city'],
            total_amount=total_amount,
            status='pending',
            stock_reserved=True,
        )

        for item in cart_items:
            product = locked_products[item.product_id]
            OrderItem.objects.create(
                order=order,
                product=product,
                product_name=product.name,
                price=product.price,
                quantity=item.quantity,
            )
            product.stock -= item.quantity
            product.save(update_fields=['stock'])

        cart.items.all().delete()

    return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)


def _payment_status_data(payment):
    return PaymentSummarySerializer(payment).data if payment else None


def _expire_pending_payment(payment, order):
    if payment.status != 'pending' or not payment.checkout_request_id:
        return False
    timeout = payment_timeout_seconds()
    if timezone.now() - payment.created_at < timedelta(seconds=timeout):
        return False

    payment.status = 'timed_out'
    payment.result_description = 'No Daraja callback was received before the payment timeout.'
    payment.save(update_fields=['status', 'result_description', 'updated_at'])
    order.status = 'failed'
    order.save(update_fields=['status', 'updated_at'])
    release_order_stock(order)
    return True


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def order_payment_initiate_view(request, order_number):
    serializer = PaymentInitiationSerializer(data=request.data)
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    try:
        phone_number = normalize_mpesa_phone(serializer.validated_data['phone_number'])
    except ValueError as error:
        return Response({'detail': str(error)}, status=status.HTTP_400_BAD_REQUEST)

    try:
        with transaction.atomic():
            order = get_object_or_404(
                Order.objects.select_for_update(),
                order_number=order_number,
                user=request.user,
            )
            latest_payment = (
                Payment.objects.select_for_update()
                .filter(order=order)
                .order_by('-created_at', '-id')
                .first()
            )

            if order.status in {'paid', 'processing', 'shipped', 'delivered', 'cancelled'}:
                return Response(
                    {'detail': 'This order has already been paid or fulfilled.'},
                    status=status.HTTP_409_CONFLICT,
                )
            if latest_payment and latest_payment.status == 'pending':
                message = (
                    'The previous request is still being verified. Do not retry the payment.'
                    if not latest_payment.checkout_request_id
                    else 'An STK Push is already pending for this order.'
                )
                return Response(
                    {'message': message, 'order_number': order.order_number, 'payment': _payment_status_data(latest_payment)},
                    status=status.HTTP_202_ACCEPTED,
                )
            if latest_payment and latest_payment.status == 'timed_out':
                return Response(
                    {'detail': 'The previous payment timed out. Contact the store before attempting another payment.'},
                    status=status.HTTP_409_CONFLICT,
                )
            try:
                reserve_order_stock(order)
            except ValueError as error:
                return Response({'detail': str(error)}, status=status.HTTP_409_CONFLICT)

            order.status = 'pending'
            order.save(update_fields=['status', 'updated_at'])
            payment = Payment.objects.create(
                order=order,
                phone_number=phone_number,
                amount=order.total_amount,
                status='pending',
            )
    except DarajaError as error:
        return Response({'detail': str(error)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)

    try:
        result = initiate_stk_push(phone_number, payment.amount, order.order_number)
    except DarajaError as error:
        with transaction.atomic():
            locked_order = Order.objects.select_for_update().get(pk=order.pk)
            locked_payment = Payment.objects.select_for_update().get(pk=payment.pk)
            locked_payment.result_description = str(error)[:255]
            if error.request_may_have_been_accepted:
                locked_payment.save(update_fields=['result_description', 'updated_at'])
                return Response(
                    {
                        'message': 'The request response is uncertain. Check payment status and do not retry.',
                        'order_number': order.order_number,
                        'payment': _payment_status_data(locked_payment),
                    },
                    status=status.HTTP_202_ACCEPTED,
                )
            locked_payment.status = 'failed'
            locked_payment.save(update_fields=['status', 'result_description', 'updated_at'])
            locked_order.status = 'failed'
            locked_order.save(update_fields=['status', 'updated_at'])
            release_order_stock(locked_order)
        return Response(
            {'detail': str(error), 'order_number': order.order_number, 'payment': _payment_status_data(locked_payment)},
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    with transaction.atomic():
        locked_payment = Payment.objects.select_for_update().get(pk=payment.pk)
        locked_payment.checkout_request_id = result['checkout_request_id']
        locked_payment.merchant_request_id = result['merchant_request_id']
        locked_payment.result_description = result['customer_message'][:255]
        locked_payment.save(
            update_fields=[
                'checkout_request_id',
                'merchant_request_id',
                'result_description',
                'updated_at',
            ]
        )

    return Response(
        {
            'message': result['customer_message'],
            'order_number': order.order_number,
            'payment': _payment_status_data(locked_payment),
        },
        status=status.HTTP_202_ACCEPTED,
    )


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def order_payment_status_view(request, order_number):
    with transaction.atomic():
        order = get_object_or_404(
            Order.objects.select_for_update(),
            order_number=order_number,
            user=request.user,
        )
        payment = (
            Payment.objects.select_for_update()
            .filter(order=order)
            .order_by('-created_at', '-id')
            .first()
        )
        try:
            if payment:
                _expire_pending_payment(payment, order)
        except DarajaError as error:
            return Response({'detail': str(error)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)

        order_data = OrderSerializer(order).data
        return Response({
            'order': order_data,
            'payment': _payment_status_data(payment),
        })


def _callback_metadata(callback):
    metadata = callback.get('CallbackMetadata') or {}
    items = metadata.get('Item') or []
    return {
        item.get('Name'): item.get('Value')
        for item in items
        if isinstance(item, dict) and item.get('Name')
    }


@api_view(['POST'])
@permission_classes([AllowAny])
def mpesa_callback_view(request, callback_token):
    try:
        if not is_valid_callback_token(callback_token):
            return Response({'detail': 'Invalid callback token.'}, status=status.HTTP_403_FORBIDDEN)
    except DarajaError as error:
        return Response({'detail': str(error)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)

    body = request.data.get('Body') or {}
    callback = body.get('stkCallback') if isinstance(body, dict) else None
    if not isinstance(callback, dict):
        return Response({'detail': 'Invalid Daraja callback payload.'}, status=status.HTTP_400_BAD_REQUEST)

    checkout_request_id = str(callback.get('CheckoutRequestID') or '')
    merchant_request_id = str(callback.get('MerchantRequestID') or '')
    try:
        result_code = int(callback.get('ResultCode'))
    except (TypeError, ValueError):
        return Response({'detail': 'Daraja callback is missing a valid result code.'}, status=status.HTTP_400_BAD_REQUEST)
    if not checkout_request_id or not merchant_request_id:
        return Response({'detail': 'Daraja callback is missing its request references.'}, status=status.HTTP_400_BAD_REQUEST)

    reference = Payment.objects.filter(
        checkout_request_id=checkout_request_id,
        merchant_request_id=merchant_request_id,
    ).values('id', 'order_id').first()
    if not reference:
        logger.warning('Received an unmatched Daraja callback.')
        return Response({'ResultCode': 0, 'ResultDesc': 'Callback received.'})

    with transaction.atomic():
        order = Order.objects.select_for_update().get(pk=reference['order_id'])
        payment = Payment.objects.select_for_update().get(
            pk=reference['id'],
            order=order,
            checkout_request_id=checkout_request_id,
            merchant_request_id=merchant_request_id,
        )
        if payment.status in {'completed', 'failed', 'cancelled'}:
            return Response({'ResultCode': 0, 'ResultDesc': 'Callback already processed.'})

        payment.raw_callback = request.data
        payment.result_code = result_code
        payment.result_description = str(callback.get('ResultDesc') or '')[:255]
        if result_code == 0:
            metadata = _callback_metadata(callback)
            try:
                received_amount = Decimal(str(metadata.get('Amount')))
            except (TypeError, ValueError):
                received_amount = None
            receipt = str(metadata.get('MpesaReceiptNumber') or '').strip()
            if received_amount != payment.amount or not receipt:
                payment.status = 'failed'
                payment.result_description = 'Daraja success callback could not be verified against the order amount and receipt.'
                order.status = 'failed'
                release_order_stock(order)
                order.save(update_fields=['status', 'stock_reserved', 'updated_at'])
                logger.error('Unverified success callback for payment %s.', payment.pk)
            else:
                payment.status = 'completed'
                payment.mpesa_receipt_number = receipt[:50]
                transaction_date = metadata.get('TransactionDate')
                if transaction_date:
                    try:
                        transaction_time = datetime.strptime(str(transaction_date), '%Y%m%d%H%M%S')
                        payment.transaction_date = timezone.make_aware(
                            transaction_time,
                            ZoneInfo('Africa/Nairobi'),
                        )
                    except (TypeError, ValueError):
                        logger.warning('Invalid transaction timestamp for payment %s.', payment.pk)
                if not order.stock_reserved:
                    try:
                        reserve_order_stock(order)
                    except ValueError:
                        payment.result_description = (
                            'Payment confirmed, but stock needs manual review. Contact the store.'
                        )
                        logger.error('Payment %s succeeded after its stock reservation expired.', payment.pk)
                    else:
                        order.stock_reserved = False
                else:
                    order.stock_reserved = False
                order.status = 'paid'
                order.save(update_fields=['status', 'stock_reserved', 'updated_at'])
        else:
            payment.status = 'cancelled' if result_code == 1032 else 'timed_out' if result_code == 1037 else 'failed'
            order.status = 'cancelled' if payment.status == 'cancelled' else 'failed'
            release_order_stock(order)
            order.save(update_fields=['status', 'stock_reserved', 'updated_at'])
        payment.save(
            update_fields=[
                'status',
                'result_code',
                'result_description',
                'mpesa_receipt_number',
                'transaction_date',
                'raw_callback',
                'updated_at',
            ]
        )

    return Response({'ResultCode': 0, 'ResultDesc': 'Callback processed.'})


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def order_detail_view(request, order_number):
    """Retrieve a single order owned by the authenticated customer."""
    order = get_object_or_404(
        Order.objects.prefetch_related('items', 'payments'),
        order_number=order_number,
        user=request.user,
    )
    return Response(OrderSerializer(order).data)

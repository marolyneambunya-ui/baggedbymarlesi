import base64
import hmac
import ipaddress
import json
import os
import re
from decimal import Decimal
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from django.db import transaction
from django.utils import timezone

from .models import OrderItem, Product

SANDBOX_BASE_URL = 'https://sandbox.safaricom.co.ke'


class DarajaError(Exception):
    def __init__(self, message, request_may_have_been_accepted=False):
        self.request_may_have_been_accepted = request_may_have_been_accepted
        super().__init__(message)


def normalize_mpesa_phone(value):
    digits = re.sub(r'\D', '', value or '')
    if digits.startswith('0'):
        digits = f'254{digits[1:]}'
    if not re.fullmatch(r'254[17]\d{8}', digits):
        raise ValueError('Enter a valid Kenyan M-Pesa number, such as 0712345678 or +254712345678.')
    return digits


def payment_timeout_seconds():
    raw_value = os.environ.get('MPESA_PAYMENT_TIMEOUT_SECONDS', '300')
    try:
        timeout = int(raw_value)
    except ValueError as error:
        raise DarajaError('MPESA_PAYMENT_TIMEOUT_SECONDS must be a whole number between 60 and 900.') from error
    if not 60 <= timeout <= 900:
        raise DarajaError('MPESA_PAYMENT_TIMEOUT_SECONDS must be between 60 and 900.')
    return timeout


def _required_configuration():
    if os.environ.get('MPESA_ENVIRONMENT', 'sandbox').strip().lower() != 'sandbox':
        raise DarajaError('This integration is configured for Safaricom sandbox only.')

    required = {
        'MPESA_CONSUMER_KEY': os.environ.get('MPESA_CONSUMER_KEY', '').strip(),
        'MPESA_CONSUMER_SECRET': os.environ.get('MPESA_CONSUMER_SECRET', '').strip(),
        'MPESA_SHORTCODE': os.environ.get('MPESA_SHORTCODE', '').strip(),
        'MPESA_PASSKEY': os.environ.get('MPESA_PASSKEY', '').strip(),
        'MPESA_CALLBACK_URL': os.environ.get('MPESA_CALLBACK_URL', '').strip(),
    }
    missing = [key for key, value in required.items() if not value]
    if missing:
        raise DarajaError(f'Daraja sandbox configuration is incomplete: {", ".join(missing)}.')

    callback = urlparse(required['MPESA_CALLBACK_URL'])
    if callback.scheme != 'https' or not callback.hostname or callback.username or callback.password:
        raise DarajaError('MPESA_CALLBACK_URL must be a public HTTPS URL.')
    hostname = callback.hostname.lower()
    if hostname in {'localhost', '127.0.0.1', '::1'} or hostname.endswith('.local'):
        raise DarajaError('MPESA_CALLBACK_URL must be publicly reachable, not localhost.')
    try:
        address = ipaddress.ip_address(hostname)
    except ValueError:
        address = None
    if address and (address.is_private or address.is_loopback or address.is_reserved):
        raise DarajaError('MPESA_CALLBACK_URL must use a public host.')
    if not re.fullmatch(
        r'/api/payments/mpesa/callback/[A-Za-z0-9_-]{32,}/?',
        callback.path,
    ):
        raise DarajaError(
            'MPESA_CALLBACK_URL must end in /api/payments/mpesa/callback/<random-token>/ '
            'with a token of at least 32 characters.'
        )

    transaction_type = os.environ.get('MPESA_TRANSACTION_TYPE', 'CustomerPayBillOnline').strip()
    if transaction_type not in {'CustomerPayBillOnline', 'CustomerBuyGoodsOnline'}:
        raise DarajaError('MPESA_TRANSACTION_TYPE must be CustomerPayBillOnline or CustomerBuyGoodsOnline.')
    return required, transaction_type


def is_valid_callback_token(candidate):
    config, _ = _required_configuration()
    expected = urlparse(config['MPESA_CALLBACK_URL']).path.rstrip('/').rsplit('/', 1)[-1]
    return hmac.compare_digest(candidate, expected)


def _request_json(url, *, method='GET', payload=None, headers=None, may_have_been_accepted=False):
    request_headers = {'Accept': 'application/json', **(headers or {})}
    body = None
    if payload is not None:
        body = json.dumps(payload).encode('utf-8')
        request_headers['Content-Type'] = 'application/json'
    request = Request(url, data=body, headers=request_headers, method=method)
    try:
        with urlopen(request, timeout=30) as response:
            response_body = response.read()
    except HTTPError as error:
        response_text = error.read().decode('utf-8', errors='replace')
        try:
            response_json = json.loads(response_text)
        except json.JSONDecodeError:
            response_json = {}
        detail = response_json.get('errorMessage') or response_json.get('ResponseDescription')
        uncertain = may_have_been_accepted and error.code >= 500
        raise DarajaError(
            detail or f'Safaricom Daraja returned HTTP {error.code}.',
            request_may_have_been_accepted=uncertain,
        ) from error
    except (TimeoutError, URLError, OSError) as error:
        raise DarajaError(
            'Could not confirm the response from Safaricom Daraja. Check payment status before retrying.',
            request_may_have_been_accepted=may_have_been_accepted,
        ) from error

    try:
        return json.loads(response_body.decode('utf-8'))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise DarajaError(
            'Safaricom Daraja returned an unreadable response.',
            request_may_have_been_accepted=may_have_been_accepted,
        ) from error


def initiate_stk_push(phone_number, amount, order_number):
    config, transaction_type = _required_configuration()
    phone = normalize_mpesa_phone(phone_number)
    amount = Decimal(amount)
    if amount <= 0 or amount != amount.to_integral_value():
        raise DarajaError('M-Pesa STK Push requires a positive whole-number KES amount.')

    credentials = base64.b64encode(
        f"{config['MPESA_CONSUMER_KEY']}:{config['MPESA_CONSUMER_SECRET']}".encode('utf-8')
    ).decode('ascii')
    token_response = _request_json(
        f'{SANDBOX_BASE_URL}/oauth/v1/generate?grant_type=client_credentials',
        headers={'Authorization': f'Basic {credentials}'},
    )
    access_token = token_response.get('access_token')
    if not access_token:
        raise DarajaError('Safaricom Daraja did not return an access token.')

    timestamp = timezone.localtime().strftime('%Y%m%d%H%M%S')
    password = base64.b64encode(
        f"{config['MPESA_SHORTCODE']}{config['MPESA_PASSKEY']}{timestamp}".encode('utf-8')
    ).decode('ascii')
    account_reference = re.sub(r'[^A-Za-z0-9]', '', order_number)[:12] or 'BBM'
    payload = {
        'BusinessShortCode': config['MPESA_SHORTCODE'],
        'Password': password,
        'Timestamp': timestamp,
        'TransactionType': transaction_type,
        'Amount': int(amount),
        'PartyA': phone,
        'PartyB': config['MPESA_SHORTCODE'],
        'PhoneNumber': phone,
        'CallBackURL': config['MPESA_CALLBACK_URL'],
        'AccountReference': account_reference,
        'TransactionDesc': 'Bagged by Marlesi order',
    }
    response = _request_json(
        f'{SANDBOX_BASE_URL}/mpesa/stkpush/v1/processrequest',
        method='POST',
        payload=payload,
        headers={'Authorization': f'Bearer {access_token}'},
        may_have_been_accepted=True,
    )
    if str(response.get('ResponseCode', '')) != '0':
        description = response.get('ResponseDescription') or response.get('errorMessage')
        raise DarajaError(description or 'Safaricom Daraja rejected the STK Push request.')

    checkout_request_id = response.get('CheckoutRequestID')
    merchant_request_id = response.get('MerchantRequestID')
    if not checkout_request_id or not merchant_request_id:
        raise DarajaError(
            'Safaricom accepted a request but returned no callback reference. Contact the store before retrying.',
            request_may_have_been_accepted=True,
        )
    return {
        'checkout_request_id': str(checkout_request_id),
        'merchant_request_id': str(merchant_request_id),
        'customer_message': response.get('CustomerMessage') or 'STK Push sent to your phone.',
    }


@transaction.atomic
def reserve_order_stock(order):
    if order.stock_reserved:
        return
    items = list(order.items.exclude(product__isnull=True).order_by('product_id'))
    product_ids = sorted({item.product_id for item in items})
    products = {
        product.pk: product
        for product in Product.objects.select_for_update().filter(pk__in=product_ids).order_by('pk')
    }
    for item in items:
        product = products.get(item.product_id)
        if not product or not product.is_active or product.stock < item.quantity:
            raise ValueError(f'Not enough available stock for {item.product_name}.')
    for item in items:
        product = products[item.product_id]
        product.stock -= item.quantity
        product.save(update_fields=['stock'])
    order.stock_reserved = True
    order.save(update_fields=['stock_reserved', 'updated_at'])


@transaction.atomic
def release_order_stock(order):
    if not order.stock_reserved:
        return
    items = list(order.items.exclude(product__isnull=True).order_by('product_id'))
    product_ids = sorted({item.product_id for item in items})
    products = {
        product.pk: product
        for product in Product.objects.select_for_update().filter(pk__in=product_ids).order_by('pk')
    }
    for item in items:
        product = products.get(item.product_id)
        if product:
            product.stock += item.quantity
            product.save(update_fields=['stock'])
    order.stock_reserved = False
    order.save(update_fields=['stock_reserved', 'updated_at'])

import os
from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from .models import Category, Order, OrderItem, Payment, Product
from .payments import DarajaError, initiate_stk_push, normalize_mpesa_phone

CALLBACK_TOKEN = 'private-test-callback-token-that-is-long-enough'


class PaymentFlowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='buyer', password='a-safe-password')
        self.category = Category.objects.create(name='Totes')
        self.product = Product.objects.create(
            category=self.category,
            name='Canvas Tote',
            description='Everyday tote.',
            price=Decimal('4500.00'),
            stock=1,
        )
        self.order = Order.objects.create(
            user=self.user,
            full_name='A Buyer',
            email='buyer@example.com',
            phone_number='0712345678',
            shipping_address='Nairobi',
            city='Nairobi',
            total_amount=Decimal('4500.00'),
            status='pending',
            stock_reserved=True,
        )
        OrderItem.objects.create(
            order=self.order,
            product=self.product,
            product_name=self.product.name,
            price=self.product.price,
            quantity=2,
        )
        self.product.stock = 0
        self.product.save(update_fields=['stock'])
        self.payment = Payment.objects.create(
            order=self.order,
            phone_number='254712345678',
            amount=self.order.total_amount,
            merchant_request_id='merchant-ref',
            checkout_request_id='checkout-ref',
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def callback_url(self, token=CALLBACK_TOKEN):
        return reverse('api-mpesa-callback', kwargs={'callback_token': token})

    def callback_environment(self):
        return {
            'MPESA_ENVIRONMENT': 'sandbox',
            'MPESA_CONSUMER_KEY': 'test-consumer-key',
            'MPESA_CONSUMER_SECRET': 'test-consumer-secret',
            'MPESA_SHORTCODE': '174379',
            'MPESA_PASSKEY': 'test-passkey',
            'MPESA_CALLBACK_URL': f'https://shop.example{self.callback_url()}',
        }

    def test_kenyan_mpesa_phone_formats_are_normalized_and_invalid_numbers_rejected(self):
        self.assertEqual(normalize_mpesa_phone('0712 345 678'), '254712345678')
        self.assertEqual(normalize_mpesa_phone('+254 712-345-678'), '254712345678')
        self.assertEqual(normalize_mpesa_phone('0112345678'), '254112345678')
        for invalid_number in ('071234567', '254812345678', '1234567890'):
            with self.subTest(phone=invalid_number):
                with self.assertRaises(ValueError):
                    normalize_mpesa_phone(invalid_number)

    def test_stk_push_uses_sandbox_oauth_and_normalized_phone(self):
        with (
            patch.dict(os.environ, self.callback_environment()),
            patch(
                'myapp.payments._request_json',
                side_effect=[
                    {'access_token': 'sandbox-access-token'},
                    {
                        'ResponseCode': '0',
                        'CheckoutRequestID': 'new-checkout-ref',
                        'MerchantRequestID': 'new-merchant-ref',
                        'CustomerMessage': 'STK Push sent.',
                    },
                ],
            ) as request,
        ):
            result = initiate_stk_push(
                '+254 712-345-678',
                Decimal('4500.00'),
                self.order.order_number,
            )

        self.assertEqual(result['checkout_request_id'], 'new-checkout-ref')
        self.assertEqual(
            request.call_args_list[0].args[0],
            'https://sandbox.safaricom.co.ke/oauth/v1/generate?grant_type=client_credentials',
        )
        stk_call = request.call_args_list[1]
        self.assertEqual(
            stk_call.args[0],
            'https://sandbox.safaricom.co.ke/mpesa/stkpush/v1/processrequest',
        )
        self.assertEqual(stk_call.kwargs['payload']['PhoneNumber'], '254712345678')
        self.assertEqual(stk_call.kwargs['payload']['PartyA'], '254712345678')
        self.assertEqual(stk_call.kwargs['payload']['Amount'], 4500)
        self.assertTrue(stk_call.kwargs['payload']['CallBackURL'].startswith('https://shop.example/'))

    def valid_callback(self, result_code=0):
        callback = {
            'MerchantRequestID': 'merchant-ref',
            'CheckoutRequestID': 'checkout-ref',
            'ResultCode': result_code,
            'ResultDesc': 'The service request is processed successfully.',
        }
        if result_code == 0:
            callback['CallbackMetadata'] = {
                'Item': [
                    {'Name': 'Amount', 'Value': 4500},
                    {'Name': 'MpesaReceiptNumber', 'Value': 'QAB123XYZ'},
                ]
            }
        return {'Body': {'stkCallback': callback}}

    def test_success_callback_marks_paid_only_after_amount_and_receipt_match(self):
        with patch.dict(os.environ, self.callback_environment()):
            response = self.client.post(
                self.callback_url(),
                self.valid_callback(),
                format='json',
            )
            duplicate_response = self.client.post(
                self.callback_url(),
                self.valid_callback(),
                format='json',
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(duplicate_response.status_code, 200)
        self.order.refresh_from_db()
        self.payment.refresh_from_db()
        self.assertEqual(self.order.status, 'paid')
        self.assertFalse(self.order.stock_reserved)
        self.assertEqual(self.payment.status, 'completed')
        self.assertEqual(self.payment.mpesa_receipt_number, 'QAB123XYZ')
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 0)

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 0)

    def test_cancelled_callback_releases_reserved_stock_once(self):
        with patch.dict(os.environ, self.callback_environment()):
            response = self.client.post(
                self.callback_url(),
                self.valid_callback(result_code=1032),
                format='json',
            )

        self.assertEqual(response.status_code, 200)
        self.order.refresh_from_db()
        self.payment.refresh_from_db()
        self.product.refresh_from_db()
        self.assertEqual(self.order.status, 'cancelled')
        self.assertFalse(self.order.stock_reserved)
        self.assertEqual(self.payment.status, 'cancelled')
        self.assertEqual(self.product.stock, 2)

    def test_success_callback_with_wrong_amount_is_not_marked_paid(self):
        body = self.valid_callback()
        body['Body']['stkCallback']['CallbackMetadata']['Item'][0]['Value'] = 1
        with patch.dict(os.environ, self.callback_environment()):
            response = self.client.post(self.callback_url(), body, format='json')

        self.assertEqual(response.status_code, 200)
        self.order.refresh_from_db()
        self.payment.refresh_from_db()
        self.product.refresh_from_db()
        self.assertEqual(self.order.status, 'failed')
        self.assertEqual(self.payment.status, 'failed')
        self.assertFalse(self.order.stock_reserved)
        self.assertEqual(self.product.stock, 2)

    def test_callback_requires_the_configured_secret_path(self):
        with patch.dict(os.environ, self.callback_environment()):
            response = self.client.post(
                self.callback_url('wrong-token-that-is-long-enough-123'),
                self.valid_callback(),
                format='json',
            )

        self.assertEqual(response.status_code, 403)
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, 'pending')

    def test_expired_pending_payment_releases_stock(self):
        Payment.objects.filter(pk=self.payment.pk).update(
            created_at=timezone.now() - timedelta(seconds=61),
        )
        with patch('myapp.views.payment_timeout_seconds', return_value=60):
            response = self.client.get(
                reverse('api-order-payment-status', kwargs={'order_number': self.order.order_number}),
            )

        self.assertEqual(response.status_code, 200)
        self.order.refresh_from_db()
        self.payment.refresh_from_db()
        self.product.refresh_from_db()
        self.assertEqual(self.payment.status, 'timed_out')
        self.assertEqual(self.order.status, 'failed')
        self.assertFalse(self.order.stock_reserved)
        self.assertEqual(self.product.stock, 2)

    def test_stk_request_is_recorded_as_pending_without_claiming_success(self):
        self.payment.delete()
        with patch('myapp.views.initiate_stk_push', return_value={
            'checkout_request_id': 'new-checkout-ref',
            'merchant_request_id': 'new-merchant-ref',
            'customer_message': 'STK Push sent.',
        }) as initiate:
            response = self.client.post(
                reverse('api-order-payment-initiate', kwargs={'order_number': self.order.order_number}),
                {'phone_number': '0712345678'},
                format='json',
            )

        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.data['payment']['status'], 'pending')
        initiate.assert_called_once()
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, 'pending')

    def test_missing_daraja_credentials_fail_explicitly(self):
        empty_configuration = {
            'MPESA_CONSUMER_KEY': '',
            'MPESA_CONSUMER_SECRET': '',
            'MPESA_SHORTCODE': '',
            'MPESA_PASSKEY': '',
            'MPESA_CALLBACK_URL': '',
        }
        with patch.dict(os.environ, empty_configuration):
            with self.assertRaises(DarajaError):
                initiate_stk_push('0712345678', Decimal('4500'), self.order.order_number)

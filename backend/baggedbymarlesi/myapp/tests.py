from decimal import Decimal

from django.contrib.auth.models import User
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Cart, CartItem, Category, Order, Product


class BaggedByMarlesiAPITests(APITestCase):
    def setUp(self):
        self.tote_category = Category.objects.create(
            name='Tote Bags',
            description='Spacious everyday totes.',
        )
        self.crossbody_category = Category.objects.create(
            name='Crossbody Bags',
            description='Hands-free elegance.',
        )
        self.tote = Product.objects.create(
            category=self.tote_category,
            name='Classic Leather Tote',
            description='Structured tote bag for daily essentials.',
            price=Decimal('4500.00'),
            stock=5,
            is_best_seller=True,
            is_featured=True,
        )
        self.crossbody = Product.objects.create(
            category=self.crossbody_category,
            name='Elegant Crossbody',
            description='Compact chain-strap crossbody.',
            price=Decimal('3200.00'),
            stock=3,
        )

    def test_health_and_catalog_endpoints(self):
        health_res = self.client.get(reverse('api-health'))
        self.assertEqual(health_res.status_code, status.HTTP_200_OK)
        self.assertEqual(health_res.data['status'], 'ok')

        cat_res = self.client.get(reverse('api-category-list'))
        self.assertEqual(cat_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(cat_res.data), 2)

        prod_res = self.client.get(reverse('api-product-list'))
        self.assertEqual(prod_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(prod_res.data), 2)

        best_res = self.client.get(reverse('api-product-list'), {'best_seller': 'true'})
        self.assertEqual(best_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(best_res.data), 1)
        self.assertEqual(best_res.data[0]['name'], 'Classic Leather Tote')

        detail_res = self.client.get(
            reverse('api-product-detail', kwargs={'slug': self.tote.slug})
        )
        self.assertEqual(detail_res.status_code, status.HTTP_200_OK)
        self.assertEqual(detail_res.data['price'], '4500.00')

    def test_auth_cart_and_order_flow(self):
        # 1. Register
        reg_res = self.client.post(
            reverse('api-register'),
            {
                'username': 'marlesi_customer',
                'email': 'customer@example.com',
                'first_name': 'Grace',
                'last_name': 'Wanjiku',
                'password': 'StrongPassword123',
                'password_confirm': 'StrongPassword123',
            },
            format='json',
        )
        self.assertEqual(reg_res.status_code, status.HTTP_201_CREATED)
        token = reg_res.data['token']

        # 2. Login by email
        login_res = self.client.post(
            reverse('api-login'),
            {'username': 'customer@example.com', 'password': 'StrongPassword123'},
            format='json',
        )
        self.assertEqual(login_res.status_code, status.HTTP_200_OK)
        self.assertEqual(login_res.data['token'], token)

        # Authenticate requests
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token}')

        # 3. Current user
        me_res = self.client.get(reverse('api-current-user'))
        self.assertEqual(me_res.status_code, status.HTTP_200_OK)
        self.assertEqual(me_res.data['username'], 'marlesi_customer')

        # 4. Add to cart
        add_res = self.client.post(
            reverse('api-cart-add'),
            {'product_id': self.tote.id, 'quantity': 2},
            format='json',
        )
        self.assertEqual(add_res.status_code, status.HTTP_200_OK)
        self.assertEqual(add_res.data['total_items'], 2)
        self.assertEqual(add_res.data['total_amount'], '9000.00')

        item_id = add_res.data['items'][0]['id']

        # 5. Update cart quantity
        upd_res = self.client.patch(
            reverse('api-cart-update-item', kwargs={'item_id': item_id}),
            {'quantity': 1},
            format='json',
        )
        self.assertEqual(upd_res.status_code, status.HTTP_200_OK)
        self.assertEqual(upd_res.data['total_amount'], '4500.00')

        # 6. Stock overflow guard
        over_res = self.client.patch(
            reverse('api-cart-update-item', kwargs={'item_id': item_id}),
            {'quantity': 99},
            format='json',
        )
        self.assertEqual(over_res.status_code, status.HTTP_400_BAD_REQUEST)

        # 7. Create order from cart
        order_res = self.client.post(
            reverse('api-order-create'),
            {
                'full_name': 'Grace Wanjiku',
                'email': 'customer@example.com',
                'phone_number': '0712345678',
                'shipping_address': 'Kilimani, Ring Road',
                'city': 'Nairobi',
            },
            format='json',
        )
        self.assertEqual(order_res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(order_res.data['total_amount'], '4500.00')
        self.assertEqual(order_res.data['status'], 'pending')
        self.assertEqual(order_res.data['phone_number'], '254712345678')
        self.assertEqual(len(order_res.data['items']), 1)

        # Stock decremented and cart cleared
        self.tote.refresh_from_db()
        self.assertEqual(self.tote.stock, 4)

        cart_res = self.client.get(reverse('api-cart-detail'))
        self.assertEqual(cart_res.data['total_items'], 0)

        # 8. Order list and detail
        list_res = self.client.get(reverse('api-order-list'))
        self.assertEqual(list_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(list_res.data), 1)

        order_num = order_res.data['order_number']
        detail_res = self.client.get(
            reverse('api-order-detail', kwargs={'order_number': order_num})
        )
        self.assertEqual(detail_res.status_code, status.HTTP_200_OK)
        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(User.objects.count(), 1)

    def test_invalid_mpesa_phone_is_rejected_before_order_and_stock_changes(self):
        user = User.objects.create_user(username='invalid_phone_buyer', password='a-safe-password')
        cart = Cart.objects.create(user=user)
        CartItem.objects.create(cart=cart, product=self.tote, quantity=1)
        self.client.force_authenticate(user=user)

        response = self.client.post(
            reverse('api-order-create'),
            {
                'full_name': 'A Buyer',
                'email': 'buyer@example.com',
                'phone_number': '12345',
                'shipping_address': 'Nairobi',
                'city': 'Nairobi',
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('phone_number', response.data)
        self.assertFalse(Order.objects.filter(user=user).exists())
        self.assertTrue(CartItem.objects.filter(cart=cart).exists())
        self.tote.refresh_from_db()
        self.assertEqual(self.tote.stock, 5)

    def test_rejected_overstock_cart_add_does_not_create_cart_item(self):
        user = User.objects.create_user(username='cart_buyer', password='a-safe-password')
        self.client.force_authenticate(user=user)

        response = self.client.post(
            reverse('api-cart-add'),
            {'product_id': self.tote.id, 'quantity': self.tote.stock + 1},
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(CartItem.objects.filter(cart__user=user, product=self.tote).exists())

from django.contrib.auth.models import User
from datetime import timedelta
from django.test import override_settings
import requests
from unittest.mock import patch
from rest_framework.test import APITestCase
from django.utils import timezone
from .models import (
    Bank,
    Cart,
    Category,
    ChapaTransaction,
    ChapaTransactionItem,
    Message,
    Order,
    Payment,
    Product,
    StoreConfiguration,
    UserDeletion,
)


class AdminDashboardApiTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            username='store-admin',
            email='admin@example.com',
            password='test-password-123',
        )
        self.customer = User.objects.create_user(
            username='customer',
            email='customer@example.com',
            password='test-password-123',
        )

    @override_settings(GROQ_API_KEY='')
    @patch('api.views.requests.post')
    def test_groq_assistant_requires_server_api_key(self, mock_post):
        response = self.client.post('/api/assistant/chat/', {
            'messages': [{'role': 'user', 'content': 'Do you sell skincare?'}],
        }, format='json')

        self.assertEqual(response.status_code, 503)
        self.assertIn('GROQ_API_KEY', response.data['detail'])
        mock_post.assert_not_called()

    @override_settings(
        GROQ_API_KEY='groq-test-secret',
        GROQ_MODEL='openai/gpt-oss-120b',
    )
    @patch('api.views.requests.post')
    def test_groq_assistant_uses_public_catalog_without_customer_data(self, mock_post):
        category = Category.objects.create(name='Skincare')
        Product.objects.create(
            product_name='Daily cream',
            description='A gentle moisturizer.',
            price='25.00',
            stock=3,
            category=category,
        )
        mock_post.return_value.status_code = 200
        mock_post.return_value.json.return_value = {
            'choices': [{'message': {'content': 'Yes, we have Daily cream.'}}],
        }

        response = self.client.post('/api/assistant/chat/', {
            'messages': [{'role': 'user', 'content': 'Do you sell moisturizer?'}],
        }, format='json')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['reply'], 'Yes, we have Daily cream.')
        request_payload = mock_post.call_args.kwargs
        self.assertEqual(
            request_payload['headers']['Authorization'],
            'Bearer groq-test-secret',
        )
        system_prompt = request_payload['json']['messages'][0]['content']
        self.assertIn('Daily cream', system_prompt)
        self.assertIn('25.00', system_prompt)
        self.assertNotIn(self.customer.email, system_prompt)
        self.assertEqual(request_payload['json']['model'], 'openai/gpt-oss-120b')
        self.assertEqual(request_payload['json']['max_completion_tokens'], 500)
        self.assertEqual(request_payload['json']['reasoning_effort'], 'medium')

    @override_settings(GROQ_API_KEY='groq-test-secret')
    @patch('api.views.requests.post')
    def test_groq_assistant_reports_provider_auth_failure_safely(self, mock_post):
        provider_response = mock_post.return_value
        provider_response.status_code = 401
        provider_response.json.return_value = {
            'error': {'code': 'invalid_api_key', 'message': 'Invalid API key'},
        }
        provider_response.raise_for_status.side_effect = requests.HTTPError(
            response=provider_response,
        )

        response = self.client.post('/api/assistant/chat/', {
            'messages': [{'role': 'user', 'content': 'Help me choose a product.'}],
        }, format='json')

        self.assertEqual(response.status_code, 502)
        self.assertIn('Verify GROQ_API_KEY', response.data['detail'])
        self.assertNotIn('groq-test-secret', response.data['detail'])

    @override_settings(DEBUG=True, CHAPA_SECRET_KEY='public-key-placeholder')
    @patch('api.views.requests.post')
    def test_chapa_development_rejects_non_test_secret_without_sending_request(self, mock_post):
        self.client.force_authenticate(self.customer)
        response = self.client.post('/api/payments/chapa/initialize/', {
            'name': 'Customer One',
            'phone_number': '0912345678',
            'address': 'Test delivery address',
        }, format='json', HTTP_ORIGIN='https://melakeshop.vercel.app')

        self.assertEqual(response.status_code, 503)
        self.assertIn('CHASECK_TEST-', response.data['detail'])
        mock_post.assert_not_called()

    def test_dashboard_requires_superuser(self):
        response = self.client.get('/api/admin/dashboard/')
        self.assertEqual(response.status_code, 401)

        self.client.force_authenticate(self.customer)
        response = self.client.get('/api/admin/dashboard/')
        self.assertEqual(response.status_code, 403)

        self.client.force_authenticate(self.admin)
        response = self.client.get('/api/admin/dashboard/')
        self.assertEqual(response.status_code, 200)
        self.assertIn('sales', response.data)
        self.assertIn('order_statuses', response.data)

    def test_bank_transfer_payment_records_selected_bank(self):
        bank = Bank.objects.create(
            bank_name='Dashen Bank',
            account_number='00123456789',
        )
        category = Category.objects.create(name='Care')
        product = Product.objects.create(
            product_name='Daily cream',
            description='Test item',
            price='25.00',
            stock=8,
            category=category,
        )
        self.client.force_authenticate(self.customer)

        response = self.client.post('/api/payments/', {
            'bank_id': bank.pk,
            'user': self.customer.pk,
            'product': product.pk,
            'product_name': product.product_name,
            'name': 'Customer One',
            'amount': '25.00',
            'quantity': 1,
            'address': 'Test delivery address',
            'phone_number': '0912345678',
        }, format='json')

        self.assertEqual(response.status_code, 201)
        payment = Payment.objects.get(pk=response.data['payment_id'])
        self.assertEqual(payment.payment_method, Payment.Method.BANK_TRANSFER)
        self.assertEqual(payment.bank_name, bank.bank_name)
        order = Order.objects.create(
            user=self.customer,
            product=product,
            payment=payment,
            product_name=product.product_name,
            name='Customer One',
            amount='25.00',
            quantity=1,
            address='Test delivery address',
            phone_number='0912345678',
        )
        order_response = self.client.get(f'/api/orders/{order.pk}/')
        self.assertEqual(order_response.status_code, 200)
        self.assertEqual(order_response.data['payment_method'], Payment.Method.BANK_TRANSFER)
        self.assertEqual(order_response.data['bank_name'], bank.bank_name)

    def test_store_management_writes_require_superuser(self):
        self.client.force_authenticate(self.customer)
        response = self.client.post('/api/banks/', {
            'bank_name': 'Test Bank',
            'account_number': '1234567890',
        })
        self.assertEqual(response.status_code, 403)

        self.client.force_authenticate(self.admin)
        response = self.client.post('/api/banks/', {
            'bank_name': 'Test Bank',
            'account_number': '1234567890',
        })
        self.assertEqual(response.status_code, 201)
        bank_id = response.data['id']
        self.assertEqual(self.client.patch(f'/api/banks/{bank_id}/', {
            'account_number': '0987654321',
        }).status_code, 200)
        self.assertEqual(self.client.delete(f'/api/banks/{bank_id}/').status_code, 204)

    def test_superuser_can_create_edit_and_delete_products(self):
        category = Category.objects.create(name='Skincare')
        self.client.force_authenticate(self.admin)
        response = self.client.post('/api/products/', {
            'product_name': 'Daily cream',
            'description': 'A test product.',
            'price': '25.00',
            'stock': 10,
            'category': category.category_id,
            'status': True,
        })
        self.assertEqual(response.status_code, 201)
        product_id = response.data['product_id']

        response = self.client.patch(f'/api/products/{product_id}/', {'price': '30.00'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['price'], '30.00')

        self.assertEqual(self.client.delete(f'/api/products/{product_id}/').status_code, 204)

    @override_settings(
        NEON_PRODUCT_LIVE_FUNCTION_URL='https://branch-prodquery.example.neon.tech',
        PRODUCT_LIVE_SECRET='backend-test-secret',
        NEON_REALTIME_URL='wss://realtime.example.neon.tech',
    )
    @patch('api.views.requests.post')
    def test_public_product_live_query_uses_server_secret(self, mock_post):
        category = Category.objects.create(name='Skincare')
        product = Product.objects.create(
            product_name='Daily cream',
            description='A test product.',
            price='25.00',
            stock=10,
            category=category,
        )
        mock_post.return_value.status_code = 200
        mock_post.return_value.is_redirect = False
        mock_post.return_value.json.return_value = {
            'capability': 'sealed-test-capability',
            'expiresAt': 1_900_000_000_000,
        }

        response = self.client.post(
            f'/api/products/{product.product_id}/live-query/',
            {},
            format='json',
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['query']['capability'], 'sealed-test-capability')
        self.assertEqual(response.data['realtime_url'], 'wss://realtime.example.neon.tech')
        self.assertEqual(
            mock_post.call_args.kwargs['headers']['X-Secret'],
            'backend-test-secret',
        )
        self.assertEqual(
            mock_post.call_args.kwargs['json'],
            {'productId': product.product_id},
        )

    def test_superuser_login_identifies_dashboard_role(self):
        response = self.client.post('/api/users/login/', {
            'username': 'store-admin',
            'password': 'test-password-123',
        })
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data['user']['is_superuser'])

    def test_maintenance_blocks_customers_but_keeps_superuser_access(self):
        StoreConfiguration.objects.create(
            maintenance_mode=True,
            maintenance_message='We are making improvements.',
        )
        response = self.client.get('/api/products/')
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()['message'], 'We are making improvements.')

        response = self.client.post('/api/users/login/', {
            'username': 'customer',
            'password': 'test-password-123',
        })
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()['message'], 'We are making improvements.')

        response = self.client.post('/api/users/login/', {
            'username': 'store-admin',
            'password': 'test-password-123',
        })
        self.assertEqual(response.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {response.data['token']}")
        self.assertEqual(self.client.get('/api/products/').status_code, 200)

    def test_superuser_controls_maintenance_message(self):
        self.client.force_authenticate(self.customer)
        self.assertEqual(self.client.patch('/api/system/status/', {
            'maintenance_mode': True,
            'maintenance_message': 'Please wait.',
        }).status_code, 403)

        self.client.force_authenticate(self.admin)
        response = self.client.patch('/api/system/status/', {
            'maintenance_mode': True,
            'maintenance_message': 'We are upgrading the store.',
        })
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data['maintenance_mode'])
        self.assertEqual(response.data['maintenance_message'], 'We are upgrading the store.')

    def test_customers_cannot_create_or_list_user_accounts(self):
        self.client.force_authenticate(self.customer)
        self.assertEqual(self.client.get('/api/users/').status_code, 403)
        self.assertEqual(self.client.post('/api/users/', {'username': 'another'}).status_code, 403)

    def test_superuser_can_create_edit_and_delete_accounts(self):
        self.client.force_authenticate(self.admin)
        response = self.client.post('/api/users/', {
            'username': 'managed-user',
            'email': 'managed@example.com',
            'password': 'Orange-Desk-7481!',
            'profile_full_name': 'Managed User',
            'is_active': True,
            'is_staff': False,
            'is_superuser': False,
        })
        self.assertEqual(response.status_code, 201)
        user_id = response.data['id']

        response = self.client.patch(f'/api/users/{user_id}/', {
            'profile_full_name': 'Updated User',
            'is_active': False,
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['full_name'], 'Updated User')
        self.assertFalse(response.data['is_active'])

        response = self.client.delete(f'/api/users/{user_id}/')
        self.assertEqual(response.status_code, 204)
        managed_user = User.objects.get(pk=user_id)
        self.assertFalse(managed_user.is_active)
        self.assertTrue(UserDeletion.objects.filter(user=managed_user).exists())

    def test_deleted_users_can_be_restored_within_seven_days(self):
        category = Category.objects.create(name='Care')
        product = Product.objects.create(
            product_name='Test product',
            description='Test item',
            price='25.00',
            stock=5,
            category=category,
        )
        order = Order.objects.create(
            order_number='RESTORE-100',
            product_name=product.product_name,
            name='Customer',
            amount='25.00',
            quantity=1,
            address='Test address',
            phone_number='1234567890',
            user=self.customer,
            product=product,
        )
        self.client.force_authenticate(self.admin)

        self.assertEqual(self.client.delete(f'/api/users/{self.customer.id}/').status_code, 204)
        deleted_user = User.objects.get(pk=self.customer.id)
        self.assertFalse(deleted_user.is_active)
        self.assertTrue(Order.objects.filter(pk=order.pk).exists())

        deleted_list = self.client.get('/api/users/?deleted=true')
        self.assertEqual(deleted_list.status_code, 200)
        self.assertTrue(deleted_list.data['results'][0]['is_deleted'])
        self.assertIsNotNone(deleted_list.data['results'][0]['restore_until'])

        response = self.client.post(f'/api/users/{self.customer.id}/restore/')
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data['is_active'])
        self.assertFalse(response.data['is_deleted'])
        self.assertTrue(Order.objects.filter(pk=order.pk).exists())

    def test_deleted_user_cannot_be_restored_after_seven_days(self):
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.delete(f'/api/users/{self.customer.id}/').status_code, 204)
        deletion = UserDeletion.objects.get(user=self.customer)
        deletion.deleted_at = timezone.now() - timedelta(days=8)
        deletion.save(update_fields=['deleted_at'])

        response = self.client.post(f'/api/users/{self.customer.id}/restore/')
        self.assertEqual(response.status_code, 410)
        self.assertTrue(UserDeletion.objects.filter(user=self.customer).exists())

    def test_order_list_filters_status_and_accepts_page_size(self):
        category = Category.objects.create(name='Care')
        product = Product.objects.create(
            product_name='Test product',
            description='Test item',
            price='25.00',
            stock=20,
            category=category,
        )
        for index in range(12):
            Order.objects.create(
                order_number=f'PAGE-{index:03}',
                product_name=product.product_name,
                name='Customer',
                amount='25.00',
                quantity=1,
                address='Test address',
                phone_number='1234567890',
                status='pending' if index == 0 else 'delivered',
                user=self.customer,
                product=product,
            )
        self.client.force_authenticate(self.admin)

        response = self.client.get('/api/orders/?status=delivered&page_size=100')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 11)
        self.assertEqual(len(response.data['results']), 11)
        self.assertTrue(all(order['status'] == 'delivered' for order in response.data['results']))

    def test_order_cancellation_requires_and_returns_reason(self):
        category = Category.objects.create(name='Care')
        product = Product.objects.create(
            product_name='Test product',
            description='Test item',
            price='25.00',
            stock=5,
            category=category,
        )
        order = Order.objects.create(
            order_number='TEST-100',
            product_name=product.product_name,
            name='Customer',
            amount='25.00',
            quantity=1,
            address='Test address',
            phone_number='1234567890',
            user=self.customer,
            product=product,
        )
        self.client.force_authenticate(self.customer)

        response = self.client.patch(f'/api/orders/{order.order_id}/', {'status': 'cancelled'})
        self.assertEqual(response.status_code, 400)
        self.assertIn('cancellation_reason', response.data)

        response = self.client.patch(f'/api/orders/{order.order_id}/', {
            'status': 'cancelled',
            'cancellation_reason': 'Customer changed their mind.',
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['cancellation_reason'], 'Customer changed their mind.')

    def test_customer_and_staff_share_a_persistent_support_thread(self):
        self.client.force_authenticate(self.customer)
        response = self.client.post('/api/messages/', {
            'message': 'Can you help me with my order?',
        }, format='json')
        self.assertEqual(response.status_code, 201)
        customer_message = Message.objects.get(pk=response.data['message_id'])
        self.assertEqual(customer_message.receiver, self.admin)

        self.client.force_authenticate(self.admin)
        thread = self.client.get(
            f'/api/messages/?conversation_with={self.customer.pk}'
        )
        self.assertEqual(thread.status_code, 200)
        self.assertEqual(len(thread.data), 1)

        response = self.client.post('/api/messages/', {
            'receiver': self.customer.pk,
            'message': 'We will be glad to help.',
        }, format='json')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['sender'], self.admin.pk)

        self.assertEqual(
            self.client.post(
                f'/api/messages/{customer_message.message_id}/mark_read/'
            ).status_code,
            200,
        )
        customer_message.refresh_from_db()
        self.assertTrue(customer_message.is_read)

        self.client.force_authenticate(self.customer)
        history = self.client.get('/api/messages/')
        self.assertEqual(history.status_code, 200)
        self.assertEqual(len(history.data), 2)
        self.assertTrue(history.data[0]['sender_is_staff'] or history.data[1]['sender_is_staff'])
        self.assertEqual(
            self.client.delete(f'/api/messages/{customer_message.message_id}/').status_code,
            405,
        )

        other_customer = User.objects.create_user(username='other-customer')
        response = self.client.post('/api/messages/', {
            'receiver': other_customer.pk,
            'message': 'This must not reach another customer.',
        }, format='json')
        self.assertEqual(response.status_code, 400)

    @override_settings(
        CHAPA_SECRET_KEY='CHASECK_TEST-placeholder',
        FRONTEND_URL='http://localhost:3000',
    )
    @patch('api.views.requests.post')
    def test_chapa_initialize_uses_server_cart_total_and_stores_a_pending_reference(
        self,
        mock_post,
    ):
        category = Category.objects.create(name='Care')
        product = Product.objects.create(
            product_name='Daily cream',
            description='Test item',
            price='25.00',
            stock=8,
            category=category,
        )
        Cart.objects.create(
            user=self.customer,
            product=product,
            quantity=2,
            price='1.00',
        )
        mock_post.return_value.status_code = 200
        mock_post.return_value.ok = True
        mock_post.return_value.json.return_value = {
            'status': 'success',
            'data': {'checkout_url': 'https://checkout.chapa.co/checkout/test'},
        }

        self.client.force_authenticate(self.customer)
        response = self.client.post('/api/payments/chapa/initialize/', {
            'name': 'Customer One',
            'phone_number': '0912345678',
            'address': 'Test delivery address',
        }, format='json', HTTP_ORIGIN='https://melakeshop.vercel.app')

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['amount'], '50.00')
        chapa_transaction = ChapaTransaction.objects.get(tx_ref=response.data['tx_ref'])
        self.assertEqual(chapa_transaction.status, ChapaTransaction.Status.PENDING)
        self.assertEqual(chapa_transaction.items.count(), 1)
        self.assertEqual(mock_post.call_args.kwargs['json']['amount'], '50.00')
        self.assertEqual(
            mock_post.call_args.kwargs['json']['return_url'],
            f"https://melakeshop.vercel.app/checkout?payment=chapa&tx_ref={chapa_transaction.tx_ref}",
        )
        self.assertTrue(
            mock_post.call_args.kwargs['headers']['Authorization'].startswith('Bearer CHASECK_TEST-')
        )

        response = self.client.post('/api/payments/chapa/initialize/', {
            'name': 'Customer One',
            'phone_number': '0912345678',
            'address': 'Test delivery address',
        }, format='json', HTTP_ORIGIN='http://localhost:3000')

        self.assertEqual(response.status_code, 201)
        self.assertEqual(
            mock_post.call_args.kwargs['json']['return_url'],
            f"http://localhost:3000/checkout?payment=chapa&tx_ref={response.data['tx_ref']}",
        )

    @override_settings(CHAPA_SECRET_KEY='CHAPA_TEST_PRIV_placeholder')
    @patch('api.views.requests.post')
    def test_chapa_initialization_returns_provider_rejection_message(self, mock_post):
        category = Category.objects.create(name='Care')
        product = Product.objects.create(
            product_name='Daily cream',
            description='Test item',
            price='25.00',
            stock=8,
            category=category,
        )
        Cart.objects.create(user=self.customer, product=product, quantity=1, price='25.00')
        mock_post.return_value.status_code = 401
        mock_post.return_value.ok = False
        mock_post.return_value.json.return_value = {
            'status': 'failed',
            'message': 'Invalid test secret key.',
        }

        self.client.force_authenticate(self.customer)
        response = self.client.post('/api/payments/chapa/initialize/', {
            'name': 'Customer One',
            'phone_number': '0912345678',
            'address': 'Test delivery address',
        }, format='json')

        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.data['detail'], 'Invalid test secret key.')
        self.assertEqual(
            mock_post.call_args.kwargs['headers']['Authorization'],
            'Bearer CHAPA_TEST_PRIV_placeholder',
        )
        chapa_transaction = ChapaTransaction.objects.get(user=self.customer)
        self.assertEqual(chapa_transaction.status, ChapaTransaction.Status.FAILED)

    @override_settings(CHAPA_SECRET_KEY='CHASECK_TEST-placeholder')
    @patch('api.views.requests.get')
    def test_chapa_verification_creates_orders_once_and_uses_verified_amount(
        self,
        mock_get,
    ):
        category = Category.objects.create(name='Care')
        product = Product.objects.create(
            product_name='Daily cream',
            description='Test item',
            price='25.00',
            stock=8,
            category=category,
        )
        cart_item = Cart.objects.create(
            user=self.customer,
            product=product,
            quantity=2,
            price='25.00',
        )
        chapa_transaction = ChapaTransaction.objects.create(
            tx_ref='ECO-VERIFY-ONCE',
            user=self.customer,
            amount='50.00',
            name='Customer One',
            email=self.customer.email,
            phone_number='0912345678',
            address='Test delivery address',
        )
        ChapaTransactionItem.objects.create(
            transaction=chapa_transaction,
            product=product,
            product_name=product.product_name,
            quantity=2,
            unit_price='25.00',
            cart_id=cart_item.cart_id,
        )
        mock_get.return_value.status_code = 200
        mock_get.return_value.ok = True
        mock_get.return_value.json.return_value = {
            'status': 'success',
            'data': {
                'status': 'success',
                'tx_ref': chapa_transaction.tx_ref,
                'amount': '50.00',
                'currency': 'ETB',
                'reference': 'provider-reference',
            },
        }

        self.client.force_authenticate(self.customer)
        response = self.client.post('/api/payments/chapa/verify/', {
            'tx_ref': chapa_transaction.tx_ref,
        }, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['status'], 'paid')
        self.assertEqual(Order.objects.filter(payment__transaction_ref=chapa_transaction.tx_ref).count(), 1)
        chapa_order = response.data['orders'][0]
        self.assertEqual(chapa_order['payment_method'], Payment.Method.CHAPA)
        self.assertEqual(chapa_order['bank_name'], '')
        self.assertEqual(chapa_order['payment_display_image'], '/static/api/chapa-payment.svg')
        payment = Payment.objects.get(transaction_ref=chapa_transaction.tx_ref)
        self.assertEqual(payment.amount, 50)
        self.assertEqual(payment.payment_method, Payment.Method.CHAPA)
        self.assertEqual(payment.bank_name, '')
        product.refresh_from_db()
        self.assertEqual(product.stock, 6)
        self.assertFalse(Cart.objects.filter(pk=cart_item.pk).exists())

        response = self.client.post('/api/payments/chapa/verify/', {
            'tx_ref': chapa_transaction.tx_ref,
        }, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Order.objects.filter(payment__transaction_ref=chapa_transaction.tx_ref).count(), 1)
        self.assertEqual(mock_get.call_count, 1)

    @override_settings(CHAPA_SECRET_KEY='CHASECK_TEST-placeholder')
    @patch('api.views.requests.get')
    def test_chapa_verification_rejects_a_mismatched_provider_amount(self, mock_get):
        category = Category.objects.create(name='Care')
        product = Product.objects.create(
            product_name='Daily cream',
            description='Test item',
            price='25.00',
            stock=8,
            category=category,
        )
        Cart.objects.create(
            user=self.customer,
            product=product,
            quantity=1,
            price='25.00',
        )
        chapa_transaction = ChapaTransaction.objects.create(
            tx_ref='ECO-VERIFY-MISMATCH',
            user=self.customer,
            amount='25.00',
            name='Customer One',
            email=self.customer.email,
            phone_number='0912345678',
            address='Test delivery address',
        )
        ChapaTransactionItem.objects.create(
            transaction=chapa_transaction,
            product=product,
            product_name=product.product_name,
            quantity=1,
            unit_price='25.00',
        )
        mock_get.return_value.status_code = 200
        mock_get.return_value.ok = True
        mock_get.return_value.json.return_value = {
            'status': 'success',
            'data': {
                'status': 'success',
                'tx_ref': chapa_transaction.tx_ref,
                'amount': '24.00',
                'currency': 'ETB',
            },
        }

        self.client.force_authenticate(self.customer)
        response = self.client.post('/api/payments/chapa/verify/', {
            'tx_ref': chapa_transaction.tx_ref,
        }, format='json')

        self.assertEqual(response.status_code, 400)
        self.assertFalse(Order.objects.filter(payment__transaction_ref=chapa_transaction.tx_ref).exists())
        product.refresh_from_db()
        self.assertEqual(product.stock, 8)

import csv
import io
import zipfile
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from PIL import Image

from .models import Category, Product
from .product_import import ProductImportError, import_products


def image_zip(filename='sample-bag.jpg'):
    image_bytes = io.BytesIO()
    Image.new('RGB', (12, 12), color='pink').save(image_bytes, format='JPEG')
    zip_bytes = io.BytesIO()
    with zipfile.ZipFile(zip_bytes, 'w') as archive:
        archive.writestr(filename, image_bytes.getvalue())
    return SimpleUploadedFile('photos.zip', zip_bytes.getvalue(), content_type='application/zip')


def product_csv(name='Sample Bag', image_filename='sample-bag.jpg', category='Shoulder Bags'):
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['name', 'category', 'description', 'price', 'stock', 'image_filename'])
    writer.writerow([name, category, 'A practical sample handbag.', '4500.00', '4', image_filename])
    return SimpleUploadedFile('products.csv', output.getvalue().encode('utf-8'), content_type='text/csv')


class ProductImportTests(TestCase):
    def test_import_creates_product_and_matching_image(self):
        result = import_products(product_csv(), image_zip())

        self.assertEqual(result, {'products_created': 1, 'categories_created': 1})
        product = Product.objects.get(name='Sample Bag')
        self.assertEqual(product.category.name, 'Shoulder Bags')
        self.assertEqual(product.price, Decimal('4500.00'))
        self.assertTrue(product.image.name.endswith('sample-bag.jpg'))
        self.addCleanup(product.image.delete, save=False)

    def test_nested_double_extension_image_matches_and_is_saved_with_csv_name(self):
        result = import_products(
            product_csv(),
            image_zip('exported folder/Sample-Bag.jpg.jpg'),
        )

        self.assertEqual(result['products_created'], 1)
        product = Product.objects.get(name='Sample Bag')
        self.assertTrue(product.image.name.endswith('/sample-bag.jpg'))
        self.addCleanup(product.image.delete, save=False)

    def test_validation_errors_do_not_create_products_or_categories(self):
        Category.objects.create(name='Shoulder Bags')
        with self.assertRaises(ProductImportError) as raised:
            import_products(
                product_csv(name='Existing Bag', image_filename='missing.jpg'),
                image_zip(),
            )

        self.assertTrue(any('missing.jpg' in error for error in raised.exception.errors))
        self.assertEqual(Product.objects.count(), 0)
        self.assertEqual(Category.objects.count(), 1)

    def test_duplicate_existing_products_are_rejected_without_overwrite(self):
        category = Category.objects.create(name='Shoulder Bags')
        Product.objects.create(
            category=category,
            name='Sample Bag',
            slug='sample-bag-existing',
            description='Keep this existing listing.',
            price=Decimal('5000.00'),
            stock=2,
        )

        with self.assertRaises(ProductImportError):
            import_products(product_csv(image_filename=''), None)

        self.assertEqual(Product.objects.count(), 1)
        self.assertEqual(Product.objects.get(name='Sample Bag').stock, 2)

    def test_bulk_upload_is_available_in_django_admin(self):
        admin_user = User.objects.create_superuser(
            username='catalog-admin',
            email='admin@example.com',
            password='a-safe-password',
        )
        self.client.force_login(admin_user)

        response = self.client.get(reverse('admin:myapp_product_bulk_upload'))

        self.assertEqual(response.status_code, 200)

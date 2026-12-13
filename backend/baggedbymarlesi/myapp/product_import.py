import csv
import io
import stat
import warnings
import zipfile
from decimal import Decimal, InvalidOperation
from pathlib import PurePosixPath

from PIL import Image, UnidentifiedImageError
from django.core.files.base import ContentFile
from django.db import transaction
from django.utils.text import slugify

from .models import Category, Product

REQUIRED_COLUMNS = {'name', 'category', 'description', 'price', 'stock', 'image_filename'}
ALLOWED_IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp'}
MAX_CSV_BYTES = 2 * 1024 * 1024
MAX_ZIP_BYTES = 50 * 1024 * 1024
MAX_UNCOMPRESSED_BYTES = 100 * 1024 * 1024
MAX_IMAGE_BYTES = 15 * 1024 * 1024
MAX_ROWS = 500


class ProductImportError(Exception):
    def __init__(self, errors):
        self.errors = errors
        super().__init__('The product upload contains errors.')


def _read_images(images_zip):
    if not images_zip:
        return {}, []
    if images_zip.size > MAX_ZIP_BYTES:
        return {}, ['The images ZIP must be 50 MB or smaller.']

    images = {}
    errors = []
    try:
        with zipfile.ZipFile(images_zip) as archive:
            members = [member for member in archive.infolist() if not member.is_dir()]
            if len(members) > MAX_ROWS * 2:
                return {}, ['The images ZIP contains too many files.']
            if sum(member.file_size for member in members) > MAX_UNCOMPRESSED_BYTES:
                return {}, ['The uncompressed images ZIP must be 100 MB or smaller.']

            for member in members:
                path = PurePosixPath(member.filename.replace('\\', '/'))
                if any(part == '__MACOSX' for part in path.parts) or path.name.startswith('._'):
                    continue
                if path.is_absolute() or '..' in path.parts or not path.name:
                    errors.append(f'Unsafe image path in ZIP: {member.filename}')
                    continue
                if stat.S_ISLNK(member.external_attr >> 16):
                    errors.append(f'Symbolic links are not allowed in the image ZIP: {path.name}')
                    continue
                extension = PurePosixPath(path.name).suffix.lower()
                if extension not in ALLOWED_IMAGE_EXTENSIONS:
                    errors.append(f'Unsupported image type in ZIP: {path.name}')
                    continue
                if member.file_size > MAX_IMAGE_BYTES:
                    errors.append(f'{path.name} is larger than 15 MB.')
                    continue

                content = archive.read(member)
                try:
                    with warnings.catch_warnings():
                        warnings.simplefilter('error', Image.DecompressionBombWarning)
                        image = Image.open(io.BytesIO(content))
                        image.verify()
                        image_format = (image.format or '').lower()
                except (
                    UnidentifiedImageError,
                    OSError,
                    ValueError,
                    Image.DecompressionBombError,
                    Image.DecompressionBombWarning,
                ):
                    errors.append(f'{path.name} is not a valid image.')
                    continue
                expected_formats = {
                    '.jpg': {'jpeg'},
                    '.jpeg': {'jpeg'},
                    '.png': {'png'},
                    '.webp': {'webp'},
                }
                if image_format not in expected_formats[extension]:
                    errors.append(f'{path.name} extension does not match its image format.')
                    continue

                image_names = [(path.name.casefold(), path.name)]
                if PurePosixPath(path.stem).suffix.lower() == extension:
                    image_names.append((path.stem.casefold(), path.stem))
                duplicate = False
                for key, storage_name in image_names:
                    existing = images.get(key)
                    if existing and existing[1] != member.filename:
                        errors.append(f'Multiple ZIP files match the image name {storage_name}.')
                        duplicate = True
                        break
                if duplicate:
                    continue
                for key, _ in image_names:
                    images[key] = (content, member.filename)
    except zipfile.BadZipFile:
        return {}, ['The image upload is not a valid ZIP file.']
    return images, errors


def parse_product_csv(csv_file, images_zip=None, create_categories=True):
    if csv_file.size > MAX_CSV_BYTES:
        raise ProductImportError(['The CSV file must be 2 MB or smaller.'])

    try:
        csv_text = csv_file.read().decode('utf-8-sig')
    except UnicodeDecodeError as error:
        raise ProductImportError(['The CSV file must use UTF-8 encoding.']) from error

    reader = csv.DictReader(io.StringIO(csv_text))
    normalized_headers = [(header or '').strip().lower() for header in (reader.fieldnames or [])]
    headers = {header for header in normalized_headers if header}
    if len(normalized_headers) != len(headers):
        raise ProductImportError(['CSV column names must be non-empty and unique.'])
    missing_columns = sorted(REQUIRED_COLUMNS - headers)
    if missing_columns:
        raise ProductImportError([f'Missing required CSV columns: {", ".join(missing_columns)}.'])

    image_files, errors = _read_images(images_zip)
    categories = {category.name.casefold(): category for category in Category.objects.all()}
    existing_products = list(Product.objects.values_list('name', 'category__name', 'slug'))
    existing_names = {(name.casefold(), category.casefold()) for name, category, _ in existing_products}
    existing_slugs = {slug.casefold() for _, _, slug in existing_products}

    parsed_rows = []
    batch_names = set()
    batch_slugs = set()

    for row_number, raw_row in enumerate(reader, start=2):
        if row_number > MAX_ROWS + 1:
            errors.append(f'The CSV may contain no more than {MAX_ROWS} products.')
            break
        row = {}
        if None in raw_row:
            errors.append(f'Row {row_number}: there are more values than CSV columns.')
            continue
        for key, value in raw_row.items():
            if not isinstance(value, str):
                errors.append(f'Row {row_number}: all product fields must be single text values.')
                continue
            row[(key or '').strip().lower()] = value.strip()
        if not any(row.values()):
            continue

        name = row.get('name', '')
        category_name = row.get('category', '')
        description = row.get('description', '')
        slug = row.get('slug', '') or slugify(name)
        image_filename = row.get('image_filename', '')

        if not name or len(name) > 150:
            errors.append(f'Row {row_number}: name is required and must be at most 150 characters.')
        if not description:
            errors.append(f'Row {row_number}: description is required.')
        if not category_name or len(category_name) > 100:
            errors.append(f'Row {row_number}: category is required and must be at most 100 characters.')
        if not slug or len(slug) > 170:
            errors.append(f'Row {row_number}: slug is invalid or longer than 170 characters.')

        category_key = category_name.casefold()
        if category_name and category_key not in categories and not create_categories:
            errors.append(f'Row {row_number}: category "{category_name}" does not exist.')

        try:
            price = Decimal(row.get('price', ''))
            if not price.is_finite() or price <= 0 or price.as_tuple().exponent < -2 or len(price.as_tuple().digits) > 10:
                raise InvalidOperation
        except (InvalidOperation, ValueError):
            errors.append(f'Row {row_number}: price must be a positive amount with at most two decimal places.')
            price = None

        try:
            stock_text = row.get('stock', '')
            stock = int(stock_text)
            if str(stock) != stock_text or stock < 0:
                raise ValueError
        except (ValueError, TypeError):
            errors.append(f'Row {row_number}: stock must be a whole number greater than or equal to zero.')
            stock = None

        if image_filename:
            filename = PurePosixPath(image_filename.replace('\\', '/'))
            if filename.is_absolute() or len(filename.parts) != 1 or filename.name in {'.', '..'}:
                errors.append(f'Row {row_number}: image_filename must be a filename, not a path.')
                image_filename = ''
            elif filename.suffix.lower() not in ALLOWED_IMAGE_EXTENSIONS:
                errors.append(f'Row {row_number}: image_filename must end in JPG, PNG, or WEBP.')
                image_filename = ''
            elif filename.name.casefold() not in image_files:
                errors.append(f'Row {row_number}: image "{filename.name}" is missing from the ZIP file.')

        name_key = (name.casefold(), category_key)
        slug_key = slug.casefold()
        if name and category_name and (name_key in existing_names or name_key in batch_names):
            errors.append(f'Row {row_number}: duplicate product name "{name}" in category "{category_name}".')
        if slug and (slug_key in existing_slugs or slug_key in batch_slugs):
            errors.append(f'Row {row_number}: duplicate product slug "{slug}".')
        batch_names.add(name_key)
        batch_slugs.add(slug_key)

        def parse_flag(field_name, default):
            value = row.get(field_name, '').casefold()
            if not value:
                return default
            if value in {'true', '1', 'yes', 'y'}:
                return True
            if value in {'false', '0', 'no', 'n'}:
                return False
            errors.append(f'Row {row_number}: {field_name} must be true or false.')
            return default

        parsed_rows.append({
            'row_number': row_number,
            'name': name,
            'category_name': category_name,
            'description': description,
            'slug': slug,
            'price': price,
            'stock': stock,
            'image_filename': image_filename,
            'image': image_files.get(PurePosixPath(image_filename).name.casefold()) if image_filename else None,
            'is_best_seller': parse_flag('is_best_seller', False),
            'is_featured': parse_flag('is_featured', False),
            'is_active': parse_flag('is_active', True),
        })

    if not parsed_rows:
        errors.append('The CSV contains no product rows.')
    if errors:
        raise ProductImportError(errors)
    return parsed_rows


@transaction.atomic
def import_products(csv_file, images_zip=None, create_categories=True):
    rows = parse_product_csv(csv_file, images_zip, create_categories)
    categories = {}
    created_categories = 0
    for row in rows:
        key = row['category_name'].casefold()
        if key not in categories:
            category = Category.objects.filter(name__iexact=row['category_name']).first()
            if category is None:
                category = Category.objects.create(name=row['category_name'])
                created_categories += 1
            categories[key] = category

        image_file = None
        if row['image']:
            content, _ = row['image']
            image_file = ContentFile(content, name=row['image_filename'])
        Product.objects.create(
            category=categories[key],
            name=row['name'],
            slug=row['slug'],
            description=row['description'],
            price=row['price'],
            stock=row['stock'],
            image=image_file,
            is_best_seller=row['is_best_seller'],
            is_featured=row['is_featured'],
            is_active=row['is_active'],
        )
    return {'products_created': len(rows), 'categories_created': created_categories}

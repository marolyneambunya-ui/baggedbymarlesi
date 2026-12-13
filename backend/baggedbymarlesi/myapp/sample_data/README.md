# Sample product upload

`products.csv` contains ten example handbag/accessory rows with KES prices,
inventory quantities and matching image filenames. Add your own images under
`product_images/` and zip the images before importing. If a product should not
have a photo yet, leave its `image_filename` cell blank.

The Admin importer can create categories that do not yet exist (the checkbox
is enabled by default). It validates the complete CSV and ZIP first, rejects
duplicates, and only creates new products; it does not overwrite existing
records.

CSV columns:

- Required: `name`, `category`, `description`, `price`, `stock`, `image_filename`
- Optional: `slug`, `is_best_seller`, `is_featured`, `is_active`
- Boolean values accept `true`/`false`, `yes`/`no`, or `1`/`0`.

Image matching is case-insensitive on the filename. Accepted image formats are
JPG, PNG and WEBP.

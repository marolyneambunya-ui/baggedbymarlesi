# Bagged by Marlesi

Responsive React + Vite storefront for the Django project in `../backend/baggedbymarlesi`. The catalog is loaded from Django; the sample CSV is optional import data, not a frontend product source.

## Run locally

1. In `../backend/baggedbymarlesi`, install the backend requirements if needed, configure its `.env`, then run:

   ```sh
   python manage.py migrate
   python manage.py runserver 127.0.0.1:8000
   ```

2. In this directory, copy `.env.example` to `.env.local`, set the actual store Instagram profile and contact email, then run:

   ```sh
   npm install
   npm run dev
   ```

3. Open `http://localhost:5173`.

The frontend defaults to `http://127.0.0.1:8000/api`. Authenticated requests use Django REST Framework token authentication. Guest carts use browser storage and merge into the server cart after login. Product images are served by Django from its configured media storage.

## Connected Django endpoints

| Feature | Endpoint |
| --- | --- |
| Products / product details | `GET /api/products/`, `GET /api/products/<slug>/` |
| Categories | `GET /api/categories/` |
| Register / login / logout / current user | `/api/auth/register/`, `/api/auth/login/`, `/api/auth/logout/`, `/api/auth/me/` |
| Customer cart | `GET /api/cart/`, `POST /api/cart/add/`, `PATCH /api/cart/items/<id>/`, `DELETE /api/cart/items/<id>/remove/` |
| Orders | `POST /api/orders/create/`, `GET /api/orders/`, `GET /api/orders/<order_number>/` |
| M-Pesa | `POST /api/orders/<order_number>/pay/`, `GET /api/orders/<order_number>/payment/` |
| Daraja callback | `POST /api/payments/mpesa/callback/<random-token>/` |

## Bulk product and image upload

1. Sign in to `/admin/` as a staff account with Product add permission.
2. Open **Products → Bulk upload CSV + images**.
3. Use `../backend/baggedbymarlesi/myapp/sample_data/products.csv` as a starting template. Add your own products and keep the required column names: `name, category, description, price, stock, image_filename`. Optional columns are `slug, is_best_seller, is_featured, is_active`.
4. Put your photos in `../backend/baggedbymarlesi/myapp/sample_data/product_images/`. Set each `image_filename` to the exact photo filename, then ZIP the photos.
5. Upload the CSV and ZIP and submit. The importer validates all rows/images before creating anything; it never overwrites or deletes existing products. If a product already exists, correct the CSV rather than re-importing it.

Accepted image formats are JPG/JPEG, PNG and WEBP. The importer matches basenames even if ZIP entries are in folders. The sample folder contains filename instructions, not stock photos; provide your own product photography. Verify Django's `MEDIA_ROOT` is writable and that `MEDIA_URL` is served in development.

## Daraja sandbox setup

Payments are initiated only by Django. Daraja keys/passkey must never be added to the React environment.

1. Copy the `MPESA_*` settings from `../backend/baggedbymarlesi/.env.example` into the backend `.env` (do not overwrite other existing settings). Obtain sandbox credentials from Safaricom Daraja. Keep `MPESA_ENVIRONMENT=sandbox`.
   The Daraja sandbox test Paybill shortcode is `174379`; use the sandbox Consumer Key, Consumer Secret and Passkey issued by Safaricom. Django loads these backend-only values from its `.env` via `python-dotenv`; never place them in frontend environment files.
2. Generate a private callback-path token, for example with `python -c "import secrets; print(secrets.token_urlsafe(32))"`. Set `MPESA_CALLBACK_URL` to `https://<your-public-host>/api/payments/mpesa/callback/<token>/` using the generated token as the final path segment. The URL must be publicly reachable over HTTPS; the sample URL in `.env.example` is only a placeholder and must be replaced. Keep the full callback URL private.
3. For local callback testing, start a public HTTPS tunnel to Django, for example `ngrok http 8000`. Put the HTTPS forwarding host in `MPESA_CALLBACK_URL` with the full callback path and token. Also add the tunnel hostname (without `https://`) to `ALLOWED_HOSTS` in `.env`, preserving `localhost,127.0.0.1`, then restart Django after changing `.env`. A new temporary tunnel URL requires updating both values; the tunnel must remain online while testing.
4. Use a Daraja sandbox-supported Kenyan test phone number. Checkout accepts Kenyan mobile numbers beginning `07`, `01`, or `254` (optionally with spaces or punctuation) and normalizes them to `254...` before sending them to Django. Place an order and request M-Pesa in checkout. The order remains pending until Django receives and validates the callback. Failed/cancelled responses release the reserved stock; an uncertain or timed-out request should be checked before retrying.
5. Do not test with real customer payments or switch to production credentials as part of a classroom demo. Sandbox credentials, Safaricom availability and an active public tunnel are needed to verify the external STK flow. The code has not been verified against a live Daraja sandbox in this environment.

The callback matches Daraja request identifiers and checks the amount and receipt before marking an order paid. Django does not expose credentials to React. A pending attempt with an uncertain response is deliberately not retried automatically to reduce duplicate-charge risk.

## Store profile and contact

Set `VITE_INSTAGRAM_URL` and `VITE_CONTACT_EMAIL` in `.env.local` to real store values. The Instagram link is shown only for a valid HTTPS Instagram profile. Contact form messages are opened in the visitor's email application; this project has no contact-submission API.

## Validation commands

Run `npm run lint` and `npm run build` in this directory. From `../backend/baggedbymarlesi`, run `python manage.py check`, `python manage.py makemigrations --check`, and `python manage.py test myapp`.

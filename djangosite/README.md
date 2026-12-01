# Zepto Grocery Delivery – Django + MySQL (ORM CRUD, RBAC, Cart, Payment, Order Tracking)

A grocery delivery web app built with Django and MySQL. Visitors browse products by category, customers add items to a session-based cart, check out with a delivery address and a payment method, and track their order. Managers and Admins manage products and move orders through the delivery stages.

## Features
* Signup / login / logout with three roles (Admin, Manager, Customer) – role-based access control (RBAC)
* Product CRUD through the Django ORM, product images, CSV export, private document upload/download
* **Categories** stored in their own table and linked to products by a foreign key
* **Session-based shopping cart** (works for guests, survives login)
* **Cookies** – remembers the last category browsed
* **Recently viewed products** stored in the session
* **AJAX with the Fetch API** – add to cart, change quantity / remove, live order status, no page reloads
* **Checkout** with delivery details and payment method, stock reduction inside a database transaction
* **Payment records** – Cash on Delivery, UPI or Card (simulated, no real gateway)
* **Order tracking** – status flow with a history log, live progress bar, Manager/Admin status updates
* **Feedback** form that saves into the database
* **Profile pictures** – every user can upload, replace and remove their own picture (JPG, PNG or WEBP, max 5 MB); Admins can remove anyone's picture

## Run it
Requirements: Python, MySQL 8.x, and these packages:
```bash
pip install "django>=5.2,<6.0" pillow mysqlclient
```
(Django 5.2 is used because Django 6 needs MySQL 8.4 or later. If `mysqlclient` fails to install on Windows, use `pip install pymysql` and add the PyMySQL lines to `djangosite/djangosite/__init__.py`.)

**1. Create the MySQL database and user** (MySQL Workbench or the `mysql` client):
```sql
CREATE DATABASE zepto_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'zepto_user'@'localhost' IDENTIFIED BY 'Zepto@12345';
GRANT ALL PRIVILEGES ON zepto_db.* TO 'zepto_user'@'localhost';
GRANT ALL PRIVILEGES ON `test_zepto_db`.* TO 'zepto_user'@'localhost';
FLUSH PRIVILEGES;
```
The settings are in `djangosite/settings.py` under `DATABASES` (name `zepto_db`, user `zepto_user`, host `127.0.0.1`, port `3306`). Change the password there if you use a different one.

**2. Create the tables and start the app:**
```bash
cd djangosite
python manage.py migrate          # creates all tables, loads starter products and categories, gives users a role
python manage.py seed_demo        # demo users: admin1 / manager1 / customer1
python manage.py make_admin YOUR_USERNAME   # make an existing account an Admin
python manage.py runserver
python manage.py test djangoapp   # 48 tests
python manage.py crud_demo        # prints Create/Read/Update/Delete via the ORM
```
Demo logins (after `seed_demo`), password `Zepto@12345`: `admin1`, `manager1`, `customer1`.
`python manage.py createsuperuser` also works – superusers are treated as Admin.

## Roles (RBAC)
| Action                         | Anonymous | Customer | Manager | Admin |
|--------------------------------|:---------:|:--------:|:-------:|:-----:|
| View products / product detail | yes | yes | yes | yes |
| Add to cart / view cart        | yes | yes | yes | yes |
| Send feedback                  | yes | yes | yes | yes |
| Checkout (place an order)      | login | yes | yes | yes |
| View own orders / track order  | login | yes | yes | yes |
| View any customer's order      | login | 403 | yes | yes |
| Manage orders / update status  | login | 403 | yes | yes |
| Add product (Create)           | login | 403 | yes | yes |
| Edit product (Update)          | login | 403 | yes | yes |
| Delete product (Delete)        | login | 403 | 403 | yes |
| Manage user roles              | login | 403 | 403 | yes |
| Download products CSV          | yes | yes | yes | yes |
| View / download documents      | login | yes | yes | yes |
| Upload document / product image | login | 403 | yes | yes |
| Delete document                | login | 403 | 403 | yes |
| Upload / replace / remove own profile picture | login | yes | yes | yes |
| Remove another user's profile picture | login |	403 | 403 |	yes |

* Signup always creates a **Customer** (users cannot pick their own role). An Admin promotes users at `/manage-users/`.
* Enforced on the server by `@role_required(...)` in `djangoapp/decorators.py`; the buttons are also hidden in templates.
* A customer opening another customer's order gets **403 Forbidden** (`_order_for_user` in `views.py`).

## Shopping cart, sessions and cookies
* **Session cart** – `djangoapp/cart.py` keeps the cart in `request.session['cart']` as `{ "product_id": quantity }`. The data stays on the server; the browser only holds the `sessionid` cookie. Quantities are capped at the product's stock. Guests can fill a cart; checkout requires login, and the cart is kept after login.
* **Session settings** (`settings.py`): `SESSION_COOKIE_AGE` = 7 days, `SESSION_EXPIRE_AT_BROWSER_CLOSE = False`, `SESSION_COOKIE_HTTPONLY = True`. Session data is stored in the `django_session` table.
* **Cart count in the navbar** – a context processor (`context_processors.cart`) adds `cart_count` to every template.
* **Recently viewed** – `product_detail` stores up to 5 product ids in `request.session['recently_viewed']` and shows them on the product page.
* **Cookie** – the `products` view sets a `last_category` cookie (30 days) when a category is chosen, and shows a "Last time you browsed …" link on the next visit.
* *Session vs cookie:* a session keeps data on the server, a cookie keeps data in the browser, so nothing sensitive is stored in cookies.

## AJAX with the Fetch API
`static/zepto/script.js` uses `fetch()` and the views return JSON, so pages update without reloading. The CSRF token is read from `<meta name="csrf-token">` and sent in the `X-CSRFToken` header.

| URL | Method | Returns | Used for |
|-----|--------|---------|----------|
| `/cart/add/<id>/` | POST | `{ok, cart_count, message}` | Add to Cart button |
| `/cart/update/<id>/` | POST | `{ok, quantity, line_total, cart_total, cart_count}` | Change quantity; quantity `0` removes the item |
| `/orders/<id>/status.json` | GET | `{label, steps, final}` | Order page polls every 10 seconds for live tracking |

## Checkout, payment and order tracking
* **Checkout** (`/checkout/`, login required) – `CheckoutForm` collects name, 10-digit phone, address and payment method. The view runs inside `transaction.atomic()`: it creates the `Order`, locks and reduces each product's stock, creates the `OrderItem` rows, the `Payment` row and the first history record. If anything fails (for example stock ran out), everything is rolled back.
* **Payment** (simulated, no real money): Cash on Delivery is saved as *Pending* and becomes *Paid* when a Manager marks the order Delivered (or *Failed* if it is cancelled). UPI and Card are saved as *Paid* immediately.
* **Status flow:** Order Placed → Packed → Out for Delivery → Delivered (or Cancelled). Closed orders (Delivered / Cancelled) cannot be changed again.
* **Customers** see their orders at `/orders/` and a progress bar and payment line on `/orders/<id>/`.
* **Manager / Admin** filter all orders at `/orders/manage/` and update the status on the order page. Every change is stored in `OrderStatusHistory` with the time and who changed it.

## Database design (MySQL, 19 tables)
Project tables (9):

| Table | Key fields | Relationships |
|-------|------------|---------------|
| `djangoapp_profile` | role, image | 1 : 1 `auth_user` |
| `djangoapp_category` | name (unique), description | 1 : N `Product` |
| `djangoapp_product` | name, price, unit, stock, image | N : 1 `Category` (PROTECT), N : 1 `User` (created_by), 1 : N `OrderItem` |
| `djangoapp_order` | full_name, phone, address, status, total, created_at | N : 1 `User`, 1 : N `OrderItem`, 1 : N `OrderStatusHistory`, 1 : 1 `Payment` |
| `djangoapp_orderitem` | product_name, price, quantity | N : 1 `Order`, N : 1 `Product` (SET_NULL) |
| `djangoapp_orderstatushistory` | status, changed_at, changed_by | N : 1 `Order` |
| `djangoapp_payment` | method, status, amount, paid_at | 1 : 1 `Order` (UNIQUE order_id) |
| `djangoapp_feedback` | name, email, rating, comments | N : 1 `User` (optional) |
| `djangoapp_document` | title, file, uploaded_by | N : 1 `User` |

Django's own tables (10): `auth_user`, `auth_group`, `auth_permission`, `auth_group_permissions`, `auth_user_groups`, `auth_user_user_permissions`, `django_session`, `django_admin_log`, `django_content_type`, `django_migrations`.

* `OrderItem` stores the product name and the **price at purchase time**, so old orders stay correct if a price changes or a product is deleted.
* A category that still has products cannot be deleted (foreign key with `PROTECT`; MySQL error 1451).
* The cart is intentionally **not** a table: it is temporary per-visitor data kept in the session.
* Tables are created through Django migrations. `python manage.py sqlmigrate djangoapp <number>` prints the SQL of any migration.

## Useful SQL (run in MySQL Workbench, after `USE zepto_db;`)
```sql
SHOW TABLES;
SHOW CREATE TABLE djangoapp_order;

-- Orders with customer names (JOIN)
SELECT o.id, u.username, o.status, o.total
FROM djangoapp_order o JOIN auth_user u ON u.id = o.user_id
ORDER BY o.created_at DESC;

-- Products per category (LEFT JOIN + GROUP BY)
SELECT c.name, COUNT(p.id) AS products
FROM djangoapp_category c LEFT JOIN djangoapp_product p ON p.category_id = c.id
GROUP BY c.name;

-- Payments by method and status
SELECT method, status, COUNT(*) AS payments, SUM(amount) AS total
FROM djangoapp_payment GROUP BY method, status;

-- Best-selling products
SELECT product_name, SUM(quantity) AS units_sold
FROM djangoapp_orderitem GROUP BY product_name ORDER BY units_sold DESC;
```

## Administration (Django admin at /admin/)
* Open `http://127.0.0.1:8000/admin/` – Admins also get an **Administration** link in the site navbar.
* **Products**: all products with category, price, stock and availability; price and stock are editable in the list; search and filter by category.
* **Categories, Orders, Payments, Feedback**: registered with list columns and filters; each order shows its items inline (read-only).
* **Users**: each user's role can be changed inline (on the "Add user" page the profile is created automatically as Customer; set the role after saving). Giving someone the Admin role gives them access to `/admin/`; changing them back removes it.
* Managers and Customers cannot open `/admin/`.

## Where things are
| File | What |
|------|------|
| `models.py` | `Profile` (auto-created by a signal), `Category`, `Product`, `Document`, `Order`, `OrderItem`, `OrderStatusHistory`, `Feedback`, `Payment` |
| `cart.py` | `Cart` class – session-based cart |
| `forms.py` | `SignupForm`, `ProductForm`, `RoleForm`, `CheckoutForm`, `FeedbackForm`, `DocumentForm` |
| `decorators.py` | `role_required`, `get_role` |
| `views.py` | signup / login / logout, product CRUD, role management, cart, checkout, orders, feedback |
| `context_processors.py` | exposes `user_role`, `is_admin`, `can_manage_products`, `cart_count` to templates |
| `static/zepto/script.js` | search, feedback validation, fetch-based cart and live order tracking |
| `management/commands/` | `seed_demo`, `crud_demo`, `make_admin` |
| `migrations/` | schema history, including the data migrations that load products and categories |
| `tests.py` | auth, RBAC, product CRUD, files, cart (session), checkout, payment and order-access tests |

## ORM CRUD cheat sheet (Product)
```python
dairy = Category.objects.get(name='Dairy Products')
Product.objects.create(name='Milk', category=dairy, price=60, stock=50)           # Create
Product.objects.all(); .get(pk=1); .filter(price__gt=50); .exclude(...); .order_by('-price')  # Read
Product.objects.filter(category__name='Fruits')                                   # Read across a foreign key
p.price = 65; p.save();  Product.objects.filter(category__name='Snacks').update(stock=100)  # Update
p.delete();  Product.objects.filter(stock=0).delete()                             # Delete
```

## File uploading & downloading
* **Product image** – Add/Edit Product has an image field (form uses `enctype="multipart/form-data"`, view passes `request.FILES`). Saved in `media/products/`, shown on the list and detail pages.
* **Documents** (`/documents/`) – Admin/Manager upload (pdf, txt, csv, xlsx, docx, png, jpg; max 5 MB, checked in `DocumentForm`). Files are saved in `private_media/` (outside `MEDIA_ROOT`, no public URL) and downloaded through `document_download`, which checks login and streams the file with `FileResponse(as_attachment=True)`. Admin can delete (file removed from disk too).
* **CSV export** – `/products/export/` downloads the product list as `zepto_products.csv`.
* Limits live in `settings.py`: `MAX_UPLOAD_SIZE`, `ALLOWED_DOCUMENT_EXTENSIONS`, `MEDIA_ROOT`, `PRIVATE_MEDIA_ROOT`.
* **Profile picture** – stored in media/profiles/ (public, like product images). The form accepts only real JPG, PNG or WEBP images (checked with Pillow), up to 5 MB. Replacing or removing a picture also deletes the old file from disk.

## Known limitations
* No real payment gateway – payments are recorded and simulated.
* Order tracking uses polling every 10 seconds, not real-time push.
* The cart lives in the session, so it is lost when the session expires.
* Data from before the move to MySQL stayed in the old SQLite file and was not migrated.

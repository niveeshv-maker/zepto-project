from django.db import migrations

STARTER_PRODUCTS = [
    # name, category, price, unit, stock
    ('Milk', 'Dairy Products', 60, '', 50),
    ('Curd', 'Dairy Products', 35, '', 40),
    ('Paneer', 'Dairy Products', 90, '', 20),
    ('Apple', 'Fruits', 120, 'kg', 25),
    ('Banana', 'Fruits', 40, 'dozen', 30),
    ('Tomato', 'Vegetables', 30, 'kg', 60),
    ('Potato', 'Vegetables', 25, 'kg', 80),
    ('Bread', 'Snacks', 45, '', 8),
    ('Chips', 'Snacks', 20, '', 0),
    ('Orange Juice', 'Beverages', 95, 'litre', 15),
]


def seed_products(apps, schema_editor):
    Product = apps.get_model('djangoapp', 'Product')
    for name, category, price, unit, stock in STARTER_PRODUCTS:
        Product.objects.get_or_create(
            name=name,
            defaults={'category': category, 'price': price, 'unit': unit, 'stock': stock},
        )


class Migration(migrations.Migration):

    dependencies = [
        ('djangoapp', '0002_backfill_profiles'),
    ]

    operations = [
        migrations.RunPython(seed_products, migrations.RunPython.noop),
    ]

from django.core.management.base import BaseCommand
from django.db.models import Avg, Count, Q

from djangoapp.models import Category, Product


class Command(BaseCommand):
    help = 'Walks through Create / Read / Update / Delete on Product using the Django ORM.'

    def handle(self, *args, **options):
        out = self.stdout.write
        cats = {c.name: c for c in Category.objects.all()}

        out('--- CREATE ---')
        p1 = Product.objects.create(name='Banana', category=cats['Fruits'], price=40, unit='dozen', stock=30)
        p2 = Product(name='Orange Juice', category=cats['Beverages'], price=95, stock=5)
        p2.save()
        Product.objects.bulk_create([
            Product(name='Carrot', category=cats['Vegetables'], price=50, unit='kg', stock=40),
            Product(name='Chips', category=cats['Snacks'], price=20, stock=0),
        ])
        out(f'Created: {p1}, {p2}, Carrot, Chips')

        out('--- READ ---')
        out(f'All products      : {list(Product.objects.values_list("name", flat=True))}')
        out(f'get(pk)           : {Product.objects.get(pk=p1.pk)}')
        out(f'filter(Fruits)    : {list(Product.objects.filter(category__name="Fruits"))}')
        out(f'price > 50        : {list(Product.objects.filter(price__gt=50))}')
        out(f'exclude(Snacks)   : {Product.objects.exclude(category__name="Snacks").count()} items')
        out(f'Q (veg OR stock=0): {list(Product.objects.filter(Q(category__name="Vegetables") | Q(stock=0)))}')
        out(f'order_by(-price)  : {[p.name for p in Product.objects.order_by("-price")[:3]]}')
        out(f'first()/exists()  : {Product.objects.first()} / {Product.objects.filter(name="Nope").exists()}')
        out(f'aggregate avg     : {Product.objects.aggregate(avg=Avg("price"))}')
        out(f'count per category: {list(Product.objects.values("category__name").annotate(n=Count("id")))}')

        out('--- UPDATE ---')
        p1.price = 45
        p1.save()                                              # update one object
        n = Product.objects.filter(category__name='Snacks').update(stock=100)   # bulk update
        out(f'Banana price now {Product.objects.get(pk=p1.pk).price}; restocked {n} snack item(s)')

        out('--- DELETE ---')
        p2.delete()                                            # delete one object
        deleted, _ = Product.objects.filter(name__in=['Banana', 'Carrot', 'Chips']).delete()
        out(f'Deleted Orange Juice + {deleted} demo rows; {Product.objects.count()} products remain')

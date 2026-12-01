from decimal import Decimal

from .models import Product


class Cart:
    """Cart stored in request.session as {"<product_id>": quantity}."""
    KEY = 'cart'

    def __init__(self, request):
        self.session = request.session
        self.data = self.session.get(self.KEY, {})

    def _save(self):
        self.session[self.KEY] = self.data
        self.session.modified = True

    def set(self, product, qty):
        key = str(product.pk)
        qty = min(qty, product.stock)          # never more than stock
        if qty <= 0:
            self.data.pop(key, None)
        else:
            self.data[key] = qty
        self._save()
        return self.data.get(key, 0)

    def add(self, product, qty=1):
        return self.set(product, self.data.get(str(product.pk), 0) + qty)

    def clear(self):
        self.data = {}
        self._save()

    def items(self):
        products = Product.objects.in_bulk([int(k) for k in self.data])
        rows = []
        for key, qty in self.data.items():
            p = products.get(int(key))
            if p:
                rows.append({'product': p, 'quantity': qty, 'subtotal': p.price * qty})
        return rows

    def count(self):
        return sum(self.data.values())

    def total(self):
        return sum((r['subtotal'] for r in self.items()), Decimal('0'))
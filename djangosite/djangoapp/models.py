import os

from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver


class Profile(models.Model):
    """Extends the built-in User with a role used for Role Based Access Control."""

    ADMIN = 'admin'
    MANAGER = 'manager'
    CUSTOMER = 'customer'
    ROLE_CHOICES = [
        (ADMIN, 'Admin'),
        (MANAGER, 'Manager'),
        (CUSTOMER, 'Customer'),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='profile'
    )
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default=CUSTOMER)
    image = models.ImageField(upload_to='profiles/', blank=True)   
    def __str__(self):
        return f'{self.user.username} ({self.get_role_display()})'

    def save(self, *args, **kwargs):
        user = self.user
        should_be_admin = self.role == self.ADMIN
        if (user.is_staff, user.is_superuser) != (should_be_admin, should_be_admin):
            user.is_staff = user.is_superuser = should_be_admin
            user.save(update_fields=['is_staff', 'is_superuser'])
        super().save(*args, **kwargs)


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_profile(sender, instance, created, **kwargs):
    """Every new user automatically gets a Profile.
    Superusers (createsuperuser) start as Admin, everyone else as Customer."""
    if created:
        Profile.objects.create(
            user=instance,
            role=Profile.ADMIN if instance.is_superuser else Profile.CUSTOMER,
        )


class Product(models.Model):
    name = models.CharField(max_length=100)
    category = models.ForeignKey('Category', on_delete=models.PROTECT, related_name='products')
    price = models.DecimalField(max_digits=8, decimal_places=2)
    unit = models.CharField(max_length=10, blank=True, help_text='e.g. kg, litre (optional)')
    stock = models.PositiveIntegerField(default=0)
    description = models.TextField(blank=True)
    image = models.ImageField(upload_to='products/', blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name='products',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name

    @property
    def availability(self):
        if self.stock == 0:
            return 'Out of Stock'
        if self.stock <= 10:
            return 'Limited Stock'
        return 'In Stock'


def private_storage():
    """Storage outside MEDIA_ROOT, so files have no public URL."""
    return FileSystemStorage(location=settings.PRIVATE_MEDIA_ROOT)


class Document(models.Model):
    """A file uploaded by staff (price lists, invoices...). Downloaded via a protected view."""

    title = models.CharField(max_length=100)
    file = models.FileField(upload_to='documents/%Y/%m/', storage=private_storage)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name='documents',
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-uploaded_at']

    def __str__(self):
        return self.title

    @property
    def filename(self):
        return os.path.basename(self.file.name)

    @property
    def size_kb(self):
        try:
            return round(self.file.size / 1024, 1)
        except (OSError, ValueError):
            return None

    def delete(self, *args, **kwargs):
        # remove the file from disk too, not just the DB row
        storage, name = self.file.storage, self.file.name
        super().delete(*args, **kwargs)
        if name:
            storage.delete(name)

class Order(models.Model):
    PLACED, PACKED, OUT, DELIVERED, CANCELLED = (
        'placed', 'packed', 'out_for_delivery', 'delivered', 'cancelled')
    STATUS_CHOICES = [
        (PLACED, 'Order Placed'),
        (PACKED, 'Packed'),
        (OUT, 'Out for Delivery'),
        (DELIVERED, 'Delivered'),
        (CANCELLED, 'Cancelled'),
    ]
    FLOW = [PLACED, PACKED, OUT, DELIVERED]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='orders')
    full_name = models.CharField(max_length=100)
    phone = models.CharField(max_length=10)
    address = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=PLACED)
    total = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'Order #{self.pk} ({self.get_status_display()})'

    @property
    def timeline(self):
        """[(label, done), ...] used to draw the tracking bar."""
        if self.status == self.CANCELLED:
            return []
        labels = dict(self.STATUS_CHOICES)
        current = self.FLOW.index(self.status)
        return [(labels[s], i <= current) for i, s in enumerate(self.FLOW)]


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, null=True, on_delete=models.SET_NULL)
    product_name = models.CharField(max_length=100)          # snapshot, survives product deletion
    price = models.DecimalField(max_digits=8, decimal_places=2)  # price at purchase time
    quantity = models.PositiveIntegerField()

    @property
    def subtotal(self):
        return self.price * self.quantity


class OrderStatusHistory(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='history')
    status = models.CharField(max_length=20, choices=Order.STATUS_CHOICES)
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    changed_at = models.DateTimeField(auto_now_add=True)

class Feedback(models.Model):
    RATING_CHOICES = [
        (5, 'Excellent'),
        (4, 'Good'),
        (3, 'Average'),
        (2, 'Poor'),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                             on_delete=models.SET_NULL, related_name='feedbacks')
    name = models.CharField(max_length=100)
    email = models.EmailField()
    rating = models.PositiveSmallIntegerField(choices=RATING_CHOICES, default=5)
    comments = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.name} - {self.get_rating_display()}'

class Payment(models.Model):
    COD, UPI, CARD = 'cod', 'upi', 'card'
    METHOD_CHOICES = [
        (COD, 'Cash on Delivery'),
        (UPI, 'UPI'),
        (CARD, 'Card'),
    ]
    PENDING, PAID, FAILED = 'pending', 'paid', 'failed'
    STATUS_CHOICES = [
        (PENDING, 'Pending'),
        (PAID, 'Paid'),
        (FAILED, 'Failed'),
    ]

    order = models.OneToOneField(Order, on_delete=models.CASCADE, related_name='payment')
    method = models.CharField(max_length=10, choices=METHOD_CHOICES, default=COD)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=PENDING)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    paid_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'Payment for order #{self.order_id}: {self.get_status_display()}'

class Category(models.Model):
    name = models.CharField(max_length=50, unique=True)
    description = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ['name']
        verbose_name_plural = 'categories'

    def __str__(self):
        return self.name
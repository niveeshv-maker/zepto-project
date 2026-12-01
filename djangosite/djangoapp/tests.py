from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Category, Order, Product, Profile


def make_user(username, role):
    user = User.objects.create_user(username, f'{username}@x.com', 'Str0ng!pass99')
    user.profile.role = role
    user.profile.save()
    return user

def cat(name):
    """The categories are loaded by a migration, so they exist in the test database."""
    return Category.objects.get(name=name)

class AuthTests(TestCase):
    def test_signup_creates_customer_and_logs_in(self):
        r = self.client.post(reverse('signup'), {
            'username': 'newbie', 'email': 'n@x.com',
            'password1': 'Str0ng!pass99', 'password2': 'Str0ng!pass99'})
        self.assertRedirects(r, reverse('products'))
        self.assertEqual(User.objects.get(username='newbie').profile.role, Profile.CUSTOMER)
        self.assertIn('_auth_user_id', self.client.session)

    def test_signup_cannot_choose_role(self):
        self.client.post(reverse('signup'), {
            'username': 'sneaky', 'email': 's@x.com', 'role': 'admin',
            'password1': 'Str0ng!pass99', 'password2': 'Str0ng!pass99'})
        self.assertEqual(User.objects.get(username='sneaky').profile.role, Profile.CUSTOMER)

    def test_duplicate_email_rejected(self):
        make_user('a', Profile.CUSTOMER)
        r = self.client.post(reverse('signup'), {
            'username': 'b', 'email': 'a@x.com',
            'password1': 'Str0ng!pass99', 'password2': 'Str0ng!pass99'})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(User.objects.filter(username='b').exists())

    def test_login_and_logout(self):
        make_user('bob', Profile.CUSTOMER)
        self.assertEqual(self.client.post(reverse('login'), {'username': 'bob', 'password': 'wrong'}).status_code, 200)
        self.assertNotIn('_auth_user_id', self.client.session)
        self.client.post(reverse('login'), {'username': 'bob', 'password': 'Str0ng!pass99'})
        self.assertIn('_auth_user_id', self.client.session)
        self.client.post(reverse('logout'))
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_logout_requires_post(self):
        self.assertEqual(self.client.get(reverse('logout')).status_code, 405)

    def test_login_next_redirect_blocks_external(self):
        make_user('bob', Profile.CUSTOMER)
        r = self.client.post(reverse('login'), {
            'username': 'bob', 'password': 'Str0ng!pass99', 'next': '//evil.com'})
        self.assertRedirects(r, reverse('products'))


class RBACTests(TestCase):
    def setUp(self):
        self.admin = make_user('adm', Profile.ADMIN)
        self.manager = make_user('mgr', Profile.MANAGER)
        self.customer = make_user('cus', Profile.CUSTOMER)
        self.product = Product.objects.create(name='Milk', category=cat('Dairy Products'), price=60, stock=20)
        self.data = {'name': 'Egg', 'category': cat('Dairy Products').pk, 'price': '7', 'unit': '', 'stock': 100, 'description': ''}

    def test_anonymous_can_read_but_not_write(self):
        self.assertEqual(self.client.get(reverse('products')).status_code, 200)
        r = self.client.get(reverse('product_create'))
        self.assertEqual(r.status_code, 302)
        self.assertIn(reverse('login'), r.url)

    def test_customer_read_only(self):
        self.client.force_login(self.customer)
        self.assertEqual(self.client.get(reverse('products')).status_code, 200)
        self.assertEqual(self.client.get(reverse('product_create')).status_code, 403)
        self.assertEqual(self.client.post(reverse('product_create'), self.data).status_code, 403)
        self.assertEqual(self.client.get(reverse('product_update', args=[self.product.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse('product_delete', args=[self.product.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse('manage_users')).status_code, 403)
        self.assertTrue(Product.objects.filter(pk=self.product.pk).exists())

    def test_manager_create_update_but_not_delete(self):
        self.client.force_login(self.manager)
        self.client.post(reverse('product_create'), self.data)
        egg = Product.objects.get(name='Egg')
        self.assertEqual(egg.created_by, self.manager)
        self.data['price'] = '8'
        self.client.post(reverse('product_update', args=[egg.pk]), self.data)
        egg.refresh_from_db()
        self.assertEqual(str(egg.price), '8.00')
        self.assertEqual(self.client.post(reverse('product_delete', args=[egg.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse('manage_users')).status_code, 403)

    def test_admin_full_crud(self):
        self.client.force_login(self.admin)
        self.client.post(reverse('product_create'), self.data)
        egg = Product.objects.get(name='Egg')
        self.assertEqual(self.client.get(reverse('product_detail', args=[egg.pk])).status_code, 200)
        self.client.post(reverse('product_delete', args=[egg.pk]))
        self.assertFalse(Product.objects.filter(name='Egg').exists())

    def test_invalid_price_rejected(self):
        self.client.force_login(self.admin)
        self.data['price'] = '0'
        r = self.client.post(reverse('product_create'), self.data)
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Product.objects.filter(name='Egg').exists())

    def test_admin_changes_role_but_not_own(self):
        self.client.force_login(self.admin)
        self.client.post(reverse('change_role', args=[self.customer.pk]), {'role': 'manager'})
        self.customer.profile.refresh_from_db()
        self.assertEqual(self.customer.profile.role, Profile.MANAGER)
        self.client.post(reverse('change_role', args=[self.admin.pk]), {'role': 'customer'})
        self.admin.profile.refresh_from_db()
        self.assertEqual(self.admin.profile.role, Profile.ADMIN)

    def test_manager_cannot_change_roles(self):
        self.client.force_login(self.manager)
        r = self.client.post(reverse('change_role', args=[self.customer.pk]), {'role': 'admin'})
        self.assertEqual(r.status_code, 403)
        self.customer.profile.refresh_from_db()
        self.assertEqual(self.customer.profile.role, Profile.CUSTOMER)

    def test_superuser_treated_as_admin(self):
        su = User.objects.create_superuser('root', 'r@x.com', 'Str0ng!pass99')
        self.assertEqual(su.profile.role, Profile.ADMIN)

    def test_buttons_hidden_by_role(self):
        self.client.force_login(self.customer)
        self.assertNotContains(self.client.get(reverse('products')), 'Add Product')
        self.client.force_login(self.manager)
        page = self.client.get(reverse('products'))
        self.assertContains(page, 'Add Product')
        self.assertNotContains(page, '>Delete<')
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse('products')), '>Delete<')


class DjangoAdminTests(TestCase):
    def test_admin_role_grants_admin_site_access(self):
        user = make_user('boss', Profile.ADMIN)
        user.refresh_from_db()
        self.assertTrue(user.is_staff and user.is_superuser)
        self.client.force_login(user)
        self.assertEqual(self.client.get('/admin/').status_code, 200)
        self.assertEqual(self.client.get('/admin/djangoapp/product/').status_code, 200)

    def test_demoting_removes_admin_site_access(self):
        user = make_user('boss', Profile.ADMIN)
        user.profile.role = Profile.CUSTOMER
        user.profile.save()
        user.refresh_from_db()
        self.assertFalse(user.is_staff or user.is_superuser)
        self.client.force_login(user)
        self.assertNotEqual(self.client.get('/admin/').status_code, 200)

    def test_manager_and_customer_cannot_open_admin(self):
        for role in (Profile.MANAGER, Profile.CUSTOMER):
            self.client.force_login(make_user(f'u_{role}', role))
            self.assertEqual(self.client.get('/admin/').status_code, 302)

    def test_make_admin_command(self):
        from django.core.management import call_command
        from django.core.management.base import CommandError
        user = make_user('niveesh', Profile.CUSTOMER)
        call_command('make_admin', 'niveesh')
        user.refresh_from_db()
        self.assertEqual(user.profile.role, Profile.ADMIN)
        self.assertTrue(user.is_staff and user.is_superuser)
        with self.assertRaises(CommandError):
            call_command('make_admin', 'nobody')


# ---------------------------------------------------------------- file upload / download
import io
import os
import shutil
import tempfile

from django.core.files.storage import FileSystemStorage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings

from .models import Document


def tiny_png(name='p.png'):
    from PIL import Image
    buf = io.BytesIO()
    Image.new('RGB', (2, 2), 'green').save(buf, 'PNG')
    return SimpleUploadedFile(name, buf.getvalue(), content_type='image/png')


class FileTests(TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.media = override_settings(MEDIA_ROOT=self.tmp + '/media')
        self.media.enable()
        # the Document storage is chosen at import time, so point it at a temp dir
        self.field = Document._meta.get_field('file')
        self._old_storage = self.field.storage
        self.field.storage = FileSystemStorage(location=self.tmp + '/private')
        self.admin = make_user('adm', Profile.ADMIN)
        self.manager = make_user('mgr', Profile.MANAGER)
        self.customer = make_user('cus', Profile.CUSTOMER)

    def tearDown(self):
        self.field.storage = self._old_storage
        self.media.disable()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def upload(self, name='prices.txt', content=b'milk,60', title='Price list'):
        return self.client.post(reverse('document_upload'), {
            'title': title, 'file': SimpleUploadedFile(name, content)})

    # --- documents
    def test_manager_can_upload_and_file_is_saved(self):
        self.client.force_login(self.manager)
        r = self.upload()
        self.assertRedirects(r, reverse('documents'))
        doc = Document.objects.get()
        self.assertEqual(doc.uploaded_by, self.manager)
        self.assertTrue(doc.file.storage.exists(doc.file.name))

    def test_customer_and_anonymous_cannot_upload(self):
        self.assertEqual(self.client.get(reverse('document_upload')).status_code, 302)
        self.client.force_login(self.customer)
        self.assertEqual(self.upload().status_code, 403)
        self.assertEqual(Document.objects.count(), 0)

    def test_bad_extension_rejected(self):
        self.client.force_login(self.manager)
        r = self.upload(name='virus.exe')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Document.objects.count(), 0)

    @override_settings(MAX_UPLOAD_SIZE=10)
    def test_oversize_rejected(self):
        self.client.force_login(self.manager)
        r = self.upload(content=b'x' * 11)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Document.objects.count(), 0)

    def test_download_requires_login_and_returns_content(self):
        self.client.force_login(self.manager)
        self.upload(content=b'milk,60')
        doc = Document.objects.get()
        self.client.logout()
        r = self.client.get(reverse('document_download', args=[doc.pk]))
        self.assertEqual(r.status_code, 302)               # anonymous -> login
        self.client.force_login(self.customer)             # any logged-in user may download
        r = self.client.get(reverse('document_download', args=[doc.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertIn('attachment', r['Content-Disposition'])
        self.assertEqual(b''.join(r.streaming_content), b'milk,60')

    def test_missing_file_is_404_not_500(self):
        self.client.force_login(self.manager)
        self.upload()
        doc = Document.objects.get()
        doc.file.storage.delete(doc.file.name)
        self.client.force_login(self.customer)
        self.assertEqual(self.client.get(reverse('document_download', args=[doc.pk])).status_code, 404)

    def test_only_admin_deletes_and_file_removed_from_disk(self):
        self.client.force_login(self.manager)
        self.upload()
        doc = Document.objects.get()
        name, storage = doc.file.name, doc.file.storage
        self.assertEqual(self.client.post(reverse('document_delete', args=[doc.pk])).status_code, 403)
        self.client.force_login(self.admin)
        self.client.post(reverse('document_delete', args=[doc.pk]))
        self.assertFalse(Document.objects.exists())
        self.assertFalse(storage.exists(name))

    # --- product image + csv
    def test_manager_uploads_product_image(self):
        self.client.force_login(self.manager)
        self.client.post(reverse('product_create'), {
            'name': 'Egg', 'category': cat('Dairy Products').pk, 'price': '7', 'unit': '',
            'stock': 10, 'description': '', 'image': tiny_png()})
        egg = Product.objects.get(name='Egg')
        self.assertTrue(egg.image)
        self.assertContains(self.client.get(reverse('product_detail', args=[egg.pk])), egg.image.url)

    def test_non_image_rejected_as_product_image(self):
        self.client.force_login(self.manager)
        r = self.client.post(reverse('product_create'), {
            'name': 'Egg', 'category': cat('Dairy Products').pk, 'price': '7', 'unit': '', 'stock': 10,
            'description': '', 'image': SimpleUploadedFile('x.png', b'not an image')})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Product.objects.filter(name='Egg').exists())

    def test_products_csv_download(self):
        Product.objects.create(name='Milk', category=cat('Dairy Products'), price=60, stock=20)
        r = self.client.get(reverse('products_export_csv'))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r['Content-Type'], 'text/csv')
        self.assertIn('attachment', r['Content-Disposition'])
        body = r.content.decode()
        self.assertIn('Name,Category,Price,Unit,Stock,Availability', body)
        self.assertIn('Milk,Dairy Products,60', body)


class ShopTests(TestCase):
    def setUp(self):
        self.customer = make_user('shopper', Profile.CUSTOMER)
        self.other = make_user('other', Profile.CUSTOMER)
        self.manager = make_user('mgr', Profile.MANAGER)
        self.product = Product.objects.create(name='Test Rice', category=cat('Snacks'), price=50, stock=5)
        self.details = {'full_name': 'A B', 'phone': '9876543210',
                        'address': '12 MG Road, Bengaluru', 'payment_method': 'cod'}

    def place_order(self, qty=2):
        """Log in as the customer, put `qty` items in the cart and check out."""
        self.client.login(username='shopper', password='Str0ng!pass99')
        self.client.post(reverse('cart_update', args=[self.product.pk]), {'quantity': qty})
        return self.client.post(reverse('checkout'), self.details)

    def test_add_to_cart_uses_session(self):
        r = self.client.post(reverse('cart_add', args=[self.product.pk]))
        self.assertEqual(r.json()['cart_count'], 1)
        self.assertEqual(self.client.session['cart'], {str(self.product.pk): 1})

    def test_cart_quantity_capped_at_stock(self):
        r = self.client.post(reverse('cart_update', args=[self.product.pk]), {'quantity': 99})
        self.assertEqual(r.json()['quantity'], 5)

    def test_checkout_requires_login(self):
        r = self.client.get(reverse('checkout'))
        self.assertEqual(r.status_code, 302)

    def test_checkout_creates_order_and_reduces_stock(self):
        r = self.place_order(qty=2)
        order = Order.objects.get()
        self.assertRedirects(r, reverse('order_detail', args=[order.pk]))
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 3)
        self.assertEqual(order.total, 100)
        self.assertEqual(order.history.count(), 1)

    def test_customer_cannot_see_another_customers_order(self):
        self.place_order()
        order = Order.objects.get()
        self.client.logout()
        self.client.login(username='other', password='Str0ng!pass99')
        r = self.client.get(reverse('order_detail', args=[order.pk]))
        self.assertEqual(r.status_code, 403)

    def test_manager_can_update_status(self):
        self.place_order()
        order = Order.objects.get()
        self.client.logout()
        self.client.login(username='mgr', password='Str0ng!pass99')
        self.client.post(reverse('order_update_status', args=[order.pk]), {'status': 'packed'})
        order.refresh_from_db()
        self.assertEqual(order.status, 'packed')
        self.assertEqual(order.history.count(), 2)

    def test_customer_cannot_update_status(self):
        self.place_order()
        order = Order.objects.get()
        r = self.client.post(reverse('order_update_status', args=[order.pk]), {'status': 'delivered'})
        self.assertEqual(r.status_code, 403)
        order.refresh_from_db()
        self.assertEqual(order.status, 'placed')

    def test_upi_payment_is_marked_paid(self):
        self.client.login(username='shopper', password='Str0ng!pass99')
        self.client.post(reverse('cart_update', args=[self.product.pk]), {'quantity': 1})
        self.client.post(reverse('checkout'), {**self.details, 'payment_method': 'upi'})
        order = Order.objects.get()
        self.assertEqual(order.payment.method, 'upi')
        self.assertEqual(order.payment.status, 'paid')

    def test_cod_payment_pending_until_delivered(self):
        self.place_order(qty=1)
        order = Order.objects.get()
        self.assertEqual(order.payment.status, 'pending')
        self.client.logout()
        self.client.login(username='mgr', password='Str0ng!pass99')
        self.client.post(reverse('order_update_status', args=[order.pk]), {'status': 'delivered'})
        order.payment.refresh_from_db()
        self.assertEqual(order.payment.status, 'paid')

    def test_cancel_restores_stock(self):
        self.place_order(qty=2)
        order = Order.objects.get()
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 3)
        self.client.logout()
        self.client.login(username='mgr', password='Str0ng!pass99')
        self.client.post(reverse('order_update_status', args=[order.pk]), {'status': 'cancelled'})
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 5)
        order.payment.refresh_from_db()
        self.assertEqual(order.payment.status, 'failed')

class ProfileImageTests(TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.media = override_settings(MEDIA_ROOT=self.tmp)     # pictures go to a temp folder
        self.media.enable()
        self.admin = make_user('adm', Profile.ADMIN)
        self.manager = make_user('mgr', Profile.MANAGER)
        self.customer = make_user('cus', Profile.CUSTOMER)

    def tearDown(self):
        self.media.disable()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def upload(self, file, **extra):
        return self.client.post(reverse('profile'), {'image': file, **extra})

    def test_profile_page_needs_login(self):
        r = self.client.get(reverse('profile'))
        self.assertEqual(r.status_code, 302)
        self.assertIn('/login/', r['Location'])

    def test_user_can_upload_picture(self):
        self.client.force_login(self.customer)
        r = self.upload(tiny_png('me.png'))
        self.assertRedirects(r, reverse('profile'))
        self.customer.profile.refresh_from_db()
        self.assertTrue(self.customer.profile.image)
        self.assertTrue(os.path.exists(self.customer.profile.image.path))

    def test_replacing_picture_deletes_old_file(self):
        self.client.force_login(self.customer)
        self.upload(tiny_png('first.png'))
        self.customer.profile.refresh_from_db()
        old_path = self.customer.profile.image.path
        self.upload(tiny_png('second.png'))
        self.customer.profile.refresh_from_db()
        self.assertNotEqual(self.customer.profile.image.path, old_path)
        self.assertFalse(os.path.exists(old_path))
        self.assertTrue(os.path.exists(self.customer.profile.image.path))

    def test_bad_pictures_are_rejected(self):
        from PIL import Image
        self.client.force_login(self.customer)
        self.upload(SimpleUploadedFile('fake.png', b'not an image'))          # not an image at all
        buf = io.BytesIO()
        Image.new('RGB', (2, 2)).save(buf, 'GIF')
        self.upload(SimpleUploadedFile('a.gif', buf.getvalue(), content_type='image/gif'))  # wrong format
        self.customer.profile.refresh_from_db()
        self.assertFalse(self.customer.profile.image)

    @override_settings(MAX_UPLOAD_SIZE=10)
    def test_oversize_picture_is_rejected(self):
        self.client.force_login(self.customer)
        self.upload(tiny_png('big.png'))
        self.customer.profile.refresh_from_db()
        self.assertFalse(self.customer.profile.image)

    def test_user_can_remove_own_picture(self):
        self.client.force_login(self.customer)
        self.upload(tiny_png())
        self.customer.profile.refresh_from_db()
        path = self.customer.profile.image.path
        r = self.client.post(reverse('profile_image_remove'))
        self.assertRedirects(r, reverse('profile'))
        self.customer.profile.refresh_from_db()
        self.assertFalse(self.customer.profile.image)
        self.assertFalse(os.path.exists(path))

    def test_remove_requires_post(self):
        self.client.force_login(self.customer)
        self.assertEqual(self.client.get(reverse('profile_image_remove')).status_code, 405)

    def test_only_admin_can_remove_another_users_picture(self):
        self.client.force_login(self.customer)
        self.upload(tiny_png())
        url = reverse('admin_remove_profile_image', args=[self.customer.pk])
        self.client.force_login(self.manager)
        self.assertEqual(self.client.post(url).status_code, 403)
        self.customer.profile.refresh_from_db()
        self.assertTrue(self.customer.profile.image)              # a manager changed nothing
        self.client.force_login(self.admin)
        self.client.post(url)
        self.customer.profile.refresh_from_db()
        self.assertFalse(self.customer.profile.image)

    def test_profile_form_cannot_change_role(self):
        self.client.force_login(self.customer)
        self.upload(tiny_png(), role='admin')                      # a sneaky extra field
        self.customer.profile.refresh_from_db()
        self.assertEqual(self.customer.profile.role, Profile.CUSTOMER)
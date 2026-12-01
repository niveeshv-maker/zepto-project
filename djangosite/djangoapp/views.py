import csv
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login, logout
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import F
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from django.utils import timezone

from .cart import Cart
from .decorators import get_role, role_required
from .forms import (CheckoutForm, DocumentForm, FeedbackForm, ProductForm, ProfileImageForm,
                    RoleForm, SignupForm)
from .models import Category, Document, Order, OrderItem, OrderStatusHistory, Payment, Product, Profile

ADMIN, MANAGER = Profile.ADMIN, Profile.MANAGER


# ---------------------------------------------------------------- public pages
def home(request):
    return render(request, 'zepto/index.html')


def feedback(request):
    """Saves feedback into the Feedback table. Logged-in users get their details pre-filled."""
    initial = {}
    if request.user.is_authenticated:
        initial = {
            'name': request.user.get_full_name() or request.user.username,
            'email': request.user.email,
        }
    form = FeedbackForm(request.POST or None, initial=initial)
    if request.method == 'POST' and form.is_valid():
        entry = form.save(commit=False)
        if request.user.is_authenticated:
            entry.user = request.user
        entry.save()
        messages.success(request, 'Thank you for your feedback!')
        return redirect('feedback')
    return render(request, 'zepto/feedback.html', {'form': form})


# ---------------------------------------------------------------- authentication
def signup_view(request):
    if request.user.is_authenticated:
        return redirect('home')
    form = SignupForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()                      # CREATE (User) -> signal creates Profile
        login(request, user)
        messages.success(request, f'Welcome, {user.username}! Your account was created.')
        return redirect('products')
    return render(request, 'registration/signup.html', {'form': form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect('home')
    form = AuthenticationForm(request, data=request.POST or None)
    if request.method == 'POST' and form.is_valid():
        login(request, form.get_user())
        messages.success(request, f'Logged in as {form.get_user().username}.')
        next_url = request.POST.get('next') or request.GET.get('next')
        # only follow same-site redirects
        if next_url and next_url.startswith('/') and not next_url.startswith('//'):
            return redirect(next_url)
        return redirect('products')
    return render(request, 'registration/login.html',
                  {'form': form, 'next': request.GET.get('next', '')})


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, 'You have been logged out.')
    return redirect('login')


# ---------------------------------------------------------------- products: CRUD via ORM
def products(request):
    """READ (list): everyone, including anonymous visitors, can browse.
    The last category browsed is remembered in a cookie."""
    names = list(Category.objects.values_list('name', flat=True))
    category = request.GET.get('category')
    items = Product.objects.select_related('category')
    if category in names:
        items = items.filter(category__name=category)
    else:
        category = None
    last = request.COOKIES.get('last_category')
    response = render(request, 'zepto/products.html', {
        'products': items,
        'categories': names,
        'selected_category': category,
        'last_category': last if (not category and last in names) else None,
    })
    if category:
        response.set_cookie('last_category', category, max_age=60 * 60 * 24 * 30)  # 30 days
    return response


def product_detail(request, pk):
    """READ (single object). Keeps a 'recently viewed' list in the session."""
    product = get_object_or_404(Product, pk=pk)
    viewed = [i for i in request.session.get('recently_viewed', []) if i != pk]
    ids = viewed[:4]                                   # other products, newest first
    request.session['recently_viewed'] = [pk] + ids
    found = Product.objects.in_bulk(ids)
    recent = [found[i] for i in ids if i in found]
    return render(request, 'zepto/product_detail.html',
                  {'product': product, 'recent_products': recent})


@role_required(ADMIN, MANAGER)
def product_create(request):
    """CREATE: Admin + Manager."""
    form = ProductForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        product = form.save(commit=False)
        product.created_by = request.user
        product.save()                          # INSERT
        messages.success(request, f'"{product.name}" added.')
        return redirect('products')
    return render(request, 'zepto/product_form.html', {'form': form, 'title': 'Add Product'})


@role_required(ADMIN, MANAGER)
def product_update(request, pk):
    """UPDATE: Admin + Manager."""
    product = get_object_or_404(Product, pk=pk)
    form = ProductForm(request.POST or None, request.FILES or None, instance=product)
    if request.method == 'POST' and form.is_valid():
        form.save()                             # UPDATE
        messages.success(request, f'"{product.name}" updated.')
        return redirect('products')
    return render(request, 'zepto/product_form.html',
                  {'form': form, 'title': f'Edit {product.name}'})


@role_required(ADMIN)
def product_delete(request, pk):
    """DELETE: Admin only. GET shows a confirmation page, POST deletes."""
    product = get_object_or_404(Product, pk=pk)
    if request.method == 'POST':
        name = product.name
        product.delete()                        # DELETE
        messages.success(request, f'"{name}" deleted.')
        return redirect('products')
    return render(request, 'zepto/product_confirm_delete.html', {'product': product})


# ---------------------------------------------------------------- user/role management (Admin only)
@role_required(ADMIN)
def manage_users(request):
    users = User.objects.select_related('profile').order_by('username')
    return render(request, 'zepto/manage_users.html', {'users': users})


@role_required(ADMIN)
@require_POST
def change_role(request, user_id):
    target = get_object_or_404(User, pk=user_id)
    if target == request.user:
        messages.error(request, "You can't change your own role.")
        return redirect('manage_users')
    profile, _ = Profile.objects.get_or_create(user=target)
    form = RoleForm(request.POST, instance=profile)
    if form.is_valid():
        form.save()
        messages.success(request, f'{target.username} is now {target.profile.get_role_display()}.')
    else:
        messages.error(request, 'Invalid role.')
    return redirect('manage_users')


# ---------------------------------------------------------------- file download: products as CSV
def products_export_csv(request):
    """DOWNLOAD: everyone can export the product list as a CSV file."""
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="zepto_products.csv"'
    writer = csv.writer(response)
    writer.writerow(['Name', 'Category', 'Price', 'Unit', 'Stock', 'Availability'])
    for p in Product.objects.select_related('category'):
        writer.writerow([p.name, p.category, p.price, p.unit, p.stock, p.availability])
    return response


# ---------------------------------------------------------------- documents: upload / download / delete
@login_required
def documents(request):
    """List documents. Any logged-in user can see and download them."""
    return render(request, 'zepto/documents.html',
                  {'documents': Document.objects.select_related('uploaded_by')})


@role_required(ADMIN, MANAGER)
def document_upload(request):
    """UPLOAD: Admin + Manager. The form must be multipart and read request.FILES."""
    form = DocumentForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        doc = form.save(commit=False)
        doc.uploaded_by = request.user
        doc.save()
        messages.success(request, f'"{doc.title}" uploaded.')
        return redirect('documents')
    return render(request, 'zepto/document_form.html', {'form': form})


@login_required
def document_download(request, pk):
    """DOWNLOAD: files are private, so they are streamed through this view
    after the login check instead of being exposed at a public URL."""
    doc = get_object_or_404(Document, pk=pk)
    try:
        fh = doc.file.open('rb')
    except FileNotFoundError:
        raise Http404('File is missing from the server.')
    return FileResponse(fh, as_attachment=True, filename=doc.filename)


@role_required(ADMIN)
def document_delete(request, pk):
    """DELETE: Admin only. GET shows a confirmation page, POST deletes."""
    doc = get_object_or_404(Document, pk=pk)
    if request.method == 'POST':
        title = doc.title
        doc.delete()
        messages.success(request, f'"{title}" deleted.')
        return redirect('documents')
    return render(request, 'zepto/document_confirm_delete.html', {'document': doc})


# ---------------------------------------------------------------- cart (session + fetch/AJAX)
def _cart_json(cart, product=None):
    data = {'ok': True, 'cart_count': cart.count(), 'cart_total': f'{cart.total():.2f}'}
    if product is not None:
        qty = cart.data.get(str(product.pk), 0)
        data.update(quantity=qty, line_total=f'{product.price * qty:.2f}')
    return data


def cart_view(request):
    cart = Cart(request)
    return render(request, 'zepto/cart.html', {'rows': cart.items(), 'total': cart.total()})


@require_POST
def cart_add(request, pk):
    product = get_object_or_404(Product, pk=pk)
    if product.stock == 0:
        return JsonResponse({'ok': False, 'message': f'{product.name} is out of stock.'}, status=400)
    cart = Cart(request)
    cart.add(product)
    data = _cart_json(cart, product)
    data['message'] = f'{product.name} added to cart.'
    return JsonResponse(data)


@require_POST
def cart_update(request, pk):
    """Set quantity; quantity 0 removes the item."""
    product = get_object_or_404(Product, pk=pk)
    try:
        qty = int(request.POST.get('quantity', 1))
    except ValueError:
        return JsonResponse({'ok': False, 'message': 'Invalid quantity.'}, status=400)
    cart = Cart(request)
    cart.set(product, qty)
    return JsonResponse(_cart_json(cart, product))

# ---------------------------------------------------------------- checkout + orders
@login_required
def checkout(request):
    cart = Cart(request)
    rows = cart.items()
    if not rows:
        messages.info(request, 'Your cart is empty.')
        return redirect('products')
    form = CheckoutForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        try:
            with transaction.atomic():              # all-or-nothing
                order = form.save(commit=False)
                order.user = request.user
                order.save()
                total = Decimal('0')
                for r in rows:
                    product = Product.objects.select_for_update().get(pk=r['product'].pk)
                    if product.stock < r['quantity']:
                        raise ValueError(f'Only {product.stock} of {product.name} left.')
                    product.stock -= r['quantity']
                    product.save(update_fields=['stock', 'updated_at'])
                    OrderItem.objects.create(
                        order=order, product=product, product_name=product.name,
                        price=product.price, quantity=r['quantity'])
                    total += product.price * r['quantity']
                order.total = total
                order.save(update_fields=['total'])
                method = form.cleaned_data['payment_method']
                paid_now = method != Payment.COD
                Payment.objects.create(
                    order=order,
                    method=method,
                    status=Payment.PAID if paid_now else Payment.PENDING,
                    amount=total,
                    paid_at=timezone.now() if paid_now else None,
                )
                OrderStatusHistory.objects.create(
                    order=order, status=order.status, changed_by=request.user)
        except ValueError as e:
            messages.error(request, str(e))
            return redirect('cart')
        cart.clear()
        messages.success(request, f'Order #{order.pk} placed!')
        return redirect('order_detail', pk=order.pk)
    return render(request, 'zepto/checkout.html', {'form': form, 'rows': rows, 'total': cart.total()})


def _order_for_user(request, pk):
    """Customers may only open their own orders; Admin/Manager can open any."""
    order = get_object_or_404(Order, pk=pk)
    if order.user_id != request.user.id and get_role(request.user) not in (ADMIN, MANAGER):
        raise PermissionDenied
    return order


@login_required
def my_orders(request):
    return render(request, 'zepto/my_orders.html',
                  {'orders': Order.objects.filter(user=request.user)})


@login_required
def order_detail(request, pk):
    order = _order_for_user(request, pk)
    return render(request, 'zepto/order_detail.html', {
        'order': order,
        'items': order.items.all(),
        'history': order.history.select_related('changed_by').order_by('changed_at'),
        'status_choices': Order.STATUS_CHOICES,
    })


@login_required
def order_status_api(request, pk):
    """Polled by fetch() on the order page for live tracking."""
    order = _order_for_user(request, pk)
    return JsonResponse({
        'label': order.get_status_display(),
        'steps': [{'label': l, 'done': d} for l, d in order.timeline],
        'final': order.status in (Order.DELIVERED, Order.CANCELLED),
    })


@role_required(ADMIN, MANAGER)
def manage_orders(request):
    orders = Order.objects.select_related('user')
    status = request.GET.get('status')
    if status in dict(Order.STATUS_CHOICES):
        orders = orders.filter(status=status)
    return render(request, 'zepto/manage_orders.html', {
        'orders': orders, 'status_choices': Order.STATUS_CHOICES, 'selected_status': status})


@role_required(ADMIN, MANAGER)
@require_POST
def order_update_status(request, pk):
    order = get_object_or_404(Order, pk=pk)
    new = request.POST.get('status')
    if order.status in (Order.DELIVERED, Order.CANCELLED):
        messages.error(request, 'This order is already closed.')
    elif new in dict(Order.STATUS_CHOICES) and new != order.status:
        order.status = new
        order.save(update_fields=['status'])
        OrderStatusHistory.objects.create(order=order, status=new, changed_by=request.user)
        if new == Order.DELIVERED:
            Payment.objects.filter(order=order, status=Payment.PENDING).update(
                status=Payment.PAID, paid_at=timezone.now())
        if new == Order.DELIVERED:
            Payment.objects.filter(order=order, status=Payment.PENDING).update(
                status=Payment.PAID, paid_at=timezone.now())
        elif new == Order.CANCELLED:
            Payment.objects.filter(order=order, status=Payment.PENDING).update(status=Payment.FAILED)
            for item in order.items.all():          # put the items back into stock
                if item.product_id:
                    Product.objects.filter(pk=item.product_id).update(stock=F('stock') + item.quantity)
        messages.success(request, f'Order #{order.pk} is now {order.get_status_display()}.')
    return redirect('order_detail', pk=pk)


# ---------------------------------------------------------------- profile picture
@login_required
def profile_view(request):
    """My Profile: see, upload or replace your own picture.
    The picture always belongs to request.user, so nobody can change someone else's."""
    profile = get_object_or_404(Profile, user=request.user)
    old_name = profile.image.name          # remember it BEFORE the form changes the instance
    form = ProfileImageForm(request.POST or None, request.FILES or None, instance=profile)
    if request.method == 'POST' and form.is_valid():
        form.save()                                              # saves the new file + updates the row
        if old_name and old_name != profile.image.name:
            profile.image.storage.delete(old_name)               # remove the replaced file from disk
        messages.success(request, 'Profile picture updated.')
        return redirect('profile')
    return render(request, 'zepto/profile.html', {'form': form, 'profile': profile})


@login_required
@require_POST
def profile_image_remove(request):
    """Remove your own picture: clear the column and delete the file."""
    profile = get_object_or_404(Profile, user=request.user)
    if profile.image:
        storage, name = profile.image.storage, profile.image.name
        profile.image = ''
        profile.save(update_fields=['image'])
        storage.delete(name)
        messages.success(request, 'Profile picture removed.')
    else:
        messages.info(request, 'You have no profile picture to remove.')
    return redirect('profile')

@role_required(ADMIN)
@require_POST
def admin_remove_profile_image(request, user_id):
    """Admin only: remove any user's profile picture (for example an inappropriate one)."""
    target = get_object_or_404(User, pk=user_id)
    profile = get_object_or_404(Profile, user=target)
    if profile.image:
        storage, name = profile.image.storage, profile.image.name
        profile.image = ''
        profile.save(update_fields=['image'])
        storage.delete(name)
        messages.success(request, f"{target.username}'s picture was removed.")
    else:
        messages.info(request, f'{target.username} has no picture.')
    return redirect('manage_users')
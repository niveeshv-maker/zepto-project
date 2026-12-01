from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import User

from .models import Category, Document, Feedback, Order, OrderItem, Payment, Product, Profile

admin.site.site_header = 'Zepto Administration'
admin.site.site_title = 'Zepto Admin'
admin.site.index_title = 'Manage products, users and roles'


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('name', 'category', 'price', 'unit', 'stock', 'availability', 'created_by', 'updated_at')
    list_editable = ('price', 'stock')          # edit straight from the list page
    list_filter = ('category',)
    search_fields = ('name', 'description')
    ordering = ('name',)
    readonly_fields = ('created_by', 'created_at', 'updated_at')

    def save_model(self, request, obj, form, change):
        if not change and not obj.created_by:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ('title', 'file', 'uploaded_by', 'uploaded_at')
    readonly_fields = ('uploaded_by', 'uploaded_at')

    def save_model(self, request, obj, form, change):
        if not change and not obj.uploaded_by:
            obj.uploaded_by = request.user
        super().save_model(request, obj, form, change)


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'role')
    list_filter = ('role',)
    search_fields = ('user__username', 'user__email')


class ProfileInline(admin.StackedInline):
    model = Profile
    can_delete = False


class UserAdmin(BaseUserAdmin):
    """Users page shows each user's role and lets an admin change it inline."""
    inlines = [ProfileInline]
    list_display = ('username', 'email', 'get_role', 'is_staff', 'is_superuser')
    list_select_related = ('profile',)

    def get_inline_instances(self, request, obj=None):
        # On the "Add user" page the signal creates the Profile itself,
        # so hide the inline there to avoid creating a second one.
        if obj is None:
            return []
        return super().get_inline_instances(request, obj)
    
    @admin.display(description='Role')
    def get_role(self, obj):
        return obj.profile.get_role_display() if hasattr(obj, 'profile') else '-'


admin.site.unregister(User)
admin.site.register(User, UserAdmin)

class OrderItemInline(admin.TabularInline):
    """Shows an order's items inside the order page (read-only)."""
    model = OrderItem
    extra = 0
    can_delete = False
    readonly_fields = ('product', 'product_name', 'price', 'quantity')

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'status', 'total', 'created_at')
    list_filter = ('status',)
    search_fields = ('user__username', 'full_name', 'phone')
    inlines = [OrderItemInline]

@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    list_display = ('name', 'email', 'rating', 'user', 'created_at')
    list_filter = ('rating',)
    search_fields = ('name', 'email', 'comments')

@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('order', 'method', 'status', 'amount', 'paid_at')
    list_filter = ('method', 'status')

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'description')
    search_fields = ('name',)
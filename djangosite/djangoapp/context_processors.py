from .cart import Cart
from .decorators import get_role
from .models import Profile


def role(request):
    """Makes `user_role`, `is_admin`, `can_manage_products` available in every template."""
    r = get_role(request.user)
    return {
        'user_role': r,
        'is_admin': r == Profile.ADMIN,
        'can_manage_products': r in (Profile.ADMIN, Profile.MANAGER),
    }

def cart(request):
    """Cart item count for the navbar badge on every page."""
    return {'cart_count': Cart(request).count()}
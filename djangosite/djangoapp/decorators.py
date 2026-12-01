from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied

from .models import Profile


def get_role(user):
    """Return the user's role string, or None for anonymous users."""
    if not user.is_authenticated:
        return None
    if user.is_superuser:
        return Profile.ADMIN
    profile = getattr(user, 'profile', None)
    return profile.role if profile else Profile.CUSTOMER


def role_required(*allowed_roles):
    """Allow only logged-in users whose role is in `allowed_roles`.
    Anonymous -> redirected to login.  Wrong role -> 403 Forbidden."""

    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path())
            if get_role(request.user) not in allowed_roles:
                raise PermissionDenied
            return view_func(request, *args, **kwargs)

        return wrapper

    return decorator

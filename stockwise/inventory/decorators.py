from functools import wraps

from django.contrib import messages
from django.contrib.auth.views import redirect_to_login
from django.shortcuts import redirect


def _role_required(check, denied_message):
    """Build a decorator that requires login plus a role check."""
    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            # Not signed in: send to the login page
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path())
            # Signed in but not allowed: show a message
            if not check(request.user):
                messages.error(request, denied_message)
                return redirect('dashboard')
            return view_func(request, *args, **kwargs)
        return wrapper
    return decorator


# Staff and admins: add and edit
staff_required = _role_required(
    lambda user: user.is_staff,
    'You need staff access to do that.',
)

# Admins only: delete
admin_required = _role_required(
    lambda user: user.is_superuser,
    'Only admins can do that.',
)
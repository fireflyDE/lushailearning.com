from django.contrib.auth.decorators import user_passes_test
from django.http import HttpResponseForbidden
from functools import wraps

def instructor_required(view_func):
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if request.user.is_authenticated and (request.user.is_instructor() or request.user.is_admin()):
            return view_func(request, *args, **kwargs)
        return HttpResponseForbidden("You must be an instructor to access this page.")
    return _wrapped_view

def admin_required(view_func):
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        if request.user.is_authenticated and request.user.is_admin():
            return view_func(request, *args, **kwargs)
        return HttpResponseForbidden("You must be an admin to access this page.")
    return _wrapped_view
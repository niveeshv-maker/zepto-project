from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('djangoapp.urls')),
]

# Serve product images while developing (DEBUG only; use a web server in production).
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

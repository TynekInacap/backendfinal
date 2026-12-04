"""Rutas principales del proyecto.

- /admin/  -> administrador de Django
- /        -> aplicación soporte (vista pública, CRUD web y API REST en /api/)
"""
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('soporte.urls')),
]

handler404 = 'soporte.views.error_404'

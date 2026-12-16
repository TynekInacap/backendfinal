"""Rutas principales del proyecto.

- /admin/    -> administrador de Django
- /swagger/  -> documentación interactiva de la API (Swagger UI, drf-yasg)
- /redoc/    -> documentación de referencia de la API (ReDoc, drf-yasg)
- /swagger.json, /swagger.yaml -> especificación OpenAPI generada automáticamente
- /          -> aplicación soporte (vista pública, CRUD web, grupos y API REST en /api/)
"""
from django.contrib import admin
from django.contrib.auth.decorators import login_required
from django.urls import include, path, re_path
from drf_yasg import openapi
from drf_yasg.views import get_schema_view
from rest_framework import permissions

schema_view = get_schema_view(
    openapi.Info(
        title='API Mesa de Ayuda - Sistema de Tickets de Soporte',
        default_version='v1',
        description=(
            'API REST del Proyecto 14 (Programación Backend - INACAP 2026).\n\n'
            'Permite gestionar tickets de soporte, sus categorías, comentarios y el historial '
            'de cambios de estado.\n\n'
            '**Autenticación:** la API usa la sesión de Django (SessionAuthentication). '
            'Inicia sesión con el botón *Django Login* y luego usa *Try it out*.\n\n'
            '**Autorización:** cada operación exige el permiso CRUD del modelo '
            '(`view_`, `add_`, `change_`, `delete_`), heredado de los grupos '
            '`administrador`, `tecnico` y `usuario`.'
        ),
        contact=openapi.Contact(name='Mesa de Ayuda'),
        license=openapi.License(name='Uso académico'),
    ),
    # El esquema lista todos los endpoints; ejecutar cada uno sigue exigiendo sesión y permisos.
    public=True,
    permission_classes=[permissions.IsAuthenticated],
)

urlpatterns = [
    path('admin/', admin.site.urls),

    # Documentación OpenAPI (drf-yasg). Requiere sesión iniciada: sin ella redirige al login.
    re_path(r'^swagger(?P<format>\.json|\.yaml)$',
            login_required(schema_view.without_ui(cache_timeout=0)), name='schema-json'),
    path('swagger/', login_required(schema_view.with_ui('swagger', cache_timeout=0)), name='schema-swagger-ui'),
    path('redoc/', login_required(schema_view.with_ui('redoc', cache_timeout=0)), name='schema-redoc'),

    path('', include('soporte.urls')),
]

handler403 = 'soporte.views.error_403'
handler404 = 'soporte.views.error_404'

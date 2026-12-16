from django.apps import AppConfig
from django.db.models.signals import post_migrate


def crear_grupos_y_permisos(sender, **kwargs):
    """Después de migrar, crea los grupos base con sus permisos iniciales."""
    from .roles import ensure_default_roles

    ensure_default_roles()


class SoporteConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'soporte'
    verbose_name = 'Soporte'

    def ready(self):
        # Django crea los permisos de cada modelo en la señal post_migrate;
        # este receptor se conecta después, así que los permisos ya existen.
        post_migrate.connect(crear_grupos_y_permisos, sender=self)

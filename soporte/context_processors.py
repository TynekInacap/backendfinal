from .roles import ROLE_LABELS, get_user_role


def rol_usuario(request):
    """Deja disponible el rol del usuario en todas las plantillas (menú y permisos visuales)."""
    role = get_user_role(request.user) if hasattr(request, 'user') else None
    return {'role': role, 'role_label': ROLE_LABELS.get(role, '')}

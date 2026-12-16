"""Grupos, permisos y reglas de acceso, compartidos por las vistas web (CBV/FBV) y la API REST.

La autorización se basa en el sistema nativo de Django:

- Cada modelo tiene los 4 permisos CRUD que Django crea al migrar (add, view, change, delete)
  y algunos permisos propios declarados en ``Meta.permissions`` (ver models.py).
- Los permisos se asignan a GRUPOS (administrador, tecnico, usuario) y cada usuario
  hereda los permisos de los grupos a los que pertenece.
- Las vistas exigen el permiso con ``PermissionRequiredMixin`` / ``@permission_required``
  y aquí se definen las reglas adicionales que dependen de un registro concreto
  (por ejemplo, "solo el autor puede editar su comentario").

El nombre del grupo solo se usa para mostrar la etiqueta del perfil en la interfaz.
"""

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.db.models import Q

from .models import Ticket, TicketComment, TicketStatusHistory

ADMINISTRADOR = 'administrador'
TECNICO = 'tecnico'
USUARIO = 'usuario'

ROLE_LABELS = {
    ADMINISTRADOR: 'Administrador',
    TECNICO: 'Técnico',
    USUARIO: 'Usuario',
}

# ---------------------------------------------------------------------------
# Permisos iniciales de cada grupo ("app_label.codename")
# ---------------------------------------------------------------------------

PERMISOS_USUARIO = [
    # Tickets: crea, ve y corrige sus propias solicitudes
    'soporte.add_ticket',
    'soporte.view_ticket',
    'soporte.change_ticket',
    # Categorías: solo consulta
    'soporte.view_ticketcategory',
    # Comentarios: CRUD sobre los propios
    'soporte.add_ticketcomment',
    'soporte.view_ticketcomment',
    'soporte.change_ticketcomment',
    'soporte.delete_ticketcomment',
    # Historial: solo consulta
    'soporte.view_ticketstatushistory',
]

PERMISOS_TECNICO = PERMISOS_USUARIO + [
    'soporte.view_all_tickets',
    'soporte.manage_ticket',
    'soporte.claim_ticket',
]

PERMISOS_ADMINISTRADOR = PERMISOS_USUARIO + [
    'soporte.view_all_tickets',
    'soporte.edit_any_ticket',
    'soporte.manage_ticket',
    'soporte.delete_ticket',
    'soporte.add_ticketcategory',
    'soporte.change_ticketcategory',
    'soporte.delete_ticketcategory',
    'soporte.moderate_ticketcomment',
    # Administración de grupos, usuarios y permisos
    'auth.view_group',
    'auth.add_group',
    'auth.change_group',
    'auth.delete_group',
    'auth.view_user',
    'auth.view_permission',
]

PERMISOS_POR_GRUPO = {
    ADMINISTRADOR: PERMISOS_ADMINISTRADOR,
    TECNICO: PERMISOS_TECNICO,
    USUARIO: PERMISOS_USUARIO,
}


def obtener_permisos(nombres):
    """Convierte ["app.codename", ...] en un queryset de Permission."""
    filtro = Q(pk__in=[])
    for nombre in nombres:
        app_label, codename = nombre.split('.')
        filtro |= Q(content_type__app_label=app_label, codename=codename)
    return Permission.objects.filter(filtro)


def ensure_default_roles(reset=False):
    """Crea los grupos base y les asigna sus permisos iniciales.

    Solo asigna permisos a los grupos recién creados o sin permisos, para no pisar
    los cambios que el administrador haga desde la pantalla de grupos.
    Con ``reset=True`` restablece los permisos iniciales.
    """
    for nombre, permisos in PERMISOS_POR_GRUPO.items():
        grupo, creado = Group.objects.get_or_create(name=nombre)
        if reset or creado or not grupo.permissions.exists():
            grupo.permissions.set(obtener_permisos(permisos))


# ---------------------------------------------------------------------------
# Perfil (solo para mostrarlo en la interfaz)
# ---------------------------------------------------------------------------

def get_user_role(user):
    if not user.is_authenticated:
        return None
    if user.is_superuser:
        return ADMINISTRADOR
    groups = set(user.groups.values_list('name', flat=True))
    for role in ROLE_LABELS:
        if role in groups:
            return role
    return USUARIO


# ---------------------------------------------------------------------------
# Reglas de acceso basadas en permisos
# ---------------------------------------------------------------------------

def get_role_tickets(user):
    """Tickets visibles: con 'view_all_tickets' se ven todos; si no, solo los propios."""
    tickets = Ticket.objects.select_related('category', 'assigned_to')
    if not user.is_authenticated:
        return tickets.none()
    if user.has_perm('soporte.view_all_tickets'):
        return tickets.all()
    return tickets.filter(created_by=user.username)


def get_role_comments(user):
    return TicketComment.objects.select_related('ticket').filter(ticket__in=get_role_tickets(user))


def get_role_history(user):
    return TicketStatusHistory.objects.select_related('ticket').filter(ticket__in=get_role_tickets(user))


def get_technicians():
    """Usuarios que pueden atender tickets (tienen el permiso 'claim_ticket')."""
    filtro = Q(groups__permissions__codename='claim_ticket') | Q(user_permissions__codename='claim_ticket')
    return get_user_model().objects.filter(filtro, is_active=True).distinct().order_by('username')


def can_view_ticket(user, ticket):
    return get_role_tickets(user).filter(pk=ticket.pk).exists()


def can_edit_ticket(user, ticket):
    if not user.has_perm('soporte.change_ticket'):
        return False
    if user.has_perm('soporte.edit_any_ticket'):
        return True
    if user.has_perm('soporte.manage_ticket'):
        # El técnico solo modifica los tickets que tiene asignados.
        return ticket.assigned_to_id == user.pk
    # El solicitante solo puede corregir su ticket mientras nadie lo ha tomado.
    return ticket.created_by == user.username and ticket.status == 'abierto' and ticket.assigned_to_id is None


def can_delete_ticket(user, ticket):
    return user.has_perm('soporte.delete_ticket')


def can_claim_ticket(user, ticket):
    # El superusuario tiene todos los permisos, pero no atiende tickets: los gestiona.
    return (
        user.has_perm('soporte.claim_ticket')
        and not user.is_superuser
        and ticket.assigned_to_id is None
        and ticket.status in ('abierto', 'pendiente')
    )


def can_edit_comment(user, comment):
    return user.has_perm('soporte.moderate_ticketcomment') or comment.author == user.username


# ---------------------------------------------------------------------------
# Acciones del negocio
# ---------------------------------------------------------------------------

def register_status_change(ticket, previous_status, user):
    """Deja registro de auditoría cada vez que un ticket cambia de estado."""
    if previous_status == ticket.status:
        return None
    return TicketStatusHistory.objects.create(
        ticket=ticket,
        previous_status=previous_status,
        new_status=ticket.status,
        changed_by=user.username,
    )


def assign_ticket_to_technician(ticket, technician):
    previous_status = ticket.status
    ticket.assigned_to = technician
    ticket.status = 'en_proceso'
    ticket.save()
    register_status_change(ticket, previous_status, technician)

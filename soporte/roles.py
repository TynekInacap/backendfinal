"""Reglas de acceso por perfil, compartidas por las vistas web (CBV) y la API REST."""

from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib.auth.models import Group

from .models import Ticket, TicketComment, TicketStatusHistory

ADMINISTRADOR = 'administrador'
TECNICO = 'tecnico'
USUARIO = 'usuario'

ROLE_LABELS = {
    ADMINISTRADOR: 'Administrador',
    TECNICO: 'Técnico',
    USUARIO: 'Usuario',
}


def ensure_default_roles():
    for name in ROLE_LABELS:
        Group.objects.get_or_create(name=name)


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


def get_role_tickets(user):
    """Tickets visibles: administrador y técnico ven todos; el usuario solo los propios."""
    tickets = Ticket.objects.select_related('category', 'assigned_to')
    if get_user_role(user) in (ADMINISTRADOR, TECNICO):
        return tickets.all()
    return tickets.filter(created_by=user.username)


def get_role_comments(user):
    return TicketComment.objects.select_related('ticket').filter(ticket__in=get_role_tickets(user))


def get_role_history(user):
    return TicketStatusHistory.objects.select_related('ticket').filter(ticket__in=get_role_tickets(user))


def can_view_ticket(user, ticket):
    return get_role_tickets(user).filter(pk=ticket.pk).exists()


def can_edit_ticket(user, ticket):
    role = get_user_role(user)
    if role == ADMINISTRADOR:
        return True
    if role == TECNICO:
        return ticket.assigned_to_id == user.pk
    # El solicitante solo puede corregir su ticket mientras nadie lo ha tomado.
    return ticket.created_by == user.username and ticket.status == 'abierto' and ticket.assigned_to_id is None


def can_delete_ticket(user, ticket):
    return get_user_role(user) == ADMINISTRADOR


def can_claim_ticket(user, ticket):
    return (
        get_user_role(user) == TECNICO
        and ticket.assigned_to_id is None
        and ticket.status in ('abierto', 'pendiente')
    )


def can_edit_comment(user, comment):
    return get_user_role(user) == ADMINISTRADOR or comment.author == user.username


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


class RolRequeridoMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Exige sesión iniciada y que el usuario tenga uno de los roles indicados."""

    roles_permitidos = ()

    def test_func(self):
        return get_user_role(self.request.user) in self.roles_permitidos

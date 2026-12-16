"""API REST (Django REST Framework) documentada con OpenAPI (drf-yasg).

Autorización en dos niveles, igual que el CRUD web:

1. ``PermisosCRUD`` (DjangoModelPermissions): cada método HTTP exige el permiso CRUD del
   modelo (GET -> view, POST -> add, PUT/PATCH -> change, DELETE -> delete).
2. Reglas por registro de ``roles.py`` (por ejemplo, el técnico solo edita sus tickets).

Los textos de ``swagger_auto_schema`` alimentan la documentación de /swagger/ y /redoc/.
"""

from django.utils.decorators import method_decorator
from drf_yasg import openapi
from drf_yasg.utils import no_body, swagger_auto_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import SAFE_METHODS, DjangoModelPermissions
from rest_framework.response import Response

from .models import Ticket, TicketCategory, TicketComment, TicketStatusHistory
from .roles import (
    assign_ticket_to_technician,
    can_claim_ticket,
    can_delete_ticket,
    can_edit_comment,
    can_edit_ticket,
    get_role_comments,
    get_role_history,
    get_role_tickets,
    register_status_change,
)
from .serializer import (
    TicketCategorySerializer,
    TicketCommentSerializer,
    TicketSerializer,
    TicketStatusHistorySerializer,
)

# ---------------------------------------------------------------------------
# Respuestas comunes para la documentación
# ---------------------------------------------------------------------------

R_401_403 = openapi.Response('Sin sesión iniciada o sin el permiso requerido.')
R_404 = openapi.Response('El registro no existe o no es visible para tu perfil.')
R_400 = openapi.Response('Datos inválidos: el cuerpo indica el error de cada campo.')
R_204 = openapi.Response('Registro eliminado.')


def doc(summary, description, responses, tags, **extra):
    return swagger_auto_schema(
        operation_summary=summary,
        operation_description=description,
        responses=responses,
        tags=tags,
        **extra,
    )


# ---------------------------------------------------------------------------
# Permisos
# ---------------------------------------------------------------------------

class PermisosCRUD(DjangoModelPermissions):
    """DjangoModelPermissions exigiendo también el permiso 'view' para las consultas (GET)."""

    perms_map = {
        **DjangoModelPermissions.perms_map,
        'GET': ['%(app_label)s.view_%(model_name)s'],
        'HEAD': ['%(app_label)s.view_%(model_name)s'],
        'OPTIONS': ['%(app_label)s.view_%(model_name)s'],
    }


class TicketApiPermission(PermisosCRUD):
    def has_permission(self, request, view):
        if getattr(view, 'action', None) == 'claim':
            return request.user.is_authenticated and request.user.has_perm('soporte.claim_ticket')
        return super().has_permission(request, view)

    def has_object_permission(self, request, view, ticket):
        if getattr(view, 'action', None) == 'claim':
            return can_claim_ticket(request.user, ticket)
        if request.method in SAFE_METHODS:
            return True
        if request.method == 'DELETE':
            return can_delete_ticket(request.user, ticket)
        # Por API, la modificación queda reservada a quien gestiona tickets (administrador
        # y técnico asignado); el solicitante corrige su ticket desde la web.
        return request.user.has_perm('soporte.manage_ticket') and can_edit_ticket(request.user, ticket)


class CommentApiPermission(PermisosCRUD):
    def has_object_permission(self, request, view, comment):
        return request.method in SAFE_METHODS or can_edit_comment(request.user, comment)


class HistorialApiPermission(PermisosCRUD):
    """El historial es de solo lectura: basta el permiso 'view' (otros métodos responden 405)."""

    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.has_perm('soporte.view_ticketstatushistory')


# ---------------------------------------------------------------------------
# Tickets
# ---------------------------------------------------------------------------

TAG_TICKETS = ['Tickets']
P_ESTADO = openapi.Parameter(
    'status', openapi.IN_QUERY, type=openapi.TYPE_STRING,
    enum=[clave for clave, _ in Ticket.STATUS_CHOICES],
    description='Filtra por estado del ticket.',
)
P_PRIORIDAD = openapi.Parameter(
    'priority', openapi.IN_QUERY, type=openapi.TYPE_STRING,
    enum=[clave for clave, _ in Ticket.PRIORITY_CHOICES],
    description='Filtra por prioridad.',
)
P_CATEGORIA = openapi.Parameter(
    'category', openapi.IN_QUERY, type=openapi.TYPE_INTEGER,
    description='Filtra por ID de categoría.',
)


@method_decorator(name='list', decorator=doc(
    'Listar tickets',
    'Devuelve los tickets visibles para el usuario: con el permiso `view_all_tickets` '
    '(administrador y técnico) se listan todos; el resto solo ve los que creó.\n\n'
    'Permiso requerido: `soporte.view_ticket`.',
    {200: TicketSerializer(many=True), 403: R_401_403},
    TAG_TICKETS,
    manual_parameters=[P_ESTADO, P_PRIORIDAD, P_CATEGORIA],
))
@method_decorator(name='retrieve', decorator=doc(
    'Ver un ticket',
    'Detalle de un ticket por su ID. Permiso requerido: `soporte.view_ticket`.',
    {200: TicketSerializer, 403: R_401_403, 404: R_404},
    TAG_TICKETS,
))
@method_decorator(name='create', decorator=doc(
    'Crear un ticket',
    'Registra una incidencia. El solicitante (`created_by`) es el usuario autenticado y el '
    'estado inicial es siempre `abierto`; queda un registro en el historial.\n\n'
    'Permiso requerido: `soporte.add_ticket`.',
    {201: TicketSerializer, 400: R_400, 403: R_401_403},
    TAG_TICKETS,
))
@method_decorator(name='update', decorator=doc(
    'Reemplazar un ticket',
    'Modifica todos los campos editables. Solo el administrador o el técnico asignado '
    '(`soporte.change_ticket` + `soporte.manage_ticket`). Si cambia el estado, se registra en el historial.',
    {200: TicketSerializer, 400: R_400, 403: R_401_403, 404: R_404},
    TAG_TICKETS,
))
@method_decorator(name='partial_update', decorator=doc(
    'Modificar parcialmente un ticket',
    'Igual que PUT, pero solo con los campos enviados (por ejemplo, `{"status": "resuelto"}`).',
    {200: TicketSerializer, 400: R_400, 403: R_401_403, 404: R_404},
    TAG_TICKETS,
))
@method_decorator(name='destroy', decorator=doc(
    'Eliminar un ticket',
    'Borra el ticket junto con sus comentarios e historial. Permiso requerido: `soporte.delete_ticket` '
    '(solo administrador).',
    {204: R_204, 403: R_401_403, 404: R_404},
    TAG_TICKETS,
))
class TicketViewSet(viewsets.ModelViewSet):
    """Tickets de soporte."""

    serializer_class = TicketSerializer
    permission_classes = [TicketApiPermission]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):  # generación del esquema OpenAPI
            return Ticket.objects.none()
        tickets = get_role_tickets(self.request.user)
        filtros = {
            campo: self.request.query_params.get(campo)
            for campo in ('status', 'priority', 'category')
            if self.request.query_params.get(campo)
        }
        return tickets.filter(**filtros)

    def perform_create(self, serializer):
        ticket = serializer.save(created_by=self.request.user.username, status='abierto')
        register_status_change(ticket, '', self.request.user)

    def perform_update(self, serializer):
        estado_anterior = serializer.instance.status
        ticket = serializer.save()
        register_status_change(ticket, estado_anterior, self.request.user)

    @doc(
        'Reclamar un ticket (técnico)',
        'El técnico toma un ticket libre (abierto o pendiente y sin técnico): queda asignado a él y '
        'pasa a `en_proceso`. Permiso requerido: `soporte.claim_ticket`. No necesita cuerpo.',
        {200: TicketSerializer, 403: R_401_403, 404: R_404},
        TAG_TICKETS,
        request_body=no_body,
    )
    @action(detail=True, methods=['post'])
    def claim(self, request, pk=None):
        ticket = self.get_object()
        assign_ticket_to_technician(ticket, request.user)
        return Response(self.get_serializer(ticket).data, status=status.HTTP_200_OK)


# ---------------------------------------------------------------------------
# Comentarios
# ---------------------------------------------------------------------------

TAG_COMENTARIOS = ['Comentarios']


@method_decorator(name='list', decorator=doc(
    'Listar comentarios',
    'Comentarios de los tickets visibles para el usuario. Permiso: `soporte.view_ticketcomment`.',
    {200: TicketCommentSerializer(many=True), 403: R_401_403},
    TAG_COMENTARIOS,
))
@method_decorator(name='retrieve', decorator=doc(
    'Ver un comentario', 'Permiso: `soporte.view_ticketcomment`.',
    {200: TicketCommentSerializer, 403: R_401_403, 404: R_404},
    TAG_COMENTARIOS,
))
@method_decorator(name='create', decorator=doc(
    'Comentar un ticket',
    'Agrega un comentario a un ticket visible para el usuario. El autor es el usuario autenticado.\n\n'
    'Permiso: `soporte.add_ticketcomment`.',
    {201: TicketCommentSerializer, 400: R_400, 403: R_401_403},
    TAG_COMENTARIOS,
))
@method_decorator(name='update', decorator=doc(
    'Reemplazar un comentario',
    'Solo el autor o un moderador (`soporte.moderate_ticketcomment`). Permiso: `soporte.change_ticketcomment`.',
    {200: TicketCommentSerializer, 400: R_400, 403: R_401_403, 404: R_404},
    TAG_COMENTARIOS,
))
@method_decorator(name='partial_update', decorator=doc(
    'Modificar parcialmente un comentario', 'Igual que PUT, solo con los campos enviados.',
    {200: TicketCommentSerializer, 400: R_400, 403: R_401_403, 404: R_404},
    TAG_COMENTARIOS,
))
@method_decorator(name='destroy', decorator=doc(
    'Eliminar un comentario',
    'Solo el autor o un moderador. Permiso: `soporte.delete_ticketcomment`.',
    {204: R_204, 403: R_401_403, 404: R_404},
    TAG_COMENTARIOS,
))
class TicketCommentViewSet(viewsets.ModelViewSet):
    """Comentarios de seguimiento de los tickets."""

    serializer_class = TicketCommentSerializer
    permission_classes = [CommentApiPermission]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return TicketComment.objects.none()
        return get_role_comments(self.request.user)

    def perform_create(self, serializer):
        ticket = serializer.validated_data['ticket']
        if not get_role_tickets(self.request.user).filter(pk=ticket.pk).exists():
            raise PermissionDenied('No tienes permisos para comentar este ticket.')
        serializer.save(author=self.request.user.username)


# ---------------------------------------------------------------------------
# Categorías
# ---------------------------------------------------------------------------

TAG_CATEGORIAS = ['Categorías']


@method_decorator(name='list', decorator=doc(
    'Listar categorías',
    'Quien puede modificar categorías ve también las deshabilitadas; el resto, solo las habilitadas.\n\n'
    'Permiso: `soporte.view_ticketcategory`.',
    {200: TicketCategorySerializer(many=True), 403: R_401_403},
    TAG_CATEGORIAS,
))
@method_decorator(name='retrieve', decorator=doc(
    'Ver una categoría', 'Permiso: `soporte.view_ticketcategory`.',
    {200: TicketCategorySerializer, 403: R_401_403, 404: R_404},
    TAG_CATEGORIAS,
))
@method_decorator(name='create', decorator=doc(
    'Crear una categoría', 'El nombre debe ser único. Permiso: `soporte.add_ticketcategory` (administrador).',
    {201: TicketCategorySerializer, 400: R_400, 403: R_401_403},
    TAG_CATEGORIAS,
))
@method_decorator(name='update', decorator=doc(
    'Reemplazar una categoría', 'Permiso: `soporte.change_ticketcategory` (administrador).',
    {200: TicketCategorySerializer, 400: R_400, 403: R_401_403, 404: R_404},
    TAG_CATEGORIAS,
))
@method_decorator(name='partial_update', decorator=doc(
    'Modificar parcialmente una categoría',
    'Por ejemplo, `{"is_active": false}` la deshabilita sin borrarla (eliminado lógico).',
    {200: TicketCategorySerializer, 400: R_400, 403: R_401_403, 404: R_404},
    TAG_CATEGORIAS,
))
@method_decorator(name='destroy', decorator=doc(
    'Eliminar una categoría',
    'Sus tickets no se borran: quedan sin categoría. Permiso: `soporte.delete_ticketcategory`.',
    {204: R_204, 403: R_401_403, 404: R_404},
    TAG_CATEGORIAS,
))
class TicketCategoryViewSet(viewsets.ModelViewSet):
    """Categorías que clasifican los tickets."""

    serializer_class = TicketCategorySerializer
    permission_classes = [PermisosCRUD]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return TicketCategory.objects.none()
        categorias = TicketCategory.objects.all()
        if not self.request.user.has_perm('soporte.change_ticketcategory'):
            categorias = categorias.filter(is_active=True)
        return categorias


# ---------------------------------------------------------------------------
# Historial de estados
# ---------------------------------------------------------------------------

TAG_HISTORIAL = ['Historial de estados']


@method_decorator(name='list', decorator=doc(
    'Listar el historial de estados',
    'Registro de auditoría de los cambios de estado de los tickets visibles para el usuario. '
    'Es de solo lectura: POST, PUT, PATCH y DELETE responden 405.\n\n'
    'Permiso: `soporte.view_ticketstatushistory`.',
    {200: TicketStatusHistorySerializer(many=True), 403: R_401_403},
    TAG_HISTORIAL,
))
@method_decorator(name='retrieve', decorator=doc(
    'Ver un registro del historial', 'Permiso: `soporte.view_ticketstatushistory`.',
    {200: TicketStatusHistorySerializer, 403: R_401_403, 404: R_404},
    TAG_HISTORIAL,
))
class TicketStatusHistoryViewSet(viewsets.ReadOnlyModelViewSet):
    """Solo lectura: el historial es un registro de auditoría."""

    serializer_class = TicketStatusHistorySerializer
    permission_classes = [HistorialApiPermission]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return TicketStatusHistory.objects.none()
        return get_role_history(self.request.user)

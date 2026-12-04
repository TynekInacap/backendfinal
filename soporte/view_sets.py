"""API REST (Django REST Framework). Comparte las reglas de acceso de roles.py con el CRUD web."""

from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import SAFE_METHODS, BasePermission, IsAuthenticated
from rest_framework.response import Response

from .models import TicketCategory
from .roles import (
    ADMINISTRADOR,
    TECNICO,
    assign_ticket_to_technician,
    can_claim_ticket,
    can_delete_ticket,
    can_edit_comment,
    can_edit_ticket,
    get_role_comments,
    get_role_history,
    get_role_tickets,
    get_user_role,
    register_status_change,
)
from .serializer import (
    TicketCategorySerializer,
    TicketCommentSerializer,
    TicketSerializer,
    TicketStatusHistorySerializer,
)


class TicketApiPermission(BasePermission):
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        if getattr(view, 'action', None) == 'claim':
            return get_user_role(request.user) == TECNICO
        return True

    def has_object_permission(self, request, view, ticket):
        if getattr(view, 'action', None) == 'claim':
            return can_claim_ticket(request.user, ticket)
        if request.method in SAFE_METHODS:
            return True
        if request.method == 'DELETE':
            return can_delete_ticket(request.user, ticket)
        # Por API, la modificación queda reservada a administrador y técnico asignado.
        role = get_user_role(request.user)
        return role in (ADMINISTRADOR, TECNICO) and can_edit_ticket(request.user, ticket)


class TicketViewSet(viewsets.ModelViewSet):
    serializer_class = TicketSerializer
    permission_classes = [TicketApiPermission]

    def get_queryset(self):
        return get_role_tickets(self.request.user)

    def perform_create(self, serializer):
        ticket = serializer.save(created_by=self.request.user.username, status='abierto')
        register_status_change(ticket, '', self.request.user)

    def perform_update(self, serializer):
        estado_anterior = serializer.instance.status
        ticket = serializer.save()
        register_status_change(ticket, estado_anterior, self.request.user)

    @action(detail=True, methods=['post'])
    def claim(self, request, pk=None):
        ticket = self.get_object()
        assign_ticket_to_technician(ticket, request.user)
        return Response(self.get_serializer(ticket).data, status=status.HTTP_200_OK)


class CommentApiPermission(BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated

    def has_object_permission(self, request, view, comment):
        return request.method in SAFE_METHODS or can_edit_comment(request.user, comment)


class TicketCommentViewSet(viewsets.ModelViewSet):
    serializer_class = TicketCommentSerializer
    permission_classes = [CommentApiPermission]

    def get_queryset(self):
        return get_role_comments(self.request.user)

    def perform_create(self, serializer):
        ticket = serializer.validated_data['ticket']
        if not get_role_tickets(self.request.user).filter(pk=ticket.pk).exists():
            raise PermissionDenied('No tienes permisos para comentar este ticket.')
        serializer.save(author=self.request.user.username)


class TicketCategoryPermission(BasePermission):
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        return request.method in SAFE_METHODS or get_user_role(request.user) == ADMINISTRADOR


class TicketCategoryViewSet(viewsets.ModelViewSet):
    serializer_class = TicketCategorySerializer
    permission_classes = [TicketCategoryPermission]

    def get_queryset(self):
        categorias = TicketCategory.objects.all()
        if get_user_role(self.request.user) != ADMINISTRADOR:
            categorias = categorias.filter(is_active=True)
        return categorias


class TicketStatusHistoryViewSet(viewsets.ReadOnlyModelViewSet):
    """Solo lectura: el historial es un registro de auditoría."""

    serializer_class = TicketStatusHistorySerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return get_role_history(self.request.user)

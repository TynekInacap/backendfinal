from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.contrib.auth.models import Group
from django.contrib.auth.views import LoginView, LogoutView
from django.contrib.messages.views import SuccessMessageMixin
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import Resolver404, resolve, reverse, reverse_lazy
from django.views import View
from django.utils import timezone
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from .forms import (
    CambiarEstadoCategoriaForm,
    FormularioGrupo,
    LoginForm,
    RegistroForm,
    TicketCategoryForm,
    TicketCommentEditForm,
    TicketCommentForm,
    TicketFiltroForm,
    TicketForm,
    TicketGestionForm,
)
from .models import Ticket, TicketCategory, TicketComment
from .roles import (
    PERMISOS_POR_GRUPO,
    USUARIO,
    assign_ticket_to_technician,
    can_claim_ticket,
    can_delete_ticket,
    can_edit_comment,
    can_edit_ticket,
    ensure_default_roles,
    get_role_comments,
    get_role_history,
    get_role_tickets,
    register_status_change,
)


# ===========================================================================
# Vistas generales (FBV)
# ===========================================================================

def bienvenida(request):
    """Única vista pública: presentación del sistema."""
    return render(request, 'bienvenida.html')


def pagina_no_encontrada(request, ruta=''):
    # Si la ruta existe con "/" final, redirige (comportamiento de APPEND_SLASH).
    if not request.path.endswith('/'):
        try:
            if resolve(request.path + '/').url_name != 'pagina_no_encontrada':
                return redirect(request.path + '/')
        except Resolver404:
            pass
    return render(request, '404.html', status=404)


def error_404(request, exception):
    """handler404: se usa cuando una vista lanza Http404 (con DEBUG=False)."""
    return render(request, '404.html', status=404)


def error_403(request, exception=None):
    """handler403: acceso denegado por falta de permisos (PermissionDenied)."""
    return render(request, '403.html', status=403)


def registro(request):
    ensure_default_roles()
    if request.user.is_authenticated:
        return redirect('dashboard')

    form = RegistroForm(request.POST or None)
    if request.method == 'POST':
        if form.is_valid():
            user = form.save()
            user.groups.add(Group.objects.get(name=USUARIO))
            login(request, user)
            messages.success(request, 'Cuenta creada correctamente. ¡Bienvenido!')
            return redirect('dashboard')
        messages.error(request, 'No fue posible crear la cuenta. Revisa los errores del formulario.')

    return render(request, 'registration/registro.html', {'form': form})


class IniciarSesionView(LoginView):
    template_name = 'registration/login.html'
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def form_valid(self, form):
        response = super().form_valid(form)
        # Datos guardados en la sesión (se guardan en la BD: SESSION_ENGINE = db)
        self.request.session['inicio_sesion'] = timezone.now().isoformat()
        self.request.session['visitas_dashboard'] = 0
        messages.success(self.request, f'Sesión iniciada. ¡Hola, {form.get_user().get_username()}!')
        return response


class CerrarSesionView(LogoutView):
    """Cierra la sesión (solo POST), borra los datos de la sesión y redirige a la bienvenida."""

    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        messages.info(request, 'Cerraste sesión correctamente.')
        return response


@login_required
@permission_required('soporte.view_ticket', raise_exception=True)
def dashboard(request):
    """Indicadores de gestión según el perfil del usuario."""
    # Control de sesión: contador de visitas guardado en request.session
    request.session['visitas_dashboard'] = request.session.get('visitas_dashboard', 0) + 1
    inicio = request.session.get('inicio_sesion')
    sesion = {
        'visitas': request.session['visitas_dashboard'],
        'inicio': timezone.datetime.fromisoformat(inicio) if inicio else None,
        'expira': request.session.get_expiry_date(),
        'expira_al_cerrar': request.session.get_expire_at_browser_close(),
    }

    tickets = get_role_tickets(request.user)
    stats = tickets.aggregate(
        total=Count('id'),
        abiertos=Count('id', filter=Q(status='abierto')),
        en_proceso=Count('id', filter=Q(status='en_proceso')),
        pendientes=Count('id', filter=Q(status='pendiente')),
        resueltos=Count('id', filter=Q(status__in=['resuelto', 'cerrado'])),
        sin_asignar=Count('id', filter=Q(assigned_to__isnull=True)),
    )
    por_categoria = (
        tickets.values('category__name').annotate(total=Count('id')).order_by('-total', 'category__name')
    )
    conteo_prioridad = dict(tickets.values_list('priority').annotate(total=Count('id')))

    return render(request, 'dashboard.html', {
        'stats': stats,
        'tickets': tickets[:5],
        'por_categoria': por_categoria,
        'por_prioridad': [
            {'nombre': nombre, 'clave': clave, 'total': conteo_prioridad.get(clave, 0)}
            for clave, nombre in Ticket.PRIORITY_CHOICES
        ],
        'actividad': get_role_history(request.user)[:6],
        'sesion': sesion,
    })


# ===========================================================================
# CRUD de Tickets (CBV)
# ===========================================================================

class TicketListView(LoginRequiredMixin, PermissionRequiredMixin, ListView):
    permission_required = 'soporte.view_ticket'
    model = Ticket
    template_name = 'soporte/ticket/lista_tickets.html'
    context_object_name = 'tickets'
    paginate_by = 10

    def get_queryset(self):
        tickets = get_role_tickets(self.request.user)
        self.filtro = TicketFiltroForm(self.request.GET or None)
        if self.filtro.is_valid():
            datos = self.filtro.cleaned_data
            if datos['q']:
                tickets = tickets.filter(
                    Q(title__icontains=datos['q'])
                    | Q(description__icontains=datos['q'])
                    | Q(created_by__icontains=datos['q'])
                )
            if datos['status']:
                tickets = tickets.filter(status=datos['status'])
            if datos['priority']:
                tickets = tickets.filter(priority=datos['priority'])
            if datos['category']:
                tickets = tickets.filter(category=datos['category'])
            if datos['desde']:
                tickets = tickets.filter(created_at__date__gte=datos['desde'])
            if datos['hasta']:
                tickets = tickets.filter(created_at__date__lte=datos['hasta'])
        return tickets

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['filtro'] = self.filtro
        for ticket in context['tickets']:
            ticket.puede_editar = can_edit_ticket(self.request.user, ticket)
        return context


class TicketDetailView(LoginRequiredMixin, PermissionRequiredMixin, DetailView):
    permission_required = 'soporte.view_ticket'
    model = Ticket
    template_name = 'soporte/ticket/detalle_ticket.html'
    context_object_name = 'ticket'

    def get_queryset(self):
        return get_role_tickets(self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user, ticket = self.request.user, self.object
        context.update({
            'comentarios': ticket.comments.all(),
            'historial': ticket.status_history.all(),
            'puede_editar': can_edit_ticket(user, ticket),
            'puede_eliminar': can_delete_ticket(user, ticket),
            'puede_reclamar': can_claim_ticket(user, ticket),
        })
        return context


class TicketCreateView(LoginRequiredMixin, PermissionRequiredMixin, SuccessMessageMixin, CreateView):
    permission_required = 'soporte.add_ticket'
    model = Ticket
    form_class = TicketForm
    template_name = 'soporte/ticket/formulario_ticket.html'
    success_message = 'Ticket "%(title)s" creado correctamente.'

    def form_valid(self, form):
        form.instance.created_by = self.request.user.username
        form.instance.status = 'abierto'
        response = super().form_valid(form)
        register_status_change(self.object, '', self.request.user)
        return response

    def get_success_url(self):
        return reverse('ticket_detalle', args=[self.object.pk])


class TicketUpdateView(LoginRequiredMixin, PermissionRequiredMixin, SuccessMessageMixin, UpdateView):
    permission_required = 'soporte.change_ticket'
    model = Ticket
    template_name = 'soporte/ticket/formulario_ticket.html'
    success_message = 'Ticket "%(title)s" actualizado correctamente.'

    def get_queryset(self):
        return get_role_tickets(self.request.user)

    def has_permission(self):
        # Permiso de modelo (change_ticket) + regla sobre el ticket concreto.
        return super().has_permission() and can_edit_ticket(self.request.user, self.get_object())

    def get_form_class(self):
        if self.request.user.has_perm('soporte.manage_ticket'):
            return TicketGestionForm
        return TicketForm

    def form_valid(self, form):
        estado_anterior = Ticket.objects.values_list('status', flat=True).get(pk=self.object.pk)
        response = super().form_valid(form)
        register_status_change(self.object, estado_anterior, self.request.user)
        return response

    def get_success_url(self):
        return reverse('ticket_detalle', args=[self.object.pk])


class TicketDeleteView(LoginRequiredMixin, PermissionRequiredMixin, SuccessMessageMixin, DeleteView):
    permission_required = 'soporte.delete_ticket'
    model = Ticket
    template_name = 'soporte/ticket/eliminar_ticket.html'
    context_object_name = 'ticket'
    success_url = reverse_lazy('ticket_lista')
    success_message = 'Ticket eliminado correctamente.'


class TicketReclamarView(LoginRequiredMixin, PermissionRequiredMixin, View):
    """El técnico toma un ticket libre: queda asignado y pasa a 'En proceso'."""

    permission_required = 'soporte.claim_ticket'
    http_method_names = ['post']

    def post(self, request, pk):
        ticket = get_object_or_404(Ticket, pk=pk)
        if can_claim_ticket(request.user, ticket):
            assign_ticket_to_technician(ticket, request.user)
            messages.success(request, 'Ticket reclamado y asignado a tu nombre.')
        else:
            messages.error(request, 'Este ticket ya fue reclamado o no está disponible.')
        return redirect('ticket_detalle', pk=ticket.pk)


# ===========================================================================
# CRUD de Categorías (CBV)
# ===========================================================================

class CategoriaQuerysetMixin:
    """Quien puede modificar categorías ve todas; el resto solo las habilitadas."""

    def get_queryset(self):
        categorias = TicketCategory.objects.annotate(num_tickets=Count('tickets'))
        if not self.request.user.has_perm('soporte.change_ticketcategory'):
            categorias = categorias.filter(is_active=True)
        return categorias


class CategoriaListView(LoginRequiredMixin, PermissionRequiredMixin, CategoriaQuerysetMixin, ListView):
    permission_required = 'soporte.view_ticketcategory'
    model = TicketCategory
    template_name = 'soporte/categoria/lista_categorias.html'
    context_object_name = 'categorias'


class CategoriaDetailView(LoginRequiredMixin, PermissionRequiredMixin, CategoriaQuerysetMixin, DetailView):
    permission_required = 'soporte.view_ticketcategory'
    model = TicketCategory
    template_name = 'soporte/categoria/detalle_categoria.html'
    context_object_name = 'categoria'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['tickets'] = get_role_tickets(self.request.user).filter(category=self.object)[:10]
        return context


class CategoriaCreateView(LoginRequiredMixin, PermissionRequiredMixin, SuccessMessageMixin, CreateView):
    permission_required = 'soporte.add_ticketcategory'
    model = TicketCategory
    form_class = TicketCategoryForm
    template_name = 'soporte/categoria/formulario_categoria.html'
    success_url = reverse_lazy('categoria_lista')
    success_message = 'Categoría "%(name)s" creada correctamente.'


class CategoriaUpdateView(LoginRequiredMixin, PermissionRequiredMixin, SuccessMessageMixin, UpdateView):
    permission_required = 'soporte.change_ticketcategory'
    model = TicketCategory
    form_class = TicketCategoryForm
    template_name = 'soporte/categoria/formulario_categoria.html'
    success_url = reverse_lazy('categoria_lista')
    success_message = 'Categoría "%(name)s" actualizada correctamente.'


class CategoriaDeleteView(LoginRequiredMixin, PermissionRequiredMixin, CategoriaQuerysetMixin,
                          SuccessMessageMixin, DeleteView):
    permission_required = 'soporte.delete_ticketcategory'
    model = TicketCategory
    template_name = 'soporte/categoria/eliminar_categoria.html'
    context_object_name = 'categoria'
    success_url = reverse_lazy('categoria_lista')
    success_message = 'Categoría eliminada correctamente.'


class CategoriaCambiarEstadoView(LoginRequiredMixin, PermissionRequiredMixin, UpdateView):
    """Eliminado lógico: habilita o deshabilita la categoría sin borrarla."""

    permission_required = 'soporte.change_ticketcategory'
    model = TicketCategory
    form_class = CambiarEstadoCategoriaForm
    http_method_names = ['post']

    def form_valid(self, form):
        self.object = form.save()
        estado = 'habilitada' if self.object.is_active else 'deshabilitada'
        messages.success(self.request, f'Categoría "{self.object.name}" {estado}.')
        return redirect('categoria_lista')

    def form_invalid(self, form):
        messages.error(self.request, 'No fue posible cambiar el estado de la categoría.')
        return redirect('categoria_lista')


# ===========================================================================
# CRUD de Comentarios (CBV)
# ===========================================================================

class ComentarioPermisoMixin:
    """Además del permiso de modelo, solo el autor (o un moderador) modifica el comentario."""

    def get_queryset(self):
        return get_role_comments(self.request.user)

    def has_permission(self):
        return super().has_permission() and can_edit_comment(self.request.user, self.get_object())


class ComentarioListView(LoginRequiredMixin, PermissionRequiredMixin, ListView):
    permission_required = 'soporte.view_ticketcomment'
    model = TicketComment
    template_name = 'soporte/comentario/lista_comentarios.html'
    context_object_name = 'comentarios'
    paginate_by = 15

    def get_queryset(self):
        return get_role_comments(self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        for comentario in context['comentarios']:
            comentario.puede_editar = can_edit_comment(self.request.user, comentario)
        return context


class ComentarioDetailView(LoginRequiredMixin, PermissionRequiredMixin, DetailView):
    permission_required = 'soporte.view_ticketcomment'
    model = TicketComment
    template_name = 'soporte/comentario/detalle_comentario.html'
    context_object_name = 'comentario'

    def get_queryset(self):
        return get_role_comments(self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['puede_editar'] = can_edit_comment(self.request.user, self.object)
        return context


class ComentarioCreateView(LoginRequiredMixin, PermissionRequiredMixin, SuccessMessageMixin, CreateView):
    permission_required = 'soporte.add_ticketcomment'
    model = TicketComment
    form_class = TicketCommentForm
    template_name = 'soporte/comentario/formulario_comentario.html'
    success_message = 'Comentario agregado correctamente.'

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['tickets'] = get_role_tickets(self.request.user)
        return kwargs

    def get_initial(self):
        return {'ticket': self.request.GET.get('ticket')}

    def form_valid(self, form):
        form.instance.author = self.request.user.username
        return super().form_valid(form)

    def get_success_url(self):
        return reverse('ticket_detalle', args=[self.object.ticket_id])


class ComentarioUpdateView(LoginRequiredMixin, ComentarioPermisoMixin, PermissionRequiredMixin,
                           SuccessMessageMixin, UpdateView):
    permission_required = 'soporte.change_ticketcomment'
    model = TicketComment
    form_class = TicketCommentEditForm
    template_name = 'soporte/comentario/formulario_comentario.html'
    success_message = 'Comentario actualizado correctamente.'

    def get_success_url(self):
        return reverse('comentario_detalle', args=[self.object.pk])


class ComentarioDeleteView(LoginRequiredMixin, ComentarioPermisoMixin, PermissionRequiredMixin,
                           SuccessMessageMixin, DeleteView):
    permission_required = 'soporte.delete_ticketcomment'
    model = TicketComment
    template_name = 'soporte/comentario/eliminar_comentario.html'
    context_object_name = 'comentario'
    success_message = 'Comentario eliminado correctamente.'

    def get_success_url(self):
        return reverse('ticket_detalle', args=[self.object.ticket_id])


# ===========================================================================
# Historial de estados (solo lectura, ver justificación en README)
# ===========================================================================

class HistorialListView(LoginRequiredMixin, PermissionRequiredMixin, ListView):
    permission_required = 'soporte.view_ticketstatushistory'
    template_name = 'soporte/historial/lista_historial.html'
    context_object_name = 'registros'
    paginate_by = 20

    def get_queryset(self):
        return get_role_history(self.request.user)


class HistorialDetailView(LoginRequiredMixin, PermissionRequiredMixin, DetailView):
    permission_required = 'soporte.view_ticketstatushistory'
    template_name = 'soporte/historial/detalle_historial.html'
    context_object_name = 'registro'

    def get_queryset(self):
        return get_role_history(self.request.user)


# ===========================================================================
# Administración de grupos y permisos (CBV)
# ===========================================================================

class GrupoBaseMixin(LoginRequiredMixin, PermissionRequiredMixin):
    """Configuración común: sesión iniciada + permiso sobre el modelo Group (auth)."""

    model = Group

    def get_queryset(self):
        return Group.objects.annotate(
            num_usuarios=Count('user', distinct=True),
            num_permisos=Count('permissions', distinct=True),
        ).order_by('name')


class ListadoGrupos(GrupoBaseMixin, ListView):
    permission_required = 'auth.view_group'
    template_name = 'soporte/grupo/lista_grupos.html'
    context_object_name = 'grupos'


class DetalleGrupo(GrupoBaseMixin, DetailView):
    permission_required = 'auth.view_group'
    template_name = 'soporte/grupo/detalle_grupo.html'
    context_object_name = 'grupo'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['usuarios'] = self.object.user_set.order_by('username')
        context['permisos'] = self.object.permissions.select_related('content_type').order_by(
            'content_type__app_label', 'content_type__model', 'codename'
        )
        return context


class CrearGrupo(GrupoBaseMixin, SuccessMessageMixin, CreateView):
    permission_required = 'auth.add_group'
    form_class = FormularioGrupo
    template_name = 'soporte/grupo/formulario_grupo.html'
    success_message = 'Grupo "%(name)s" creado correctamente.'

    def get_success_url(self):
        return reverse('grupo_detalle', args=[self.object.pk])


class ActualizarGrupo(GrupoBaseMixin, SuccessMessageMixin, UpdateView):
    permission_required = 'auth.change_group'
    form_class = FormularioGrupo
    template_name = 'soporte/grupo/formulario_grupo.html'
    success_message = 'Grupo "%(name)s" actualizado correctamente.'

    def get_success_url(self):
        return reverse('grupo_detalle', args=[self.object.pk])


class EliminarGrupo(GrupoBaseMixin, SuccessMessageMixin, DeleteView):
    permission_required = 'auth.delete_group'
    template_name = 'soporte/grupo/eliminar_grupo.html'
    context_object_name = 'grupo'
    success_url = reverse_lazy('grupo_lista')
    success_message = 'Grupo eliminado correctamente.'

    def form_valid(self, form):
        # Los grupos base (administrador, técnico, usuario) sostienen los perfiles del sistema.
        if self.object.name in PERMISOS_POR_GRUPO:
            messages.error(self.request, f'El grupo base "{self.object.name}" no se puede eliminar.')
            return redirect('grupo_detalle', pk=self.object.pk)
        return super().form_valid(form)

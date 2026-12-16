"""Todos los formularios de la aplicación.

Los formularios de creación y edición son ModelForm con los campos declarados
explícitamente y widgets personalizados con atributos HTML (class, placeholder, rows...).
"""

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import Group, Permission
from django.db.models import Q

from .models import Ticket, TicketCategory, TicketComment
from .roles import get_technicians

User = get_user_model()


# ---------------------------------------------------------------------------
# Categorías
# ---------------------------------------------------------------------------

class TicketCategoryForm(forms.ModelForm):
    class Meta:
        model = TicketCategory
        fields = ['name', 'description']
        widgets = {
            'name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ej: Hardware, Redes, Software...',
                'maxlength': 100,
                'autofocus': True,
            }),
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'placeholder': 'Describe qué tipo de incidencias agrupa esta categoría.',
                'rows': 4,
            }),
        }


class CambiarEstadoCategoriaForm(forms.ModelForm):
    """Habilita o deshabilita una categoría sin eliminarla (eliminado lógico)."""

    class Meta:
        model = TicketCategory
        fields = ['is_active']
        widgets = {
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


# ---------------------------------------------------------------------------
# Tickets
# ---------------------------------------------------------------------------

class TicketForm(forms.ModelForm):
    """Formulario del solicitante: describe la incidencia."""

    class Meta:
        model = Ticket
        fields = ['title', 'category', 'priority', 'description']
        widgets = {
            'title': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ej: El computador no enciende',
                'maxlength': 200,
                'autofocus': True,
            }),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'priority': forms.Select(attrs={'class': 'form-select'}),
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'placeholder': 'Explica qué ocurre, desde cuándo y qué has intentado.',
                'rows': 6,
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        categorias = TicketCategory.objects.filter(is_active=True)
        if self.instance.category_id:
            categorias = categorias | TicketCategory.objects.filter(pk=self.instance.category_id)
        self.fields['category'].queryset = categorias.distinct()
        self.fields['category'].empty_label = 'Sin categoría'


class TicketGestionForm(TicketForm):
    """Formulario de administradores y técnicos: además gestiona estado y asignación."""

    class Meta(TicketForm.Meta):
        fields = ['title', 'category', 'priority', 'status', 'assigned_to', 'description']
        widgets = {
            **TicketForm.Meta.widgets,
            'status': forms.Select(attrs={'class': 'form-select'}),
            'assigned_to': forms.Select(attrs={'class': 'form-select'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['title'].widget.attrs.pop('autofocus', None)
        # Solo se puede asignar a quien tiene el permiso de atender tickets (grupo técnico).
        self.fields['assigned_to'].queryset = get_technicians()
        self.fields['assigned_to'].label_from_instance = lambda user: user.get_username()
        self.fields['assigned_to'].empty_label = 'Sin asignar'

    def clean(self):
        cleaned_data = super().clean()
        status = cleaned_data.get('status')
        if status == 'en_proceso' and not cleaned_data.get('assigned_to'):
            self.add_error('assigned_to', 'Un ticket en proceso debe tener un técnico asignado.')
        return cleaned_data


class TicketFiltroForm(forms.Form):
    """Criterios de búsqueda del listado de tickets (no guarda datos, por eso no es ModelForm)."""

    q = forms.CharField(
        label='Buscar',
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Título, descripción o solicitante',
        }),
    )
    status = forms.ChoiceField(
        label='Estado',
        required=False,
        choices=[('', 'Todos')] + Ticket.STATUS_CHOICES,
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    priority = forms.ChoiceField(
        label='Prioridad',
        required=False,
        choices=[('', 'Todas')] + Ticket.PRIORITY_CHOICES,
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    category = forms.ModelChoiceField(
        label='Categoría',
        required=False,
        queryset=TicketCategory.objects.all(),
        empty_label='Todas',
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    desde = forms.DateField(
        label='Desde',
        required=False,
        widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
    )
    hasta = forms.DateField(
        label='Hasta',
        required=False,
        widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
    )

    def clean(self):
        cleaned_data = super().clean()
        desde, hasta = cleaned_data.get('desde'), cleaned_data.get('hasta')
        if desde and hasta and desde > hasta:
            self.add_error('hasta', 'La fecha "hasta" debe ser posterior a "desde".')
        return cleaned_data


# ---------------------------------------------------------------------------
# Comentarios
# ---------------------------------------------------------------------------

class TicketCommentForm(forms.ModelForm):
    class Meta:
        model = TicketComment
        fields = ['ticket', 'message']
        widgets = {
            'ticket': forms.Select(attrs={'class': 'form-select'}),
            'message': forms.Textarea(attrs={
                'class': 'form-control',
                'placeholder': 'Escribe el avance, la solución aplicada o la información solicitada.',
                'rows': 5,
            }),
        }

    def __init__(self, *args, tickets=None, **kwargs):
        super().__init__(*args, **kwargs)
        if tickets is not None:
            self.fields['ticket'].queryset = tickets


class TicketCommentEditForm(forms.ModelForm):
    """Al editar un comentario solo se cambia el mensaje, no el ticket al que pertenece."""

    class Meta:
        model = TicketComment
        fields = ['message']
        widgets = {
            'message': forms.Textarea(attrs={'class': 'form-control', 'rows': 5}),
        }


# ---------------------------------------------------------------------------
# Autenticación
# ---------------------------------------------------------------------------

class LoginForm(AuthenticationForm):
    username = forms.CharField(
        label='Usuario',
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Nombre de usuario',
            'autofocus': True,
            'autocomplete': 'username',
        }),
    )
    password = forms.CharField(
        label='Contraseña',
        strip=False,
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Contraseña',
            'autocomplete': 'current-password',
        }),
    )


class RegistroForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = ['username', 'first_name', 'last_name', 'email']
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Nombre de usuario'}),
            'first_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Nombre'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Apellido'}),
            'email': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'correo@ejemplo.cl'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['email'].required = True
        for name in ('password1', 'password2'):
            self.fields[name].widget = forms.PasswordInput(attrs={
                'class': 'form-control',
                'autocomplete': 'new-password',
            })


# ---------------------------------------------------------------------------
# Grupos y permisos
# ---------------------------------------------------------------------------

ACCIONES_PERMISO = {
    'add': 'Crear',
    'view': 'Ver',
    'change': 'Modificar',
    'delete': 'Eliminar',
}


class PermisoMultipleField(forms.ModelMultipleChoiceField):
    """Muestra cada permiso en español: "Crear", "Ver"... o el nombre del permiso propio."""

    def label_from_instance(self, permiso):
        accion = permiso.codename.split('_', 1)[0]
        modelo = permiso.content_type.model
        if accion in ACCIONES_PERMISO and permiso.codename == f'{accion}_{modelo}':
            return f'{ACCIONES_PERMISO[accion]} ({permiso.codename})'
        return f'{permiso.name} ({permiso.codename})'


class FormularioGrupo(forms.ModelForm):
    """Crea o edita un grupo: nombre, permisos asignados y usuarios que pertenecen a él."""

    permissions = PermisoMultipleField(
        label='Permisos',
        queryset=Permission.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        help_text='Los usuarios del grupo heredan todos los permisos marcados.',
    )
    usuarios = forms.ModelMultipleChoiceField(
        label='Usuarios del grupo',
        queryset=User.objects.order_by('username'),
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )

    class Meta:
        model = Group
        fields = ['name', 'permissions']
        labels = {'name': 'Nombre del grupo'}
        widgets = {
            'name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ej: supervisores',
                'maxlength': 150,
                'autofocus': True,
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['permissions'].queryset = (
            Permission.objects.select_related('content_type')
            .filter(
                # Permisos de la aplicación y de la administración de grupos y usuarios
                Q(content_type__app_label='soporte')
                | Q(content_type__app_label='auth', content_type__model__in=['group', 'user', 'permission'])
            )
            .order_by('content_type__app_label', 'content_type__model', 'codename')
        )
        self.fields['usuarios'].label_from_instance = lambda user: user.get_username()
        if self.instance.pk:
            self.fields['usuarios'].initial = self.instance.user_set.all()

    def permisos_por_modelo(self):
        """Agrupa las casillas de permisos por modelo para dibujarlas ordenadas en la plantilla."""
        grupos = {}
        for casilla in self['permissions']:
            permiso = casilla.data['value'].instance
            modelo = permiso.content_type.model_class()
            titulo = modelo._meta.verbose_name_plural.capitalize() if modelo else permiso.content_type.model
            grupos.setdefault(f'{titulo} ({permiso.content_type.app_label})', []).append(casilla)
        return grupos.items()

    def save(self, commit=True):
        grupo = super().save(commit=commit)
        if commit:
            grupo.user_set.set(self.cleaned_data['usuarios'])
        return grupo

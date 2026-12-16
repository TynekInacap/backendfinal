from django.conf import settings
from django.db import models
from django.utils import timezone


class TicketCategory(models.Model):
    name = models.CharField('Nombre', max_length=100, unique=True)
    description = models.TextField('Descripción', blank=True)
    is_active = models.BooleanField('Habilitada', default=True)
    created_at = models.DateTimeField('Fecha de creación', default=timezone.now)

    class Meta:
        verbose_name = 'Categoría'
        verbose_name_plural = 'Categorías'
        ordering = ['name']

    def __str__(self):
        return self.name


class Ticket(models.Model):
    PRIORITY_CHOICES = [
        ('baja', 'Baja'),
        ('media', 'Media'),
        ('alta', 'Alta'),
        ('critica', 'Crítica'),
    ]

    STATUS_CHOICES = [
        ('abierto', 'Abierto'),
        ('en_proceso', 'En proceso'),
        ('pendiente', 'Pendiente'),
        ('resuelto', 'Resuelto'),
        ('cerrado', 'Cerrado'),
    ]

    title = models.CharField('Título', max_length=200)
    description = models.TextField('Descripción')
    category = models.ForeignKey(
        TicketCategory,
        verbose_name='Categoría',
        related_name='tickets',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name='Técnico asignado',
        related_name='assigned_tickets',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    priority = models.CharField('Prioridad', max_length=20, choices=PRIORITY_CHOICES, default='media')
    status = models.CharField('Estado', max_length=20, choices=STATUS_CHOICES, default='abierto')
    created_by = models.CharField('Solicitante', max_length=150, default='usuario')
    created_at = models.DateTimeField('Fecha de creación', default=timezone.now)
    updated_at = models.DateTimeField('Última actualización', auto_now=True)

    class Meta:
        verbose_name = 'Ticket'
        verbose_name_plural = 'Tickets'
        ordering = ['-created_at']
        # Además de los 4 permisos CRUD que Django crea (add, view, change, delete),
        # se definen permisos propios del negocio que se asignan a los grupos.
        permissions = [
            ('view_all_tickets', 'Puede ver los tickets de todos los usuarios'),
            ('edit_any_ticket', 'Puede editar cualquier ticket'),
            ('manage_ticket', 'Puede gestionar el estado y el técnico asignado'),
            ('claim_ticket', 'Puede reclamar tickets libres'),
        ]

    def __str__(self):
        return f'#{self.pk} {self.title}'


class TicketStatusHistory(models.Model):
    ticket = models.ForeignKey(
        Ticket, verbose_name='Ticket', related_name='status_history', on_delete=models.CASCADE
    )
    previous_status = models.CharField('Estado anterior', max_length=20, blank=True, default='')
    new_status = models.CharField('Estado nuevo', max_length=20, choices=Ticket.STATUS_CHOICES)
    changed_by = models.CharField('Modificado por', max_length=150)
    changed_at = models.DateTimeField('Fecha del cambio', default=timezone.now)

    class Meta:
        verbose_name = 'Historial de estado'
        verbose_name_plural = 'Historial de estados'
        ordering = ['-changed_at']

    def __str__(self):
        return f'{self.ticket.title}: {self.get_previous_status_display()} -> {self.get_new_status_display()}'

    def get_previous_status_display(self):
        return dict(Ticket.STATUS_CHOICES).get(self.previous_status, 'Nuevo')


class TicketComment(models.Model):
    ticket = models.ForeignKey(
        Ticket, verbose_name='Ticket', related_name='comments', on_delete=models.CASCADE
    )
    author = models.CharField('Autor', max_length=150)
    message = models.TextField('Mensaje')
    created_at = models.DateTimeField('Fecha', default=timezone.now)

    class Meta:
        verbose_name = 'Comentario'
        verbose_name_plural = 'Comentarios'
        ordering = ['-created_at']
        permissions = [
            ('moderate_ticketcomment', 'Puede editar o eliminar comentarios de otros usuarios'),
        ]

    def __str__(self):
        return f'{self.author} - {self.ticket.title}'

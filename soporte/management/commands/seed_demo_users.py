from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand
from django.utils import timezone

from soporte.models import Ticket, TicketCategory, TicketComment, TicketStatusHistory
from soporte.roles import ensure_default_roles

User = get_user_model()

DEMO_USERS = (
    # usuario, contraseña, rol, es superusuario
    ('admin', 'admin123', 'administrador', True),
    ('tecnico', 'tecnico123', 'tecnico', False),
    ('tecnico2', 'tecnico123', 'tecnico', False),
    ('usuario', 'usuario123', 'usuario', False),
    ('cliente2', 'usuario123', 'usuario', False),
)

CATEGORIAS = (
    ('Hardware', 'Equipos, periféricos y componentes físicos.'),
    ('Software', 'Aplicaciones, sistemas operativos y licencias.'),
    ('Redes', 'Conectividad, internet y acceso a la red.'),
    ('Cuentas y accesos', 'Usuarios, contraseñas y permisos de acceso.'),
)

# título, descripción, categoría, prioridad, solicitante, técnico, estados recorridos, días atrás
TICKETS = (
    ('El computador no enciende', 'Al presionar el botón de encendido no ocurre nada. La luz del cargador está encendida.',
     'Hardware', 'alta', 'usuario', None, ['abierto'], 1),
    ('No puedo ingresar al correo', 'Me aparece "contraseña incorrecta" aunque la cambié ayer.',
     'Cuentas y accesos', 'media', 'usuario', 'tecnico', ['abierto', 'en_proceso'], 3),
    ('Internet intermitente en oficina 2', 'La conexión WiFi se corta cada 10 minutos aproximadamente.',
     'Redes', 'critica', 'cliente2', 'tecnico2', ['abierto', 'en_proceso', 'pendiente'], 5),
    ('Instalar Office en notebook nuevo', 'Necesito Word y Excel para el notebook asignado esta semana.',
     'Software', 'baja', 'cliente2', 'tecnico', ['abierto', 'en_proceso', 'resuelto'], 8),
    ('Impresora atasca papel', 'La impresora del segundo piso atasca hojas en la bandeja 2.',
     'Hardware', 'media', 'usuario', 'tecnico2', ['abierto', 'en_proceso', 'resuelto', 'cerrado'], 12),
)


class Command(BaseCommand):
    help = 'Crea grupos con sus permisos, cuentas de demostración, categorías y tickets de ejemplo.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--reset-permisos', action='store_true',
            help='Restablece los permisos iniciales de los grupos administrador, tecnico y usuario.',
        )

    def handle(self, *args, **options):
        ensure_default_roles(reset=options['reset_permisos'])
        self.stdout.write('Grupos administrador, tecnico y usuario listos con sus permisos.')
        usuarios = {}
        for username, password, role_name, superuser in DEMO_USERS:
            role, _ = Group.objects.get_or_create(name=role_name)
            user = User.objects.filter(username=username).first()
            if user is None:
                user = User.objects.create_user(username=username, password=password)
                self.stdout.write(f'Cuenta creada: {username} / {password} ({role_name})')
            else:
                self.stdout.write(f'Cuenta existente, contraseña conservada: {username}')
            if superuser and not user.is_superuser:
                user.is_staff = user.is_superuser = True
                user.save()
            user.groups.add(role)
            usuarios[username] = user

        categorias = {}
        for name, description in CATEGORIAS:
            categorias[name], _ = TicketCategory.objects.get_or_create(
                name=name, defaults={'description': description}
            )

        if Ticket.objects.exists():
            self.stdout.write('Ya existen tickets: no se crean tickets de ejemplo.')
        else:
            ahora = timezone.now()
            for title, description, categoria, prioridad, solicitante, tecnico, estados, dias in TICKETS:
                fecha = ahora - timedelta(days=dias)
                ticket = Ticket.objects.create(
                    title=title, description=description, category=categorias[categoria],
                    priority=prioridad, status=estados[-1], created_by=solicitante,
                    assigned_to=usuarios.get(tecnico), created_at=fecha,
                )
                anterior = ''
                for paso, estado in enumerate(estados):
                    TicketStatusHistory.objects.create(
                        ticket=ticket, previous_status=anterior, new_status=estado,
                        changed_by=solicitante if paso == 0 else tecnico,
                        changed_at=fecha + timedelta(hours=paso * 5),
                    )
                    anterior = estado
                if tecnico:
                    TicketComment.objects.create(
                        ticket=ticket, author=tecnico,
                        message='Revisé el caso y estoy trabajando en la solución.',
                        created_at=fecha + timedelta(hours=6),
                    )
            self.stdout.write(f'{len(TICKETS)} tickets de ejemplo creados.')

        self.stdout.write(self.style.SUCCESS('Datos de demostración preparados.'))

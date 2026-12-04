# Proyecto 14 · Sistema de Tickets de Soporte

**Programación Backend · INACAP 2026 · Evaluación N° 3: CRUD manual y navegación**

Mesa de ayuda construida con Django que centraliza la gestión de incidencias de soporte. Los clientes registran tickets, los técnicos los atienden y cada cambio de estado queda en un historial de auditoría. El proyecto es acumulativo: incluye el modelo de datos, las migraciones, la API REST con serializers y ViewSets, la configuración con `.env` y los scripts SQL de las evaluaciones anteriores. A eso suma el **CRUD web completo con vistas basadas en clases (CBV)**.

---

## Tecnologías

| Componente | Versión |
| --- | --- |
| Python | 3.15 |
| Django | 6.1.2 |
| Django REST Framework | 3.18.3 |
| python-decouple | 3.8 |
| mysqlclient / MySQL | 2.3.0 |

---

## Instalación y ejecución

1. **Clonar el repositorio y entrar en la carpeta**

   ```
   git clone <URL_DEL_REPOSITORIO>
   cd Backend3
   ```

2. **Crear y activar el ambiente virtual**

   ```
   python -m venv .venv
   .\.venv\Scripts\Activate
   ```

   Si PowerShell bloquea el script: `Set-ExecutionPolicy Bypass -Scope CurrentUser`

3. **Instalar dependencias**

   ```
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```

4. **Configurar variables de entorno**: copiar `.env.example` a `.env` y completar los valores (ver [Variables de entorno](#variables-de-entorno)).

5. **Crear la base de datos MySQL**: ejecutar como root, en orden:

   ```
   sql/01_crear_base_datos.sql
   sql/02_crear_usuario_y_permisos.sql
   ```

   > Para desarrollo sin MySQL se puede usar `DB_ENGINE=sqlite3` en el `.env`.

6. **Aplicar migraciones y cargar datos de demostración**

   ```
   python manage.py migrate
   python manage.py seed_demo_users
   ```

7. **Iniciar el servidor**

   ```
   python manage.py runserver
   ```

   Abrir http://127.0.0.1:8000/

8. **Ejecutar las pruebas automáticas** (38 tests)

   ```
   python manage.py test soporte
   ```

### Cuentas de demostración (creadas por `seed_demo_users`)

| Usuario | Contraseña | Rol |
| --- | --- | --- |
| admin | admin123 | Administrador (también superusuario de `/admin/`) |
| tecnico / tecnico2 | tecnico123 | Técnico |
| usuario / cliente2 | usuario123 | Usuario (cliente) |

---

## Variables de entorno

`motor_django/settings.py` lee todos los datos sensibles con `decouple.config()`:

| Variable | Descripción |
| --- | --- |
| `SECRET_KEY` | Clave secreta de Django |
| `DEBUG` | `True` en desarrollo, `False` en producción |
| `ALLOWED_HOSTS` | Hosts permitidos, separados por coma |
| `DB_ENGINE` | `mysql` o `sqlite3` |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | Conexión a MySQL |

> Con `DEBUG=False`, el servidor de desarrollo no entrega los archivos de `static/`. En ese caso hay que ejecutar `python manage.py runserver --insecure`.

---

## Modelo de datos

```
TicketCategory 1 ──── * Ticket * ──── 0..1 User (técnico asignado)
                         │
                         ├── 1 ──── * TicketComment
                         └── 1 ──── * TicketStatusHistory
```

| Entidad | Descripción | Reglas de integridad |
| --- | --- | --- |
| `TicketCategory` | Clasificación de las incidencias | Nombre único; se puede deshabilitar sin borrarla (`is_active`) |
| `Ticket` | Incidencia de soporte | Estado y prioridad con valores fijos (`choices`); al borrar la categoría el ticket queda sin categoría (`SET_NULL`) |
| `TicketComment` | Seguimiento escrito de un ticket | Se borra junto con su ticket (`CASCADE`) |
| `TicketStatusHistory` | Auditoría de cambios de estado | Se genera automáticamente; se borra junto con su ticket (`CASCADE`) |

Los perfiles de acceso se manejan con los grupos de Django: `administrador`, `tecnico` y `usuario`.

---

## CRUD web con vistas basadas en clases

Todas las vistas están en `soporte/views.py`, registradas en `soporte/urls.py` con nombre (`name=`) y con plantillas en `soporte/templates/soporte/<entidad>/`.

### Tickets

| Operación | Vista (CBV) | URL | Nombre de ruta |
| --- | --- | --- | --- |
| Listar (con filtros y paginación) | `TicketListView` (ListView) | `/tickets/` | `ticket_lista` |
| Ver detalle | `TicketDetailView` (DetailView) | `/tickets/<pk>/` | `ticket_detalle` |
| Crear | `TicketCreateView` (CreateView) | `/tickets/crear/` | `ticket_crear` |
| Modificar | `TicketUpdateView` (UpdateView) | `/tickets/<pk>/editar/` | `ticket_editar` |
| Eliminar con confirmación | `TicketDeleteView` (DeleteView) | `/tickets/<pk>/eliminar/` | `ticket_eliminar` |
| Reclamar (técnico) | `TicketReclamarView` (View, POST) | `/tickets/<pk>/reclamar/` | `ticket_reclamar` |

### Categorías

| Operación | Vista (CBV) | URL | Nombre de ruta |
| --- | --- | --- | --- |
| Listar | `CategoriaListView` (ListView) | `/categorias/` | `categoria_lista` |
| Ver detalle | `CategoriaDetailView` (DetailView) | `/categorias/<pk>/` | `categoria_detalle` |
| Crear | `CategoriaCreateView` (CreateView) | `/categorias/crear/` | `categoria_crear` |
| Modificar | `CategoriaUpdateView` (UpdateView) | `/categorias/<pk>/editar/` | `categoria_editar` |
| Eliminar con confirmación | `CategoriaDeleteView` (DeleteView) | `/categorias/<pk>/eliminar/` | `categoria_eliminar` |
| Habilitar / deshabilitar | `CategoriaCambiarEstadoView` (UpdateView, POST) | `/categorias/<pk>/cambiar_estado/` | `categoria_cambiar_estado` |

### Comentarios

| Operación | Vista (CBV) | URL | Nombre de ruta |
| --- | --- | --- | --- |
| Listar | `ComentarioListView` (ListView) | `/comentarios/` | `comentario_lista` |
| Ver detalle | `ComentarioDetailView` (DetailView) | `/comentarios/<pk>/` | `comentario_detalle` |
| Crear | `ComentarioCreateView` (CreateView) | `/comentarios/crear/?ticket=<pk>` | `comentario_crear` |
| Modificar | `ComentarioUpdateView` (UpdateView) | `/comentarios/<pk>/editar/` | `comentario_editar` |
| Eliminar con confirmación | `ComentarioDeleteView` (DeleteView) | `/comentarios/<pk>/eliminar/` | `comentario_eliminar` |

### Historial de estados

| Operación | Vista (CBV) | URL | Nombre de ruta |
| --- | --- | --- | --- |
| Listar | `HistorialListView` (ListView) | `/historial/` | `historial_lista` |
| Ver detalle | `HistorialDetailView` (DetailView) | `/historial/<pk>/` | `historial_detalle` |

#### Justificación técnica: el historial no tiene CreateView, UpdateView ni DeleteView

`TicketStatusHistory` es un **registro de auditoría**. El enunciado del proyecto exige que "determinados eventos producirán cambios de estado que deberán quedar registrados para efectos de auditoría y seguimiento" y que el sistema mantenga "datos históricos consistentes". Para cumplirlo:

- **No se crea a mano (sin CreateView):** cada registro lo genera el sistema (`roles.register_status_change`) al crear un ticket, al reclamarlo o al cambiar su estado desde `TicketUpdateView` o desde la API. Así siempre corresponde a un cambio real, con el responsable y la fecha correctos.
- **No se modifica (sin UpdateView):** si un registro de auditoría se pudiera editar, dejaría de ser una prueba confiable de lo ocurrido.
- **No se elimina de forma individual (sin DeleteView):** borrar un registro dejaría huecos en la trazabilidad. Solo desaparece cuando el administrador elimina el ticket completo (`on_delete=CASCADE`).

La API mantiene el mismo criterio: `TicketStatusHistoryViewSet` es un `ReadOnlyModelViewSet` y responde `405 Method Not Allowed` a POST, PUT y DELETE. Las otras tres entidades tienen las cinco vistas completas.

---

## Formularios (`soporte/forms.py`)

Todos los formularios están centralizados en `soporte/forms.py`; ninguno se define en `views.py`. Los de creación y edición son `ModelForm`, declaran `fields` explícitamente y personalizan cada control con `widgets` y atributos HTML (`class`, `placeholder`, `rows`, `maxlength`, `autofocus`, `type`, `autocomplete`).

| Formulario | Tipo | Uso | Widgets |
| --- | --- | --- | --- |
| `TicketCategoryForm` | ModelForm | Crear y editar categorías | TextInput, Textarea |
| `CambiarEstadoCategoriaForm` | ModelForm | Habilitar o deshabilitar una categoría | CheckboxInput |
| `TicketForm` | ModelForm | Crear ticket; edición por el solicitante | TextInput, Select, Textarea |
| `TicketGestionForm` | ModelForm | Edición por administrador o técnico (estado y asignación) | TextInput, Select, Textarea |
| `TicketCommentForm` | ModelForm | Crear comentario | Select, Textarea |
| `TicketCommentEditForm` | ModelForm | Editar comentario (solo el mensaje) | Textarea |
| `TicketFiltroForm` | Form | Búsqueda en el listado de tickets | TextInput, Select, DateInput |
| `LoginForm` | AuthenticationForm | Inicio de sesión | TextInput, PasswordInput |
| `RegistroForm` | UserCreationForm | Registro de cuentas | TextInput, EmailInput, PasswordInput |

Los formularios también validan reglas de negocio. Por ejemplo, un ticket "En proceso" debe tener técnico asignado, la fecha "hasta" del filtro no puede ser anterior a "desde" y el nombre de categoría no puede repetirse.

### Separación de responsabilidades

| Archivo | Responsabilidad |
| --- | --- |
| `models.py` | Estructura de datos y reglas de integridad |
| `forms.py` | Campos expuestos al usuario, widgets y validación de formularios |
| `views.py` | CBV del CRUD web y vistas generales |
| `roles.py` | Reglas de acceso por perfil, compartidas por la web y la API |
| `serializer.py` / `view_sets.py` | API REST |
| `urls.py` | Registro de rutas web y del enrutador de la API |
| `templates/` | Presentación (HTML) |

---

## Navegación e interfaz

- **Vista pública:** `/` es la página de bienvenida; es la única accesible sin iniciar sesión, además de login y registro.
- **Menú principal** (en `base.html`): Inicio, Dashboard, Tickets, Categorías, Comentarios, Historial y Cerrar sesión. La sección activa queda resaltada.
- Cada pantalla tiene botones para pasar de una operación a otra: Nuevo, Ver, Editar, Eliminar, Volver, Cancelar e Ir al ticket.
- **Eliminar** siempre pasa por una pantalla de confirmación antes de borrar.
- Las operaciones muestran mensajes de éxito o error (framework `messages`).
- Hay páginas personalizadas para `404` (ruta inexistente) y `403` (sin permisos).

### Permisos por perfil

| Acción | Usuario | Técnico | Administrador |
| --- | --- | --- | --- |
| Ver tickets | Solo los propios | Todos | Todos |
| Crear ticket | ✔ | ✔ | ✔ |
| Editar ticket | Propio, abierto y sin técnico | Los asignados a él | Todos |
| Eliminar ticket | ✘ | ✘ | ✔ |
| Reclamar ticket | ✘ | Libres (abiertos o pendientes) | ✘ |
| Crear, editar o eliminar categorías | ✘ | ✘ | ✔ |
| Comentar | En tickets visibles | En tickets visibles | ✔ |
| Editar o eliminar comentario | Los propios | Los propios | Todos |

---

## API REST (acumulativa)

Disponible en `/api/` con `DefaultRouter`; requiere sesión iniciada.

| Endpoint | ViewSet | Métodos |
| --- | --- | --- |
| `/api/tickets/` | `TicketViewSet` | GET, POST, PUT, PATCH, DELETE · `POST /api/tickets/<pk>/claim/` |
| `/api/categories/` | `TicketCategoryViewSet` | GET (todos) · POST, PUT, PATCH, DELETE (administrador) |
| `/api/comments/` | `TicketCommentViewSet` | GET, POST, PUT, PATCH, DELETE |
| `/api/status-history/` | `TicketStatusHistoryViewSet` | GET (solo lectura) |

---

## Estructura del proyecto

```
Backend3/
├── motor_django/          # settings.py, urls.py (configuración del proyecto)
├── soporte/
│   ├── models.py          # modelo de datos
│   ├── forms.py           # TODOS los formularios
│   ├── views.py           # CBV del CRUD + bienvenida, dashboard, registro
│   ├── roles.py           # reglas de acceso por perfil
│   ├── serializer.py      # serializers DRF
│   ├── view_sets.py       # ViewSets DRF
│   ├── urls.py            # rutas web + enrutador API
│   ├── context_processors.py
│   ├── migrations/
│   ├── fixtures/initial_categories.json
│   ├── management/commands/seed_demo_users.py
│   ├── templates/
│   │   ├── base.html, bienvenida.html, dashboard.html, 403.html, 404.html
│   │   ├── registration/  (login.html, registro.html)
│   │   └── soporte/       (ticket/, categoria/, comentario/, historial/)
│   └── tests.py
├── static/css/estilos.css
├── sql/                   # scripts de base de datos y usuario
├── .env.example
├── requirements.txt
├── evidencias/capturas/   # capturas originales (navegador + terminal)
└── evidencias.pdf         # evidencias de la evaluación
```

---

## Evidencias

El archivo `evidencias.pdf`, junto a este README, contiene capturas con la URL visible en el navegador y el registro del servidor (solicitud HTTP, ruta y código de respuesta) para cada punto: vista pública, ListView, DetailView, CreateView, UpdateView, DeleteView y la navegación entre pantallas.

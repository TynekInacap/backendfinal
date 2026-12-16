# Proyecto 14 · Sistema de Tickets de Soporte

**Programación Backend · INACAP 2026 · Evaluación N° 4: API RESTful con integración a base de datos**

Mesa de ayuda construida con Django que centraliza la gestión de incidencias de soporte. Los clientes registran tickets, los técnicos los atienden y cada cambio de estado queda en un historial de auditoría.

El proyecto es acumulativo y mantiene todo lo de las evaluaciones anteriores:

| Evaluación | Contenido |
| --- | --- |
| N° 1 | Ambiente virtual, repositorio, proyecto y app Django, página de bienvenida |
| N° 2 | Modelo de datos, migraciones, serializers, ViewSets, routers (API REST), `.env` y scripts SQL |
| N° 3 | CRUD web con vistas basadas en clases (CBV), formularios personalizados y navegación |
| **N° 4** | **Autenticación, sesiones, permisos CRUD con `PermissionRequiredMixin`, grupos de usuarios, seguridad y documentación OpenAPI (Swagger y ReDoc con drf-yasg)** |

### Accesos rápidos (con el servidor corriendo)

| Recurso | URL |
| --- | --- |
| Bienvenida (pública) | http://127.0.0.1:8000/ |
| Iniciar sesión | http://127.0.0.1:8000/login/ |
| Dashboard | http://127.0.0.1:8000/dashboard/ |
| Grupos y permisos | http://127.0.0.1:8000/grupos/ |
| API REST | http://127.0.0.1:8000/api/ |
| **Swagger UI** | http://127.0.0.1:8000/swagger/ |
| **ReDoc** | http://127.0.0.1:8000/redoc/ |
| Esquema OpenAPI (JSON / YAML) | http://127.0.0.1:8000/swagger.json · http://127.0.0.1:8000/swagger.yaml |
| Administrador de Django | http://127.0.0.1:8000/admin/ |

---

## Tecnologías

| Componente | Versión |
| --- | --- |
| Python | 3.15 |
| Django | 6.1.2 |
| Django REST Framework | 3.18.3 |
| drf-yasg (OpenAPI 2.0: Swagger UI y ReDoc) | 1.21.18 |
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

5. **Crear la base de datos MySQL** (iniciar WAMP primero): ejecutar como root, en orden:

   ```
   scripts_sql/01_crear_base_datos.sql
   scripts_sql/02_crear_usuario_y_permisos.sql
   ```

   Después de migrar se puede ejecutar `scripts_sql/03_consultar_grupos_y_permisos.sql` para revisar en MySQL los grupos, sus permisos, los usuarios y las sesiones activas.

   > Para desarrollo sin MySQL se puede usar `DB_ENGINE=sqlite3` en el `.env`.

6. **Aplicar migraciones y cargar datos de demostración**

   ```
   python manage.py migrate
   python manage.py seed_demo_users
   ```

   `migrate` crea los permisos de cada modelo y los grupos `administrador`, `tecnico` y `usuario` con sus permisos iniciales. `seed_demo_users` crea las cuentas de prueba y los datos de ejemplo. Para volver a los permisos iniciales después de cambiarlos desde la pantalla de grupos: `python manage.py seed_demo_users --reset-permisos`.

7. **Iniciar el servidor**

   ```
   python manage.py runserver
   ```

   Abrir http://127.0.0.1:8000/

8. **Ejecutar las pruebas automáticas** (59 tests)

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
| `SESSION_COOKIE_AGE` | Duración de la sesión en segundos (por defecto 3600) |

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

Además de los 4 permisos CRUD que Django crea para cada modelo, `Ticket` y `TicketComment` declaran permisos propios en `Meta.permissions` (ver [Permisos](#permisos)).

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
| `roles.py` | Grupos con sus permisos iniciales y reglas de acceso por registro, compartidas por la web y la API |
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

---

## Autenticación y sesiones

| Elemento | Implementación |
| --- | --- |
| Login | `IniciarSesionView` (`LoginView` con `LoginForm`) en `/login/`. Guarda en la sesión la hora de inicio y reinicia el contador de visitas. |
| Logout | `CerrarSesionView` (`LogoutView`) en `/logout/`. Solo acepta **POST** con token CSRF (botón "Cerrar sesión" del menú); un GET responde 405. Borra la sesión y redirige a la bienvenida. |
| Registro | `/registro/`: crea la cuenta, la agrega al grupo `usuario` e inicia sesión. |
| Redirecciones | `LOGIN_URL = 'login'`, `LOGIN_REDIRECT_URL = 'dashboard'`, `LOGOUT_REDIRECT_URL = 'bienvenida'`. Si se pide una ruta protegida sin sesión, Django redirige a `/login/?next=<ruta>` y, tras iniciar sesión, vuelve a esa ruta. |
| Protección de recursos | Todas las vistas, salvo bienvenida, login y registro, exigen sesión (`LoginRequiredMixin` / `@login_required`). La API (`IsAuthenticated` + permisos) y la documentación OpenAPI también. |
| Sesiones | Se guardan en la base de datos (`SESSION_ENGINE = db`, tabla `django_session`), expiran a la hora (`SESSION_COOKIE_AGE`) o al cerrar el navegador (`SESSION_EXPIRE_AT_BROWSER_CLOSE`). La cookie es `HttpOnly`. |
| Datos en sesión | `request.session` guarda la hora de inicio de sesión y un contador de visitas al dashboard. Ambos se muestran en el panel "Tu sesión" junto con la fecha de expiración. |

---

## Permisos

La autorización usa el sistema nativo de Django. Cada vista exige un permiso y los usuarios lo obtienen por pertenecer a un grupo.

### Permisos disponibles

Django crea automáticamente 4 permisos CRUD por modelo: `add_`, `view_`, `change_` y `delete_` (por ejemplo, `soporte.add_ticket`). Se agregan estos permisos propios del negocio:

| Permiso | Modelo | Para qué sirve |
| --- | --- | --- |
| `soporte.view_all_tickets` | Ticket | Ver los tickets de todos los usuarios (sin él, solo los propios) |
| `soporte.edit_any_ticket` | Ticket | Editar cualquier ticket |
| `soporte.manage_ticket` | Ticket | Gestionar estado y técnico asignado (formulario `TicketGestionForm`) |
| `soporte.claim_ticket` | Ticket | Reclamar tickets libres; además define quién aparece como técnico asignable |
| `soporte.moderate_ticketcomment` | TicketComment | Editar o eliminar comentarios de otros usuarios |

### Protección de las vistas

- **CBV:** todas usan `LoginRequiredMixin` seguido de `PermissionRequiredMixin` con `permission_required`. Sin sesión, redirigen al login. Con sesión y sin el permiso, responden **403** con la página `403.html` (`handler403`).
- **FBV:** el dashboard usa `@login_required` + `@permission_required('soporte.view_ticket', raise_exception=True)`.
- **Reglas por registro:** cuando el permiso depende de un registro concreto, la vista sobrescribe `has_permission()`: exige el permiso del modelo **y** la regla de `roles.py`. Por ejemplo, para editar un comentario se necesita `change_ticketcomment` y ser su autor o tener `moderate_ticketcomment`.
- **API:** `PermisosCRUD` (subclase de `DjangoModelPermissions` que además exige `view_` en GET) mapea cada método HTTP a su permiso CRUD. Las reglas por registro se aplican en `has_object_permission`.
- **Plantillas:** los botones Nuevo, Editar y Eliminar y el menú "Grupos" solo aparecen con el permiso (`{% if perms.soporte.delete_ticket %}`). Esto solo mejora la interfaz: la protección real está en el backend.

| Vista | Permiso requerido |
| --- | --- |
| `TicketListView`, `TicketDetailView`, `dashboard` | `soporte.view_ticket` |
| `TicketCreateView` | `soporte.add_ticket` |
| `TicketUpdateView` | `soporte.change_ticket` + regla `can_edit_ticket` |
| `TicketDeleteView` | `soporte.delete_ticket` |
| `TicketReclamarView` | `soporte.claim_ticket` |
| `CategoriaListView`, `CategoriaDetailView` | `soporte.view_ticketcategory` |
| `CategoriaCreateView` | `soporte.add_ticketcategory` |
| `CategoriaUpdateView`, `CategoriaCambiarEstadoView` | `soporte.change_ticketcategory` |
| `CategoriaDeleteView` | `soporte.delete_ticketcategory` |
| `ComentarioListView`, `ComentarioDetailView` | `soporte.view_ticketcomment` |
| `ComentarioCreateView` | `soporte.add_ticketcomment` |
| `ComentarioUpdateView` / `ComentarioDeleteView` | `soporte.change_ticketcomment` / `soporte.delete_ticketcomment` + regla `can_edit_comment` |
| `HistorialListView`, `HistorialDetailView` | `soporte.view_ticketstatushistory` |
| `ListadoGrupos`, `DetalleGrupo` | `auth.view_group` |
| `CrearGrupo` / `ActualizarGrupo` / `EliminarGrupo` | `auth.add_group` / `auth.change_group` / `auth.delete_group` |

---

## Usuarios y grupos

### Grupos base y diferenciación de perfiles

Los grupos se crean en la señal `post_migrate` (`soporte/apps.py` → `roles.ensure_default_roles`) con estos permisos iniciales (`roles.PERMISOS_POR_GRUPO`):

| Permiso | usuario | tecnico | administrador |
| --- | :---: | :---: | :---: |
| Ver / crear / modificar tickets (`view`, `add`, `change_ticket`) | ✔ | ✔ | ✔ |
| Ver todos los tickets (`view_all_tickets`) | ✘ | ✔ | ✔ |
| Gestionar estado y asignación (`manage_ticket`) | ✘ | ✔ | ✔ |
| Reclamar tickets (`claim_ticket`) | ✘ | ✔ | ✘ |
| Editar cualquier ticket (`edit_any_ticket`) | ✘ | ✘ | ✔ |
| Eliminar tickets (`delete_ticket`) | ✘ | ✘ | ✔ |
| Ver categorías (`view_ticketcategory`) | ✔ | ✔ | ✔ |
| Crear / modificar / eliminar categorías | ✘ | ✘ | ✔ |
| CRUD de comentarios propios | ✔ | ✔ | ✔ |
| Moderar comentarios ajenos (`moderate_ticketcomment`) | ✘ | ✘ | ✔ |
| Ver historial (`view_ticketstatushistory`) | ✔ | ✔ | ✔ |
| Administrar grupos (`auth.*_group`) y ver usuarios y permisos | ✘ | ✘ | ✔ |

En la práctica:

| Acción | Usuario | Técnico | Administrador |
| --- | --- | --- | --- |
| Ver tickets | Solo los propios | Todos | Todos |
| Editar ticket | Propio, abierto y sin técnico | Los asignados a él | Todos |
| Eliminar ticket | ✘ (403) | ✘ (403) | ✔ |
| Reclamar ticket | ✘ (403) | Libres (abiertos o pendientes) | ✘ |
| Crear, editar o eliminar categorías | ✘ (403) | ✘ (403) | ✔ |
| Editar o eliminar comentarios | Los propios | Los propios | Todos |
| Administrar grupos y permisos | ✘ (403) | ✘ (403) | ✔ |

Un usuario sin grupo no tiene permisos: puede iniciar sesión, pero cada sección responde 403.

### Administración de grupos (`/grupos/`)

CRUD web de grupos con CBV que heredan de `GrupoBaseMixin(LoginRequiredMixin, PermissionRequiredMixin)`:

| Operación | Vista (CBV) | URL | Nombre de ruta |
| --- | --- | --- | --- |
| Listar (con cantidad de usuarios y permisos) | `ListadoGrupos` | `/grupos/` | `grupo_lista` |
| Ver permisos y usuarios del grupo | `DetalleGrupo` | `/grupos/<pk>/` | `grupo_detalle` |
| Crear | `CrearGrupo` | `/grupos/crear/` | `grupo_crear` |
| Editar nombre, permisos y usuarios | `ActualizarGrupo` | `/grupos/<pk>/editar/` | `grupo_editar` |
| Eliminar con confirmación | `EliminarGrupo` | `/grupos/<pk>/eliminar/` | `grupo_eliminar` |

`FormularioGrupo` (`forms.py`) es un `ModelForm` de `Group` con:

- `permissions`: casillas (`CheckboxSelectMultiple`) con los permisos de la app y de grupos y usuarios, agrupadas por modelo y rotuladas en español ("Crear", "Ver", "Modificar", "Eliminar").
- `usuarios`: casillas con todos los usuarios. Se precargan los miembros actuales y, al guardar, `grupo.user_set.set(...)` reemplaza la lista.

Los grupos base (`administrador`, `tecnico`, `usuario`) no se pueden eliminar porque sostienen los perfiles del sistema, pero sí se pueden editar sus permisos y usuarios. También se pueden administrar desde `/admin/`.

---

## Seguridad

| Requisito | Implementación |
| --- | --- |
| Uso de `.env` | `settings.py` lee todos los datos sensibles con `decouple.config()` desde `.env`. |
| `SECRET_KEY` protegida | `SECRET_KEY = config('SECRET_KEY')`: no está en el código ni en el repositorio. |
| Credenciales desacopladas | Usuario, contraseña, host y puerto de MySQL vienen de `.env` (`DB_*`). |
| `.env.example` | Plantilla con las variables necesarias y valores de ejemplo, sin datos reales. |
| `.gitignore` | Excluye `.env` y `.env.*` (salvo `.env.example`), `.venv/`, `__pycache__/`, bases SQLite, `staticfiles/` y archivos de VS Code. |
| CSRF | Todos los formularios POST llevan `{% csrf_token %}`; el logout solo acepta POST. |
| Errores | Páginas propias para 403 y 404 (`handler403`, `handler404`), sin mostrar información del servidor. |
| Auditoría | El historial de estados es de solo lectura en la web, la API y el admin. |
| Cabeceras | `X_FRAME_OPTIONS = 'DENY'`, `SECURE_CONTENT_TYPE_NOSNIFF`, cookie de sesión `HttpOnly`. |

---

## Documentación OpenAPI (drf-yasg)

La API se documenta automáticamente con **drf-yasg** a partir de los ViewSets, los serializers y las rutas del router.

1. Instalación: `pip install drf-yasg` (incluido en `requirements.txt`) y `'drf_yasg'` en `INSTALLED_APPS`.
2. Configuración: `get_schema_view(openapi.Info(...))` en `motor_django/urls.py`, con título, versión, descripción, contacto y licencia.
3. Rutas (requieren sesión; sin ella redirigen al login):

| Ruta | Contenido |
| --- | --- |
| `/swagger/` | **Swagger UI**: documentación interactiva; permite probar cada endpoint con *Try it out* |
| `/redoc/` | **ReDoc**: documentación de referencia en tres columnas |
| `/swagger.json` / `/swagger.yaml` | Especificación OpenAPI generada |

4. Calidad de la documentación (`soporte/view_sets.py`):
   - Cada operación tiene `swagger_auto_schema` con resumen, descripción, **permiso requerido** y etiqueta (Tickets, Categorías, Comentarios, Historial de estados).
   - Se documentan las respuestas posibles: `200`/`201` con el serializer correspondiente, `204`, `400`, `403` y `404`.
   - Parámetros de consulta documentados en `GET /api/tickets/`: `status` y `priority` (con sus valores permitidos) y `category`.
   - Los modelos (`definitions`) muestran cada campo con su tipo, su título (`verbose_name`) y sus restricciones (`maxLength`, `enum`, `readOnly`).
5. Autenticación en Swagger: `SWAGGER_SETTINGS['USE_SESSION_AUTH'] = True`. El botón **Django Login** usa la sesión de Django, y Swagger envía el token CSRF en POST, PUT, PATCH y DELETE.

---

## API REST (acumulativa)

Disponible en `/api/` con `DefaultRouter`. Requiere sesión iniciada y el permiso CRUD de cada modelo, y está documentada en `/swagger/` y `/redoc/`.

| Endpoint | ViewSet | Métodos |
| --- | --- | --- |
| `/api/tickets/` | `TicketViewSet` | GET (filtros `?status=&priority=&category=`), POST, PUT, PATCH, DELETE · `POST /api/tickets/<pk>/claim/` |
| `/api/categories/` | `TicketCategoryViewSet` | GET (todos) · POST, PUT, PATCH, DELETE (con permisos de categoría) |
| `/api/comments/` | `TicketCommentViewSet` | GET, POST, PUT, PATCH, DELETE |
| `/api/status-history/` | `TicketStatusHistoryViewSet` | GET (solo lectura; otros métodos responden 405) |

---

## Estructura del proyecto

```
Backend3/
├── motor_django/          # settings.py, urls.py (configuración, Swagger y ReDoc)
├── soporte/
│   ├── models.py          # modelo de datos + permisos propios (Meta.permissions)
│   ├── forms.py           # TODOS los formularios (incluye FormularioGrupo)
│   ├── views.py           # CBV del CRUD, grupos, login/logout, dashboard, registro
│   ├── roles.py           # grupos, permisos iniciales y reglas de acceso
│   ├── apps.py            # señal post_migrate que crea los grupos con sus permisos
│   ├── serializer.py      # serializers DRF
│   ├── view_sets.py       # ViewSets DRF + permisos de la API + documentación OpenAPI
│   ├── urls.py            # rutas web + enrutador API
│   ├── context_processors.py
│   ├── migrations/
│   ├── fixtures/initial_categories.json
│   ├── management/commands/seed_demo_users.py
│   ├── templates/
│   │   ├── base.html, bienvenida.html, dashboard.html, 403.html, 404.html
│   │   ├── registration/  (login.html, registro.html)
│   │   └── soporte/       (ticket/, categoria/, comentario/, historial/, grupo/)
│   └── tests.py
├── static/css/estilos.css
├── scripts_sql/           # 01 base de datos, 02 usuario y permisos MySQL, 03 consultas de grupos y permisos
├── .env.example
├── requirements.txt
├── evidencias/
│   ├── capturas_eva4/     # capturas de la Evaluación 4 (navegador + terminal)
│   └── capturas/          # capturas de la Evaluación 3
└── evidencias.pdf         # evidencias de las evaluaciones 4 y 3
```

---

## Evidencias

`evidencias.pdf`, junto a este README, reúne 24 capturas de la Evaluación 4, tomadas con MySQL. Cada una muestra la URL en el navegador y el terminal del servidor con la solicitud HTTP y su código de respuesta:

| Evidencia obligatoria | Capturas |
|---|---|
| Inicio de sesión y redirección | 1 a 3 (`usuario`) |
| Cierre de sesión | 8 |
| Acceso autorizado | 4, 5 (`usuario` crea un ticket) y 9 (`tecnico` ve todos los tickets) |
| Acceso denegado por permisos (403) | 6 (`/grupos/`), 7 (`/categorias/crear/`) y 10 (`tecnico` intenta eliminar un ticket) |
| Administración de grupos | 11, 12, 14, 17 y 18 (`admin`) |
| Administración de permisos | 13, 15, 16 y 19 (Django admin) |
| Swagger operativo | 20 a 22 (parámetros, ejecución con respuesta 200 y respuestas documentadas) |
| ReDoc operativo | 23, y el esquema `/swagger.json` en la 24 |

Al final del PDF, como anexo, siguen las 36 capturas de la Evaluación 3 (A1 a A36). Las imágenes originales están en `evidencias/capturas_eva4/` y `evidencias/capturas/`.

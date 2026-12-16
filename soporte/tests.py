from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.test import TestCase
from django.urls import reverse

from .models import Ticket, TicketCategory, TicketComment, TicketStatusHistory

User = get_user_model()


class BaseSoporteTest(TestCase):
    def setUp(self):
        grupos = {n: Group.objects.get_or_create(name=n)[0] for n in ('administrador', 'tecnico', 'usuario')}
        self.admin = User.objects.create_user('admin', password='admin123')
        self.admin.groups.add(grupos['administrador'])
        self.tecnico = User.objects.create_user('tecnico', password='tecnico123')
        self.tecnico.groups.add(grupos['tecnico'])
        self.usuario = User.objects.create_user('usuario', password='usuario123')
        self.usuario.groups.add(grupos['usuario'])
        self.otro = User.objects.create_user('otro', password='usuario123')
        self.otro.groups.add(grupos['usuario'])

        self.categoria = TicketCategory.objects.create(name='Hardware', description='Equipos')
        self.ticket = Ticket.objects.create(
            title='PC no enciende', description='No prende', category=self.categoria, created_by='usuario'
        )
        self.comentario = TicketComment.objects.create(ticket=self.ticket, author='usuario', message='Hola')


class VistasPublicasTests(BaseSoporteTest):
    def test_bienvenida_es_publica(self):
        response = self.client.get(reverse('bienvenida'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Sistema de Tickets de Soporte')

    def test_vistas_crud_exigen_login(self):
        for nombre in ('dashboard', 'ticket_lista', 'categoria_lista', 'comentario_lista', 'historial_lista'):
            response = self.client.get(reverse(nombre))
            self.assertRedirects(response, f"{reverse('login')}?next={reverse(nombre)}")

    def test_login_y_registro_cargan(self):
        self.assertEqual(self.client.get(reverse('login')).status_code, 200)
        self.assertEqual(self.client.get(reverse('registro')).status_code, 200)

    def test_registro_crea_usuario_con_rol_usuario(self):
        response = self.client.post(reverse('registro'), {
            'username': 'nuevo', 'first_name': 'Ana', 'last_name': 'Pérez', 'email': 'ana@test.cl',
            'password1': 'ClaveSegura.2026', 'password2': 'ClaveSegura.2026',
        })
        self.assertRedirects(response, reverse('dashboard'))
        self.assertTrue(User.objects.get(username='nuevo').groups.filter(name='usuario').exists())

    def test_ruta_inexistente_muestra_404_generico(self):
        response = self.client.get('/no-existe/')
        self.assertContains(response, '404 - Página no encontrada', status_code=404)

    def test_ruta_sin_barra_final_redirige(self):
        response = self.client.get('/tickets')
        self.assertRedirects(response, '/tickets/', target_status_code=302)


class TicketCrudTests(BaseSoporteTest):
    def test_list_view_usuario_solo_ve_sus_tickets(self):
        Ticket.objects.create(title='Ajeno', description='x', created_by='otro')
        self.client.force_login(self.usuario)
        response = self.client.get(reverse('ticket_lista'))
        self.assertContains(response, 'PC no enciende')
        self.assertNotContains(response, 'Ajeno')

    def test_list_view_filtra_por_texto_y_estado(self):
        Ticket.objects.create(title='Red caida', description='x', created_by='otro', status='pendiente')
        self.client.force_login(self.admin)
        response = self.client.get(reverse('ticket_lista'), {'q': 'red', 'status': 'pendiente'})
        self.assertContains(response, 'Red caida')
        self.assertNotContains(response, 'PC no enciende')

    def test_detail_view(self):
        self.client.force_login(self.usuario)
        response = self.client.get(reverse('ticket_detalle', args=[self.ticket.pk]))
        self.assertContains(response, 'PC no enciende')

    def test_detail_view_de_ticket_ajeno_da_404(self):
        self.client.force_login(self.otro)
        response = self.client.get(reverse('ticket_detalle', args=[self.ticket.pk]))
        self.assertEqual(response.status_code, 404)

    def test_create_view_asigna_solicitante_y_registra_historial(self):
        self.client.force_login(self.usuario)
        response = self.client.post(reverse('ticket_crear'), {
            'title': 'Mouse roto', 'description': 'No funciona', 'category': self.categoria.pk, 'priority': 'baja',
        })
        ticket = Ticket.objects.get(title='Mouse roto')
        self.assertRedirects(response, reverse('ticket_detalle', args=[ticket.pk]))
        self.assertEqual(ticket.created_by, 'usuario')
        self.assertEqual(ticket.status, 'abierto')
        self.assertTrue(TicketStatusHistory.objects.filter(ticket=ticket, new_status='abierto').exists())

    def test_create_view_valida_campos_obligatorios(self):
        self.client.force_login(self.usuario)
        response = self.client.post(reverse('ticket_crear'), {'title': '', 'description': '', 'priority': 'baja'})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Ticket.objects.filter(title='').exists())

    def test_update_view_admin_cambia_estado_y_queda_en_historial(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse('ticket_editar', args=[self.ticket.pk]), {
            'title': 'PC no enciende', 'description': 'No prende', 'category': self.categoria.pk,
            'priority': 'alta', 'status': 'en_proceso', 'assigned_to': self.tecnico.pk,
        })
        self.assertRedirects(response, reverse('ticket_detalle', args=[self.ticket.pk]))
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.status, 'en_proceso')
        self.assertEqual(self.ticket.assigned_to, self.tecnico)
        self.assertTrue(TicketStatusHistory.objects.filter(
            ticket=self.ticket, previous_status='abierto', new_status='en_proceso', changed_by='admin').exists())

    def test_update_view_en_proceso_exige_tecnico(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse('ticket_editar', args=[self.ticket.pk]), {
            'title': 'PC', 'description': 'x', 'priority': 'alta', 'status': 'en_proceso', 'assigned_to': '',
        })
        self.assertContains(response, 'debe tener un técnico asignado')

    def test_update_view_usuario_edita_su_ticket_abierto_sin_cambiar_estado(self):
        self.client.force_login(self.usuario)
        self.client.post(reverse('ticket_editar', args=[self.ticket.pk]), {
            'title': 'PC no prende', 'description': 'x', 'priority': 'media', 'status': 'cerrado',
        })
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.title, 'PC no prende')
        self.assertEqual(self.ticket.status, 'abierto')

    def test_update_view_tecnico_no_asignado_recibe_403(self):
        self.client.force_login(self.tecnico)
        response = self.client.get(reverse('ticket_editar', args=[self.ticket.pk]))
        self.assertEqual(response.status_code, 403)

    def test_delete_view_pide_confirmacion_y_elimina(self):
        self.client.force_login(self.admin)
        confirmacion = self.client.get(reverse('ticket_eliminar', args=[self.ticket.pk]))
        self.assertContains(confirmacion, '¿Seguro que deseas eliminar')
        self.assertTrue(Ticket.objects.filter(pk=self.ticket.pk).exists())
        response = self.client.post(reverse('ticket_eliminar', args=[self.ticket.pk]))
        self.assertRedirects(response, reverse('ticket_lista'))
        self.assertFalse(Ticket.objects.filter(pk=self.ticket.pk).exists())

    def test_delete_view_solo_administrador(self):
        self.client.force_login(self.usuario)
        self.assertEqual(self.client.post(reverse('ticket_eliminar', args=[self.ticket.pk])).status_code, 403)

    def test_tecnico_reclama_ticket(self):
        self.client.force_login(self.tecnico)
        self.client.post(reverse('ticket_reclamar', args=[self.ticket.pk]))
        self.ticket.refresh_from_db()
        self.assertEqual(self.ticket.assigned_to, self.tecnico)
        self.assertEqual(self.ticket.status, 'en_proceso')


class CategoriaCrudTests(BaseSoporteTest):
    def test_list_y_detail(self):
        self.client.force_login(self.usuario)
        self.assertContains(self.client.get(reverse('categoria_lista')), 'Hardware')
        self.assertContains(self.client.get(reverse('categoria_detalle', args=[self.categoria.pk])), 'Equipos')

    def test_create_update_delete_admin(self):
        self.client.force_login(self.admin)
        self.client.post(reverse('categoria_crear'), {'name': 'Redes', 'description': 'WiFi'})
        categoria = TicketCategory.objects.get(name='Redes')
        self.client.post(reverse('categoria_editar', args=[categoria.pk]), {'name': 'Redes LAN', 'description': 'x'})
        categoria.refresh_from_db()
        self.assertEqual(categoria.name, 'Redes LAN')
        self.assertContains(self.client.get(reverse('categoria_eliminar', args=[categoria.pk])), '¿Seguro')
        self.client.post(reverse('categoria_eliminar', args=[categoria.pk]))
        self.assertFalse(TicketCategory.objects.filter(pk=categoria.pk).exists())

    def test_eliminar_categoria_conserva_tickets(self):
        self.client.force_login(self.admin)
        self.client.post(reverse('categoria_eliminar', args=[self.categoria.pk]))
        self.ticket.refresh_from_db()
        self.assertIsNone(self.ticket.category)

    def test_nombre_duplicado_no_se_guarda(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse('categoria_crear'), {'name': 'Hardware'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(TicketCategory.objects.filter(name='Hardware').count(), 1)

    def test_cambiar_estado_deshabilita_y_oculta_a_usuarios(self):
        self.client.force_login(self.admin)
        self.client.post(reverse('categoria_cambiar_estado', args=[self.categoria.pk]), {'is_active': 'false'})
        self.categoria.refresh_from_db()
        self.assertFalse(self.categoria.is_active)
        self.client.force_login(self.usuario)
        response = self.client.get(reverse('categoria_lista'))
        self.assertNotIn(self.categoria, response.context['categorias'])

    def test_usuario_no_puede_crear_categorias(self):
        self.client.force_login(self.usuario)
        self.assertEqual(self.client.get(reverse('categoria_crear')).status_code, 403)


class ComentarioCrudTests(BaseSoporteTest):
    def test_list_y_detail(self):
        self.client.force_login(self.usuario)
        self.assertContains(self.client.get(reverse('comentario_lista')), 'Hola')
        self.assertContains(self.client.get(reverse('comentario_detalle', args=[self.comentario.pk])), 'Hola')

    def test_create_desde_ticket(self):
        self.client.force_login(self.usuario)
        url = reverse('comentario_crear') + f'?ticket={self.ticket.pk}'
        self.assertContains(self.client.get(url), f'value="{self.ticket.pk}" selected')
        response = self.client.post(url, {'ticket': self.ticket.pk, 'message': 'Sigue fallando'})
        self.assertRedirects(response, reverse('ticket_detalle', args=[self.ticket.pk]))
        self.assertEqual(TicketComment.objects.get(message='Sigue fallando').author, 'usuario')

    def test_no_puede_comentar_ticket_ajeno(self):
        self.client.force_login(self.otro)
        self.client.post(reverse('comentario_crear'), {'ticket': self.ticket.pk, 'message': 'intruso'})
        self.assertFalse(TicketComment.objects.filter(message='intruso').exists())

    def test_update_y_delete_por_autor(self):
        self.client.force_login(self.usuario)
        self.client.post(reverse('comentario_editar', args=[self.comentario.pk]), {'message': 'Editado'})
        self.comentario.refresh_from_db()
        self.assertEqual(self.comentario.message, 'Editado')
        self.client.post(reverse('comentario_eliminar', args=[self.comentario.pk]))
        self.assertFalse(TicketComment.objects.filter(pk=self.comentario.pk).exists())

    def test_tecnico_no_edita_comentario_ajeno(self):
        self.client.force_login(self.tecnico)
        self.assertEqual(self.client.get(reverse('comentario_editar', args=[self.comentario.pk])).status_code, 403)


class HistorialTests(BaseSoporteTest):
    def test_list_y_detail_solo_lectura(self):
        registro = TicketStatusHistory.objects.create(ticket=self.ticket, new_status='abierto', changed_by='usuario')
        self.client.force_login(self.usuario)
        self.assertContains(self.client.get(reverse('historial_lista')), 'PC no enciende')
        self.assertContains(self.client.get(reverse('historial_detalle', args=[registro.pk])), 'usuario')


class DashboardTests(BaseSoporteTest):
    def test_dashboard_muestra_indicadores(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse('dashboard'))
        self.assertEqual(response.context['stats']['total'], 1)
        self.assertEqual(response.context['stats']['abiertos'], 1)


class ApiTests(BaseSoporteTest):
    def test_api_requiere_autenticacion(self):
        self.assertIn(self.client.get('/api/tickets/').status_code, (401, 403))

    def test_indice_api_requiere_autenticacion(self):
        self.assertIn(self.client.get('/api/').status_code, (401, 403))
        self.client.force_login(self.usuario)
        self.assertEqual(self.client.get('/api/').status_code, 200)

    def test_api_lista_tickets(self):
        self.client.force_login(self.usuario)
        self.assertEqual(self.client.get('/api/tickets/').status_code, 200)

    def test_api_usuario_no_ve_ticket_ajeno(self):
        self.client.force_login(self.otro)
        self.assertEqual(self.client.get(f'/api/tickets/{self.ticket.pk}/').status_code, 404)

    def test_api_crea_ticket_con_solicitante_autenticado(self):
        self.client.force_login(self.usuario)
        response = self.client.post('/api/tickets/', {
            'title': 'API', 'description': 'desde api', 'priority': 'media', 'created_by': 'otro',
        })
        self.assertEqual(response.status_code, 201)
        self.assertEqual(Ticket.objects.get(title='API').created_by, 'usuario')

    def test_api_historial_es_solo_lectura(self):
        self.client.force_login(self.admin)
        response = self.client.post('/api/status-history/', {'ticket': self.ticket.pk, 'new_status': 'cerrado'})
        self.assertEqual(response.status_code, 405)

    def test_api_categorias_solo_admin_escribe(self):
        self.client.force_login(self.usuario)
        self.assertEqual(self.client.post('/api/categories/', {'name': 'X'}).status_code, 403)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.post('/api/categories/', {'name': 'X'}).status_code, 201)


# ===========================================================================
# Evaluación 4: autenticación, sesiones, permisos, grupos y OpenAPI
# ===========================================================================

class AutenticacionYSesionTests(BaseSoporteTest):
    def test_login_redirige_al_dashboard_y_guarda_datos_en_sesion(self):
        response = self.client.post(reverse('login'), {'username': 'usuario', 'password': 'usuario123'})
        self.assertRedirects(response, reverse('dashboard'), fetch_redirect_response=False)
        self.assertIn('inicio_sesion', self.client.session)
        self.client.get(reverse('dashboard'))
        self.client.get(reverse('dashboard'))
        self.assertEqual(self.client.session['visitas_dashboard'], 2)

    def test_login_incorrecto_no_inicia_sesion(self):
        response = self.client.post(reverse('login'), {'username': 'usuario', 'password': 'mala'})
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_logout_cierra_sesion_y_redirige(self):
        self.client.force_login(self.usuario)
        response = self.client.post(reverse('logout'))
        self.assertRedirects(response, reverse('bienvenida'))
        self.assertNotIn('_auth_user_id', self.client.session)
        self.assertRedirects(self.client.get(reverse('dashboard')), f"{reverse('login')}?next={reverse('dashboard')}")

    def test_logout_por_get_no_esta_permitido(self):
        self.client.force_login(self.usuario)
        self.assertEqual(self.client.get(reverse('logout')).status_code, 405)


class PermisosPorGrupoTests(BaseSoporteTest):
    def test_grupos_base_tienen_permisos_crud(self):
        self.assertTrue(self.usuario.has_perm('soporte.add_ticket'))
        self.assertFalse(self.usuario.has_perm('soporte.delete_ticket'))
        self.assertFalse(self.usuario.has_perm('soporte.view_all_tickets'))
        self.assertTrue(self.tecnico.has_perm('soporte.claim_ticket'))
        self.assertFalse(self.tecnico.has_perm('soporte.add_ticketcategory'))
        for permiso in ('soporte.delete_ticket', 'soporte.add_ticketcategory', 'auth.change_group'):
            self.assertTrue(self.admin.has_perm(permiso), permiso)

    def test_sin_grupo_no_hay_acceso(self):
        sin_grupo = User.objects.create_user('sin_grupo', password='x')
        self.client.force_login(sin_grupo)
        self.assertEqual(self.client.get(reverse('ticket_lista')).status_code, 403)
        self.assertEqual(self.client.get('/api/tickets/').status_code, 403)

    def test_quitar_permiso_al_grupo_restringe_la_vista(self):
        self.client.force_login(self.usuario)
        self.assertEqual(self.client.get(reverse('historial_lista')).status_code, 200)
        Group.objects.get(name='usuario').permissions.remove(
            Permission.objects.get(codename='view_ticketstatushistory')
        )
        self.usuario = User.objects.get(pk=self.usuario.pk)  # limpia la caché de permisos
        self.client.force_login(self.usuario)
        response = self.client.get(reverse('historial_lista'))
        self.assertContains(response, '403 - Acceso denegado', status_code=403)

    def test_permiso_directo_al_usuario_habilita_la_accion(self):
        self.client.force_login(self.usuario)
        self.assertEqual(self.client.get(reverse('categoria_crear')).status_code, 403)
        self.usuario.user_permissions.add(Permission.objects.get(codename='add_ticketcategory'))
        self.assertEqual(self.client.get(reverse('categoria_crear')).status_code, 200)

    def test_menu_muestra_grupos_solo_con_permiso(self):
        self.client.force_login(self.usuario)
        self.assertNotContains(self.client.get(reverse('dashboard')), reverse('grupo_lista'))
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse('dashboard')), reverse('grupo_lista'))


class GruposTests(BaseSoporteTest):
    def test_solo_con_permiso_se_administran_grupos(self):
        self.client.force_login(self.tecnico)
        for nombre in ('grupo_lista', 'grupo_crear'):
            self.assertEqual(self.client.get(reverse(nombre)).status_code, 403)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse('grupo_lista')).status_code, 200)

    def test_crear_grupo_con_permisos_y_usuarios(self):
        self.client.force_login(self.admin)
        ver = Permission.objects.get(codename='view_ticket')
        response = self.client.post(reverse('grupo_crear'), {
            'name': 'supervisores', 'permissions': [ver.pk], 'usuarios': [self.otro.pk],
        })
        grupo = Group.objects.get(name='supervisores')
        self.assertRedirects(response, reverse('grupo_detalle', args=[grupo.pk]))
        self.assertEqual(list(grupo.permissions.all()), [ver])
        self.assertTrue(self.otro.groups.filter(name='supervisores').exists())

    def test_editar_grupo_reemplaza_usuarios_y_permisos(self):
        self.client.force_login(self.admin)
        grupo = Group.objects.get(name='tecnico')
        reclamar = Permission.objects.get(codename='claim_ticket')
        self.client.post(reverse('grupo_editar', args=[grupo.pk]), {
            'name': 'tecnico', 'permissions': [reclamar.pk], 'usuarios': [self.tecnico.pk, self.otro.pk],
        })
        self.assertEqual(set(grupo.user_set.all()), {self.tecnico, self.otro})
        self.assertEqual(list(grupo.permissions.all()), [reclamar])

    def test_eliminar_grupo(self):
        self.client.force_login(self.admin)
        grupo = Group.objects.create(name='temporal')
        self.assertRedirects(self.client.post(reverse('grupo_eliminar', args=[grupo.pk])), reverse('grupo_lista'))
        self.assertFalse(Group.objects.filter(name='temporal').exists())

    def test_grupo_base_no_se_elimina(self):
        self.client.force_login(self.admin)
        grupo = Group.objects.get(name='usuario')
        self.client.post(reverse('grupo_eliminar', args=[grupo.pk]))
        self.assertTrue(Group.objects.filter(name='usuario').exists())


class ApiPermisosTests(BaseSoporteTest):
    def test_tecnico_reclama_por_api_y_usuario_no(self):
        self.client.force_login(self.usuario)
        self.assertEqual(self.client.post(f'/api/tickets/{self.ticket.pk}/claim/').status_code, 403)
        self.client.force_login(self.tecnico)
        self.assertEqual(self.client.post(f'/api/tickets/{self.ticket.pk}/claim/').status_code, 200)

    def test_solo_admin_elimina_tickets_por_api(self):
        self.client.force_login(self.tecnico)
        self.assertEqual(self.client.delete(f'/api/tickets/{self.ticket.pk}/').status_code, 403)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.delete(f'/api/tickets/{self.ticket.pk}/').status_code, 204)

    def test_filtros_de_la_api(self):
        Ticket.objects.create(title='Otro', description='x', status='cerrado', created_by='usuario')
        self.client.force_login(self.admin)
        response = self.client.get('/api/tickets/', {'status': 'cerrado'})
        self.assertEqual([t['title'] for t in response.json()], ['Otro'])


class DocumentacionOpenApiTests(BaseSoporteTest):
    def test_documentacion_exige_sesion(self):
        for url in ('/swagger/', '/redoc/', '/swagger.json'):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302, url)
            self.assertTrue(response['Location'].startswith(reverse('login')))

    def test_swagger_y_redoc_cargan(self):
        self.client.force_login(self.usuario)
        self.assertEqual(self.client.get('/swagger/').status_code, 200)
        self.assertEqual(self.client.get('/redoc/').status_code, 200)

    def test_esquema_openapi_documenta_endpoints_y_parametros(self):
        self.client.force_login(self.usuario)
        esquema = self.client.get('/swagger.json').json()
        self.assertEqual(esquema['info']['title'], 'API Mesa de Ayuda - Sistema de Tickets de Soporte')
        for ruta in ('/tickets/', '/tickets/{id}/', '/tickets/{id}/claim/', '/categories/',
                     '/comments/', '/status-history/'):
            self.assertIn(ruta, esquema['paths'])
        listar = esquema['paths']['/tickets/']['get']
        self.assertEqual(listar['summary'], 'Listar tickets')
        self.assertIn('status', [p['name'] for p in listar['parameters']])
        self.assertIn('403', listar['responses'])
        self.assertIn('Ticket', esquema['definitions'])

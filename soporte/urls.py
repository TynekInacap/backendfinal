from django.urls import include, path
from rest_framework import routers

from . import view_sets, views

# ---------------------------------------------------------------------------
# API REST (Evaluación 2)
# ---------------------------------------------------------------------------
enrutador = routers.DefaultRouter()
enrutador.register(r'categories', view_sets.TicketCategoryViewSet, basename='ticket-category')
enrutador.register(r'tickets', view_sets.TicketViewSet, basename='ticket')
enrutador.register(r'comments', view_sets.TicketCommentViewSet, basename='ticket-comment')
enrutador.register(r'status-history', view_sets.TicketStatusHistoryViewSet, basename='ticket-status-history')

urlpatterns = [
    # Vista pública y autenticación
    path('', views.bienvenida, name='bienvenida'),
    path('login/', views.IniciarSesionView.as_view(), name='login'),
    path('logout/', views.CerrarSesionView.as_view(), name='logout'),
    path('registro/', views.registro, name='registro'),
    path('dashboard/', views.dashboard, name='dashboard'),

    # CRUD Tickets
    path('tickets/', views.TicketListView.as_view(), name='ticket_lista'),
    path('tickets/crear/', views.TicketCreateView.as_view(), name='ticket_crear'),
    path('tickets/<int:pk>/', views.TicketDetailView.as_view(), name='ticket_detalle'),
    path('tickets/<int:pk>/editar/', views.TicketUpdateView.as_view(), name='ticket_editar'),
    path('tickets/<int:pk>/eliminar/', views.TicketDeleteView.as_view(), name='ticket_eliminar'),
    path('tickets/<int:pk>/reclamar/', views.TicketReclamarView.as_view(), name='ticket_reclamar'),

    # CRUD Categorías
    path('categorias/', views.CategoriaListView.as_view(), name='categoria_lista'),
    path('categorias/crear/', views.CategoriaCreateView.as_view(), name='categoria_crear'),
    path('categorias/<int:pk>/', views.CategoriaDetailView.as_view(), name='categoria_detalle'),
    path('categorias/<int:pk>/editar/', views.CategoriaUpdateView.as_view(), name='categoria_editar'),
    path('categorias/<int:pk>/eliminar/', views.CategoriaDeleteView.as_view(), name='categoria_eliminar'),
    path('categorias/<int:pk>/cambiar_estado/', views.CategoriaCambiarEstadoView.as_view(),
         name='categoria_cambiar_estado'),

    # CRUD Comentarios
    path('comentarios/', views.ComentarioListView.as_view(), name='comentario_lista'),
    path('comentarios/crear/', views.ComentarioCreateView.as_view(), name='comentario_crear'),
    path('comentarios/<int:pk>/', views.ComentarioDetailView.as_view(), name='comentario_detalle'),
    path('comentarios/<int:pk>/editar/', views.ComentarioUpdateView.as_view(), name='comentario_editar'),
    path('comentarios/<int:pk>/eliminar/', views.ComentarioDeleteView.as_view(), name='comentario_eliminar'),

    # Historial de estados (solo lectura)
    path('historial/', views.HistorialListView.as_view(), name='historial_lista'),
    path('historial/<int:pk>/', views.HistorialDetailView.as_view(), name='historial_detalle'),

    # Administración de grupos y permisos (Evaluación 4)
    path('grupos/', views.ListadoGrupos.as_view(), name='grupo_lista'),
    path('grupos/crear/', views.CrearGrupo.as_view(), name='grupo_crear'),
    path('grupos/<int:pk>/', views.DetalleGrupo.as_view(), name='grupo_detalle'),
    path('grupos/<int:pk>/editar/', views.ActualizarGrupo.as_view(), name='grupo_editar'),
    path('grupos/<int:pk>/eliminar/', views.EliminarGrupo.as_view(), name='grupo_eliminar'),

    # API REST
    path('api/', include(enrutador.urls)),

    # Cualquier otra ruta muestra la página 404 genérica
    path('<path:ruta>', views.pagina_no_encontrada, name='pagina_no_encontrada'),
]

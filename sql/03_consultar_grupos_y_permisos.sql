-- Proyecto 14 - Sistema de Tickets de Soporte
-- Script 3: verificación de grupos, permisos y usuarios (Evaluación 4)
-- Ejecutar después de "python manage.py migrate" y "python manage.py seed_demo_users".
-- Los grupos y sus permisos los crea Django (soporte/roles.py); este script solo los consulta.

USE soporte_db;

-- 1. Permisos de la aplicación: los 4 CRUD por modelo (add, view, change, delete) + los propios
SELECT ct.model AS modelo, p.codename AS codigo, p.name AS descripcion
FROM auth_permission p
JOIN django_content_type ct ON ct.id = p.content_type_id
WHERE ct.app_label = 'soporte'
ORDER BY ct.model, p.codename;

-- 2. Grupos con su cantidad de permisos y de usuarios
SELECT g.name AS grupo,
       (SELECT COUNT(*) FROM auth_group_permissions gp WHERE gp.group_id = g.id) AS permisos,
       (SELECT COUNT(*) FROM auth_user_groups ug WHERE ug.group_id = g.id) AS usuarios
FROM auth_group g
ORDER BY g.name;

-- 3. Permisos asignados a cada grupo
SELECT g.name AS grupo, CONCAT(ct.app_label, '.', p.codename) AS permiso
FROM auth_group g
JOIN auth_group_permissions gp ON gp.group_id = g.id
JOIN auth_permission p ON p.id = gp.permission_id
JOIN django_content_type ct ON ct.id = p.content_type_id
ORDER BY g.name, ct.app_label, p.codename;

-- 4. Usuarios y los grupos a los que pertenecen
SELECT u.username AS usuario, u.is_superuser AS superusuario, g.name AS grupo
FROM auth_user u
LEFT JOIN auth_user_groups ug ON ug.user_id = u.id
LEFT JOIN auth_group g ON g.id = ug.group_id
ORDER BY u.username;

-- 5. Sesiones activas guardadas en la base de datos (SESSION_ENGINE = db)
SELECT session_key, expire_date
FROM django_session
WHERE expire_date > NOW()
ORDER BY expire_date DESC;

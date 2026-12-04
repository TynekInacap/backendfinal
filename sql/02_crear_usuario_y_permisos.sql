-- Proyecto 14 - Sistema de Tickets de Soporte
-- Script 2: creación del usuario de la aplicación y sus permisos (ejecutar como root en MySQL)
-- La contraseña debe coincidir con DB_PASSWORD del archivo .env

CREATE USER IF NOT EXISTS 'soporte_user'@'localhost' IDENTIFIED BY 'soporte_password';
CREATE USER IF NOT EXISTS 'soporte_user'@'%' IDENTIFIED BY 'soporte_password';

GRANT ALL PRIVILEGES ON soporte_db.* TO 'soporte_user'@'localhost';
GRANT ALL PRIVILEGES ON soporte_db.* TO 'soporte_user'@'%';

-- Base temporal que Django crea y borra al ejecutar "python manage.py test"
GRANT ALL PRIVILEGES ON test_soporte_db.* TO 'soporte_user'@'localhost';
GRANT ALL PRIVILEGES ON test_soporte_db.* TO 'soporte_user'@'%';

FLUSH PRIVILEGES;

SHOW GRANTS FOR 'soporte_user'@'localhost';

-- =====================================================================
-- FastStock - 05: Usuarios del motor y permisos por rol (RNF-BN5)
--
-- La aplicación NO usa root. Se conecta a MySQL con el usuario que
-- corresponde al rol del empleado que inició sesión, de modo que el
-- propio motor rechaza lo que ese rol no puede hacer
-- (error 1142: "command denied to user").
--
-- Los procedimientos y triggers se ejecutan con los privilegios de su
-- creador (SQL SECURITY DEFINER), por eso el cajero puede descontar
-- inventario a través de sp_registrar_venta aunque NO tenga permiso de
-- UPDATE sobre inventario_ingrediente.
--
-- Contraseñas de DESARROLLO: deben coincidir con el archivo .env
-- =====================================================================
USE faststock;

CREATE USER IF NOT EXISTS 'fs_login'@'%'    IDENTIFIED BY 'login_fs_2026';
CREATE USER IF NOT EXISTS 'fs_admin'@'%'    IDENTIFIED BY 'admin_fs_2026';
CREATE USER IF NOT EXISTS 'fs_cajero'@'%'   IDENTIFIED BY 'cajero_fs_2026';
CREATE USER IF NOT EXISTS 'fs_auxiliar'@'%' IDENTIFIED BY 'auxiliar_fs_2026';

-- ---------------------------------------------------------------------
-- fs_login: solo puede leer lo necesario para autenticar (RF-BN12)
-- ---------------------------------------------------------------------
GRANT SELECT (id_empleado, id_rol, cedula, nombre, usuario, contrasena_hash, activo, eliminado)
      ON faststock.empleado TO 'fs_login'@'%';
GRANT SELECT ON faststock.rol TO 'fs_login'@'%';

-- ---------------------------------------------------------------------
-- fs_admin: administra todo (precios, recetas, ingredientes, personal).
-- Aun así el stock solo cambia por procedimientos (quedan movimientos).
-- ---------------------------------------------------------------------
GRANT SELECT, INSERT, UPDATE, DELETE, EXECUTE ON faststock.* TO 'fs_admin'@'%';

-- ---------------------------------------------------------------------
-- fs_cajero: registra ventas y consulta
-- ---------------------------------------------------------------------
GRANT SELECT ON faststock.producto                  TO 'fs_cajero'@'%';
GRANT SELECT ON faststock.receta                    TO 'fs_cajero'@'%';
GRANT SELECT ON faststock.receta_ingrediente        TO 'fs_cajero'@'%';
GRANT SELECT ON faststock.inventario_ingrediente    TO 'fs_cajero'@'%';
GRANT SELECT ON faststock.venta                     TO 'fs_cajero'@'%';
GRANT SELECT ON faststock.detalle_venta             TO 'fs_cajero'@'%';
GRANT SELECT ON faststock.v_producto_disponibilidad TO 'fs_cajero'@'%';
GRANT SELECT ON faststock.v_ventas_detalladas       TO 'fs_cajero'@'%';
GRANT SELECT ON faststock.v_stock_bajo              TO 'fs_cajero'@'%';
GRANT SELECT (id_empleado, nombre) ON faststock.empleado TO 'fs_cajero'@'%';
GRANT EXECUTE ON PROCEDURE faststock.sp_registrar_venta TO 'fs_cajero'@'%';

-- ---------------------------------------------------------------------
-- fs_auxiliar: consulta y actualiza cantidades de ingredientes
-- (ajustes, mermas y compras) y atiende alertas
-- ---------------------------------------------------------------------
GRANT SELECT ON faststock.inventario_ingrediente TO 'fs_auxiliar'@'%';
GRANT SELECT ON faststock.movimiento_inventario  TO 'fs_auxiliar'@'%';
GRANT SELECT ON faststock.alerta_stock           TO 'fs_auxiliar'@'%';
GRANT SELECT ON faststock.proveedor              TO 'fs_auxiliar'@'%';
GRANT SELECT ON faststock.proveedor_ingrediente  TO 'fs_auxiliar'@'%';
GRANT SELECT ON faststock.compra                 TO 'fs_auxiliar'@'%';
GRANT SELECT ON faststock.detalle_compra         TO 'fs_auxiliar'@'%';
GRANT SELECT ON faststock.v_stock_bajo           TO 'fs_auxiliar'@'%';
GRANT SELECT ON faststock.v_valor_inventario     TO 'fs_auxiliar'@'%';
GRANT SELECT (id_empleado, nombre) ON faststock.empleado TO 'fs_auxiliar'@'%';
-- Solo puede cambiar el estado de la alerta, nada más (permiso por columna)
GRANT UPDATE (estado, fecha_atencion) ON faststock.alerta_stock TO 'fs_auxiliar'@'%';
GRANT EXECUTE ON PROCEDURE faststock.sp_ajustar_stock    TO 'fs_auxiliar'@'%';
GRANT EXECUTE ON PROCEDURE faststock.sp_registrar_compra TO 'fs_auxiliar'@'%';

FLUSH PRIVILEGES;

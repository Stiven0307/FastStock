-- =====================================================================
-- FastStock - 03: Procedimientos almacenados
-- Cada operación que cambia el inventario es UNA transacción (RNF-BN2):
-- si cualquier paso falla (incluido un trigger), se hace ROLLBACK de todo
-- y el error se reenvía (RESIGNAL) a la aplicación con su mensaje.
--
-- Los renglones de ventas y compras se reciben como un arreglo JSON, p. ej.
--   CALL sp_registrar_venta(2, '[{"id_producto":1,"cantidad":2},{"id_producto":5,"cantidad":1}]');
-- =====================================================================
SET NAMES utf8mb4;
USE faststock;

DELIMITER $$

-- Valida que el empleado exista y esté activo
CREATE PROCEDURE sp_validar_empleado(IN p_id_empleado INT UNSIGNED)
BEGIN
  IF NOT EXISTS (SELECT 1 FROM empleado
                  WHERE id_empleado = p_id_empleado AND activo = TRUE AND eliminado = FALSE) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'El empleado no existe o está inactivo';
  END IF;
END$$

-- ---------------------------------------------------------------------
-- RF-BN4..RF-BN7: registrar una venta completa
-- ---------------------------------------------------------------------
CREATE PROCEDURE sp_registrar_venta(
  IN p_id_empleado INT UNSIGNED,
  IN p_items       JSON
)
BEGIN
  DECLARE v_id_venta INT UNSIGNED;

  DECLARE EXIT HANDLER FOR SQLEXCEPTION
  BEGIN
    ROLLBACK;
    RESIGNAL;
  END;

  CALL sp_validar_empleado(p_id_empleado);

  IF p_items IS NULL OR JSON_LENGTH(p_items) = 0 THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'La venta debe tener al menos un producto';
  END IF;

  IF EXISTS (SELECT 1
               FROM JSON_TABLE(p_items, '$[*]' COLUMNS (
                      id_producto INT PATH '$.id_producto',
                      cantidad    INT PATH '$.cantidad')) j
               LEFT JOIN producto p ON p.id_producto = j.id_producto
              WHERE p.id_producto IS NULL OR j.cantidad IS NULL OR j.cantidad <= 0) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'La venta tiene un producto inexistente o una cantidad inválida';
  END IF;

  START TRANSACTION;

    INSERT INTO venta (id_empleado) VALUES (p_id_empleado);
    SET v_id_venta = LAST_INSERT_ID();

    -- El precio se copia del producto en este momento (RF-BN5).
    -- Por cada renglón los triggers validan stock, descuentan y suman el total.
    INSERT INTO detalle_venta (id_venta, id_detalle, id_producto, cantidad, precio_unitario)
    SELECT v_id_venta, j.linea, p.id_producto, j.cantidad, p.precio_venta
      FROM JSON_TABLE(p_items, '$[*]' COLUMNS (
             linea       FOR ORDINALITY,
             id_producto INT PATH '$.id_producto',
             cantidad    INT PATH '$.cantidad')) j
      JOIN producto p ON p.id_producto = j.id_producto
     ORDER BY j.linea;

  COMMIT;

  SELECT id_venta, total FROM venta WHERE id_venta = v_id_venta;
END$$

-- ---------------------------------------------------------------------
-- RF-BN11: registrar una compra a un proveedor
-- ---------------------------------------------------------------------
CREATE PROCEDURE sp_registrar_compra(
  IN p_id_empleado  INT UNSIGNED,
  IN p_id_proveedor INT UNSIGNED,
  IN p_items        JSON      -- [{"id_ingrediente":1,"cantidad":5000,"costo_unitario":28.5}, ...]
)
BEGIN
  DECLARE v_id_compra INT UNSIGNED;
  DECLARE v_msg       VARCHAR(128);

  DECLARE EXIT HANDLER FOR SQLEXCEPTION
  BEGIN
    ROLLBACK;
    RESIGNAL;
  END;

  CALL sp_validar_empleado(p_id_empleado);

  IF NOT EXISTS (SELECT 1 FROM proveedor WHERE id_proveedor = p_id_proveedor) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'El proveedor no existe';
  END IF;

  IF p_items IS NULL OR JSON_LENGTH(p_items) = 0 THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'La compra debe tener al menos un ingrediente';
  END IF;

  IF EXISTS (SELECT 1
               FROM JSON_TABLE(p_items, '$[*]' COLUMNS (
                      id_ingrediente INT           PATH '$.id_ingrediente',
                      cantidad       DECIMAL(12,3) PATH '$.cantidad',
                      costo_unitario DECIMAL(12,4) PATH '$.costo_unitario')) j
               LEFT JOIN inventario_ingrediente i ON i.id_ingrediente = j.id_ingrediente
              WHERE i.id_ingrediente IS NULL
                 OR j.cantidad IS NULL OR j.cantidad <= 0
                 OR j.costo_unitario IS NULL OR j.costo_unitario < 0) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'La compra tiene un ingrediente inexistente, una cantidad o un costo inválido';
  END IF;

  -- Lo que se mide en 'unidad' se compra en números enteros (no 0.1 botellas)
  SET v_msg = (
    SELECT LEFT(CONCAT(i.nombre, ' se mide en unidades: la cantidad debe ser un número entero'), 128)
      FROM JSON_TABLE(p_items, '$[*]' COLUMNS (
             id_ingrediente INT           PATH '$.id_ingrediente',
             cantidad       DECIMAL(12,3) PATH '$.cantidad')) j
      JOIN inventario_ingrediente i ON i.id_ingrediente = j.id_ingrediente
     WHERE i.unidad_medida = 'unidad' AND j.cantidad <> FLOOR(j.cantidad)
     LIMIT 1);

  IF v_msg IS NOT NULL THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_msg;
  END IF;

  -- Cada ingrediente debe ser uno de los que ofrece ese proveedor (tabla proveedor_ingrediente)
  SET v_msg = (
    SELECT LEFT(CONCAT(pr.nombre, ' no vende ', i.nombre), 128)
      FROM JSON_TABLE(p_items, '$[*]' COLUMNS (
             id_ingrediente INT PATH '$.id_ingrediente')) j
      JOIN inventario_ingrediente i ON i.id_ingrediente = j.id_ingrediente
      JOIN proveedor pr             ON pr.id_proveedor  = p_id_proveedor
      LEFT JOIN proveedor_ingrediente pi
             ON pi.id_proveedor = p_id_proveedor AND pi.id_ingrediente = j.id_ingrediente
     WHERE pi.id_ingrediente IS NULL
     LIMIT 1);

  IF v_msg IS NOT NULL THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_msg;
  END IF;

  START TRANSACTION;

    INSERT INTO compra (id_proveedor, id_empleado) VALUES (p_id_proveedor, p_id_empleado);
    SET v_id_compra = LAST_INSERT_ID();

    INSERT INTO detalle_compra (id_compra, id_detalle, id_ingrediente, cantidad, costo_unitario)
    SELECT v_id_compra, j.linea, j.id_ingrediente, j.cantidad, j.costo_unitario
      FROM JSON_TABLE(p_items, '$[*]' COLUMNS (
             linea          FOR ORDINALITY,
             id_ingrediente INT           PATH '$.id_ingrediente',
             cantidad       DECIMAL(12,3) PATH '$.cantidad',
             costo_unitario DECIMAL(12,4) PATH '$.costo_unitario')) j
     ORDER BY j.linea;

  COMMIT;

  SELECT id_compra, total FROM compra WHERE id_compra = v_id_compra;
END$$

-- ---------------------------------------------------------------------
-- RF-BN13: ajuste manual o merma (desperdicio) de un ingrediente
--   tipo 'ajuste': p_cantidad con signo (+ suma, - resta)
--   tipo 'merma' : siempre resta, se toma el valor absoluto
-- ---------------------------------------------------------------------
CREATE PROCEDURE sp_ajustar_stock(
  IN p_id_empleado    INT UNSIGNED,
  IN p_id_ingrediente INT UNSIGNED,
  IN p_tipo           VARCHAR(10),
  IN p_cantidad       DECIMAL(12,3),
  IN p_motivo         VARCHAR(200)
)
BEGIN
  DECLARE v_stock    DECIMAL(12,3);
  DECLARE v_unidad   VARCHAR(10);
  DECLARE v_cantidad DECIMAL(12,3);
  DECLARE v_msg      VARCHAR(128);

  DECLARE EXIT HANDLER FOR SQLEXCEPTION
  BEGIN
    ROLLBACK;
    RESIGNAL;
  END;

  CALL sp_validar_empleado(p_id_empleado);

  IF p_tipo NOT IN ('ajuste', 'merma') THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'El tipo debe ser ajuste o merma';
  END IF;
  IF p_cantidad IS NULL OR p_cantidad = 0 THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'La cantidad del ajuste no puede ser cero';
  END IF;
  IF p_motivo IS NULL OR TRIM(p_motivo) = '' THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Debe indicar el motivo del ajuste';
  END IF;

  SET v_cantidad = IF(p_tipo = 'merma', -ABS(p_cantidad), p_cantidad);

  START TRANSACTION;

    -- Bloquea la fila para que nadie cambie el stock mientras ajustamos
    SELECT stock_actual, unidad_medida INTO v_stock, v_unidad
      FROM inventario_ingrediente
     WHERE id_ingrediente = p_id_ingrediente
       FOR UPDATE;

    IF v_stock IS NULL THEN
      SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'El ingrediente no existe';
    END IF;

    IF v_unidad = 'unidad' AND v_cantidad <> FLOOR(v_cantidad) THEN
      SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Este ingrediente se mide en unidades: la cantidad debe ser un número entero';
    END IF;

    IF v_stock + v_cantidad < 0 THEN
      SET v_msg = CONCAT('El ajuste dejaría el stock en negativo (hay ', CAST(v_stock AS DOUBLE), ')');
      SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_msg;
    END IF;

    UPDATE inventario_ingrediente
       SET stock_actual = stock_actual + v_cantidad
     WHERE id_ingrediente = p_id_ingrediente;

    INSERT INTO movimiento_inventario (id_ingrediente, id_empleado, tipo, cantidad, motivo)
    VALUES (p_id_ingrediente, p_id_empleado, p_tipo, v_cantidad, TRIM(p_motivo));

  COMMIT;

  SELECT id_ingrediente, stock_actual FROM inventario_ingrediente WHERE id_ingrediente = p_id_ingrediente;
END$$

-- ---------------------------------------------------------------------
-- RF-BN1: crear un ingrediente con su stock inicial (queda como ajuste)
-- y los proveedores que lo venden, p. ej. '[1, 6]'
-- ---------------------------------------------------------------------
CREATE PROCEDURE sp_crear_ingrediente(
  IN p_id_empleado   INT UNSIGNED,
  IN p_nombre        VARCHAR(80),
  IN p_unidad        VARCHAR(10),
  IN p_costo         DECIMAL(12,4),
  IN p_stock_inicial DECIMAL(12,3),
  IN p_stock_minimo  DECIMAL(12,3),
  IN p_proveedores   JSON
)
BEGIN
  DECLARE v_id INT UNSIGNED;

  DECLARE EXIT HANDLER FOR SQLEXCEPTION
  BEGIN
    ROLLBACK;
    RESIGNAL;
  END;

  CALL sp_validar_empleado(p_id_empleado);

  IF p_unidad = 'unidad'
     AND (p_stock_inicial <> FLOOR(p_stock_inicial) OR p_stock_minimo <> FLOOR(p_stock_minimo)) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Un ingrediente que se mide en unidades solo admite cantidades enteras';
  END IF;

  IF p_proveedores IS NULL OR JSON_LENGTH(p_proveedores) = 0 THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Debe elegir al menos un proveedor que venda el ingrediente';
  END IF;

  IF EXISTS (SELECT 1
               FROM JSON_TABLE(p_proveedores, '$[*]' COLUMNS (id_proveedor INT PATH '$')) j
               LEFT JOIN proveedor pr ON pr.id_proveedor = j.id_proveedor
              WHERE pr.id_proveedor IS NULL) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Uno de los proveedores elegidos no existe';
  END IF;

  START TRANSACTION;

    INSERT INTO inventario_ingrediente (nombre, unidad_medida, costo_unitario, stock_actual, stock_minimo)
    VALUES (TRIM(p_nombre), p_unidad, p_costo, p_stock_inicial, p_stock_minimo);
    SET v_id = LAST_INSERT_ID();

    IF p_stock_inicial > 0 THEN
      INSERT INTO movimiento_inventario (id_ingrediente, id_empleado, tipo, cantidad, motivo)
      VALUES (v_id, p_id_empleado, 'ajuste', p_stock_inicial, 'Stock inicial');
    END IF;

    -- Qué proveedores lo venden (DISTINCT por si se repite alguno)
    INSERT INTO proveedor_ingrediente (id_proveedor, id_ingrediente)
    SELECT DISTINCT j.id_proveedor, v_id
      FROM JSON_TABLE(p_proveedores, '$[*]' COLUMNS (id_proveedor INT PATH '$')) j;

  COMMIT;

  SELECT v_id AS id_ingrediente;
END$$

-- ---------------------------------------------------------------------
-- Eliminar un empleado. Si ya registró ventas, compras o movimientos, se
-- conserva para la trazabilidad y solo se marca como eliminado (y deja de
-- poder iniciar sesión). Si nunca hizo nada, se borra de verdad.
-- (Los ingredientes y proveedores se borran directamente con DELETE:
--  ver las llaves foráneas en 01_esquema.sql)
-- ---------------------------------------------------------------------
CREATE PROCEDURE sp_eliminar_empleado(IN p_id_empleado INT UNSIGNED)
BEGIN
  DECLARE v_tiene_historial BOOLEAN DEFAULT FALSE;
  DECLARE CONTINUE HANDLER FOR 1451 SET v_tiene_historial = TRUE;

  IF NOT EXISTS (SELECT 1 FROM empleado WHERE id_empleado = p_id_empleado AND eliminado = FALSE) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'El empleado no existe o ya fue eliminado';
  END IF;

  DELETE FROM empleado WHERE id_empleado = p_id_empleado;

  IF v_tiene_historial THEN
    UPDATE empleado SET eliminado = TRUE, activo = FALSE WHERE id_empleado = p_id_empleado;
  END IF;

  SELECT IF(v_tiene_historial, 'eliminado_logico', 'eliminado') AS resultado;
END$$

DELIMITER ;

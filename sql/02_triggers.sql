-- =====================================================================
-- FastStock - 02: Triggers
-- Aquí vive la lógica "automática" del inventario:
--   * Validar disponibilidad antes de cada renglón de venta  (RF-BN7)
--   * Descontar stock según la receta y dejar el movimiento (RF-BN6, RF-BN13)
--   * Sumar stock y actualizar costo con cada compra        (RF-BN11)
--   * Crear alertas de stock mínimo sin duplicarlas          (RF-BN8)
--   * Mantener los totales derivados de VENTA y COMPRA       (RF-BN5)
--   * Impedir que se alteren ventas, compras y movimientos   (RF-AN7)
--   * Cantidades enteras para lo que se mide en 'unidad' (panes, botellas)
-- =====================================================================
SET NAMES utf8mb4;
USE faststock;

DELIMITER $$

-- ---------------------------------------------------------------------
-- VENTAS
-- ---------------------------------------------------------------------

-- Antes de insertar un renglón: el producto debe tener receta y debe
-- haber existencias de TODOS sus ingredientes. Si no, se aborta y, como
-- la venta corre en una transacción, se revierte la venta completa.
CREATE TRIGGER trg_detalle_venta_validar
BEFORE INSERT ON detalle_venta
FOR EACH ROW
BEGIN
  DECLARE v_msg VARCHAR(128);
  DECLARE v_ingredientes INT;

  SELECT COUNT(*) INTO v_ingredientes
    FROM receta r
    JOIN receta_ingrediente ri ON ri.id_receta = r.id_receta
   WHERE r.id_producto = NEW.id_producto;

  IF v_ingredientes = 0 THEN
    SET v_msg = LEFT(CONCAT('El producto "',
                 (SELECT nombre FROM producto WHERE id_producto = NEW.id_producto),
                 '" no tiene receta definida'), 128);
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_msg;
  END IF;

  -- Primer ingrediente que falte (o que esté marcado como no disponible)
  SET v_msg = (
    SELECT LEFT(
             CASE
               WHEN i.disponible = FALSE THEN
                 CONCAT('El ingrediente ', i.nombre, ' no está disponible')
               ELSE
                 CONCAT('Stock insuficiente de ', i.nombre,
                        ': hay ', CAST(i.stock_actual AS DOUBLE), ' ', i.unidad_medida,
                        ' y se necesitan ', CAST(ri.cantidad_requerida * NEW.cantidad AS DOUBLE))
             END, 128)
      FROM receta r
      JOIN receta_ingrediente ri   ON ri.id_receta     = r.id_receta
      JOIN inventario_ingrediente i ON i.id_ingrediente = ri.id_ingrediente
     WHERE r.id_producto = NEW.id_producto
       AND (i.disponible = FALSE
            OR i.stock_actual < ri.cantidad_requerida * NEW.cantidad)
     ORDER BY i.nombre
     LIMIT 1);

  IF v_msg IS NOT NULL THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_msg;
  END IF;
END$$

-- Después de insertar el renglón: descontar ingredientes, registrar los
-- movimientos (uno por ingrediente) y acumular el total de la venta.
CREATE TRIGGER trg_detalle_venta_descontar
AFTER INSERT ON detalle_venta
FOR EACH ROW
BEGIN
  INSERT INTO movimiento_inventario
         (id_ingrediente, id_empleado, id_venta, tipo, cantidad, motivo)
  SELECT ri.id_ingrediente, v.id_empleado, NEW.id_venta, 'venta',
         -(ri.cantidad_requerida * NEW.cantidad),
         LEFT(CONCAT('Venta #', NEW.id_venta, ': ', NEW.cantidad, ' x ', p.nombre), 200)
    FROM receta r
    JOIN receta_ingrediente ri ON ri.id_receta = r.id_receta
    JOIN producto p            ON p.id_producto = r.id_producto
    JOIN venta v               ON v.id_venta   = NEW.id_venta
   WHERE r.id_producto = NEW.id_producto;

  -- Este UPDATE dispara trg_ingrediente_alerta_upd para cada ingrediente
  UPDATE inventario_ingrediente i
    JOIN receta_ingrediente ri ON ri.id_ingrediente = i.id_ingrediente
    JOIN receta r              ON r.id_receta       = ri.id_receta
     SET i.stock_actual = i.stock_actual - ri.cantidad_requerida * NEW.cantidad
   WHERE r.id_producto = NEW.id_producto;

  UPDATE venta SET total = total + NEW.subtotal WHERE id_venta = NEW.id_venta;
END$$

-- ---------------------------------------------------------------------
-- RECETAS: un ingrediente que se mide en 'unidad' no se puede pedir en
-- fracciones (no existe media botella de agua ni 0.1 panes)
-- ---------------------------------------------------------------------
CREATE TRIGGER trg_receta_ingrediente_ins
BEFORE INSERT ON receta_ingrediente
FOR EACH ROW
BEGIN
  DECLARE v_msg VARCHAR(128);
  IF NEW.cantidad_requerida <> FLOOR(NEW.cantidad_requerida)
     AND (SELECT unidad_medida FROM inventario_ingrediente
           WHERE id_ingrediente = NEW.id_ingrediente) = 'unidad' THEN
    SET v_msg = LEFT(CONCAT((SELECT nombre FROM inventario_ingrediente WHERE id_ingrediente = NEW.id_ingrediente),
                            ' se mide en unidades: la cantidad debe ser un número entero'), 128);
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_msg;
  END IF;
END$$

CREATE TRIGGER trg_receta_ingrediente_upd
BEFORE UPDATE ON receta_ingrediente
FOR EACH ROW
BEGIN
  DECLARE v_msg VARCHAR(128);
  IF NEW.cantidad_requerida <> FLOOR(NEW.cantidad_requerida)
     AND (SELECT unidad_medida FROM inventario_ingrediente
           WHERE id_ingrediente = NEW.id_ingrediente) = 'unidad' THEN
    SET v_msg = LEFT(CONCAT((SELECT nombre FROM inventario_ingrediente WHERE id_ingrediente = NEW.id_ingrediente),
                            ' se mide en unidades: la cantidad debe ser un número entero'), 128);
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = v_msg;
  END IF;
END$$

-- ---------------------------------------------------------------------
-- COMPRAS
-- ---------------------------------------------------------------------

-- Cada renglón de compra suma stock, fija el costo vigente del
-- ingrediente, registra el movimiento de entrada y acumula el total.
CREATE TRIGGER trg_detalle_compra_ingresar
AFTER INSERT ON detalle_compra
FOR EACH ROW
BEGIN
  UPDATE inventario_ingrediente
     SET stock_actual   = stock_actual + NEW.cantidad,
         costo_unitario = NEW.costo_unitario
   WHERE id_ingrediente = NEW.id_ingrediente;

  INSERT INTO movimiento_inventario
         (id_ingrediente, id_empleado, id_compra, tipo, cantidad, motivo)
  SELECT NEW.id_ingrediente, c.id_empleado, NEW.id_compra, 'compra', NEW.cantidad,
         LEFT(CONCAT('Compra #', NEW.id_compra, ' a ', pr.nombre), 200)
    FROM compra c
    JOIN proveedor pr ON pr.id_proveedor = c.id_proveedor
   WHERE c.id_compra = NEW.id_compra;

  UPDATE compra SET total = total + NEW.subtotal WHERE id_compra = NEW.id_compra;
END$$

-- ---------------------------------------------------------------------
-- ALERTAS DE STOCK MÍNIMO
-- ---------------------------------------------------------------------

CREATE TRIGGER trg_ingrediente_alerta_ins
AFTER INSERT ON inventario_ingrediente
FOR EACH ROW
BEGIN
  IF NEW.stock_minimo > 0 AND NEW.stock_actual <= NEW.stock_minimo THEN
    INSERT INTO alerta_stock (id_ingrediente, stock_momento)
    VALUES (NEW.id_ingrediente, NEW.stock_actual);
  END IF;
END$$

CREATE TRIGGER trg_ingrediente_alerta_upd
AFTER UPDATE ON inventario_ingrediente
FOR EACH ROW
BEGIN
  IF NEW.stock_actual <= NEW.stock_minimo
     AND (NEW.stock_actual <> OLD.stock_actual OR NEW.stock_minimo <> OLD.stock_minimo)
     AND NOT EXISTS (SELECT 1 FROM alerta_stock
                      WHERE id_ingrediente = NEW.id_ingrediente
                        AND estado = 'pendiente') THEN
    INSERT INTO alerta_stock (id_ingrediente, stock_momento)
    VALUES (NEW.id_ingrediente, NEW.stock_actual);
  END IF;
END$$

-- ---------------------------------------------------------------------
-- INMUTABILIDAD DEL HISTORIAL (trazabilidad)
-- Una venta, una compra o un movimiento ya registrado no se edita ni se
-- borra: si hubo un error se corrige con un movimiento de ajuste.
-- ---------------------------------------------------------------------

CREATE TRIGGER trg_movimiento_no_update BEFORE UPDATE ON movimiento_inventario
FOR EACH ROW
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Los movimientos de inventario no se pueden modificar'$$

CREATE TRIGGER trg_movimiento_no_delete BEFORE DELETE ON movimiento_inventario
FOR EACH ROW
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Los movimientos de inventario no se pueden eliminar'$$

CREATE TRIGGER trg_detalle_venta_no_update BEFORE UPDATE ON detalle_venta
FOR EACH ROW
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Una venta registrada no se puede modificar'$$

CREATE TRIGGER trg_detalle_venta_no_delete BEFORE DELETE ON detalle_venta
FOR EACH ROW
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Una venta registrada no se puede eliminar'$$

CREATE TRIGGER trg_detalle_compra_no_update BEFORE UPDATE ON detalle_compra
FOR EACH ROW
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Una compra registrada no se puede modificar'$$

CREATE TRIGGER trg_detalle_compra_no_delete BEFORE DELETE ON detalle_compra
FOR EACH ROW
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Una compra registrada no se puede eliminar'$$

DELIMITER ;

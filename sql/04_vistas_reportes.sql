-- =====================================================================
-- FastStock - 04: Vistas para consultas y reportes (RF-AN8)
-- =====================================================================
SET NAMES utf8mb4;
USE faststock;

-- RF-BN14 y RF-BN15: costo de producción y margen de ganancia por producto
CREATE VIEW v_costo_producto AS
SELECT p.id_producto,
       p.nombre,
       p.precio_venta,
       ROUND(COALESCE(SUM(ri.cantidad_requerida * i.costo_unitario), 0), 2)                 AS costo_produccion,
       ROUND(p.precio_venta - COALESCE(SUM(ri.cantidad_requerida * i.costo_unitario), 0), 2) AS margen,
       ROUND(100 * (p.precio_venta - COALESCE(SUM(ri.cantidad_requerida * i.costo_unitario), 0))
             / p.precio_venta, 1)                                                            AS margen_pct
  FROM producto p
  LEFT JOIN receta r              ON r.id_producto     = p.id_producto
  LEFT JOIN receta_ingrediente ri ON ri.id_receta      = r.id_receta
  LEFT JOIN inventario_ingrediente i ON i.id_ingrediente = ri.id_ingrediente
 GROUP BY p.id_producto, p.nombre, p.precio_venta;

-- RF-BN16: valor de las existencias por ingrediente
CREATE VIEW v_valor_inventario AS
SELECT i.id_ingrediente,
       i.nombre,
       i.unidad_medida,
       i.stock_actual,
       i.costo_unitario,
       ROUND(i.stock_actual * i.costo_unitario, 2) AS valor
  FROM inventario_ingrediente i;

-- Ingredientes en o por debajo del stock mínimo
CREATE VIEW v_stock_bajo AS
SELECT i.id_ingrediente,
       i.nombre,
       i.unidad_medida,
       i.stock_actual,
       i.stock_minimo,
       (i.stock_minimo - i.stock_actual) AS faltante
  FROM inventario_ingrediente i
 WHERE i.stock_actual <= i.stock_minimo;

-- Cuántas unidades de cada producto se pueden preparar con el stock actual
-- (el ingrediente más escaso de la receta manda). Lo usa la pantalla de caja.
-- Si la receta usa un ingrediente no disponible, da 0.
CREATE VIEW v_producto_disponibilidad AS
SELECT p.id_producto,
       p.nombre,
       p.descripcion,
       p.precio_venta,
       CASE
         WHEN COUNT(ri.id_ingrediente) = 0 THEN 0
         WHEN SUM(i.disponible = FALSE) > 0 THEN 0
         ELSE FLOOR(MIN(i.stock_actual / ri.cantidad_requerida))
       END AS unidades_posibles
  FROM producto p
  LEFT JOIN receta r              ON r.id_producto     = p.id_producto
  LEFT JOIN receta_ingrediente ri ON ri.id_receta      = r.id_receta
  LEFT JOIN inventario_ingrediente i ON i.id_ingrediente = ri.id_ingrediente
 GROUP BY p.id_producto, p.nombre, p.descripcion, p.precio_venta;

-- Renglones de venta con su fecha (base de los reportes de ventas, RF-BN17)
CREATE VIEW v_ventas_detalladas AS
SELECT v.id_venta,
       v.fecha_hora,
       DATE(v.fecha_hora) AS fecha,
       e.nombre           AS empleado,
       dv.id_producto,
       COALESCE(p.nombre, '(producto eliminado)') AS producto,
       dv.cantidad,
       dv.precio_unitario,
       dv.subtotal
  FROM venta v
  JOIN empleado e       ON e.id_empleado = v.id_empleado
  JOIN detalle_venta dv ON dv.id_venta   = v.id_venta
  LEFT JOIN producto p  ON p.id_producto = dv.id_producto;   -- la venta se conserva aunque el producto se elimine

-- Productos más vendidos (histórico)
CREATE VIEW v_productos_mas_vendidos AS
SELECT dv.id_producto,
       COALESCE(p.nombre, '(producto eliminado)') AS nombre,
       SUM(dv.cantidad) AS unidades,
       SUM(dv.subtotal) AS ingresos
  FROM detalle_venta dv
  LEFT JOIN producto p ON p.id_producto = dv.id_producto
 GROUP BY dv.id_producto, p.nombre
 ORDER BY unidades DESC;

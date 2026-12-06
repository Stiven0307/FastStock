-- =====================================================================
-- FastStock - 06: Datos de prueba
-- Los ingredientes, compras, ventas y mermas se cargan LLAMANDO a los
-- procedimientos, así que este script también prueba toda la lógica:
-- al terminar ya hay movimientos y alertas generados por los triggers.
--
-- Usuarios de prueba de la aplicación (contraseña guardada como hash):
--   admin    / admin123     -> administrador
--   cajero   / cajero123    -> cajero
--   auxiliar / auxiliar123  -> auxiliar_inventario
-- Para generar el hash de otra contraseña: python scripts/generar_hash.py
-- =====================================================================
SET NAMES utf8mb4;
USE faststock;

-- ---------------------------------------------------------------------
-- Roles y empleados
-- ---------------------------------------------------------------------
INSERT INTO rol (id_rol, nombre, descripcion) VALUES
  (1, 'administrador',       'Modifica precios, recetas, ingredientes, inventario y personal'),
  (2, 'cajero',              'Registra ventas y consulta productos'),
  (3, 'auxiliar_inventario', 'Consulta y actualiza las cantidades de ingredientes');

INSERT INTO empleado (id_empleado, id_rol, cedula, nombre, telefono, usuario, contrasena_hash) VALUES
  (1, 1, '1088001001', 'Ana Gómez',   '3001112233', 'admin',
   'scrypt:32768:8:1$Y1hOpEgginZDWiap$273c6eabc7442add9ad5870730922a765e82f6ded3c038ab183aee87b4687a9d9de078cbeec7074285535f83c49aae9f56e127e30eb5ce6ad292625e9d8c149d'),
  (2, 2, '1088002002', 'Carlos Ruiz', '3002223344', 'cajero',
   'scrypt:32768:8:1$XUUxBzTWhls8gH6O$fa22f8a658c196c289e33dd9297cf3ada028b0a12fadce7fb06ba20d7701757a5a4174b51a91981e28526f8ce4fee8b2d47d4cc6ded953b1862908052980b034'),
  (3, 3, '1088003003', 'Diana López', '3003334455', 'auxiliar',
   'scrypt:32768:8:1$3DXOZn90xszKtOep$cdeff7ae50c8dcf1b1383a12441de018047f519f6e4ab7ca89fc263159e3ef42a5e26c68ce38f1f8a2f6917fa5c12cdd41668924db901448321d58db60020863');

-- ---------------------------------------------------------------------
-- Proveedores (van primero porque cada ingrediente dice quién lo vende)
-- ---------------------------------------------------------------------
INSERT INTO proveedor (id_proveedor, nombre, telefono, correo) VALUES
  (1, 'Carnes el Mencho',          '6063201010', 'pedidos@carneselmencho.com'),
  (2, 'Panaderia Peter Pan',       '6063202020', 'ventas@peterpan.com'),
  (3, 'Surtifruver',               '3104445566', NULL),
  (4, 'Coca Cola',                 '6063203030', 'pedidos@cocacola.com'),
  (5, 'Lacteos la Burundanga',     '6063204040', 'pedidos@burundanga.com'),
  (6, 'Tienda Papoy',              '6023205050', 'ventas@tiendapapoy.com'),
  (7, 'Distribuidora la Manuela',  '3127778899', 'pedidos@distrilamanuela.com');

-- ---------------------------------------------------------------------
-- Ingredientes (empleado, nombre, unidad, costo por unidad, stock inicial,
-- stock mínimo, proveedores que lo venden). Costos en pesos por g, ml o unidad.
-- Lo que se mide en 'unidad' siempre va en números enteros.
-- ---------------------------------------------------------------------
CALL sp_crear_ingrediente(1, 'Pan de hamburguesa',     'unidad',  900,    60,    15, '[2]');
CALL sp_crear_ingrediente(1, 'Carne de res molida',    'g',        28,  9000,  2000, '[1]');
CALL sp_crear_ingrediente(1, 'Queso cheddar',          'g',        40,  2000,   500, '[5]');
CALL sp_crear_ingrediente(1, 'Lechuga',                'g',         8,  1500,   300, '[3]');
CALL sp_crear_ingrediente(1, 'Tomate',                 'g',         6,  2500,   500, '[3]');
CALL sp_crear_ingrediente(1, 'Tocineta',               'g',        45,   450,   400, '[1]');
CALL sp_crear_ingrediente(1, 'Cebolla caramelizada',   'g',        10,   150,   200, '[7]');  -- nace bajo el mínimo: alerta
CALL sp_crear_ingrediente(1, 'Salsa de la casa',       'ml',       12,  2000,   500, '[7]');
CALL sp_crear_ingrediente(1, 'Salchicha americana',    'unidad', 1200,    40,    10, '[1, 6]');
CALL sp_crear_ingrediente(1, 'Pan de perro',           'unidad',  700,    40,    10, '[2]');
CALL sp_crear_ingrediente(1, 'Papa a la francesa',     'g',         9, 10000,  2000, '[6]');
CALL sp_crear_ingrediente(1, 'Aceite vegetal',         'ml',       10,  8000,  2000, '[7]');
CALL sp_crear_ingrediente(1, 'Pechuga de pollo',       'g',        22,  5000,  1000, '[1]');
CALL sp_crear_ingrediente(1, 'Gaseosa 400 ml',         'unidad', 1800,    48,    12, '[4]');
CALL sp_crear_ingrediente(1, 'Agua en botella 600 ml', 'unidad', 1000,    24,     6, '[4]');

-- ---------------------------------------------------------------------
-- Productos del menú, cada uno con su receta (1:1)
-- ---------------------------------------------------------------------
INSERT INTO producto (nombre, descripcion, precio_venta) VALUES
  ('Hamburguesa sencilla',     'Carne de res 150 g, queso, lechuga, tomate y salsa', 14000),
  ('Hamburguesa doble',        'Doble carne de res, doble queso, lechuga y tomate',  20000),
  ('Hamburguesa con tocineta', 'Carne de res, queso, tocineta y cebolla caramelizada', 18000),
  ('Perro caliente',           'Salchicha americana, queso y salsa de la casa',      10000),
  ('Papas a la francesa',      'Porción de 200 g',                                    6000),
  ('Sándwich de pollo',        'Pechuga a la plancha, lechuga y tomate',             15000),
  ('Gaseosa 400 ml',           'Bebida fría',                                         3500),
  ('Agua 600 ml',              'Agua en botella',                                     2500),
  ('Combo sencillo',           'Hamburguesa sencilla + papas + gaseosa',             21000);

INSERT INTO receta (id_producto, nombre, descripcion)
SELECT id_producto, CONCAT('Receta ', nombre), descripcion FROM producto;

INSERT INTO receta_ingrediente (id_receta, id_ingrediente, cantidad_requerida)
SELECT r.id_receta, i.id_ingrediente, x.cantidad
  FROM (VALUES
    ROW('Hamburguesa sencilla',     'Pan de hamburguesa',      1),
    ROW('Hamburguesa sencilla',     'Carne de res molida',   150),
    ROW('Hamburguesa sencilla',     'Queso cheddar',          20),
    ROW('Hamburguesa sencilla',     'Lechuga',                15),
    ROW('Hamburguesa sencilla',     'Tomate',                 20),
    ROW('Hamburguesa sencilla',     'Salsa de la casa',       15),

    ROW('Hamburguesa doble',        'Pan de hamburguesa',      1),
    ROW('Hamburguesa doble',        'Carne de res molida',   300),
    ROW('Hamburguesa doble',        'Queso cheddar',          40),
    ROW('Hamburguesa doble',        'Lechuga',                15),
    ROW('Hamburguesa doble',        'Tomate',                 20),
    ROW('Hamburguesa doble',        'Salsa de la casa',       20),

    ROW('Hamburguesa con tocineta', 'Pan de hamburguesa',      1),
    ROW('Hamburguesa con tocineta', 'Carne de res molida',   150),
    ROW('Hamburguesa con tocineta', 'Queso cheddar',          20),
    ROW('Hamburguesa con tocineta', 'Tocineta',               40),
    ROW('Hamburguesa con tocineta', 'Cebolla caramelizada',   20),
    ROW('Hamburguesa con tocineta', 'Salsa de la casa',       15),

    ROW('Perro caliente',           'Pan de perro',            1),
    ROW('Perro caliente',           'Salchicha americana',     1),
    ROW('Perro caliente',           'Queso cheddar',          20),
    ROW('Perro caliente',           'Salsa de la casa',       15),

    ROW('Papas a la francesa',      'Papa a la francesa',    200),
    ROW('Papas a la francesa',      'Aceite vegetal',         30),
    ROW('Papas a la francesa',      'Salsa de la casa',       10),

    ROW('Sándwich de pollo',        'Pan de hamburguesa',      1),
    ROW('Sándwich de pollo',        'Pechuga de pollo',      150),
    ROW('Sándwich de pollo',        'Lechuga',                15),
    ROW('Sándwich de pollo',        'Tomate',                 20),
    ROW('Sándwich de pollo',        'Salsa de la casa',       15),

    ROW('Gaseosa 400 ml',           'Gaseosa 400 ml',          1),
    ROW('Agua 600 ml',              'Agua en botella 600 ml',  1),

    ROW('Combo sencillo',           'Pan de hamburguesa',      1),
    ROW('Combo sencillo',           'Carne de res molida',   150),
    ROW('Combo sencillo',           'Queso cheddar',          20),
    ROW('Combo sencillo',           'Lechuga',                15),
    ROW('Combo sencillo',           'Tomate',                 20),
    ROW('Combo sencillo',           'Salsa de la casa',       25),
    ROW('Combo sencillo',           'Papa a la francesa',    200),
    ROW('Combo sencillo',           'Aceite vegetal',         30),
    ROW('Combo sencillo',           'Gaseosa 400 ml',          1)
  ) AS x (producto, ingrediente, cantidad)
  JOIN producto p               ON p.nombre = x.producto
  JOIN receta r                 ON r.id_producto = p.id_producto
  JOIN inventario_ingrediente i ON i.nombre = x.ingrediente;

-- ---------------------------------------------------------------------
-- Una compra a Carnes el Mencho (la registra la auxiliar de inventario)
-- ---------------------------------------------------------------------
CALL sp_registrar_compra(3, 1,
  '[{"id_ingrediente": 2, "cantidad": 5000, "costo_unitario": 29},
    {"id_ingrediente": 13, "cantidad": 3000, "costo_unitario": 22.5}]');

-- ---------------------------------------------------------------------
-- Ventas del día (las registra el cajero). La segunda deja la tocineta
-- por debajo del mínimo y el trigger crea la alerta.
-- ---------------------------------------------------------------------
CALL sp_registrar_venta(2, '[{"id_producto": 1, "cantidad": 2}, {"id_producto": 7, "cantidad": 2}]');
CALL sp_registrar_venta(2, '[{"id_producto": 3, "cantidad": 2}, {"id_producto": 5, "cantidad": 1}]');
CALL sp_registrar_venta(2, '[{"id_producto": 9, "cantidad": 3}]');
CALL sp_registrar_venta(2, '[{"id_producto": 4, "cantidad": 2}, {"id_producto": 8, "cantidad": 2}]');
CALL sp_registrar_venta(2, '[{"id_producto": 6, "cantidad": 1}, {"id_producto": 2, "cantidad": 1}]');

-- Una merma registrada por la auxiliar
CALL sp_ajustar_stock(3, 5, 'merma', 300, 'Tomates maduros descartados');

-- =====================================================================
-- FastStock - 01: Esquema de la base de datos
-- Convención (RNF-BN3): tablas y columnas en snake_case, singular,
-- llaves primarias id_<tabla>, llaves foráneas con el mismo nombre que
-- la llave que referencian. Restricciones nombradas: ck_, uq_, fk_, ix_.
--
-- Borrado de ingredientes, proveedores y recetas: se eliminan DE VERDAD (DELETE).
-- Eliminar una receta borra el producto completo (producto + receta).
-- Las llaves foráneas deciden qué pasa con lo que los referencia:
--   CASCADE  -> se borra con él (renglón de receta, alertas, lo que vende)
--   SET NULL -> el historial se conserva y queda sin el dato (compras y
--               movimientos muestran "(eliminado)"; las ventas muestran
--               "(producto eliminado)")
-- =====================================================================
SET NAMES utf8mb4;

CREATE DATABASE IF NOT EXISTS faststock
  CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;   -- RNF-BN7
USE faststock;

-- ---------------------------------------------------------------------
-- PERSONAL
-- ---------------------------------------------------------------------
CREATE TABLE rol (
  id_rol       TINYINT UNSIGNED NOT NULL AUTO_INCREMENT,
  nombre       VARCHAR(30)  NOT NULL,
  descripcion  VARCHAR(200) NULL,
  CONSTRAINT pk_rol PRIMARY KEY (id_rol),
  CONSTRAINT uq_rol_nombre UNIQUE (nombre)
) ENGINE = InnoDB;

CREATE TABLE empleado (
  id_empleado      INT UNSIGNED NOT NULL AUTO_INCREMENT,
  id_rol           TINYINT UNSIGNED NOT NULL,            -- Desempeña (N:1, total)
  cedula           VARCHAR(12)  NOT NULL,                -- identifica a cada empleado: no se repite
  nombre           VARCHAR(100) NOT NULL,
  telefono         VARCHAR(20)  NULL,
  usuario          VARCHAR(30)  NOT NULL,
  contrasena_hash  VARCHAR(255) NOT NULL,                -- RNF-BN4: nunca texto plano
  activo           BOOLEAN      NOT NULL DEFAULT TRUE,
  eliminado        BOOLEAN      NOT NULL DEFAULT FALSE,   -- borrado lógico (si ya tiene historial)
  CONSTRAINT pk_empleado PRIMARY KEY (id_empleado),
  CONSTRAINT uq_empleado_usuario UNIQUE (usuario),
  CONSTRAINT uq_empleado_cedula  UNIQUE (cedula),
  CONSTRAINT fk_empleado_rol FOREIGN KEY (id_rol) REFERENCES rol (id_rol),
  CONSTRAINT ck_empleado_usuario CHECK (CHAR_LENGTH(usuario) >= 3),
  CONSTRAINT ck_empleado_cedula  CHECK (REGEXP_LIKE(cedula, '^[0-9]{6,12}$'))   -- solo números
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- MENÚ E INVENTARIO
-- ---------------------------------------------------------------------
CREATE TABLE inventario_ingrediente (
  id_ingrediente  INT UNSIGNED NOT NULL AUTO_INCREMENT,
  nombre          VARCHAR(80)   NOT NULL,
  unidad_medida   ENUM('g', 'ml', 'unidad') NOT NULL,   -- unidades base: las recetas usan la misma
  costo_unitario  DECIMAL(12,4) NOT NULL DEFAULT 0,     -- costo vigente (último pagado) por unidad de medida
  stock_actual    DECIMAL(12,3) NOT NULL DEFAULT 0,
  stock_minimo    DECIMAL(12,3) NOT NULL DEFAULT 0,
  disponible      BOOLEAN       NOT NULL DEFAULT TRUE,
  CONSTRAINT pk_inventario_ingrediente PRIMARY KEY (id_ingrediente),
  CONSTRAINT uq_ingrediente_nombre UNIQUE (nombre),
  CONSTRAINT ck_ingrediente_costo  CHECK (costo_unitario >= 0),
  CONSTRAINT ck_ingrediente_stock  CHECK (stock_actual >= 0),   -- RNF-AN1: nunca stock negativo
  CONSTRAINT ck_ingrediente_minimo CHECK (stock_minimo >= 0),
  -- Lo que se mide en 'unidad' (panes, botellas...) solo se maneja en números enteros
  CONSTRAINT ck_ingrediente_unidad_entera CHECK (
      unidad_medida <> 'unidad'
   OR (stock_actual = FLOOR(stock_actual) AND stock_minimo = FLOOR(stock_minimo)))
) ENGINE = InnoDB;

CREATE TABLE producto (
  id_producto   INT UNSIGNED NOT NULL AUTO_INCREMENT,
  nombre        VARCHAR(80)   NOT NULL,
  descripcion   VARCHAR(255)  NULL,
  precio_venta  DECIMAL(12,2) NOT NULL,
  CONSTRAINT pk_producto PRIMARY KEY (id_producto),
  CONSTRAINT uq_producto_nombre UNIQUE (nombre),
  CONSTRAINT ck_producto_precio CHECK (precio_venta > 0)
) ENGINE = InnoDB;

-- Tiene (PRODUCTO - RECETA, 1:1): el UNIQUE sobre id_producto garantiza el 1:1
CREATE TABLE receta (
  id_receta    INT UNSIGNED NOT NULL AUTO_INCREMENT,
  id_producto  INT UNSIGNED NOT NULL,
  nombre       VARCHAR(80)  NOT NULL,
  descripcion  VARCHAR(255) NULL,
  CONSTRAINT pk_receta PRIMARY KEY (id_receta),
  CONSTRAINT uq_receta_producto UNIQUE (id_producto),
  CONSTRAINT fk_receta_producto FOREIGN KEY (id_producto) REFERENCES producto (id_producto) ON DELETE CASCADE
) ENGINE = InnoDB;

-- Se_usa_en (INVENTARIO_INGREDIENTE - RECETA, N:M) con atributo cantidad_requerida
-- Si se elimina un ingrediente, solo se borra su renglón de la receta (CASCADE):
-- la receta y el producto se conservan.
CREATE TABLE receta_ingrediente (
  id_receta           INT UNSIGNED  NOT NULL,
  id_ingrediente      INT UNSIGNED  NOT NULL,
  cantidad_requerida  DECIMAL(12,3) NOT NULL,
  CONSTRAINT pk_receta_ingrediente PRIMARY KEY (id_receta, id_ingrediente),
  CONSTRAINT fk_ri_receta      FOREIGN KEY (id_receta)      REFERENCES receta (id_receta) ON DELETE CASCADE,
  CONSTRAINT fk_ri_ingrediente FOREIGN KEY (id_ingrediente) REFERENCES inventario_ingrediente (id_ingrediente) ON DELETE CASCADE,
  CONSTRAINT ck_ri_cantidad CHECK (cantidad_requerida > 0)
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- VENTAS
-- ---------------------------------------------------------------------
CREATE TABLE venta (
  id_venta     INT UNSIGNED NOT NULL AUTO_INCREMENT,
  id_empleado  INT UNSIGNED NOT NULL,                    -- Registra (total para VENTA)
  fecha_hora   DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
  total        DECIMAL(14,2) NOT NULL DEFAULT 0,         -- derivado: lo mantiene un trigger
  CONSTRAINT pk_venta PRIMARY KEY (id_venta),
  CONSTRAINT fk_venta_empleado FOREIGN KEY (id_empleado) REFERENCES empleado (id_empleado),
  CONSTRAINT ck_venta_total CHECK (total >= 0),
  INDEX ix_venta_fecha (fecha_hora)                      -- RNF-BN6: reportes por rango de fechas
) ENGINE = InnoDB;

-- Entidad débil: PK = llave de VENTA + llave parcial id_detalle (Contiene, identificadora)
CREATE TABLE detalle_venta (
  id_venta         INT UNSIGNED      NOT NULL,
  id_detalle       SMALLINT UNSIGNED NOT NULL,
  id_producto      INT UNSIGNED      NULL,               -- Vende (NULL si el producto se eliminó)
  cantidad         INT UNSIGNED      NOT NULL,
  precio_unitario  DECIMAL(12,2)     NOT NULL,           -- precio vigente al momento de la venta (RF-BN5)
  subtotal         DECIMAL(14,2) GENERATED ALWAYS AS (cantidad * precio_unitario) STORED,
  CONSTRAINT pk_detalle_venta PRIMARY KEY (id_venta, id_detalle),
  CONSTRAINT fk_dv_venta    FOREIGN KEY (id_venta)    REFERENCES venta (id_venta),
  CONSTRAINT fk_dv_producto FOREIGN KEY (id_producto) REFERENCES producto (id_producto) ON DELETE SET NULL,
  CONSTRAINT ck_dv_cantidad CHECK (cantidad > 0),
  CONSTRAINT ck_dv_precio   CHECK (precio_unitario >= 0)
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- COMPRAS Y PROVEEDORES
-- ---------------------------------------------------------------------
CREATE TABLE proveedor (
  id_proveedor  INT UNSIGNED NOT NULL AUTO_INCREMENT,
  nombre        VARCHAR(100) NOT NULL,
  telefono      VARCHAR(20)  NULL,
  correo        VARCHAR(120) NULL,
  CONSTRAINT pk_proveedor PRIMARY KEY (id_proveedor),
  CONSTRAINT uq_proveedor_nombre UNIQUE (nombre),
  CONSTRAINT ck_proveedor_correo CHECK (correo IS NULL OR correo LIKE '%_@_%._%')
) ENGINE = InnoDB;

-- Ofrece (PROVEEDOR - INVENTARIO_INGREDIENTE, N:M): qué ingredientes vende cada proveedor.
-- Una compra solo puede incluir ingredientes que ese proveedor ofrece.
CREATE TABLE proveedor_ingrediente (
  id_proveedor    INT UNSIGNED NOT NULL,
  id_ingrediente  INT UNSIGNED NOT NULL,
  CONSTRAINT pk_proveedor_ingrediente PRIMARY KEY (id_proveedor, id_ingrediente),
  CONSTRAINT fk_pi_proveedor   FOREIGN KEY (id_proveedor)   REFERENCES proveedor (id_proveedor) ON DELETE CASCADE,
  CONSTRAINT fk_pi_ingrediente FOREIGN KEY (id_ingrediente) REFERENCES inventario_ingrediente (id_ingrediente) ON DELETE CASCADE
) ENGINE = InnoDB;

CREATE TABLE compra (
  id_compra     INT UNSIGNED NOT NULL AUTO_INCREMENT,
  id_proveedor  INT UNSIGNED NULL,                       -- Suministra (NULL si el proveedor se eliminó)
  id_empleado   INT UNSIGNED NOT NULL,                   -- Asienta
  fecha_hora    DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
  total         DECIMAL(14,2) NOT NULL DEFAULT 0,        -- derivado: lo mantiene un trigger
  CONSTRAINT pk_compra PRIMARY KEY (id_compra),
  CONSTRAINT fk_compra_proveedor FOREIGN KEY (id_proveedor) REFERENCES proveedor (id_proveedor) ON DELETE SET NULL,
  CONSTRAINT fk_compra_empleado  FOREIGN KEY (id_empleado)  REFERENCES empleado (id_empleado),
  CONSTRAINT ck_compra_total CHECK (total >= 0),
  INDEX ix_compra_fecha (fecha_hora)
) ENGINE = InnoDB;

-- Entidad débil: PK = llave de COMPRA + llave parcial id_detalle (Incluye, identificadora)
CREATE TABLE detalle_compra (
  id_compra       INT UNSIGNED      NOT NULL,
  id_detalle      SMALLINT UNSIGNED NOT NULL,
  id_ingrediente  INT UNSIGNED      NULL,                -- Abastece (NULL si el ingrediente se eliminó)
  cantidad        DECIMAL(12,3)     NOT NULL,
  costo_unitario  DECIMAL(12,4)     NOT NULL,
  subtotal        DECIMAL(14,2) GENERATED ALWAYS AS (cantidad * costo_unitario) STORED,
  CONSTRAINT pk_detalle_compra PRIMARY KEY (id_compra, id_detalle),
  CONSTRAINT fk_dc_compra      FOREIGN KEY (id_compra)      REFERENCES compra (id_compra),
  CONSTRAINT fk_dc_ingrediente FOREIGN KEY (id_ingrediente) REFERENCES inventario_ingrediente (id_ingrediente) ON DELETE SET NULL,
  CONSTRAINT ck_dc_cantidad CHECK (cantidad > 0),
  CONSTRAINT ck_dc_costo    CHECK (costo_unitario >= 0)
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- TRAZABILIDAD Y ALERTAS
-- ---------------------------------------------------------------------
CREATE TABLE movimiento_inventario (
  id_movimiento   BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  id_ingrediente  INT UNSIGNED  NULL,                    -- Actualiza (NULL si el ingrediente se eliminó)
  id_empleado     INT UNSIGNED  NOT NULL,                -- Realiza
  id_venta        INT UNSIGNED  NULL,                    -- Origina (parcial)
  id_compra       INT UNSIGNED  NULL,                    -- Causa (parcial)
  tipo            ENUM('venta', 'compra', 'ajuste', 'merma') NOT NULL,
  cantidad        DECIMAL(12,3) NOT NULL,                -- con signo: + entra, - sale
  motivo          VARCHAR(200)  NULL,
  fecha_hora      DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT pk_movimiento_inventario PRIMARY KEY (id_movimiento),
  CONSTRAINT fk_mov_ingrediente FOREIGN KEY (id_ingrediente) REFERENCES inventario_ingrediente (id_ingrediente) ON DELETE SET NULL,
  CONSTRAINT fk_mov_empleado    FOREIGN KEY (id_empleado)    REFERENCES empleado (id_empleado),
  CONSTRAINT fk_mov_venta       FOREIGN KEY (id_venta)       REFERENCES venta (id_venta),
  CONSTRAINT fk_mov_compra      FOREIGN KEY (id_compra)      REFERENCES compra (id_compra),
  CONSTRAINT ck_mov_cantidad CHECK (cantidad <> 0),
  -- coherencia entre el tipo y su origen
  CONSTRAINT ck_mov_origen_venta  CHECK ((tipo = 'venta')  = (id_venta  IS NOT NULL)),
  CONSTRAINT ck_mov_origen_compra CHECK ((tipo = 'compra') = (id_compra IS NOT NULL)),
  CONSTRAINT ck_mov_signo CHECK (
      (tipo IN ('venta', 'merma') AND cantidad < 0)
   OR (tipo = 'compra' AND cantidad > 0)
   OR  tipo = 'ajuste'),
  INDEX ix_mov_fecha (fecha_hora)
) ENGINE = InnoDB;

CREATE TABLE alerta_stock (
  id_alerta       INT UNSIGNED  NOT NULL AUTO_INCREMENT,
  id_ingrediente  INT UNSIGNED  NOT NULL,                -- Genera
  fecha_hora      DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
  stock_momento   DECIMAL(12,3) NOT NULL,
  estado          ENUM('pendiente', 'atendida') NOT NULL DEFAULT 'pendiente',
  fecha_atencion  DATETIME      NULL,
  CONSTRAINT pk_alerta_stock PRIMARY KEY (id_alerta),
  -- Si se elimina el ingrediente, sus alertas ya no sirven y se borran con él
  CONSTRAINT fk_alerta_ingrediente FOREIGN KEY (id_ingrediente) REFERENCES inventario_ingrediente (id_ingrediente) ON DELETE CASCADE,
  CONSTRAINT ck_alerta_atencion CHECK (
      (estado = 'pendiente' AND fecha_atencion IS NULL)
   OR (estado = 'atendida'  AND fecha_atencion IS NOT NULL))
) ENGINE = InnoDB;

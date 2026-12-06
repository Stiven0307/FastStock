# FastStock

Sistema de control de ventas e inventario para un negocio de comidas rápidas.
Proyecto final de **Bases de Datos I**, Universidad Tecnológica de Pereira.

- **Base de datos:** MySQL 8.4 en Docker (toda la lógica de inventario vive aquí: triggers, procedimientos, vistas, permisos).
- **Aplicación:** Python + Flask. Es una página web local en `http://127.0.0.1:5000`.

```
[Navegador]  <-->  [Flask (Python)]  <-->  [MySQL 8.4 en Docker]
 pantallas          login, sesión,          tablas, CHECK, FK, triggers,
 por rol            llama procedimientos    procedimientos, vistas, GRANTs
```

---

## 1. Requisitos (una sola vez por PC)

1. **Docker Desktop**, abierto antes de trabajar.
2. **Python 3.11 o superior**.
3. **Git**.

## 2. Montar el proyecto

**Guía completa paso a paso, con solución de problemas: [docs/instalacion.md](docs/instalacion.md).** Resumen:

En PowerShell, dentro de la carpeta del proyecto:

```powershell
Copy-Item .env.example .env
```

```powershell
docker compose up -d
```

La primera vez, MySQL ejecuta solo los scripts de `sql/` en orden. Tarda unos 30 segundos.

```powershell
python -m venv .venv
```

```powershell
.venv\Scripts\python -m pip install -r requirements.txt
```

```powershell
.venv\Scripts\python run.py
```

Abre **http://127.0.0.1:5000**.

### Usuarios de prueba

| Usuario    | Contraseña    | Rol                    | Puede                                                        |
|------------|---------------|------------------------|--------------------------------------------------------------|
| `admin`    | `admin123`    | Administrador          | Todo: precios, recetas, ingredientes, compras, reportes, personal |
| `cajero`   | `cajero123`   | Cajero                 | Registrar ventas, consultar menú e ingredientes              |
| `auxiliar` | `auxiliar123` | Auxiliar de inventario | Ajustes, mermas, compras, alertas                            |

## 3. Comandos útiles

| Para…                                                  | Comando                                   |
|--------------------------------------------------------|-------------------------------------------|
| Encender la base                                        | `docker compose up -d`                    |
| Apagarla (los datos se conservan)                       | `docker compose down`                     |
| **Reiniciar la base desde cero** (después de cambiar un `.sql`) | `docker compose down -v` y luego `docker compose up -d` |
| Abrir la consola de MySQL como root                     | `docker exec -it faststock-mysql mysql -uroot -proot_faststock faststock` |
| Ver si MySQL arrancó bien                               | `docker logs faststock-mysql`             |

> **Importante:** los scripts de `sql/` **solo se ejecutan cuando el volumen está vacío**.
> Si alguien cambia un `.sql`, todos deben correr `docker compose down -v` y `docker compose up -d`.

Para conectarse con **MySQL Workbench / DBeaver**: host `127.0.0.1`, puerto `3307`, usuario `root`, contraseña `root_faststock`.
(Se usa el puerto 3307 para no chocar con un MySQL o XAMPP que ya tengan instalado.)

---

## 4. Estructura

```
sql/                          ← la base de datos (lo más importante del proyecto)
  01_esquema.sql              tablas, PK, FK, CHECK, UNIQUE, índices, utf8mb4
  02_triggers.sql             validar stock, descontar inventario, alertas, totales, inmutabilidad
  03_procedimientos.sql       sp_registrar_venta, sp_registrar_compra, sp_ajustar_stock, sp_crear_ingrediente
  04_vistas_reportes.sql      costo/margen, valor del inventario, stock bajo, ventas
  05_usuarios_permisos.sql    usuarios del motor por rol y sus GRANT
  06_datos_prueba.sql         datos de ejemplo cargados llamando a los procedimientos
app/
  db.py                       conexión a MySQL con el usuario del rol que inició sesión
  auth.py                     login con hash y control de acceso por rol
  rutas/                      una sección por módulo (ventas, inventario, productos, compras…)
  templates/  static/         pantallas (Bootstrap 5)
docker-compose.yml            MySQL 8.4 + carga automática de sql/
scripts/generar_hash.py       genera el hash de una contraseña
```

## 5. Dónde se cumple cada requerimiento

| Requerimiento | Dónde |
|---|---|
| RF-BN1 Ingredientes | tabla `inventario_ingrediente`, `sp_crear_ingrediente` (recibe también los proveedores que lo venden), pantalla *Ingredientes* |
| Cantidades enteras | lo que se mide en `unidad` (panes, botellas) solo admite enteros: `CHECK ck_ingrediente_unidad_entera`, triggers `trg_receta_ingrediente_*` y validación en `sp_registrar_compra`, `sp_ajustar_stock`, `sp_crear_ingrediente` |
| RF-BN2 / RF-BN3 Productos y recetas | `producto`, `receta` (1:1 por `UNIQUE`), `receta_ingrediente` (N:M); se guardan en una transacción |
| RF-BN4 / RF-BN5 Venta y totales | `sp_registrar_venta` (renglones en JSON); `precio_unitario` copiado del producto; `subtotal` es columna generada; el trigger acumula `venta.total` |
| RF-BN6 Descuento automático | trigger `trg_detalle_venta_descontar` |
| RF-BN7 Rechazo si falta stock | trigger `trg_detalle_venta_validar` + `ROLLBACK` del procedimiento: se cancela **toda** la venta y se informa el ingrediente que falta |
| RF-BN8 Alertas sin duplicar | triggers `trg_ingrediente_alerta_*`: solo crean una alerta si el ingrediente no tiene otra pendiente |
| RF-BN9 Gestión de alertas | pantalla *Alertas*; el auxiliar solo tiene `UPDATE (estado, fecha_atencion)` |
| RF-BN10 / RF-BN11 Proveedores y compras | `proveedor`, `proveedor_ingrediente` (qué vende cada uno), `sp_registrar_compra` (rechaza comprarle a un proveedor algo que no vende), trigger `trg_detalle_compra_ingresar` (suma stock y fija el costo vigente) |
| Eliminar ingredientes y proveedores | `DELETE` definitivo (no se pueden restaurar). Las llaves foráneas hacen el resto: `ON DELETE CASCADE` borra su renglón de las recetas, lo que vende cada proveedor y las alertas; `ON DELETE SET NULL` conserva compras y movimientos, que se muestran como "(ingrediente eliminado)" / "(proveedor eliminado)". Las recetas y productos **no** se borran |
| Eliminar empleados | `sp_eliminar_empleado`: borra de verdad si no tiene historial; si registró ventas o compras hace borrado lógico (`eliminado = TRUE`) y ya no puede entrar |
| Cédula de empleados | columna `cedula` con `UNIQUE uq_empleado_cedula` (no hay dos empleados iguales) y `CHECK` de solo números |
| Eliminar recetas | `DELETE FROM receta` (sus ingredientes caen por `ON DELETE CASCADE`); el producto queda sin receta y no se puede vender hasta tener una nueva |
| RF-BN12 Autenticación | `auth.py`; consulta hecha con el usuario MySQL `fs_login` (solo lectura) |
| RF-BN13 Movimientos | `movimiento_inventario`, con `CHECK` de coherencia tipo/origen/signo; no se puede editar ni borrar (triggers) |
| RF-BN14 – RF-BN16 Costos, margen, valor | vistas `v_costo_producto` (se ve en *Menú y recetas*) y `v_valor_inventario` (en *Reportes*) |
| RF-BN17 Reportes de ventas | `v_ventas_detalladas`, pantalla *Reportes* (rango de fechas, por producto, más vendidos) |
| RNF-BN1 Restricciones | `CHECK`, `NOT NULL`, `UNIQUE`, `FOREIGN KEY` en `01_esquema.sql` |
| RNF-BN2 Transacciones ACID | todos los procedimientos usan `START TRANSACTION` + `EXIT HANDLER` con `ROLLBACK` |
| RNF-BN4 Contraseñas | hash `scrypt` (werkzeug), nunca texto plano |
| RNF-BN5 Control de acceso | usuarios `fs_admin`, `fs_cajero`, `fs_auxiliar` con `GRANT` distintos **y** validación en la app |
| RNF-BN6 Índices | índices de las FK (InnoDB) + `ix_venta_fecha`, `ix_compra_fecha`, `ix_mov_fecha` |
| RNF-BN7 utf8mb4 | base de datos y servidor en `utf8mb4` |

## 6. Demostraciones para la sustentación

Abran la consola de MySQL como cajero:

```powershell
docker exec -it faststock-mysql mysql -ufs_cajero -pcajero_fs_2026 faststock
```

```sql
-- El motor rechaza al cajero:  ERROR 1142 UPDATE command denied
UPDATE producto SET precio_venta = 1 WHERE id_producto = 1;

-- Pero sí puede vender (el procedimiento descuenta el inventario por él)
CALL sp_registrar_venta(2, '[{"id_producto": 1, "cantidad": 1}]');

-- Venta imposible: se rechaza completa y dice qué falta
CALL sp_registrar_venta(2, '[{"id_producto": 1, "cantidad": 1}, {"id_producto": 3, "cantidad": 50}]');
```

Y como root:

```sql
UPDATE inventario_ingrediente SET stock_actual = -5 WHERE id_ingrediente = 1;  -- CHECK lo impide
DELETE FROM movimiento_inventario WHERE id_movimiento = 1;                     -- trigger lo impide
```

Más detalles sobre las decisiones técnicas (Docker, Flask vs. Django) en [docs/decisiones.md](docs/decisiones.md).

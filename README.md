# FastStock

Sistema de control de ventas e inventario para un negocio de comidas rápidas.
Proyecto final de Bases de Datos I, Universidad Tecnológica de Pereira.

Integrantes:

- Jorge Stiven Calderón Gil
- Manuela Gutierrez Benitez
- Luis Esteban Ospina Monje

Docente: Juan Manuel Velásquez Isaza.

## Tecnologías

- Base de datos: MySQL 8.4 en Docker. La lógica de inventario está en la base de datos (triggers, procedimientos, vistas y permisos).
- Aplicación: Python con Flask. Se usa como una página web local en `http://127.0.0.1:5000`.

```
[Navegador]  <-->  [Flask (Python)]  <-->  [MySQL 8.4 en Docker]
 pantallas          login, sesión,          tablas, CHECK, FK, triggers,
 por rol            llama procedimientos    procedimientos, vistas, GRANT
```

## 1. Requisitos

Se instala una sola vez en cada computador:

1. Docker Desktop (se abre antes de trabajar).
2. Python 3.11 o superior.
3. Git.

## 2. Instalación y ejecución

La guía paso a paso, con solución de problemas, está en [docs/instalacion.md](docs/instalacion.md).

Se abre la consola (PowerShell) en la carpeta del proyecto y se ejecuta el siguiente comando para crear el archivo de configuración:

```powershell
Copy-Item .env.example .env
```

Se usa Docker para levantar la base de datos:

```powershell
docker compose up -d
```

La primera vez, MySQL ejecuta en orden los scripts de la carpeta `sql/`. El proceso tarda unos 30 segundos.

Se crea el entorno virtual de Python:

```powershell
python -m venv .venv
```

Se instalan las dependencias:

```powershell
.venv\Scripts\python -m pip install -r requirements.txt
```

Se inicia la aplicación:

```powershell
.venv\Scripts\python run.py
```

Se abre el navegador en `http://127.0.0.1:5000`. Se requiere conexión a internet para que carguen los estilos y las gráficas.

### Usuarios de prueba

| Usuario    | Contraseña    | Rol                    | Puede                                                             |
|------------|---------------|------------------------|-------------------------------------------------------------------|
| `admin`    | `admin123`    | Administrador          | Todo: precios, recetas, ingredientes, compras, reportes, personal |
| `cajero`   | `cajero123`   | Cajero                 | Registrar ventas, consultar menú e ingredientes                   |
| `auxiliar` | `auxiliar123` | Auxiliar de inventario | Ajustes, mermas, compras, alertas                                 |

## 3. Comandos de Docker

| Acción                                      | Comando                                                                   |
|---------------------------------------------|---------------------------------------------------------------------------|
| Se enciende la base de datos                | `docker compose up -d`                                                    |
| Se apaga (los datos se conservan)           | `docker compose down`                                                     |
| Se borra la base de datos y sus datos       | `docker compose down -v`                                                  |
| Se abre la consola de MySQL como root       | `docker exec -it faststock-mysql mysql -uroot -proot_faststock faststock` |
| Se revisa el arranque de MySQL              | `docker logs faststock-mysql`                                             |

Los scripts de `sql/` solo se ejecutan cuando la base de datos está vacía. Cuando cambia un archivo `.sql`, se ejecuta `docker compose down -v` y después `docker compose up -d`. Esto borra los datos registrados.

Para la conexión desde MySQL Workbench o DBeaver se usa el host `127.0.0.1`, el puerto `3307`, el usuario `root` y la contraseña `root_faststock`. El puerto 3307 evita el choque con otro MySQL o XAMPP instalado en el equipo.

## 4. Estructura del proyecto

```
sql/
  01_esquema.sql              tablas, llaves primarias y foráneas, CHECK, UNIQUE
  02_triggers.sql             validación y descuento de stock, alertas, protección del historial
  03_procedimientos.sql       ventas, compras, ajustes, ingredientes y empleados
  04_vistas_reportes.sql      costo y margen, valor del inventario, stock bajo, ventas
  05_usuarios_permisos.sql    usuarios de MySQL por rol y sus GRANT
  06_datos_prueba.sql         datos de ejemplo
app/
  db.py                       conexión a MySQL con el usuario del rol que inició sesión
  auth.py                     inicio de sesión y control de acceso por rol
  rutas/                      un archivo por módulo (ventas, inventario, productos, compras...)
  templates/  static/         pantallas (Bootstrap 5)
docker-compose.yml            MySQL 8.4 y carga automática de sql/
run.py                        inicio de la aplicación
scripts/generar_hash.py       genera el hash de una contraseña
```

## 5. Cumplimiento de los requerimientos

### Funcionales

| Requerimiento | Dónde se cumple |
|---|---|
| RF-BN1 Gestión de ingredientes | tabla `inventario_ingrediente`, procedimiento `sp_crear_ingrediente`, pantalla *Ingredientes* |
| RF-BN2 y RF-BN3 Productos y recetas | tablas `producto`, `receta` (1:1) y `receta_ingrediente` (N:M), pantalla *Menú y recetas* |
| RF-BN4 y RF-BN5 Registro de venta y totales | `sp_registrar_venta`; el precio vigente queda guardado en cada renglón |
| RF-BN6 Descuento automático de stock | trigger `trg_detalle_venta_descontar` |
| RF-BN7 Validación de disponibilidad | trigger `trg_detalle_venta_validar`: se rechaza toda la venta y se informa el ingrediente que falta |
| RF-BN8 Alertas automáticas | triggers `trg_ingrediente_alerta_ins` y `trg_ingrediente_alerta_upd`, sin duplicar alertas pendientes |
| RF-BN9 Gestión de alertas | pantalla *Alertas* |
| RF-BN10 y RF-BN11 Proveedores y compras | `sp_registrar_compra` y trigger `trg_detalle_compra_ingresar` (suma el stock y actualiza el costo) |
| RF-BN12 Autenticación | `app/auth.py` |
| RF-BN13 Registro de movimientos | tabla `movimiento_inventario`; no se puede editar ni borrar |
| RF-BN14 y RF-BN15 Costo de producción y margen | vista `v_costo_producto` |
| RF-BN16 Valor del inventario | vista `v_valor_inventario` |
| RF-BN17 Reporte de ventas | vista `v_ventas_detalladas`, pantalla *Reportes* |

### No funcionales

| Requerimiento | Dónde se cumple |
|---|---|
| RNF-BN1 Restricciones de dominio | `NOT NULL`, `CHECK`, `UNIQUE`, llaves primarias y foráneas en `01_esquema.sql` |
| RNF-BN2 Transaccionalidad | la venta, la compra y el ajuste se guardan completos o no se guarda nada (`START TRANSACTION` y `ROLLBACK`) |
| RNF-BN3 Almacenamiento seguro de contraseñas | se guarda el hash `scrypt`, nunca el texto plano |
| RNF-BN4 Control de acceso | usuarios `fs_admin`, `fs_cajero` y `fs_auxiliar` con permisos distintos, y validación en la aplicación |
| RNF-BN5 Rendimiento | las consultas de ventas, stock mínimo y reportes responden según la funcionalidad implementada |
| RNF-BN6 Codificación de caracteres | base de datos y servidor en `utf8mb4` |

## 6. Reglas de eliminación

| Elemento | Comportamiento |
|---|---|
| Ingrediente | se borra de la base de datos y de las recetas; las compras y movimientos se conservan como "(ingrediente eliminado)" |
| Proveedor | se borra de la base de datos; las compras se conservan como "(proveedor eliminado)" |
| Receta | se borra junto con su producto; las ventas se conservan como "(producto eliminado)" |
| Empleado | se borra si no tiene historial; si lo tiene, queda marcado como eliminado y no puede ingresar |

## 7. Pruebas de las reglas en la base de datos

Se abre la consola de MySQL con el usuario del cajero:

```powershell
docker exec -it faststock-mysql mysql -ufs_cajero -pcajero_fs_2026 faststock
```

Se ejecutan las siguientes consultas:

```sql
-- Se rechaza: el cajero no puede cambiar precios
UPDATE producto SET precio_venta = 1 WHERE id_producto = 1;

-- Se registra la venta y se descuenta el inventario
CALL sp_registrar_venta(2, '[{"id_producto": 1, "cantidad": 1}]');

-- Se rechaza la venta completa y se informa qué falta
CALL sp_registrar_venta(2, '[{"id_producto": 1, "cantidad": 1}, {"id_producto": 3, "cantidad": 50}]');
```

Después se abre la consola como root y se ejecuta:

```sql
-- Se rechaza: el stock no puede ser negativo
UPDATE inventario_ingrediente SET stock_actual = -5 WHERE id_ingrediente = 1;

-- Se rechaza: los movimientos no se pueden borrar
DELETE FROM movimiento_inventario WHERE id_movimiento = 1;
```

Las decisiones técnicas (Docker y Flask) se explican en [docs/decisiones.md](docs/decisiones.md).

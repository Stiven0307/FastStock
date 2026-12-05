# Decisiones técnicas de FastStock

## 1. ¿Dónde vive la base de datos? MySQL en Docker, local

- **La misma base en los tres computadores.** El `docker-compose.yml` y los scripts de `sql/` están en el repositorio. Cada integrante corre `docker compose up -d` y obtiene exactamente la misma base, con datos de prueba.
- **Reproducible.** Si alguien daña la base, `docker compose down -v` y `docker compose up -d` la reconstruyen desde los scripts en segundos.
- **El SQL queda versionado.** Todo el diseño (tablas, triggers, procedimientos, permisos) está en archivos `.sql` revisables en GitHub, que es justo lo que se evalúa.
- **Por qué no la nube:** no se necesita que varias personas compartan datos vivos al mismo tiempo. Además dependería de internet durante la sustentación.
- **Por qué no MongoDB Atlas:** MongoDB no es relacional. No tiene llaves foráneas, CHECK ni triggers como MySQL, y el proyecto exige una base relacional en MySQL.

## 2. ¿Qué interfaz? Web local

- Una página web en `localhost` se ve mejor y es más fácil de usar para personal sin formación técnica (RNF-AN2) que una consola o una ventana de Tkinter.
- Si se quiere que parezca app de escritorio, se puede envolver con `pywebview` sin cambiar nada más.

## 3. ¿Flask o Django? Flask

La lógica de negocio del proyecto está **en MySQL** (procedimientos, triggers, CHECK, permisos por usuario del motor). Por eso la aplicación Python es una capa delgada que muestra pantallas y llama a la base.

| Tema | Django | Flask |
|---|---|---|
| Crear tablas | El ORM genera las tablas con `migrate`. CHECK, triggers y procedimientos quedan por fuera. | El esquema se escribe en SQL a mano: es el SQL que se sustenta. |
| Entidades débiles con PK compuesta (`detalle_venta`, `detalle_compra`) | El ORM no las soporta bien: exige un `id` único por tabla. | Se definen tal cual el modelo ER. |
| Permisos con usuarios del motor (RNF-BN5) | Se conecta con un solo usuario de MySQL. | Usa la conexión del rol que inició sesión. El motor rechaza lo no permitido. |
| Login con `EMPLEADO` y `ROL` | Trae su propio `auth_user` y sus propios grupos, que duplican el modelo. | Lee `empleado` y compara el hash. |
| Tablas extra | Crea unas 10 (`auth_*`, `django_session`, …). | Ninguna. |
| Curva de aprendizaje | Muchas piezas (settings, apps, models, migrations, admin). | Un archivo de rutas por módulo. |

Django sería la mejor opción si la lógica viviera en Python. En este proyecto vive en el motor, que es lo que se evalúa en Bases de Datos.

## 4. Cómo se registran los renglones de una venta

MySQL no recibe arreglos como parámetro. Por eso `sp_registrar_venta` recibe los renglones como **JSON** y los convierte en filas con `JSON_TABLE`:

```sql
CALL sp_registrar_venta(2, '[{"id_producto":1,"cantidad":2},{"id_producto":7,"cantidad":2}]');
```

Así la venta completa (encabezado, renglones, descuentos, movimientos y alertas) es una sola llamada y una sola transacción.

## 5. Atributos derivados

- `detalle_venta.subtotal` y `detalle_compra.subtotal` son **columnas generadas** (`GENERATED ALWAYS AS ... STORED`). Nunca pueden quedar inconsistentes.
- `venta.total` y `compra.total` los mantienen los triggers al insertar cada renglón.
- `stock_actual` se guarda (no se recalcula sumando movimientos) para consultarlo rápido. Solo cambia por procedimientos y triggers, y cada cambio deja su movimiento.

"""Ingredientes (RF-BN1), ajustes y mermas, e historial de movimientos (RF-BN13)."""
from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from .. import db
from ..auth import login_requerido, rol_requerido
from ..roles import ADMIN, AUXILIAR
from ..utilidades import ErrorValidacion, numero, texto
from ..utilidades import cantidad as cantidad_fmt

bp = Blueprint("inventario", __name__)

UNIDADES = ("g", "ml", "unidad")


@bp.route("/ingredientes")
@login_requerido
def ingredientes():
    filas = db.consultar(
        """SELECT i.*, (i.stock_actual <= i.stock_minimo) AS bajo
             FROM inventario_ingrediente i
            ORDER BY i.nombre"""
    )

    # Qué proveedores venden cada ingrediente (el cajero no tiene permiso sobre proveedores)
    proveedores = {}
    if session["rol"] in (ADMIN, AUXILIAR):
        for fila in db.consultar(
            """SELECT pi.id_ingrediente, p.nombre
                 FROM proveedor_ingrediente pi JOIN proveedor p ON p.id_proveedor = pi.id_proveedor
                ORDER BY p.nombre"""
        ):
            proveedores.setdefault(fila["id_ingrediente"], []).append(fila["nombre"])

    # En qué recetas se usa cada ingrediente (para advertir antes de eliminar)
    usos = {}
    if session["rol"] == ADMIN:
        usos = _recetas_que_usan()

    return render_template("inventario/ingredientes.html", ingredientes=filas,
                           proveedores=proveedores, usos=usos)


def _recetas_que_usan(id_ingrediente=None):
    """{id_ingrediente: [nombres de productos cuya receta lo usa]}"""
    sql = """SELECT ri.id_ingrediente, p.nombre
               FROM receta_ingrediente ri
               JOIN receta r   ON r.id_receta   = ri.id_receta
               JOIN producto p ON p.id_producto = r.id_producto"""
    parametros = None
    if id_ingrediente is not None:
        sql += " WHERE ri.id_ingrediente = %s"
        parametros = (id_ingrediente,)
    usos = {}
    for fila in db.consultar(sql + " ORDER BY p.nombre", parametros):
        usos.setdefault(fila["id_ingrediente"], []).append(fila["nombre"])
    return usos


@bp.route("/ingredientes/<int:id_ingrediente>/eliminar", methods=["POST"])
@rol_requerido(ADMIN)
def eliminar_ingrediente(id_ingrediente):
    ingrediente = db.consultar_uno("SELECT nombre FROM inventario_ingrediente WHERE id_ingrediente = %s",
                                   (id_ingrediente,))
    if ingrediente is None:
        flash("Ese ingrediente no existe.", "warning")
        return redirect(url_for("inventario.ingredientes"))

    productos = _recetas_que_usan(id_ingrediente).get(id_ingrediente, [])

    # Borrado definitivo. Las llaves foráneas hacen el resto (ver 01_esquema.sql):
    #  - receta_ingrediente, proveedor_ingrediente y alerta_stock: se borran sus filas (CASCADE)
    #  - movimiento_inventario y detalle_compra: se conservan con el ingrediente en NULL (SET NULL)
    # Las recetas y los productos NO se borran: solo pierden ese ingrediente.
    db.ejecutar("DELETE FROM inventario_ingrediente WHERE id_ingrediente = %s", (id_ingrediente,))

    mensaje = f"Ingrediente «{ingrediente['nombre']}» eliminado definitivamente."
    if productos:
        mensaje += " Se quitó de la receta de: " + ", ".join(productos) + "."
    flash(mensaje, "success")
    return redirect(url_for("inventario.ingredientes"))


def _todos_los_proveedores():
    return db.consultar("SELECT id_proveedor, nombre FROM proveedor ORDER BY nombre")


def _leer_formulario_ingrediente():
    unidad = request.form.get("unidad_medida")
    if unidad not in UNIDADES:
        raise ErrorValidacion("Unidad de medida inválida.")
    # Lo que se mide en 'unidad' (panes, botellas...) solo va en números enteros
    entero = unidad == "unidad"
    proveedores = [numero(p, "Proveedor", entero=True) for p in request.form.getlist("proveedores")]
    if not proveedores:
        raise ErrorValidacion("Marca al menos un proveedor que venda este ingrediente.")
    return {
        "nombre": texto("nombre", "Nombre", maximo=80),
        "unidad_medida": unidad,
        "entero": entero,
        "costo_unitario": numero(request.form.get("costo_unitario"), "Costo unitario", minimo=0),
        "stock_minimo": numero(request.form.get("stock_minimo"), "Stock mínimo", minimo=0, entero=entero),
        "proveedores": proveedores,
    }


@bp.route("/ingredientes/nuevo", methods=["GET", "POST"])
@rol_requerido(ADMIN)
def nuevo_ingrediente():
    if request.method == "POST":
        datos = _leer_formulario_ingrediente()
        stock_inicial = numero(request.form.get("stock_actual"), "Stock inicial", minimo=0, entero=datos["entero"])
        db.llamar("sp_crear_ingrediente", session["id_empleado"], datos["nombre"], datos["unidad_medida"],
                  datos["costo_unitario"], stock_inicial, datos["stock_minimo"], datos["proveedores"])
        flash(f"Ingrediente «{datos['nombre']}» creado.", "success")
        return redirect(url_for("inventario.ingredientes"))
    return render_template("inventario/form_ingrediente.html", ingrediente=None, unidades=UNIDADES,
                           proveedores=_todos_los_proveedores(), seleccionados=[])


@bp.route("/ingredientes/<int:id_ingrediente>/editar", methods=["GET", "POST"])
@rol_requerido(ADMIN)
def editar_ingrediente(id_ingrediente):
    ingrediente = db.consultar_uno("SELECT * FROM inventario_ingrediente WHERE id_ingrediente = %s",
                                   (id_ingrediente,))
    if ingrediente is None:
        flash("Ese ingrediente no existe.", "warning")
        return redirect(url_for("inventario.ingredientes"))

    if request.method == "POST":
        datos = _leer_formulario_ingrediente()
        # Ingrediente + proveedores que lo venden, en una sola transacción.
        # El stock NO se edita aquí: solo cambia por ventas, compras o ajustes (queda trazado)
        with db.transaccion() as cur:
            cur.execute(
                """UPDATE inventario_ingrediente
                      SET nombre = %s, unidad_medida = %s, costo_unitario = %s, stock_minimo = %s, disponible = %s
                    WHERE id_ingrediente = %s""",
                (datos["nombre"], datos["unidad_medida"], datos["costo_unitario"], datos["stock_minimo"],
                 request.form.get("disponible") == "on", id_ingrediente),
            )
            cur.execute("DELETE FROM proveedor_ingrediente WHERE id_ingrediente = %s", (id_ingrediente,))
            cur.executemany("INSERT INTO proveedor_ingrediente (id_proveedor, id_ingrediente) VALUES (%s, %s)",
                            [(p, id_ingrediente) for p in set(datos["proveedores"])])
        flash("Ingrediente actualizado.", "success")
        return redirect(url_for("inventario.ingredientes"))

    seleccionados = [f["id_proveedor"] for f in db.consultar(
        "SELECT id_proveedor FROM proveedor_ingrediente WHERE id_ingrediente = %s", (id_ingrediente,))]
    return render_template("inventario/form_ingrediente.html", ingrediente=ingrediente, unidades=UNIDADES,
                           proveedores=_todos_los_proveedores(), seleccionados=seleccionados)


@bp.route("/ingredientes/<int:id_ingrediente>/ajuste", methods=["POST"])
@rol_requerido(ADMIN, AUXILIAR)
def ajustar(id_ingrediente):
    tipo = request.form.get("tipo")
    if tipo not in ("ajuste", "merma"):
        raise ErrorValidacion("Tipo de movimiento inválido.")
    unidad = db.consultar_valor("SELECT unidad_medida FROM inventario_ingrediente WHERE id_ingrediente = %s",
                                (id_ingrediente,))
    cantidad = numero(request.form.get("cantidad"), "Cantidad", mayor_que=0, entero=unidad == "unidad")
    if tipo == "ajuste" and request.form.get("sentido") == "restar":
        cantidad = -abs(cantidad)
    motivo = texto("motivo", "Motivo", maximo=200)

    resultado = db.llamar("sp_ajustar_stock", session["id_empleado"], id_ingrediente, tipo, cantidad, motivo)
    flash(f"Movimiento registrado. Stock actual: {cantidad_fmt(resultado['stock_actual'])}.", "success")
    return redirect(request.referrer or url_for("inventario.ingredientes"))


@bp.route("/movimientos")
@rol_requerido(ADMIN, AUXILIAR)
def movimientos():
    id_ingrediente = request.args.get("ingrediente", type=int)
    tipo = request.args.get("tipo") or None

    condiciones, parametros = [], []
    if id_ingrediente:
        condiciones.append("m.id_ingrediente = %s")
        parametros.append(id_ingrediente)
    if tipo in ("venta", "compra", "ajuste", "merma"):
        condiciones.append("m.tipo = %s")
        parametros.append(tipo)
    where = ("WHERE " + " AND ".join(condiciones)) if condiciones else ""

    filas = db.consultar(
        f"""SELECT m.*, COALESCE(i.nombre, '(ingrediente eliminado)') AS ingrediente,
                   COALESCE(i.unidad_medida, '') AS unidad_medida, e.nombre AS empleado
              FROM movimiento_inventario m
              LEFT JOIN inventario_ingrediente i ON i.id_ingrediente = m.id_ingrediente  -- NULL si se eliminó
              JOIN empleado e ON e.id_empleado = m.id_empleado
              {where}
             ORDER BY m.id_movimiento DESC
             LIMIT 300""",
        parametros,
    )
    ingredientes = db.consultar("SELECT id_ingrediente, nombre FROM inventario_ingrediente ORDER BY nombre")
    return render_template("inventario/movimientos.html", movimientos=filas, ingredientes=ingredientes,
                           filtro_ingrediente=id_ingrediente, filtro_tipo=tipo)

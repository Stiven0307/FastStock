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
            WHERE i.eliminado = FALSE
            ORDER BY i.nombre"""
    )

    eliminados, usos = [], {}
    if session["rol"] == ADMIN:
        eliminados = db.consultar(
            "SELECT id_ingrediente, nombre, unidad_medida FROM inventario_ingrediente "
            "WHERE eliminado = TRUE ORDER BY nombre"
        )
        # En cuántas recetas se usa cada ingrediente (para advertir antes de eliminar)
        for fila in db.consultar(
            "SELECT id_ingrediente, COUNT(*) AS recetas FROM receta_ingrediente GROUP BY id_ingrediente"
        ):
            usos[fila["id_ingrediente"]] = fila["recetas"]

    return render_template("inventario/ingredientes.html", ingredientes=filas,
                           eliminados=eliminados, usos=usos)


@bp.route("/ingredientes/<int:id_ingrediente>/eliminar", methods=["POST"])
@rol_requerido(ADMIN)
def eliminar_ingrediente(id_ingrediente):
    resultado = db.llamar("sp_eliminar_ingrediente", id_ingrediente)
    if resultado["resultado"] == "eliminado":
        flash("Ingrediente eliminado.", "success")
    else:
        flash("El ingrediente ya tenía historial (movimientos, compras o recetas), así que se ocultó en vez de "
              "borrarlo. Los productos que lo usan no se podrán vender hasta que cambies su receta.", "warning")
    return redirect(url_for("inventario.ingredientes"))


@bp.route("/ingredientes/<int:id_ingrediente>/restaurar", methods=["POST"])
@rol_requerido(ADMIN)
def restaurar_ingrediente(id_ingrediente):
    db.ejecutar("UPDATE inventario_ingrediente SET eliminado = FALSE WHERE id_ingrediente = %s", (id_ingrediente,))
    flash("Ingrediente restaurado. Recuerda asignarle sus proveedores.", "success")
    return redirect(url_for("inventario.ingredientes"))


def _leer_formulario_ingrediente():
    unidad = request.form.get("unidad_medida")
    if unidad not in UNIDADES:
        raise ErrorValidacion("Unidad de medida inválida.")
    return {
        "nombre": texto("nombre", "Nombre", maximo=80),
        "unidad_medida": unidad,
        "costo_unitario": numero(request.form.get("costo_unitario"), "Costo unitario", minimo=0),
        "stock_minimo": numero(request.form.get("stock_minimo"), "Stock mínimo", minimo=0),
    }


@bp.route("/ingredientes/nuevo", methods=["GET", "POST"])
@rol_requerido(ADMIN)
def nuevo_ingrediente():
    if request.method == "POST":
        datos = _leer_formulario_ingrediente()
        stock_inicial = numero(request.form.get("stock_actual"), "Stock inicial", minimo=0)
        db.llamar("sp_crear_ingrediente", session["id_empleado"], datos["nombre"], datos["unidad_medida"],
                  datos["costo_unitario"], stock_inicial, datos["stock_minimo"])
        flash(f"Ingrediente «{datos['nombre']}» creado.", "success")
        return redirect(url_for("inventario.ingredientes"))
    return render_template("inventario/form_ingrediente.html", ingrediente=None, unidades=UNIDADES)


@bp.route("/ingredientes/<int:id_ingrediente>/editar", methods=["GET", "POST"])
@rol_requerido(ADMIN)
def editar_ingrediente(id_ingrediente):
    ingrediente = db.consultar_uno(
        "SELECT * FROM inventario_ingrediente WHERE id_ingrediente = %s AND eliminado = FALSE",
        (id_ingrediente,),
    )
    if ingrediente is None:
        flash("Ese ingrediente no existe.", "warning")
        return redirect(url_for("inventario.ingredientes"))

    if request.method == "POST":
        datos = _leer_formulario_ingrediente()
        # El stock NO se edita aquí: solo cambia por ventas, compras o ajustes (queda trazado)
        db.ejecutar(
            """UPDATE inventario_ingrediente
                  SET nombre = %s, unidad_medida = %s, costo_unitario = %s, stock_minimo = %s, disponible = %s
                WHERE id_ingrediente = %s""",
            (datos["nombre"], datos["unidad_medida"], datos["costo_unitario"], datos["stock_minimo"],
             request.form.get("disponible") == "on", id_ingrediente),
        )
        flash("Ingrediente actualizado.", "success")
        return redirect(url_for("inventario.ingredientes"))

    return render_template("inventario/form_ingrediente.html", ingrediente=ingrediente, unidades=UNIDADES)


@bp.route("/ingredientes/<int:id_ingrediente>/ajuste", methods=["POST"])
@rol_requerido(ADMIN, AUXILIAR)
def ajustar(id_ingrediente):
    tipo = request.form.get("tipo")
    if tipo not in ("ajuste", "merma"):
        raise ErrorValidacion("Tipo de movimiento inválido.")
    cantidad = numero(request.form.get("cantidad"), "Cantidad")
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
        f"""SELECT m.*, i.nombre AS ingrediente, i.unidad_medida, e.nombre AS empleado
              FROM movimiento_inventario m
              JOIN inventario_ingrediente i ON i.id_ingrediente = m.id_ingrediente
              JOIN empleado e ON e.id_empleado = m.id_empleado
              {where}
             ORDER BY m.id_movimiento DESC
             LIMIT 300""",
        parametros,
    )
    ingredientes = db.consultar("SELECT id_ingrediente, nombre FROM inventario_ingrediente ORDER BY nombre")
    return render_template("inventario/movimientos.html", movimientos=filas, ingredientes=ingredientes,
                           filtro_ingrediente=id_ingrediente, filtro_tipo=tipo)

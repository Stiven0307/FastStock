"""Caja: registro de ventas (RF-BN4..RF-BN7) y consulta de ventas."""
import json
from datetime import date

from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from .. import db
from ..auth import rol_requerido
from ..roles import ADMIN, CAJERO
from ..utilidades import ErrorValidacion, fecha, pesos

bp = Blueprint("ventas", __name__, url_prefix="/ventas")


@bp.route("/nueva", methods=["GET", "POST"])
@rol_requerido(ADMIN, CAJERO)
def nueva():
    if request.method == "POST":
        try:
            items = json.loads(request.form.get("items") or "[]")
            renglones = [
                {"id_producto": int(i["id_producto"]), "cantidad": int(i["cantidad"])}
                for i in items
                if int(i["cantidad"]) > 0
            ]
        except (ValueError, KeyError, TypeError):
            raise ErrorValidacion("El pedido no es válido.") from None
        if not renglones:
            raise ErrorValidacion("Agrega al menos un producto a la venta.")

        # Toda la lógica (validar stock, descontar, alertas, total) la hace MySQL
        venta = db.llamar("sp_registrar_venta", session["id_empleado"], renglones)
        flash(f"Venta #{venta['id_venta']} registrada por {pesos(venta['total'])}.", "success")
        return redirect(url_for("ventas.nueva"))

    productos = db.consultar("SELECT * FROM v_producto_disponibilidad ORDER BY nombre")
    return render_template("ventas/nueva.html", productos=productos)


@bp.route("/")
@rol_requerido(ADMIN, CAJERO)
def lista():
    hoy = date.today()
    desde = fecha("desde", hoy)
    hasta = fecha("hasta", hoy)
    ventas = db.consultar(
        """SELECT v.id_venta, v.fecha_hora, v.total, e.nombre AS empleado,
                  (SELECT SUM(dv.cantidad) FROM detalle_venta dv WHERE dv.id_venta = v.id_venta) AS articulos
             FROM venta v
             JOIN empleado e ON e.id_empleado = v.id_empleado
            WHERE v.fecha_hora >= %s AND v.fecha_hora < %s + INTERVAL 1 DAY
            ORDER BY v.id_venta DESC""",
        (desde, hasta),
    )
    total = sum(v["total"] for v in ventas)
    return render_template("ventas/lista.html", ventas=ventas, total=total, desde=desde, hasta=hasta)


@bp.route("/<int:id_venta>")
@rol_requerido(ADMIN, CAJERO)
def detalle(id_venta):
    venta = db.consultar_uno(
        """SELECT v.*, e.nombre AS empleado FROM venta v
             JOIN empleado e ON e.id_empleado = v.id_empleado
            WHERE v.id_venta = %s""",
        (id_venta,),
    )
    if venta is None:
        flash("Esa venta no existe.", "warning")
        return redirect(url_for("ventas.lista"))

    renglones = db.consultar(
        """SELECT dv.id_detalle, COALESCE(p.nombre, '(producto eliminado)') AS producto,
                  dv.cantidad, dv.precio_unitario, dv.subtotal
             FROM detalle_venta dv LEFT JOIN producto p ON p.id_producto = dv.id_producto
            WHERE dv.id_venta = %s ORDER BY dv.id_detalle""",
        (id_venta,),
    )

    movimientos = []
    if session["rol"] == ADMIN:  # el cajero no tiene permiso sobre movimiento_inventario
        movimientos = db.consultar(
            """SELECT COALESCE(i.nombre, '(ingrediente eliminado)') AS ingrediente,
                      COALESCE(i.unidad_medida, '') AS unidad_medida, m.cantidad
                 FROM movimiento_inventario m
                 LEFT JOIN inventario_ingrediente i ON i.id_ingrediente = m.id_ingrediente
                WHERE m.id_venta = %s ORDER BY m.id_movimiento""",
            (id_venta,),
        )
    return render_template("ventas/detalle.html", venta=venta, renglones=renglones, movimientos=movimientos)

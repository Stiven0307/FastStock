"""Pantalla de inicio: resumen según el rol."""
from flask import Blueprint, render_template, session

from .. import db
from ..auth import login_requerido
from ..roles import ADMIN, AUXILIAR, CAJERO

bp = Blueprint("panel", __name__)


@bp.route("/")
@login_requerido
def inicio():
    rol = session["rol"]
    datos = {}

    if rol in (ADMIN, CAJERO):
        datos["ventas_hoy"] = db.consultar_uno(
            "SELECT COUNT(*) AS cantidad, COALESCE(SUM(total), 0) AS total "
            "FROM venta WHERE fecha_hora >= CURDATE()"
        )
        datos["ultimas_ventas"] = db.consultar(
            """SELECT v.id_venta, v.fecha_hora, v.total, e.nombre AS empleado
                 FROM venta v JOIN empleado e ON e.id_empleado = v.id_empleado
                ORDER BY v.id_venta DESC LIMIT 6"""
        )

    if rol in (ADMIN, AUXILIAR):
        datos["valor_inventario"] = db.consultar_valor("SELECT COALESCE(SUM(valor), 0) FROM v_valor_inventario")
        datos["ultimos_movimientos"] = db.consultar(
            """SELECT m.fecha_hora, m.tipo, m.cantidad,
                      COALESCE(i.nombre, '(ingrediente eliminado)') AS ingrediente,
                      COALESCE(i.unidad_medida, '') AS unidad_medida
                 FROM movimiento_inventario m
                 LEFT JOIN inventario_ingrediente i ON i.id_ingrediente = m.id_ingrediente
                ORDER BY m.id_movimiento DESC LIMIT 8"""
        )

    datos["stock_bajo"] = db.consultar("SELECT * FROM v_stock_bajo ORDER BY faltante DESC")
    datos["total_ingredientes"] = db.consultar_valor(
        "SELECT COUNT(*) FROM inventario_ingrediente"
    )

    return render_template("panel.html", **datos)

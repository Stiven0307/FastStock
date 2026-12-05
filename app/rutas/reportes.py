"""Reportes (RF-BN16 y RF-BN17). El costo y margen por producto se ven en "Menú y recetas"."""
from datetime import date, timedelta

from flask import Blueprint, render_template

from .. import db
from ..auth import rol_requerido
from ..roles import ADMIN
from ..utilidades import fecha

bp = Blueprint("reportes", __name__, url_prefix="/reportes")


@bp.route("/")
@rol_requerido(ADMIN)
def inicio():
    hoy = date.today()
    desde = fecha("desde", hoy - timedelta(days=29))
    hasta = fecha("hasta", hoy)

    # RF-BN16: valor del inventario
    inventario = db.consultar("SELECT * FROM v_valor_inventario ORDER BY valor DESC")
    valor_total = sum(f["valor"] for f in inventario)

    # RF-BN17: ventas por rango de fechas
    por_dia = db.consultar(
        """SELECT DATE(fecha_hora) AS fecha, COUNT(*) AS ventas, SUM(total) AS total
             FROM venta
            WHERE fecha_hora >= %s AND fecha_hora < %s + INTERVAL 1 DAY
            GROUP BY DATE(fecha_hora) ORDER BY fecha""",
        (desde, hasta),
    )
    # RF-BN17: ventas por producto y más vendidos en el rango
    por_producto = db.consultar(
        """SELECT producto, SUM(cantidad) AS unidades, SUM(subtotal) AS ingresos
             FROM v_ventas_detalladas
            WHERE fecha BETWEEN %s AND %s
            GROUP BY id_producto, producto
            ORDER BY unidades DESC, ingresos DESC""",
        (desde, hasta),
    )
    total_rango = sum(f["total"] for f in por_dia)
    ventas_rango = sum(f["ventas"] for f in por_dia)

    grafica = {
        "dias": [f["fecha"].strftime("%d/%m") for f in por_dia],
        "totales": [float(f["total"]) for f in por_dia],
        "productos": [f["producto"] for f in por_producto[:8]],
        "unidades": [int(f["unidades"]) for f in por_producto[:8]],
    }

    return render_template(
        "reportes.html", inventario=inventario, valor_total=valor_total,
        por_dia=por_dia, por_producto=por_producto, total_rango=total_rango,
        ventas_rango=ventas_rango, desde=desde, hasta=hasta, grafica=grafica,
    )

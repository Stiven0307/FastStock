"""Alertas de stock mínimo (RF-BN9). Las crea MySQL; aquí se consultan y se atienden."""
from flask import Blueprint, flash, redirect, render_template, request, url_for

from .. import db
from ..auth import rol_requerido
from ..roles import ADMIN, AUXILIAR

bp = Blueprint("alertas", __name__, url_prefix="/alertas")


@bp.route("/")
@rol_requerido(ADMIN, AUXILIAR)
def lista():
    pendientes = db.consultar(
        """SELECT a.*, i.nombre AS ingrediente, i.unidad_medida, i.stock_actual, i.stock_minimo
             FROM alerta_stock a JOIN inventario_ingrediente i ON i.id_ingrediente = a.id_ingrediente
            WHERE a.estado = 'pendiente' ORDER BY a.fecha_hora"""
    )
    atendidas = db.consultar(
        """SELECT a.*, i.nombre AS ingrediente, i.unidad_medida
             FROM alerta_stock a JOIN inventario_ingrediente i ON i.id_ingrediente = a.id_ingrediente
            WHERE a.estado = 'atendida' ORDER BY a.fecha_atencion DESC LIMIT 30"""
    )
    return render_template("alertas.html", pendientes=pendientes, atendidas=atendidas)


@bp.route("/<int:id_alerta>/atender", methods=["POST"])
@rol_requerido(ADMIN, AUXILIAR)
def atender(id_alerta):
    # El auxiliar solo tiene permiso UPDATE sobre (estado, fecha_atencion) de esta tabla
    db.ejecutar(
        """UPDATE alerta_stock SET estado = 'atendida', fecha_atencion = NOW()
            WHERE id_alerta = %s AND estado = 'pendiente'""",
        (id_alerta,),
    )
    flash("Alerta marcada como atendida.", "success")
    return redirect(request.referrer or url_for("alertas.lista"))

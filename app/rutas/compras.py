"""Proveedores (RF-BN10) y compras de reabastecimiento (RF-BN11)."""
from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from .. import db
from ..auth import rol_requerido
from ..roles import ADMIN, AUXILIAR
from ..utilidades import ErrorValidacion, numero, pesos, texto

bp = Blueprint("compras", __name__)


# ---------------------------------------------------------------------
# Proveedores
# ---------------------------------------------------------------------
@bp.route("/proveedores")
@rol_requerido(ADMIN, AUXILIAR)
def proveedores():
    filas = db.consultar(
        """SELECT p.*, COUNT(c.id_compra) AS compras, MAX(c.fecha_hora) AS ultima_compra
             FROM proveedor p LEFT JOIN compra c ON c.id_proveedor = p.id_proveedor
            GROUP BY p.id_proveedor ORDER BY p.nombre"""
    )
    # Qué ingredientes ofrece cada proveedor (tabla proveedor_ingrediente)
    ofrece = {}
    for fila in db.consultar(
        """SELECT pi.id_proveedor, i.nombre
             FROM proveedor_ingrediente pi
             JOIN inventario_ingrediente i ON i.id_ingrediente = pi.id_ingrediente
            ORDER BY i.nombre"""
    ):
        ofrece.setdefault(fila["id_proveedor"], []).append(fila["nombre"])
    return render_template("compras/proveedores.html", proveedores=filas, ofrece=ofrece)


def _ingredientes_activos():
    return db.consultar("SELECT id_ingrediente, nombre, unidad_medida FROM inventario_ingrediente ORDER BY nombre")


def _guardar_proveedor(id_proveedor=None):
    nombre = texto("nombre", "Nombre", maximo=100)
    telefono = texto("telefono", "Teléfono", obligatorio=False, maximo=20)
    correo = texto("correo", "Correo", obligatorio=False, maximo=120)
    ingredientes = [numero(i, "Ingrediente", entero=True) for i in request.form.getlist("ingredientes")]
    if not ingredientes:
        raise ErrorValidacion("Marca al menos un ingrediente que venda este proveedor.")

    # Proveedor + lista de ingredientes que ofrece, en una sola transacción
    with db.transaccion() as cur:
        if id_proveedor is None:
            cur.execute("INSERT INTO proveedor (nombre, telefono, correo) VALUES (%s, %s, %s)",
                        (nombre, telefono, correo))
            id_proveedor = cur.lastrowid
        else:
            cur.execute("UPDATE proveedor SET nombre = %s, telefono = %s, correo = %s WHERE id_proveedor = %s",
                        (nombre, telefono, correo, id_proveedor))
            cur.execute("DELETE FROM proveedor_ingrediente WHERE id_proveedor = %s", (id_proveedor,))
        cur.executemany("INSERT INTO proveedor_ingrediente (id_proveedor, id_ingrediente) VALUES (%s, %s)",
                        [(id_proveedor, i) for i in ingredientes])
    return nombre


@bp.route("/proveedores/nuevo", methods=["GET", "POST"])
@rol_requerido(ADMIN)
def nuevo_proveedor():
    if request.method == "POST":
        nombre = _guardar_proveedor()
        flash(f"Proveedor «{nombre}» creado.", "success")
        return redirect(url_for("compras.proveedores"))
    return render_template("compras/form_proveedor.html", proveedor=None,
                           ingredientes=_ingredientes_activos(), seleccionados=[])


@bp.route("/proveedores/<int:id_proveedor>/editar", methods=["GET", "POST"])
@rol_requerido(ADMIN)
def editar_proveedor(id_proveedor):
    proveedor = db.consultar_uno("SELECT * FROM proveedor WHERE id_proveedor = %s", (id_proveedor,))
    if proveedor is None:
        flash("Ese proveedor no existe.", "warning")
        return redirect(url_for("compras.proveedores"))
    if request.method == "POST":
        _guardar_proveedor(id_proveedor)
        flash("Proveedor actualizado.", "success")
        return redirect(url_for("compras.proveedores"))

    seleccionados = [f["id_ingrediente"] for f in db.consultar(
        "SELECT id_ingrediente FROM proveedor_ingrediente WHERE id_proveedor = %s", (id_proveedor,))]
    return render_template("compras/form_proveedor.html", proveedor=proveedor,
                           ingredientes=_ingredientes_activos(), seleccionados=seleccionados)


@bp.route("/proveedores/<int:id_proveedor>/eliminar", methods=["POST"])
@rol_requerido(ADMIN)
def eliminar_proveedor(id_proveedor):
    proveedor = db.consultar_uno("SELECT nombre FROM proveedor WHERE id_proveedor = %s", (id_proveedor,))
    if proveedor is None:
        flash("Ese proveedor no existe.", "warning")
        return redirect(url_for("compras.proveedores"))

    # Borrado definitivo. proveedor_ingrediente se borra con él (CASCADE) y las
    # compras que se le hicieron se conservan con id_proveedor en NULL (SET NULL).
    db.ejecutar("DELETE FROM proveedor WHERE id_proveedor = %s", (id_proveedor,))

    # Ingredientes que se quedaron sin nadie que los venda
    huerfanos = db.consultar(
        """SELECT i.nombre FROM inventario_ingrediente i
            WHERE NOT EXISTS (SELECT 1 FROM proveedor_ingrediente pi WHERE pi.id_ingrediente = i.id_ingrediente)
            ORDER BY i.nombre"""
    )
    mensaje = f"Proveedor «{proveedor['nombre']}» eliminado definitivamente."
    if huerfanos:
        mensaje += (" Estos ingredientes quedaron sin proveedor (asígnales uno al editarlos): "
                    + ", ".join(f["nombre"] for f in huerfanos) + ".")
    flash(mensaje, "success" if not huerfanos else "warning")
    return redirect(url_for("compras.proveedores"))


# ---------------------------------------------------------------------
# Compras
# ---------------------------------------------------------------------
@bp.route("/compras")
@rol_requerido(ADMIN, AUXILIAR)
def lista():
    compras = db.consultar(
        """SELECT c.id_compra, c.fecha_hora, c.total, e.nombre AS empleado,
                  COALESCE(p.nombre, '(proveedor eliminado)') AS proveedor,
                  (SELECT COUNT(*) FROM detalle_compra d WHERE d.id_compra = c.id_compra) AS renglones
             FROM compra c
             LEFT JOIN proveedor p ON p.id_proveedor = c.id_proveedor  -- NULL si se eliminó
             JOIN empleado e  ON e.id_empleado  = c.id_empleado
            ORDER BY c.id_compra DESC LIMIT 200"""
    )
    return render_template("compras/lista.html", compras=compras)


@bp.route("/compras/nueva", methods=["GET", "POST"])
@rol_requerido(ADMIN, AUXILIAR)
def nueva():
    if request.method == "POST":
        id_proveedor = numero(request.form.get("id_proveedor"), "Proveedor", entero=True)
        renglones = []
        for id_ing, cant, costo in zip(request.form.getlist("id_ingrediente"),
                                       request.form.getlist("cantidad"),
                                       request.form.getlist("costo_unitario")):
            if not id_ing and not cant.strip() and not costo.strip():
                continue
            if not id_ing:
                raise ErrorValidacion("Selecciona el ingrediente de cada fila.")
            renglones.append({
                "id_ingrediente": numero(id_ing, "Ingrediente", entero=True),
                "cantidad": numero(cant, "Cantidad", mayor_que=0),
                "costo_unitario": numero(costo, "Costo unitario", minimo=0),
            })
        if not renglones:
            raise ErrorValidacion("La compra debe tener al menos un ingrediente.")

        compra = db.llamar("sp_registrar_compra", session["id_empleado"], id_proveedor, renglones)
        flash(f"Compra #{compra['id_compra']} registrada por {pesos(compra['total'])}. "
              "El stock y los costos ya se actualizaron.", "success")
        return redirect(url_for("compras.detalle", id_compra=compra["id_compra"]))

    proveedores = db.consultar(
        """SELECT p.id_proveedor, p.nombre, GROUP_CONCAT(pi.id_ingrediente) AS ingredientes
             FROM proveedor p
             JOIN proveedor_ingrediente pi ON pi.id_proveedor = p.id_proveedor
            GROUP BY p.id_proveedor, p.nombre
            ORDER BY p.nombre"""
    )
    ingredientes = db.consultar(
        "SELECT id_ingrediente, nombre, unidad_medida, costo_unitario FROM inventario_ingrediente ORDER BY nombre"
    )
    return render_template("compras/nueva.html", proveedores=proveedores, ingredientes=ingredientes,
                           proveedor_elegido=request.args.get("proveedor", type=int))


@bp.route("/compras/<int:id_compra>")
@rol_requerido(ADMIN, AUXILIAR)
def detalle(id_compra):
    compra = db.consultar_uno(
        """SELECT c.*, COALESCE(p.nombre, '(proveedor eliminado)') AS proveedor, e.nombre AS empleado
             FROM compra c
             LEFT JOIN proveedor p ON p.id_proveedor = c.id_proveedor
             JOIN empleado e  ON e.id_empleado  = c.id_empleado
            WHERE c.id_compra = %s""",
        (id_compra,),
    )
    if compra is None:
        flash("Esa compra no existe.", "warning")
        return redirect(url_for("compras.lista"))
    renglones = db.consultar(
        """SELECT d.*, COALESCE(i.nombre, '(ingrediente eliminado)') AS ingrediente,
                  COALESCE(i.unidad_medida, '') AS unidad_medida
             FROM detalle_compra d LEFT JOIN inventario_ingrediente i ON i.id_ingrediente = d.id_ingrediente
            WHERE d.id_compra = %s ORDER BY d.id_detalle""",
        (id_compra,),
    )
    return render_template("compras/detalle.html", compra=compra, renglones=renglones)

"""Empleados, roles y credenciales (RF-AN6). La contraseña se guarda como hash (RNF-BN4)."""
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from werkzeug.security import generate_password_hash

from .. import db
from ..auth import rol_requerido
from ..roles import ADMIN, NOMBRES
from ..utilidades import ErrorValidacion, numero, texto

bp = Blueprint("empleados", __name__, url_prefix="/empleados")


@bp.route("/")
@rol_requerido(ADMIN)
def lista():
    empleados = db.consultar(
        """SELECT e.id_empleado, e.cedula, e.nombre, e.telefono, e.usuario, e.activo, r.nombre AS rol,
                  (SELECT COUNT(*) FROM venta v WHERE v.id_empleado = e.id_empleado) AS ventas
             FROM empleado e JOIN rol r ON r.id_rol = e.id_rol
            WHERE e.eliminado = FALSE
            ORDER BY e.activo DESC, e.nombre"""
    )
    return render_template("empleados/lista.html", empleados=empleados, nombres_rol=NOMBRES)


def _roles():
    return db.consultar("SELECT id_rol, nombre, descripcion FROM rol ORDER BY id_rol")


def _cedula(id_empleado=None):
    """Lee la cédula y revisa que no la tenga otro empleado (MySQL también lo impide con uq_empleado_cedula)."""
    cedula = texto("cedula", "Cédula").replace(".", "").replace(" ", "")  # acepta 1.088.123.456
    if not cedula.isdigit() or not 6 <= len(cedula) <= 12:
        raise ErrorValidacion("La cédula debe tener solo números (entre 6 y 12 dígitos).")
    otro = db.consultar_uno("SELECT nombre, eliminado FROM empleado WHERE cedula = %s AND id_empleado <> %s",
                            (cedula, id_empleado or 0))
    if otro:
        if otro["eliminado"]:
            raise ErrorValidacion(f"La cédula {cedula} es de {otro['nombre']}, un empleado eliminado que se "
                                  "conserva en el historial. No se puede repetir.")
        raise ErrorValidacion(f"Ya existe un empleado con la cédula {cedula} ({otro['nombre']}).")
    return cedula


def _contrasena(obligatoria):
    clave = request.form.get("contrasena") or ""
    if not clave and not obligatoria:
        return None
    if len(clave) < 6:
        raise ErrorValidacion("La contraseña debe tener al menos 6 caracteres.")
    if clave != request.form.get("confirmacion"):
        raise ErrorValidacion("Las contraseñas no coinciden.")
    return generate_password_hash(clave)


@bp.route("/nuevo", methods=["GET", "POST"])
@rol_requerido(ADMIN)
def nuevo():
    if request.method == "POST":
        nombre = texto("nombre", "Nombre", maximo=100)
        db.ejecutar(
            """INSERT INTO empleado (id_rol, cedula, nombre, telefono, usuario, contrasena_hash)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (numero(request.form.get("id_rol"), "Rol", entero=True), _cedula(), nombre,
             texto("telefono", "Teléfono", obligatorio=False, maximo=20),
             texto("usuario", "Usuario", maximo=30).lower(), _contrasena(obligatoria=True)),
        )
        flash(f"Empleado «{nombre}» creado.", "success")
        return redirect(url_for("empleados.lista"))
    return render_template("empleados/form.html", empleado=None, roles=_roles(), nombres_rol=NOMBRES)


@bp.route("/<int:id_empleado>/editar", methods=["GET", "POST"])
@rol_requerido(ADMIN)
def editar(id_empleado):
    empleado = db.consultar_uno("SELECT * FROM empleado WHERE id_empleado = %s AND eliminado = FALSE",
                                (id_empleado,))
    if empleado is None:
        flash("Ese empleado no existe.", "warning")
        return redirect(url_for("empleados.lista"))

    if request.method == "POST":
        activo = request.form.get("activo") == "on"
        id_rol = numero(request.form.get("id_rol"), "Rol", entero=True)
        if id_empleado == session["id_empleado"] and (not activo or id_rol != empleado["id_rol"]):
            raise ErrorValidacion("No puedes desactivarte ni quitarte el rol de administrador a ti mismo.")

        db.ejecutar(
            "UPDATE empleado SET cedula = %s, nombre = %s, telefono = %s, id_rol = %s, activo = %s "
            "WHERE id_empleado = %s",
            (_cedula(id_empleado), texto("nombre", "Nombre", maximo=100), texto("telefono", "Teléfono", obligatorio=False, maximo=20),
             id_rol, activo, id_empleado),
        )
        nuevo_hash = _contrasena(obligatoria=False)
        if nuevo_hash:
            db.ejecutar("UPDATE empleado SET contrasena_hash = %s WHERE id_empleado = %s", (nuevo_hash, id_empleado))
        flash("Empleado actualizado.", "success")
        return redirect(url_for("empleados.lista"))

    return render_template("empleados/form.html", empleado=empleado, roles=_roles(), nombres_rol=NOMBRES)


@bp.route("/<int:id_empleado>/eliminar", methods=["POST"])
@rol_requerido(ADMIN)
def eliminar(id_empleado):
    if id_empleado == session["id_empleado"]:
        raise ErrorValidacion("No puedes eliminar tu propio usuario.")

    resultado = db.llamar("sp_eliminar_empleado", id_empleado)
    if resultado["resultado"] == "eliminado":
        flash("Empleado eliminado.", "success")
    else:
        flash("El empleado ya tenía ventas, compras o movimientos registrados, así que se conserva en el historial "
              "pero ya no aparece en la lista ni puede iniciar sesión.", "warning")
    return redirect(url_for("empleados.lista"))

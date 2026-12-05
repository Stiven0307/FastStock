"""Inicio de sesión (RF-BN12) y control de acceso por rol en la aplicación (RNF-BN5)."""
from functools import wraps

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from . import db
from .roles import ADMIN, AUXILIAR, NOMBRES

bp = Blueprint("auth", __name__)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if "id_empleado" in session:
        return redirect(url_for("panel.inicio"))

    if request.method == "POST":
        usuario = (request.form.get("usuario") or "").strip()
        clave = request.form.get("contrasena") or ""

        # Esta consulta corre con el usuario MySQL fs_login (solo lectura de empleado y rol)
        empleado = db.consultar_uno(
            """SELECT e.id_empleado, e.nombre, e.contrasena_hash, e.activo, r.nombre AS rol
                 FROM empleado e
                 JOIN rol r ON r.id_rol = e.id_rol
                WHERE e.usuario = %s AND e.eliminado = FALSE""",
            (usuario,),
        )

        if empleado is None or not check_password_hash(empleado["contrasena_hash"], clave):
            flash("Usuario o contraseña incorrectos.", "danger")
        elif not empleado["activo"]:
            flash("Este usuario está inactivo. Habla con el administrador.", "warning")
        else:
            db.cerrar_conexion()  # la próxima consulta usará el usuario MySQL del rol
            session.clear()
            session["id_empleado"] = empleado["id_empleado"]
            session["nombre"] = empleado["nombre"]
            session["rol"] = empleado["rol"]
            destino = request.args.get("siguiente")
            if not destino or not destino.startswith("/") or destino.startswith("//"):
                destino = url_for("panel.inicio")
            return redirect(destino)

    return render_template("login.html")


@bp.route("/logout")
def logout():
    session.clear()
    flash("Sesión cerrada.", "info")
    return redirect(url_for("auth.login"))


def login_requerido(vista):
    @wraps(vista)
    def envoltura(*args, **kwargs):
        if "id_empleado" not in session:
            return redirect(url_for("auth.login", siguiente=request.path))
        return vista(*args, **kwargs)

    return envoltura


def rol_requerido(*roles):
    """Restringe una vista a ciertos roles (la primera barrera; la segunda es MySQL)."""

    def decorador(vista):
        @wraps(vista)
        @login_requerido
        def envoltura(*args, **kwargs):
            if session.get("rol") not in roles:
                flash("Tu rol no tiene acceso a esa sección.", "warning")
                return redirect(url_for("panel.inicio"))
            return vista(*args, **kwargs)

        return envoltura

    return decorador


def registrar_contexto(app):
    @app.context_processor
    def datos_de_sesion():
        rol = session.get("rol")

        def puede(*roles):
            return rol in roles

        alertas = 0
        if rol in (ADMIN, AUXILIAR) and request.endpoint not in (None, "static"):
            try:
                alertas = db.consultar_valor("SELECT COUNT(*) FROM alerta_stock WHERE estado = 'pendiente'")
            except Exception:  # sin conexión: la página mostrará su propio error
                alertas = 0

        return {
            "usuario_actual": session.get("nombre"),
            "rol_actual": rol,
            "nombre_rol": NOMBRES.get(rol, ""),
            "puede": puede,
            "alertas_pendientes": alertas,
        }

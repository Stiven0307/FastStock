"""Formatos para las plantillas, validación de formularios y manejo de errores."""
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

import pymysql
from flask import flash, redirect, render_template, request, url_for


# ---------------------------------------------------------------------
# Validación de formularios
# ---------------------------------------------------------------------
class ErrorValidacion(Exception):
    """Dato inválido en un formulario: se muestra al usuario y se vuelve atrás."""


def texto(nombre, campo, obligatorio=True, maximo=None):
    valor = (request.form.get(nombre) or "").strip()
    if obligatorio and not valor:
        raise ErrorValidacion(f"El campo «{campo}» es obligatorio.")
    if maximo and len(valor) > maximo:
        raise ErrorValidacion(f"El campo «{campo}» admite máximo {maximo} caracteres.")
    return valor or None


def numero(valor, campo, minimo=None, mayor_que=None, entero=False):
    """Convierte un texto del formulario a Decimal (acepta coma decimal)."""
    bruto = (valor or "").strip().replace(",", ".")
    if not bruto:
        raise ErrorValidacion(f"El campo «{campo}» es obligatorio.")
    try:
        n = Decimal(bruto)
    except InvalidOperation:
        raise ErrorValidacion(f"El campo «{campo}» debe ser un número.") from None
    if entero and n != n.to_integral_value():
        raise ErrorValidacion(f"El campo «{campo}» debe ser un número entero.")
    if minimo is not None and n < minimo:
        raise ErrorValidacion(f"El campo «{campo}» no puede ser menor que {minimo}.")
    if mayor_que is not None and n <= mayor_que:
        raise ErrorValidacion(f"El campo «{campo}» debe ser mayor que {mayor_que}.")
    return int(n) if entero else n


def fecha(nombre, por_defecto):
    valor = request.args.get(nombre)
    try:
        return date.fromisoformat(valor) if valor else por_defecto
    except ValueError:
        return por_defecto


# ---------------------------------------------------------------------
# Filtros de Jinja
# ---------------------------------------------------------------------
def _formato_colombiano(numero_texto):
    # "12,650.5" -> "12.650,5"
    return numero_texto.replace(",", "_").replace(".", ",").replace("_", ".")


def pesos(valor):
    if valor is None:
        return "$0"
    return "$" + _formato_colombiano(f"{float(valor):,.0f}")


def cantidad(valor):
    if valor is None:
        return "0"
    texto_num = f"{float(valor):,.3f}".rstrip("0").rstrip(".")
    return _formato_colombiano(texto_num)


def numero_campo(valor):
    """Número para un <input type="number">: sin ceros sobrantes (150.000 -> 150, 22.5000 -> 22.5)."""
    if valor is None:
        return ""
    return f"{float(valor):.4f}".rstrip("0").rstrip(".")


def fecha_hora(valor):
    if isinstance(valor, datetime):
        return valor.strftime("%d/%m/%Y %I:%M %p").replace("AM", "a. m.").replace("PM", "p. m.")
    if isinstance(valor, date):
        return valor.strftime("%d/%m/%Y")
    return valor or ""


def registrar_filtros(app):
    app.add_template_filter(pesos)
    app.add_template_filter(cantidad)
    app.add_template_filter(fecha_hora)
    app.add_template_filter(numero_campo)


# ---------------------------------------------------------------------
# Errores de MySQL traducidos para el usuario
# ---------------------------------------------------------------------
REGLAS_CHECK = {
    "ck_producto_precio": "El precio de venta debe ser mayor que cero.",
    "ck_ingrediente_costo": "El costo no puede ser negativo.",
    "ck_ingrediente_stock": "El stock no puede quedar negativo.",
    "ck_ingrediente_minimo": "El stock mínimo no puede ser negativo.",
    "ck_ri_cantidad": "La cantidad de cada ingrediente de la receta debe ser mayor que cero.",
    "ck_proveedor_correo": "El correo no tiene un formato válido.",
    "ck_empleado_usuario": "El usuario debe tener al menos 3 caracteres.",
    "ck_empleado_cedula": "La cédula debe tener solo números (entre 6 y 12 dígitos).",
    "ck_ingrediente_unidad_entera": "Lo que se mide en «unidad» solo admite cantidades enteras "
                                    "(revisa el stock y el stock mínimo).",
}

# Mensaje según el UNIQUE que se repitió (error 1062)
REGLAS_UNIQUE = {
    "uq_empleado_cedula": "Ya existe un empleado con esa cédula.",
    "uq_empleado_usuario": "Ya existe un empleado con ese usuario.",
    "uq_ingrediente_nombre": "Ya existe un ingrediente con ese nombre.",
    "uq_producto_nombre": "Ya existe un producto con ese nombre.",
    "uq_proveedor_nombre": "Ya existe un proveedor con ese nombre.",
}

ERRORES_CONEXION = {2002, 2003, 2006, 2013}


def mensaje_error(error):
    codigo = error.args[0] if error.args else None
    detalle = error.args[1] if len(error.args) > 1 else str(error)

    if codigo == 1644:  # SIGNAL de un trigger o procedimiento: mensaje de negocio
        return detalle
    if codigo in (1142, 1143, 1370):
        return f"MySQL rechazó la operación porque tu rol no tiene permiso ({detalle})."
    if codigo == 1062:
        for regla, mensaje in REGLAS_UNIQUE.items():
            if regla in detalle:
                return mensaje
        return "Ya existe un registro con ese valor (nombre o usuario repetido)."
    if codigo == 3819:
        regla = re.search(r"'(\w+)'", detalle)
        return REGLAS_CHECK.get(regla.group(1) if regla else "", f"Los datos violan una regla de la base: {detalle}")
    if codigo == 1451:
        return "No se puede eliminar porque el registro está siendo usado."
    if codigo == 1452:
        return "Se hace referencia a un registro que no existe."
    return f"Error de base de datos ({codigo}): {detalle}"


def registrar_errores(app):
    @app.errorhandler(ErrorValidacion)
    def error_validacion(error):
        flash(str(error), "warning")
        return redirect(request.referrer or url_for("panel.inicio"))

    @app.errorhandler(pymysql.MySQLError)
    def error_mysql(error):
        codigo = error.args[0] if error.args else None
        if codigo in ERRORES_CONEXION:
            return render_template(
                "error.html",
                titulo="No hay conexión con la base de datos",
                detalle="Abre Docker Desktop y ejecuta «docker compose up -d» en la carpeta del proyecto.",
            ), 503
        if codigo == 1045:
            return render_template(
                "error.html",
                titulo="MySQL rechazó el usuario de la aplicación",
                detalle="Revisa que las contraseñas del archivo .env coincidan con sql/05_usuarios_permisos.sql.",
            ), 503
        mensaje = mensaje_error(error)
        if request.method == "POST":
            flash(mensaje, "danger")
            return redirect(request.referrer or url_for("panel.inicio"))
        return render_template("error.html", titulo="La base de datos rechazó la consulta", detalle=mensaje), 400

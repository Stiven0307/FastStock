"""Productos del menú (RF-BN2) y sus recetas (RF-BN3)."""
from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from .. import db
from ..auth import rol_requerido
from ..roles import ADMIN, CAJERO
from ..utilidades import ErrorValidacion, numero, texto

bp = Blueprint("productos", __name__, url_prefix="/productos")


@bp.route("/")
@rol_requerido(ADMIN, CAJERO)
def lista():
    if session["rol"] == ADMIN:
        # Costo de producción y margen (RF-BN14, RF-BN15)
        productos = db.consultar(
            """SELECT c.*, p.descripcion, d.unidades_posibles
                 FROM v_costo_producto c
                 JOIN producto p ON p.id_producto = c.id_producto
                 JOIN v_producto_disponibilidad d ON d.id_producto = c.id_producto
                ORDER BY c.nombre"""
        )
    else:
        productos = db.consultar("SELECT * FROM v_producto_disponibilidad ORDER BY nombre")

    recetas = db.consultar(
        """SELECT r.id_producto, i.nombre, i.unidad_medida, ri.cantidad_requerida
             FROM receta r
             JOIN receta_ingrediente ri ON ri.id_receta = r.id_receta
             JOIN inventario_ingrediente i ON i.id_ingrediente = ri.id_ingrediente
            ORDER BY i.nombre"""
    )
    por_producto = {}
    for fila in recetas:
        por_producto.setdefault(fila["id_producto"], []).append(fila)
    return render_template("productos/lista.html", productos=productos, recetas=por_producto)


def _leer_receta():
    ids = request.form.getlist("id_ingrediente")
    cantidades = request.form.getlist("cantidad_requerida")
    renglones = {}
    for id_ing, cant in zip(ids, cantidades):
        if not id_ing and not cant.strip():
            continue  # fila vacía
        if not id_ing:
            raise ErrorValidacion("Selecciona el ingrediente de cada fila de la receta.")
        id_ing = numero(id_ing, "Ingrediente", entero=True)
        if id_ing in renglones:
            raise ErrorValidacion("Un ingrediente aparece dos veces en la receta.")
        renglones[id_ing] = numero(cant, "Cantidad requerida", mayor_que=0)
    if not renglones:
        # Participación total de RECETA en Se_usa_en: una receta vacía no es válida
        raise ErrorValidacion("La receta debe tener al menos un ingrediente.")

    # Lo que se mide en 'unidad' va en números enteros (1 pan, no 0.5 panes).
    # MySQL también lo revisa con el trigger trg_receta_ingrediente_ins.
    marcadores = ", ".join(["%s"] * len(renglones))
    for fila in db.consultar(
        f"SELECT id_ingrediente, nombre FROM inventario_ingrediente "
        f"WHERE unidad_medida = 'unidad' AND id_ingrediente IN ({marcadores})",
        list(renglones),
    ):
        cantidad = renglones[fila["id_ingrediente"]]
        if cantidad != cantidad.to_integral_value():
            raise ErrorValidacion(f"«{fila['nombre']}» se mide en unidades: la cantidad debe ser un número entero.")
    return renglones


def _guardar(id_producto=None):
    nombre = texto("nombre", "Nombre", maximo=80)
    descripcion = texto("descripcion", "Descripción", obligatorio=False, maximo=255)
    precio = numero(request.form.get("precio_venta"), "Precio de venta", mayor_que=0)
    receta = _leer_receta()

    # Producto + receta + ingredientes en UNA transacción: o queda todo o nada
    with db.transaccion() as cur:
        if id_producto is None:
            cur.execute("INSERT INTO producto (nombre, descripcion, precio_venta) VALUES (%s, %s, %s)",
                        (nombre, descripcion, precio))
            id_producto = cur.lastrowid
            cur.execute("INSERT INTO receta (id_producto, nombre, descripcion) VALUES (%s, %s, %s)",
                        (id_producto, f"Receta {nombre}", descripcion))
            id_receta = cur.lastrowid
        else:
            cur.execute("UPDATE producto SET nombre = %s, descripcion = %s, precio_venta = %s "
                        "WHERE id_producto = %s", (nombre, descripcion, precio, id_producto))
            cur.execute("SELECT id_receta FROM receta WHERE id_producto = %s", (id_producto,))
            fila = cur.fetchone()
            if fila:
                id_receta = fila["id_receta"]
                cur.execute("UPDATE receta SET nombre = %s, descripcion = %s WHERE id_receta = %s",
                            (f"Receta {nombre}", descripcion, id_receta))
                cur.execute("DELETE FROM receta_ingrediente WHERE id_receta = %s", (id_receta,))
            else:
                cur.execute("INSERT INTO receta (id_producto, nombre, descripcion) VALUES (%s, %s, %s)",
                            (id_producto, f"Receta {nombre}", descripcion))
                id_receta = cur.lastrowid

        cur.executemany(
            "INSERT INTO receta_ingrediente (id_receta, id_ingrediente, cantidad_requerida) VALUES (%s, %s, %s)",
            [(id_receta, id_ing, cant) for id_ing, cant in receta.items()],
        )
    return nombre


def _ingredientes():
    return db.consultar("SELECT id_ingrediente, nombre, unidad_medida FROM inventario_ingrediente ORDER BY nombre")


@bp.route("/nuevo", methods=["GET", "POST"])
@rol_requerido(ADMIN)
def nuevo():
    if request.method == "POST":
        nombre = _guardar()
        flash(f"Producto «{nombre}» creado con su receta.", "success")
        return redirect(url_for("productos.lista"))
    return render_template("productos/form.html", producto=None, receta=[], ingredientes=_ingredientes())


@bp.route("/<int:id_producto>/editar", methods=["GET", "POST"])
@rol_requerido(ADMIN)
def editar(id_producto):
    producto = db.consultar_uno("SELECT * FROM producto WHERE id_producto = %s", (id_producto,))
    if producto is None:
        flash("Ese producto no existe.", "warning")
        return redirect(url_for("productos.lista"))

    if request.method == "POST":
        nombre = _guardar(id_producto)
        flash(f"Producto «{nombre}» actualizado.", "success")
        return redirect(url_for("productos.lista"))

    receta = db.consultar(
        """SELECT ri.id_ingrediente, ri.cantidad_requerida
             FROM receta r JOIN receta_ingrediente ri ON ri.id_receta = r.id_receta
            WHERE r.id_producto = %s""",
        (id_producto,),
    )
    return render_template("productos/form.html", producto=producto, receta=receta, ingredientes=_ingredientes())


@bp.route("/<int:id_producto>/eliminar-receta", methods=["POST"])
@rol_requerido(ADMIN)
def eliminar_receta(id_producto):
    # Se borra el producto completo de la base de datos. Las llaves foráneas hacen el resto:
    #   receta y receta_ingrediente -> ON DELETE CASCADE (se borran con él)
    #   detalle_venta               -> ON DELETE SET NULL (las ventas se conservan
    #                                  y lo muestran como "(producto eliminado)")
    producto = db.consultar_uno("SELECT nombre FROM producto WHERE id_producto = %s", (id_producto,))
    if producto is None:
        flash("Ese producto no existe.", "warning")
        return redirect(url_for("productos.lista"))
    db.ejecutar("DELETE FROM producto WHERE id_producto = %s", (id_producto,))
    flash(f"Receta de «{producto['nombre']}» eliminada definitivamente. "
          "Las ventas anteriores se conservan en el historial.", "success")
    return redirect(url_for("productos.lista"))

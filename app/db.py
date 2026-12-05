"""Acceso a MySQL.

La app se conecta con un usuario de MySQL distinto según el rol de quien
inició sesión (RNF-BN5). Así, aunque la app tuviera un error, el motor
sigue impidiendo que un cajero cambie precios o un auxiliar registre ventas.
"""
import json

import pymysql
from flask import current_app, g, session

from .roles import ADMIN, AUXILIAR, CAJERO

# rol de la sesión -> (usuario MySQL, clave de configuración con su contraseña)
USUARIOS_BD = {
    None: ("fs_login", "DB_PASS_LOGIN"),  # antes de iniciar sesión
    ADMIN: ("fs_admin", "DB_PASS_ADMIN"),
    CAJERO: ("fs_cajero", "DB_PASS_CAJERO"),
    AUXILIAR: ("fs_auxiliar", "DB_PASS_AUXILIAR"),
}


def obtener_conexion():
    """Una conexión por petición, con el usuario MySQL del rol actual."""
    if "db" not in g:
        usuario, clave = USUARIOS_BD[session.get("rol")]
        cfg = current_app.config
        g.db = pymysql.connect(
            host=cfg["DB_HOST"],
            port=cfg["DB_PORT"],
            user=usuario,
            password=cfg[clave],
            database=cfg["DB_NAME"],
            charset="utf8mb4",
            cursorclass=pymysql.cursors.DictCursor,
            autocommit=True,  # las transacciones las abren los procedimientos
        )
    return g.db


def cerrar_conexion(_error=None):
    conexion = g.pop("db", None)
    if conexion is not None:
        conexion.close()


def consultar(sql, parametros=None):
    """SELECT que devuelve una lista de diccionarios."""
    with obtener_conexion().cursor() as cur:
        cur.execute(sql, parametros)
        return cur.fetchall()


def consultar_uno(sql, parametros=None):
    with obtener_conexion().cursor() as cur:
        cur.execute(sql, parametros)
        return cur.fetchone()


def consultar_valor(sql, parametros=None):
    fila = consultar_uno(sql, parametros)
    return next(iter(fila.values())) if fila else None


def ejecutar(sql, parametros=None):
    """INSERT/UPDATE/DELETE. Devuelve el id generado (si lo hay)."""
    with obtener_conexion().cursor() as cur:
        cur.execute(sql, parametros)
        return cur.lastrowid


def llamar(procedimiento, *argumentos):
    """CALL a un procedimiento almacenado; devuelve la primera fila que retorne.

    Las listas y diccionarios se envían como JSON (renglones de ventas y compras).
    """
    valores = [json.dumps(a, default=float) if isinstance(a, (list, dict)) else a
               for a in argumentos]
    marcadores = ", ".join(["%s"] * len(valores))
    with obtener_conexion().cursor() as cur:
        cur.execute(f"CALL {procedimiento}({marcadores})", valores)
        fila = cur.fetchone()
        while cur.nextset():  # consumir el resto de resultados del CALL
            pass
        return fila


class transaccion:
    """Bloque transaccional desde Python: COMMIT si todo sale bien, ROLLBACK si no.

        with transaccion() as cur:
            cur.execute(...)
            cur.execute(...)
    """

    def __enter__(self):
        self.conexion = obtener_conexion()
        self.conexion.begin()
        self.cursor = self.conexion.cursor()
        return self.cursor

    def __exit__(self, tipo, valor, traza):
        self.cursor.close()
        if tipo is None:
            self.conexion.commit()
        else:
            self.conexion.rollback()
        return False  # la excepción sigue su curso

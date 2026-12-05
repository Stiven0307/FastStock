"""FastStock: aplicación web local para el control de ventas e inventario."""
from flask import Flask

from . import db
from .auth import registrar_contexto
from .config import Config
from .utilidades import registrar_errores, registrar_filtros


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    app.teardown_appcontext(db.cerrar_conexion)

    from .auth import bp as auth_bp
    from .rutas.alertas import bp as alertas_bp
    from .rutas.compras import bp as compras_bp
    from .rutas.empleados import bp as empleados_bp
    from .rutas.inventario import bp as inventario_bp
    from .rutas.panel import bp as panel_bp
    from .rutas.productos import bp as productos_bp
    from .rutas.reportes import bp as reportes_bp
    from .rutas.ventas import bp as ventas_bp

    for blueprint in (auth_bp, panel_bp, ventas_bp, inventario_bp, productos_bp,
                      compras_bp, alertas_bp, reportes_bp, empleados_bp):
        app.register_blueprint(blueprint)

    registrar_filtros(app)
    registrar_errores(app)
    registrar_contexto(app)
    return app

"""Genera el hash de una contraseña para insertarlo a mano en la tabla empleado.

Uso:  python scripts/generar_hash.py
"""
from getpass import getpass

from werkzeug.security import generate_password_hash

clave = getpass("Contraseña: ")
print(generate_password_hash(clave))

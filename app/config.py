"""Configuración leída del archivo .env (ver .env.example)."""
import os

from dotenv import load_dotenv

load_dotenv()


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "clave-de-desarrollo")

    DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
    DB_PORT = int(os.getenv("DB_PORT", "3307"))
    DB_NAME = os.getenv("DB_NAME", "faststock")

    # Una contraseña por cada usuario de MySQL (uno por rol)
    DB_PASS_LOGIN = os.getenv("DB_PASS_LOGIN", "")
    DB_PASS_ADMIN = os.getenv("DB_PASS_ADMIN", "")
    DB_PASS_CAJERO = os.getenv("DB_PASS_CAJERO", "")
    DB_PASS_AUXILIAR = os.getenv("DB_PASS_AUXILIAR", "")

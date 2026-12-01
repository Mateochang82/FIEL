"""Configuración de la aplicación: variables de entorno y nombre del producto.

El nombre del producto vive en UN solo lugar: app/marca.json. De ahí lo toman la API,
la página web y los generadores de documentos.
"""
import json
import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent          # carpeta app/ (en el contenedor: /app)
WEB = RAIZ / "web"                                      # página web estática

MARCA = json.loads((RAIZ / "marca.json").read_text(encoding="utf-8"))

# Conexión a la base. El host es «db»: el nombre del servicio en docker-compose.yml,
# que la red interna de Docker resuelve al contenedor de PostgreSQL.
BD = {
    "host": os.getenv("DB_HOST", "db"),
    "port": os.getenv("DB_PORT", "5432"),
    "dbname": os.getenv("DB_NAME", "creditos"),
    "user": os.getenv("DB_USER", "creditos_api"),       # rol con permisos mínimos (sql/07_roles.sql)
    "password": os.getenv("DB_PASSWORD", ""),
}

COOKIE_SESION = "sesion"                                 # cookie HttpOnly con el token (para el navegador)
COOKIE_SEGURA = os.getenv("COOKIE_SEGURA", "0") == "1"   # «1» cuando se sirve por HTTPS

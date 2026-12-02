# Contenedor «db» para la nube (Railway).
#
# En local, docker-compose.yml monta la carpeta sql/ dentro de la imagen oficial de PostgreSQL.
# En Railway no se pueden montar carpetas del repositorio, así que los mismos scripts se copian
# dentro de la imagen. Es la misma imagen oficial y la misma versión; no cambia nada más.
#
# Se construye desde la raíz del repositorio (ver despliegue/railway/README.md).
FROM postgres:16.6-alpine

# Scripts de inicialización: corren una sola vez, cuando el volumen está vacío.
COPY sql/ /docker-entrypoint-initdb.d/

# Inventario de la base, para ejecutarlo con: psql -f /scripts/objetos.sql
COPY scripts/objetos.sql /scripts/objetos.sql

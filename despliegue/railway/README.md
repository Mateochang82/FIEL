# Fiel en la nube (Railway)

Copia publicada para practicar: **https://app-production-2c8dc5fc.up.railway.app**

Es el mismo sistema que corre en local, con los mismos dos contenedores, pero en Railway. Tiene su propia base de datos, con los datos iniciales. Lo que se haga ahí no cambia la base de ningún computador, ni al revés.

## Qué hay publicado

| Servicio | De dónde sale | Qué expone |
|----------|---------------|------------|
| `db` | `despliegue/railway/db.Dockerfile`: la imagen oficial `postgres:16.6-alpine` con los scripts de `sql/` adentro | Nada hacia internet. Solo la red privada del proyecto. Sus datos están en un volumen de Railway |
| `app` | `app/Dockerfile`, el mismo de local | La dirección pública, por HTTPS, hacia el puerto 8000 |

La única diferencia con local es cómo llegan los scripts a la base. En local, `docker-compose.yml` monta la carpeta `sql/`. Railway no monta carpetas del repositorio, así que `db.Dockerfile` los copia dentro de la imagen. Los scripts son los mismos y corren una sola vez, cuando el volumen está vacío.

## Seguridad de la copia publicada

- La base no tiene dirección pública ni proxy TCP: solo `app` puede llegar a ella, por la red privada (`db.railway.internal`).
- Las claves de PostgreSQL (la del dueño y la del rol de la API) se generaron al azar y están solo en las variables del servicio en Railway. No están en el repositorio ni son las de demostración de `docker-compose.yml`.
- La cookie de sesión viaja con `Secure` (variable `COOKIE_SEGURA=1`), además de `HttpOnly` y `SameSite=Strict`.
- **Los usuarios de la plataforma son los de demostración** (`sql/usuarios_demo.csv`), y ese archivo está en el repositorio. Cualquiera que tenga la dirección y el repositorio puede entrar, incluso como administrador, y cambiar los datos de práctica. Todos los datos son ficticios. Si eso no conviene, un administrador puede cambiar las claves en la pantalla **Usuarios** de la copia publicada.

## Cómo se publicó

Con la herramienta de línea de comandos de Railway, ya con la sesión iniciada (`railway login`). En Git Bash hay que anteponer `MSYS_NO_PATHCONV=1` a los comandos que llevan rutas que empiezan por `/`.

```bash
# 1. Proyecto nuevo, enlazado a esta carpeta
railway init --name fiel

# 2. Servicio db: variables, volumen y despliegue desde la raíz del repositorio
railway add --service db \
  --variables "POSTGRES_DB=creditos" --variables "POSTGRES_USER=creditos_owner" \
  --variables "API_DB_USER=creditos_api" \
  --variables "POSTGRES_INITDB_ARGS=--encoding=UTF8 --locale-provider=icu --icu-locale=es-CO" \
  --variables "TZ=America/Bogota" --variables "PGTZ=America/Bogota" \
  --variables "PGDATA=/var/lib/postgresql/data/pgdata" \
  --variables "RAILWAY_DOCKERFILE_PATH=despliegue/railway/db.Dockerfile"
python -c "import secrets,sys; sys.stdout.write(secrets.token_urlsafe(30))" | railway variable set POSTGRES_PASSWORD --stdin --service db --skip-deploys
python -c "import secrets,sys; sys.stdout.write(secrets.token_urlsafe(30))" | railway variable set API_DB_PASSWORD --stdin --service db --skip-deploys
railway service link db
railway volume add --mount-path /var/lib/postgresql/data
railway up --service db --ci

# 3. Servicio app: se conecta a db por la red privada con el rol de permisos mínimos
railway add --service app \
  --variables 'DB_HOST=${{db.RAILWAY_PRIVATE_DOMAIN}}' --variables "DB_PORT=5432" --variables "DB_NAME=creditos" \
  --variables "DB_USER=creditos_api" --variables 'DB_PASSWORD=${{db.API_DB_PASSWORD}}' \
  --variables "TZ=America/Bogota" --variables "COOKIE_SEGURA=1" --variables "PORT=8000"
railway up app --path-as-root --service app --ci

# 4. Dirección pública, solo para app
railway domain --service app --port 8000
```

`PGDATA` apunta a una subcarpeta del volumen porque el volumen recién creado no está vacío y PostgreSQL exige una carpeta vacía para inicializarse.

## Cómo actualizarla después de un cambio

```bash
railway up app --path-as-root --service app --ci      # cambios en app/ (API o página web)
```

Los cambios en `sql/` no se aplican a una base que ya existe, igual que en local: los scripts solo corren con el volumen vacío.

## Cómo volver a los datos iniciales

Borra todo lo que se haya guardado en la copia publicada.

```bash
railway volume list                                   # ver el nombre del volumen de db
railway volume delete --volume db-volume
railway service link db
railway volume add --mount-path /var/lib/postgresql/data
railway up --service db --ci
railway service restart --service app
```

## Cómo apagarla o quitarla

- Quitar el último despliegue de un servicio: `railway down --service app`.
- Borrar todo el proyecto `fiel`: desde el panel de Railway (Settings del proyecto) o con `railway delete`.

Railway cobra por uso. El gasto del espacio de trabajo se ve con `railway usage`.

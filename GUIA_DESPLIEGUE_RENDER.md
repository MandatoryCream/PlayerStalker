# Guia paso a paso: publicar PlayerStalker en Render

Esta guia prepara el codigo para GitHub y despliega PlayerStalker como un servicio Django con PostgreSQL. El usuario crea y publica el repositorio y configura los secretos en los paneles de GitHub/Render; nunca los pegues en el codigo ni en este chat.

## 1. Revisar la carpeta que se publicara

La raiz Django esta en la carpeta `playerstalker/` del workspace: contiene `manage.py`, `requirements.txt`, `build.sh` y el paquete `playerstalker/`. El entorno virtual del workspace no se debe subir.

Antes de publicar:

1. Confirma que el `.gitignore` de la raiz excluye `venv/`, `playerstalker/.env`, `playerstalker/db.sqlite3` y `playerstalker/staticfiles/`.
2. Copia `playerstalker/.env.example` a `.env` solo para desarrollo local y no agregues `.env` al repositorio.
3. Ejecuta las comprobaciones locales:

   ```powershell
   cd playerstalker
   python manage.py check
   python manage.py test profiles.tests
   python manage.py spectacular --validate
   ```

4. Confirma que no hay claves privadas dentro de archivos versionados. La `SECRET_KEY` que estaba escrita en la configuracion antigua ya no esta en el codigo; si fue compartida/publicada, genera otra.

## 2. Subir el proyecto a GitHub

Desde la carpeta del workspace (la que contiene `playerstalker/`):

```powershell
git init
git add .
git status
git commit -m "Preparar API PlayerStalker para Render"
git branch -M main
git remote add origin https://github.com/USUARIO/REPOSITORIO.git
git push -u origin main
```

Reemplaza la URL por el repositorio propio. Si Git ya esta inicializado, omite `git init`; si ya existe un remoto, revisa `git remote -v` y no lo agregues otra vez. Antes del commit, revisa `git status` para comprobar que no aparecen `.env`, `venv/` ni `db.sqlite3`.

## 3. Crear PostgreSQL en Render

1. Inicia sesion en Render y crea una base **PostgreSQL**.
2. Escoge una region y conserva esa misma region para el servicio web.
3. Cuando la base este lista, copia su **Internal Database URL** desde el panel de la base. No uses una URL local ni publiques la cadena de conexion.
4. Mantén la base activa mientras el servicio dependa de ella; consulta el plan/ciclo de vida indicado por Render para conocer las condiciones de persistencia aplicables.

La aplicacion corre migraciones durante el build mediante `build.sh`; no hace falta crear tablas manualmente.

## 4. Crear el servicio web

1. En Render, elige crear un **Web Service** desde el repositorio GitHub publicado.
2. Selecciona la rama `main`.
3. Configura el **Root Directory** como `playerstalker` (directorio que contiene `manage.py`). Si publicaste solamente el contenido de esa carpeta en la raiz del repositorio, deja este valor vacio.
4. Selecciona el entorno nativo de Python.
5. Configura:

   - **Build Command:** `bash build.sh`
   - **Start Command:** `python -m gunicorn playerstalker.wsgi:application --bind 0.0.0.0:$PORT`
   - **Health Check Path:** `/health/`

6. Selecciona un plan/region apropiado para tu cuenta y la base de datos. El plan gratuito y sus condiciones pueden cambiar; verifica las opciones actuales en Render antes de crear recursos.

## 5. Configurar variables de entorno

En la seccion **Environment** del Web Service, agrega estos valores:

| Variable | Valor |
|---|---|
| `PYTHON_VERSION` | Una version completa soportada por Render, por ejemplo `3.14.10` (confirma la version vigente en la documentacion de Render) |
| `DEBUG` | `False` |
| `SECRET_KEY` | Secreto nuevo, largo y aleatorio |
| `ALLOWED_HOSTS` | Host asignado por Render, sin `https://`, por ejemplo `playerstalker.onrender.com` |
| `DATABASE_URL` | Internal Database URL de PostgreSQL creado en el paso anterior |
| `STEAM_API_KEY` | Clave valida de Steam Web API |
| `PLAYERDB_TIMEOUT` | `5` |
| `STEAM_API_TIMEOUT` | `5` |
| `CACHE_TTL_SECONDS` | `600` |

Genera una `SECRET_KEY` fuera del repositorio (por ejemplo, con el comando Django en un entorno local) y copiala directamente en el panel de Render. No la reutilices ni la incluyas en un commit. La API puede arrancar sin `STEAM_API_KEY`, pero respondera `502` al pedir detalles de Steam hasta que configures una clave valida.

Render documenta la variable `PYTHON_VERSION` como una version completamente especificada. El ejemplo de arriba corresponde a la version que Render indicaba como predeterminada a fines de 2026; si no estuviera disponible al crear el servicio, usa una version Python 3.11+ que Render ofrezca y sea compatible con Django 5.2.

## 6. Desplegar y comprobar

1. Crea el servicio y revisa **Events/Logs**. El build debe instalar dependencias, ejecutar `collectstatic` y aplicar migraciones sin errores.
2. Espera el estado **Live** y abre:

   - `https://TU-HOST.onrender.com/health/` — debe devolver `{"status":"ok"}`.
   - `https://TU-HOST.onrender.com/api/docs/` — Swagger UI.
   - `https://TU-HOST.onrender.com/api/schema/` — esquema OpenAPI.
3. Desde Swagger o un cliente HTTP, prueba:
   - `GET /api/steam/profile/{vanity-o-steam64}/` para la resolucion PlayerDB.
   - `GET /api/steam/profile/{steam64id}/details/` para las consultas de Steam.
   - `POST /api/auth/register/`, `POST /api/token/` y luego `GET/POST /api/saved-profiles/` con `Authorization: Bearer <access>`.
4. Comparte la URL publica para revisar el despliegue. No compartas valores de `SECRET_KEY`, `DATABASE_URL` o `STEAM_API_KEY`.

## 7. Diagnostico rapido

| Sintoma | Que comprobar |
|---|---|
| Build no encuentra `manage.py` o `requirements.txt` | El **Root Directory** debe ser `playerstalker` cuando el repo contiene la carpeta anidada |
| Build falla al instalar paquetes | Verifica que `requirements.txt` esta en el root directory y que la version Python elegida es compatible |
| Error de `SECRET_KEY` al arrancar | Define `SECRET_KEY` en Environment y comprueba `DEBUG=False` |
| `DisallowedHost` | `ALLOWED_HOSTS` debe contener exactamente el hostname del servicio, sin protocolo ni ruta |
| Error conectando PostgreSQL | Usa la Internal Database URL y confirma que la base y el servicio estan en la misma region |
| Error estatico/Swagger tras despliegue | Revisa que `collectstatic` termino en el build y que WhiteNoise sigue en el middleware |
| `502` al pedir detalles Steam | Configura una `STEAM_API_KEY` valida; errores de cuota/Valve tambien se reportan como fallo externo |
| `504` al consultar PlayerDB o Steam | Revisa disponibilidad del proveedor y vuelve a intentar; los timeouts por defecto son 5 s |
| El servicio duerme o reinicia y cachea de nuevo | LocMemCache es temporal y por proceso; una cache vacia despues de reiniciar es esperada |

## Referencias oficiales

- [Render: Deploy a Django App](https://render.com/docs/deploy-django)
- [Render: Setting Your Python Version](https://render.com/docs/python-version)
- [Django: deployment checklist](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/)

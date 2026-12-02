# PlayerStalker

Aplicacion web y API REST para buscar perfiles de Steam y consultar sus estadisticas bajo demanda. La interfaz usa Django Templates, CSS responsive y JavaScript nativo; no requiere un framework frontend adicional.

[Visita la demostración en Render haciendo click aquí](https://playerstalker.onrender.com)

## Funcionalidades

- Busqueda por URL de Steam, vanity name, SteamID2, SteamID3 o SteamID64.
- Perfil basico resuelto mediante PlayerDB.
- Estadisticas de juegos, actividad, nivel y sanciones consultadas en paralelo a Steam Web API solo al solicitarlas.
- Interfaz oscura con acentos verdes, adaptable a movil y escritorio.
- Registro y autenticacion JWT; perfiles guardados protegidos con Django Guardian mediante la API.
- Cache temporal de respuestas exitosas y manejo de bibliotecas de juegos privadas.

## Requisitos

- Python 3.11 o superior.
- Dependencias instaladas desde `requirements.txt`.
- Una `STEAM_API_KEY` para consultar estadisticas detalladas. La busqueda basica con PlayerDB no necesita esa clave.

## Desarrollo local

Ejecuta estos comandos desde la carpeta que contiene este README y `manage.py`:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Si tu instalacion de Python usa otra version compatible, reemplaza `3.14` en el primer comando.

Edita `.env` y configura un `SECRET_KEY` local. Para cargar estadisticas avanzadas, agrega tu `STEAM_API_KEY`. No subas `.env` al repositorio ni incluyas credenciales reales en `.env.example`.

```powershell
python manage.py migrate
python manage.py runserver
```

Abre la interfaz local en <http://127.0.0.1:8000/> o visita la [versión desplegada en Render](https://playerstalker.onrender.com/). La base local usa SQLite; para Render, configura PostgreSQL mediante `DATABASE_URL`.

## API

| Metodo y ruta | Funcion |
|---|---|
| `GET /api/steam/profile/{query}/` | Resuelve y devuelve el perfil basico |
| `GET /api/steam/profile/{steam64id}/details/` | Carga estadisticas detalladas bajo demanda |
| `POST /api/auth/register/` | Registra un usuario |
| `POST /api/token/` | Obtiene tokens access y refresh |
| `POST /api/token/refresh/` | Renueva el token access |
| `GET, POST /api/saved-profiles/` | Lista o guarda perfiles propios; requiere JWT |
| `GET, DELETE /api/saved-profiles/{id}/` | Consulta o elimina un perfil guardado propio; requiere JWT |

La busqueda y los detalles de Steam son publicos. Para los perfiles guardados, envia `Authorization: Bearer <access>`. La interfaz web actual cubre busqueda y estadisticas; la gestion de cuentas y perfiles guardados se realiza por los endpoints de la API.

- Swagger: <http://127.0.0.1:8000/api/docs/>
- OpenAPI: <http://127.0.0.1:8000/api/schema/>
- Health check: <http://127.0.0.1:8000/health/>

## Pruebas y comprobaciones

```powershell
python manage.py check
python manage.py test profiles.tests
python manage.py spectacular --validate
```

Las pruebas mockean las llamadas externas y no necesitan una API key real.

## Despliegue y documentacion

- [Contexto maestro: arquitectura, estructura y uso](contexto_maestro.md)
- [Guia paso a paso para desplegar en Render](GUIA_DESPLIEGUE_RENDER.md)

Render utiliza `build.sh` para instalar dependencias, recopilar archivos estaticos y aplicar migraciones. Configura los secretos directamente en las variables de entorno del servicio.

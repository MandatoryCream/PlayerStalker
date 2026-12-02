# PlayerStalker — contexto maestro

## Proposito

PlayerStalker es una API REST para resolver identificadores de Steam y mostrar informacion del perfil en dos fases. La primera consulta PlayerDB y no consume la Steam Web API. La segunda consulta a Steam solo cuando el cliente pide los detalles.

El proyecto usa Django 5.2, Django REST Framework, Simple JWT y Django Guardian. PlayerDB y Steam se consultan en tiempo real; los resultados exitosos se guardan temporalmente en cache y no se persisten en modelos.

## Estructura

```text
proyectoPlayerStalker/
|-- .gitignore
|-- README.md
|-- venv/                         # Entorno local; no se publica
`-- playerstalker/                # Raiz Django y raiz de servicio en Render
    |-- manage.py
    |-- requirements.txt
    |-- .env.example
    |-- build.sh
    |-- contexto_maestro.md
    |-- GUIA_DESPLIEGUE_RENDER.md
    |-- db.sqlite3                 # Base local; ignorada por Git
    |-- playerstalker/
    |   |-- settings.py            # Entorno, DRF, JWT, Guardian, cache y base de datos
    |   |-- urls.py                # Prefijo API, schema, Swagger y health check
    |   |-- wsgi.py
    |   `-- asgi.py
    |-- profiles/
    |   |-- models.py              # Perfil Steam guardado por usuario
    |   |-- serializers.py         # Entrada y salida JSON
    |   |-- views.py               # Endpoints y cache
    |   |-- urls.py                # Rutas API
    |   |-- templates/
    |   |   `-- profiles/
    |   |       `-- index.html     # Interfaz web en /
    |   |-- static/
    |   |   `-- profiles/
    |   |       |-- css/app.css    # Tema responsive verde oscuro
    |   |       `-- js/app.js      # Busqueda y render de respuestas API
    |   |-- exceptions.py          # Errores HTTP estandarizados
    |   |-- services/
    |   |   |-- playerdb.py        # Normalizacion y resolucion de identidad
    |   |   `-- steam_api.py       # Consultas concurrentes de Valve
    |   |-- migrations/
    |   `-- tests/
    `-- proyects/                  # CRUD anterior, desactivado; no esta en INSTALLED_APPS
```

La raiz del repositorio contiene `.gitignore` y `README.md`; la raiz Django y de Render es `playerstalker/`.

## Arquitectura y flujo

### Fase 1: perfil basico

`GET /api/steam/profile/{query}/` normaliza la entrada recibida (URL Steam, vanity name, SteamID2, SteamID3 o SteamID64) y llama a PlayerDB. El servicio agrega la cabecera `User-Agent: PlayerStalker/1.0`, aplica timeout y transforma la respuesta al formato publico del API. Steam2/Steam3 se derivan de SteamID64 si PlayerDB no los incluye. La visibilidad o fecha de creacion quedan como `null` si la fuente no aporta esos datos.

Se cachea el perfil por SteamID64 (`steam_profile_{id}`) y un alias temporal para resolver consultas repetidas del mismo vanity name/URL (`steam_query_{hash}`). Asi la consulta basica puede responder sin volver a PlayerDB tras una resolucion exitosa.

### Fase 2: detalles bajo demanda

`GET /api/steam/profile/{steam64id}/details/` valida 17 digitos y usa `ThreadPoolExecutor` para hacer en paralelo cuatro consultas de Steam Web API:

1. `IPlayerService/GetOwnedGames`
2. `IPlayerService/GetRecentlyPlayedGames`
3. `ISteamUser/GetPlayerBans`
4. `IPlayerService/GetSteamLevel`

Cada peticion tiene timeout configurado (5 segundos por defecto). Se convierten minutos a horas y se construyen URLs de iconos cuando Steam entrega su hash.

Cuando `GetOwnedGames` devuelve `response` vacio o sin `games` ni `game_count`, el resultado incluye `games_private: true`, cero juegos/horas y listas vacias. No se interpreta la ausencia de biblioteca como un error de clave inexistente.

Los detalles se cachean con `steam_details_{steam64id}` durante 10 minutos por defecto. Los fallos externos no se cachean. `LocMemCache` es local al proceso y no se comparte entre instancias; Redis queda fuera del alcance inicial.

### Interfaz web

`GET /` entrega `profiles/templates/profiles/index.html`. Sus estilos y logica se sirven desde `profiles/static/profiles/css/app.css` y `profiles/static/profiles/js/app.js`; Django usa archivos estaticos sin hash en desarrollo y WhiteNoise/manifest despues de ejecutar `collectstatic` en produccion.

La interfaz usa HTML semantico, CSS responsive y JavaScript nativo, sin framework de frontend ni dependencias adicionales. Su tema oscuro con acentos verdes es propio de PlayerStalker y no replica assets ni composicion de Steam. Incluye soporte de teclado, foco visible, mensajes accesibles, animaciones sutiles y respeto a `prefers-reduced-motion`.

El formulario llama al endpoint basico y presenta nombre, avatar, identificadores, visibilidad y URL de Steam. El panel de estadisticas permanece sin solicitar hasta que se pulsa **Cargar estadísticas**; entonces consume el endpoint de detalles existente en el mismo origen. Los datos de respuesta se escriben como texto en el DOM, y nunca se envia la clave de Steam al navegador.

## Endpoints

| Metodo y ruta | Acceso | Funcion |
|---|---|---|
| `GET /` | Publico | Interfaz web de busqueda y exploracion |
| `GET /api/steam/profile/{query}/` | Publico | Resuelve una entrada y devuelve el perfil basico |
| `GET /api/steam/profile/{steam64id}/details/` | Publico | Devuelve estadisticas; llama a Steam solo bajo demanda |
| `POST /api/auth/register/` | Publico | Crea una cuenta con username y password |
| `POST /api/token/` | Publico | Devuelve access y refresh JWT |
| `POST /api/token/refresh/` | Publico | Renueva un access token |
| `GET /api/saved-profiles/` | JWT | Lista perfiles guardados propios |
| `POST /api/saved-profiles/` | JWT | Guarda un SteamID64 en la cuenta propia |
| `GET /api/saved-profiles/{id}/` | JWT y permiso del objeto | Recupera un perfil guardado propio |
| `DELETE /api/saved-profiles/{id}/` | JWT y permiso del objeto | Elimina un perfil guardado propio |
| `GET /api/docs/` | Publico | Swagger UI |
| `GET /api/schema/` | Publico | Esquema OpenAPI |
| `GET /health/` | Publico | Health check sencillo para Render |

El CRUD de perfiles guardados es intencionalmente limitado a listar, crear, consultar y eliminar; no permite cambiar el propietario ni actualizar el SteamID64. Django Guardian concede permisos de objeto al usuario que crea cada registro. Las busquedas Steam siguen siendo publicas.

### Ejemplos

Perfil basico:

```http
GET /api/steam/profile/gabelogannewell/
GET /api/steam/profile/76561197960287930/
GET /api/steam/profile/STEAM_0:0:11101/
```

Detalles:

```http
GET /api/steam/profile/76561197960287930/details/
```

Crear cuenta:

```http
POST /api/auth/register/
Content-Type: application/json

{"username": "demo", "password": "un-password-fuerte"}
```

Obtener JWT:

```http
POST /api/token/
Content-Type: application/json

{"username": "demo", "password": "un-password-fuerte"}
```

Para `/api/saved-profiles/`, enviar `Authorization: Bearer <access>` y un cuerpo JSON como `{"steam64id":"76561197960287930"}`.

## Errores

Los errores siguen esta forma:

```json
{
  "error": {
    "code": "profile_not_found",
    "message": "No se encontro el perfil de Steam solicitado."
  }
}
```

- `400`: entrada/SteamID64 invalido o validacion de datos.
- `401`/`403`: autenticacion ausente o permiso insuficiente.
- `404`: PlayerDB no encontro al usuario o el recurso guardado no es visible para esa cuenta.
- `502`: error HTTP, autenticacion o respuesta no valida de un servicio externo.
- `504`: timeout de PlayerDB o Steam.

La API key de Steam nunca se devuelve al cliente.

## Ejecucion local

Desde PowerShell, en la carpeta `playerstalker/`:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edita `.env`, coloca un `SECRET_KEY` propio y configura `STEAM_API_KEY` para probar detalles. SQLite se usa automaticamente cuando `DATABASE_URL` no esta definida. A continuacion:

```powershell
python manage.py migrate
python manage.py runserver
```

Abre `http://127.0.0.1:8000/` para la interfaz o `http://127.0.0.1:8000/api/docs/` para Swagger. La busqueda web necesita acceso a PlayerDB; el detalle requiere una Steam API key valida en `.env`. Registro, autenticacion y operaciones con perfiles guardados no necesitan una Steam API key.

Validaciones automaticas:

```powershell
python manage.py check
python manage.py test profiles.tests
python manage.py spectacular --validate
```

Las pruebas mockean las peticiones externas, por lo que no requieren credenciales reales ni acceso de red.

## Configuracion

| Variable | Uso |
|---|---|
| `SECRET_KEY` | Secreto Django; obligatorio en produccion |
| `DEBUG` | `True` local y `False` en Render |
| `ALLOWED_HOSTS` | Lista separada por comas de hosts permitidos |
| `STEAM_API_KEY` | Clave de Steam Web API; solo se necesita para detalles |
| `DATABASE_URL` | URL PostgreSQL en Render; omitida usa SQLite local |
| `PLAYERDB_TIMEOUT` | Timeout PlayerDB en segundos (5 por defecto) |
| `STEAM_API_TIMEOUT` | Timeout por peticion Steam en segundos (5 por defecto) |
| `CACHE_TTL_SECONDS` | TTL de respuestas exitosas en segundos (600 por defecto) |

`.env` no se versiona. En produccion, configurar valores sensibles directamente en el panel de Render.

## Seguridad y limites conocidos

- Los endpoints de busqueda y detalle son publicos; considerar throttling y/o autenticacion adicional antes de una exposicion de alto trafico.
- El frontend solo consume la API del mismo origen y no conoce ninguna clave externa; los textos de PlayerDB/Steam se agregan al DOM mediante `textContent`.
- `.env.example` solo debe contener nombres de variables y placeholders. Mantener las credenciales locales en `.env`, que esta excluido de Git.
- El cache local protege llamadas repetidas dentro de un mismo proceso, pero se vacia al reiniciar y no se comparte entre workers.
- Una biblioteca privada de juegos no impide devolver nivel, sanciones o actividad reciente si Steam publica esos datos.
- `proyects/` conserva el codigo CRUD anterior, pero no se carga como aplicacion ni tiene rutas activas.
- Si la `SECRET_KEY` anterior fue publicada o compartida, reemplazarla; el codigo actual ya la lee desde entorno.

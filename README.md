# PlayerStalker

API REST con Django REST Framework para resolver perfiles de Steam y consultar estadisticas detalladas bajo demanda.

El proyecto Django esta dentro de `playerstalker/`. Para ejecutarlo localmente, instalar dependencias y lanzar comandos de Django, primero entra en esa carpeta.

## Inicio rapido

```powershell
cd playerstalker
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python manage.py migrate
python manage.py runserver
```

Configura un `SECRET_KEY` local y `STEAM_API_KEY` en `.env` antes de usar las funciones correspondientes. No subas ese archivo al repositorio.

- Documentacion interactiva: `/api/docs/`
- Guia de endpoints y arquitectura: [contexto_maestro.md](playerstalker/contexto_maestro.md)
- Guia de despliegue: [GUIA_DESPLIEGUE_RENDER.md](playerstalker/GUIA_DESPLIEGUE_RENDER.md)

La carpeta `proyects/` conserva el CRUD anterior, pero ya no esta instalado ni expone rutas en la API activa.

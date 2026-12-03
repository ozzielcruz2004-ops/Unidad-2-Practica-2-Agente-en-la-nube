# Unidad 2 Práctica 2: Agente en la nube

Agente de soporte al cliente automatizado en **GitHub Actions**. Lee periódicamente las quejas y sugerencias registradas mediante **Google Forms** en **Google Sheets**, las clasifica (`Ventas`, `Soporte Técnico` o `Logística`) y detecta su sentimiento (`Positivo`, `Negativo` o `Neutro`) usando **Gemini AI**, y actualiza la hoja de cálculo sin necesidad de mantener la computadora encendida.

## Flujo en la nube

```text
GitHub Actions (cron cada 30 min / manual)
        │
        ▼
agente_soporte.py --una-vez ──► Gemini AI (análisis JSON)
        │
        ▼
Google Sheets (actualiza columnas D, E y F y termina)
```

## Estructura del proyecto

```text
.
├── .github/
│   └── workflows/
│       └── agente.yml            # Workflow programado cada 30 min y manual
├── agente_soporte.py             # Script compatible con modo local y --una-vez en la nube
├── client_secrets.example.json   # Plantilla de credenciales OAuth 2.0
├── .env.example                  # Plantilla de variables de entorno
├── requirements.txt              # Dependencias de Python
├── .gitignore                    # Excluye .env, client_secrets.json y authorized_user.json
└── README.md                     # Documentación del proyecto
```

## Requisitos previos

- Python 3.12 o superior
- Cuenta de Google con Google Forms, Google Sheets y proyecto en Google Cloud Console
- Clave de API de Gemini ([Google AI Studio](https://aistudio.google.com/app/api-keys))
- Cuenta de GitHub (repositorio **privado** para proteger los registros de ejecución)

## Configuración local

1. Instala las dependencias:
   ```bash
   pip install -r requirements.txt
   ```

2. Crea tu archivo `.env` a partir de `.env.example` y coloca tu clave real:
   ```env
   GEMINI_API_KEY=TU_API_KEY_REAL
   ```

3. Coloca `client_secrets.json` en la raíz del proyecto si vas a iniciar sesión de forma local por primera vez.

4. Ejecuta el agente en modo **una sola vez** (como lo hace GitHub Actions) o en modo continuo:
   ```bash
   # Modo nube / una sola ejecución
   python agente_soporte.py --una-vez

   # Modo continuo local (Práctica 1)
   python agente_soporte.py
   ```

## Despliegue en GitHub Actions

1. Sube este proyecto a un repositorio **privado** en GitHub.
2. En **Settings → Secrets and variables → Actions**, agrega dos secrets:
   - `GEMINI_API_KEY`: tu API Key de Google AI Studio.
   - `GOOGLE_TOKEN_JSON`: el contenido completo del archivo `%APPDATA%\gspread\authorized_user.json` generado tras autenticar con Google.
3. El workflow `.github/workflows/agente.yml` se ejecutará automáticamente cada 30 minutos (`*/30 * * * *`) y también puede probarse manualmente desde **Actions → Agente de Soporte → Run workflow**.

## Publicación en producción (GitHub Pages)

Para evitar que el token OAuth caduque cada 7 días (modo *Testing* en Google Cloud), las páginas informativas y la política de privacidad se publican en el repositorio público `agente-soporte-info` mediante **GitHub Pages**:

- Página principal: `https://ozzielcruz2004-ops.github.io/agente-soporte-info/`
- Política de privacidad: `https://ozzielcruz2004-ops.github.io/agente-soporte-info/privacidad.html`

## Nota de seguridad

Los archivos `.env`, `client_secrets.json` y `authorized_user.json` están excluidos en `.gitignore` para evitar exponer secretos o credenciales en el historial de Git.

from datetime import datetime
import json
import os
import sys
import time

from dotenv import load_dotenv
from google import genai
from google.auth.transport.requests import Request
from google.genai import types
from google.oauth2.credentials import Credentials
import gspread
import schedule

# ==============================================================================
# SECCIÓN DE CONFIGURACIÓN
# ==============================================================================
load_dotenv()

ARCHIVO_CREDENCIALES = "client_secrets.json"
NOMBRE_HOJA = "Respuestas de Quejas (Base de Datos)"
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "TU_API_KEY_AQUI")
INTERVALO_MINUTOS = 15
SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]

# Índices de columnas en Google Sheets (1-indexado)
COL_CLASIFICACION = 4  # Columna D
COL_SENTIMIENTO = 5    # Columna E
COL_EJECUTADO = 6      # Columna F

# Cliente global de Gemini (se inicializa en el bloque principal)
cliente_gemini = None


def conectar_sheets():
    """Autentica con Google Sheets (headless por Secret o OAuth local) y retorna la primera hoja."""
    token_json = os.getenv("GOOGLE_TOKEN_JSON")
    if token_json and token_json.strip():
        info_token = json.loads(token_json)
        creds = Credentials.from_authorized_user_info(info_token, SCOPES)
        creds.refresh(Request())
        gc = gspread.authorize(creds)
    else:
        gc = gspread.oauth(credentials_filename=ARCHIVO_CREDENCIALES)

    libro = gc.open(NOMBRE_HOJA)
    return libro.sheet1


def analizar_con_gemini(comentario):
    """Envía un comentario a Gemini para clasificarlo y detectar su sentimiento."""
    instruccion_sistema = (
        "Eres un analista de soporte al cliente. Tu única tarea es devolver una "
        "respuesta en formato JSON válido con exactamente dos claves: "
        '"clasificacion" y "sentimiento", sin texto adicional ni explicaciones.'
    )

    instruccion_usuario = (
        "Analiza el siguiente comentario de un cliente.\n"
        'Clasifícalo en una de estas tres categorías exactas: "Ventas", '
        '"Soporte Técnico" o "Logística".\n'
        'Detecta el sentimiento en una de estas tres opciones exactas: '
        '"Positivo", "Negativo" o "Neutro".\n\n'
        f"Comentario: {comentario}"
    )

    respuesta = cliente_gemini.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=instruccion_usuario,
        config=types.GenerateContentConfig(
            system_instruction=instruccion_sistema,
        ),
    )

    texto_limpio = (respuesta.text or "").strip()
    if texto_limpio.startswith("```"):
        lineas = texto_limpio.splitlines()
        if lineas and lineas[0].startswith("```"):
            lineas = lineas[1:]
        if lineas and lineas[-1].strip() == "```":
            lineas = lineas[:-1]
        texto_limpio = "\n".join(lineas).strip()

    return json.loads(texto_limpio)


def ejecutar_agente():
    """Orquesta un ciclo completo: lee filas nuevas, analiza con Gemini y escribe resultados."""
    marca_tiempo = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"\n[Agente] Ejecución iniciada ({marca_tiempo}) - Conectando con Google Sheets...")
    try:
        hoja = conectar_sheets()
    except Exception as error:
        print(f"[Error de conexión] No se pudo conectar a Google Sheets: {error}")
        return False

    filas = hoja.get_all_values()
    if len(filas) <= 1:
        print("[Agente] No hay filas de respuestas para procesar.")
        print("[Resumen] Filas ya procesadas: 0 | Filas nuevas procesadas: 0")
        return True

    ya_procesadas = 0
    procesadas = 0
    for numero_fila, fila in enumerate(filas[1:], start=2):
        estado_ejecutado = (
            fila[COL_EJECUTADO - 1].strip().upper()
            if len(fila) >= COL_EJECUTADO
            else ""
        )
        if estado_ejecutado == "SI":
            ya_procesadas += 1
            continue

        nombre_cliente = fila[1].strip() if len(fila) > 1 and fila[1].strip() else "Anónimo"
        comentario = fila[2].strip() if len(fila) > 2 else ""

        if not comentario:
            continue

        try:
            resultado = analizar_con_gemini(comentario)
            clasificacion = resultado["clasificacion"]
            sentimiento = resultado["sentimiento"]
        except json.JSONDecodeError as error:
            print(
                f"[Error JSON] Fila {numero_fila} ({nombre_cliente}): "
                f"Gemini no devolvió un JSON válido ({error}). Se continúa con la siguiente fila."
            )
            continue
        except Exception as error:
            print(
                f"[Error de análisis] Fila {numero_fila} ({nombre_cliente}): "
                f"{error}. Se continúa con la siguiente fila."
            )
            continue

        print(
            f"[Resultado] Fila {numero_fila} | Cliente: {nombre_cliente} | "
            f"Clasificación: {clasificacion} | Sentimiento: {sentimiento}"
        )

        hoja.update_cell(numero_fila, COL_CLASIFICACION, clasificacion)
        hoja.update_cell(numero_fila, COL_SENTIMIENTO, sentimiento)
        hoja.update_cell(numero_fila, COL_EJECUTADO, "SI")
        print(f"[Sheets] Fila {numero_fila} actualizada y marcada con 'SI'.")
        procesadas += 1

    if procesadas == 0:
        print("[Agente] No se encontraron quejas nuevas por procesar.")

    print(
        f"[Resumen] Filas ya procesadas: {ya_procesadas} | "
        f"Filas nuevas procesadas: {procesadas}"
    )
    return True


if __name__ == "__main__":
    if not GEMINI_API_KEY or GEMINI_API_KEY == "TU_API_KEY_AQUI":
        print(
            "[Error] Debes reemplazar GEMINI_API_KEY con tu clave real de Gemini "
            "en el archivo .env o en los Secrets de GitHub antes de ejecutar el agente."
        )
        sys.exit(1)

    if not os.getenv("GOOGLE_TOKEN_JSON") and not os.path.exists(ARCHIVO_CREDENCIALES):
        print(
            f"[Error] No se encontró el archivo de credenciales '{ARCHIVO_CREDENCIALES}' "
            "ni la variable de entorno GOOGLE_TOKEN_JSON."
        )
        sys.exit(1)

    cliente_gemini = genai.Client(api_key=GEMINI_API_KEY)

    if "--una-vez" in sys.argv:
        exito = ejecutar_agente()
        sys.exit(0 if exito else 1)

    print(
        f"Agente de Soporte iniciado. Revisando '{NOMBRE_HOJA}' "
        f"cada {INTERVALO_MINUTOS} minutos... (Presiona Ctrl+C para detener)"
    )

    ejecutar_agente()
    schedule.every(INTERVALO_MINUTOS).minutes.do(ejecutar_agente)

    try:
        while True:
            schedule.run_pending()
            time.sleep(30)
    except KeyboardInterrupt:
        print("\n[Agente] Detenido por el usuario.")

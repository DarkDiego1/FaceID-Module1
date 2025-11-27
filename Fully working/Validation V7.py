import base64
import json
import os
import time
from io import BytesIO
from PIL import Image, UnidentifiedImageError
import requests

# Intentamos importar pdf2image (recomendado para PDFs multipágina)
try:
    from pdf2image import convert_from_path
    PDF2IMAGE_AVAILABLE = True
except Exception:
    PDF2IMAGE_AVAILABLE = False

# A. CONFIGURACIÓN GLOBAL (ajusta rutas / API_KEY)

INE = []
CV = []

API_KEY = "AIzaSyBsNu6PWHnphaTsGFxt_l-juqyixrBvdv0"  
MODEL_NAME = "gemini-2.5-flash"
API_URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL_NAME}:generateContent?key={API_KEY}"

RUTAS_DOCUMENTOS = {
    "INE": r"C:\Users\blakd\Documents\My projects\Apoyos IA\INE3.jpeg", #Aqui va a ir la imagen del INE
    "CV": r"C:\Users\blakd\Documents\My projects\Apoyos IA\CV2.pdf", #Aqui va a ir la imagen del INE
}

# -------------------------------------------------------------------
# B. SCHEMAS y PROMPTS (actualizados para extraer más información)
# -------------------------------------------------------------------

INE_VALIDATION_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "TIPO_DE_DOCUMENTO": {"type": "STRING"},
        "ES_DOCUMENTO_VALIDO": {"type": "BOOLEAN"},
        "DATOS_EXTRAIDOS": {
            "type": "OBJECT",
            "properties": {
                "NOMBRE": {"type": "STRING"},
                "PRIMER_APELLIDO": {"type": "STRING"},
                "SEGUNDO_APELLIDO": {"type": "STRING"},
                "CURP": {"type": "STRING"},
                "GENERO": {"type": "STRING"},
                "DOMICILIO": {"type": "STRING"},
                "FECHA_DE_NACIMIENTO": {"type": "STRING"},
                "CLAVE_DE_ELECTOR": {"type": "STRING"},
                "ANO_DE_REGISTRO": {"type": "STRING"},
                "VIGENCIA": {"type": "STRING"},
                "FOTO_PRESENTE": {"type": "BOOLEAN"},
                "PALABRA_CLAVE_MEXICO": {"type": "BOOLEAN"},
            },
            "required": [
                "NOMBRE", "PRIMER_APELLIDO", "SEGUNDO_APELLIDO", "CURP", "GENERO",
                "DOMICILIO", "FECHA_DE_NACIMIENTO", "CLAVE_DE_ELECTOR", "ANO_DE_REGISTRO", 
                "VIGENCIA", "FOTO_PRESENTE", "PALABRA_CLAVE_MEXICO",
            ],
        },
    },
    "required": ["TIPO_DE_DOCUMENTO", "ES_DOCUMENTO_VALIDO", "DATOS_EXTRAIDOS"],
}

INE_INSTRUCCION = (
    "Eres un verificador de credenciales INE extremadamente estricto. "
    "Clasifica como 'INE' o 'OTRO_DOCUMENTO'. "
    "Extrae los datos obligatorios incluyendo nombre completo (separado en nombre, primer apellido y segundo apellido), género (Hombre/Mujer) y CURP. "
    "Asegura que el INE una foto de una persona real. "
    "Si falta cualquier dato, ES_DOCUMENTO_VALIDO debe ser false. SOLO JSON."
)

CV_VALIDATION_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "TIPO_DE_DOCUMENTO": {"type": "STRING"},
        "ES_DOCUMENTO_VALIDO": {"type": "BOOLEAN"},
        "RAZON_DE_VALIDEZ": {"type": "STRING"},
        "DATOS_EXTRAIDOS": {
            "type": "OBJECT",
            "properties": {
                "DESCRIPCION": {"type": "STRING"},
                "HABILIDADES_KEYWORDS": {"type": "STRING"},
            },
            "required": ["DESCRIPCION", "HABILIDADES_KEYWORDS"],
        },
    },
    "required": ["TIPO_DE_DOCUMENTO", "ES_DOCUMENTO_VALIDO", "RAZON_DE_VALIDEZ", "DATOS_EXTRAIDOS"],
}

CV_INSTRUCCION = (
    "Eres un verificador general de currículums. "
    "Determina únicamente si la imagen parece ser un CV o currículum. "
    "NO VALIDES CAMPOS, NO EXIJAS SECCIONES. "
    "Si parece un CV: ES_DOCUMENTO_VALIDO = true. "
    "Si no parece un CV: ES_DOCUMENTO_VALIDO = false. "
    "Además, extrae una descripción breve (DESCRIPCION) de 1-2 líneas sobre el perfil profesional "
    "y una lista de habilidades/keywords separadas por comas (HABILIDADES_KEYWORDS). "
    "Explica por qué en 'RAZON_DE_VALIDEZ'. "
    "Responde solo JSON."
)

# C. UTIL: Convertir cualquier imagen (or bytes) a JPG bytes

def convertir_bytes_a_jpg_bytes(byte_data):
    """
    Toma bytes de imagen (cualquier formato reconocido por PIL) y devuelve bytes JPEG.
    """
    try:
        with Image.open(BytesIO(byte_data)) as img:
            rgb = img.convert("RGB")
            buf = BytesIO()
            rgb.save(buf, format="JPEG", quality=90)
            return buf.getvalue(), None
    except Exception as e:
        return None, f"Error convertir bytes -> jpg: {e}"

def convertir_archivo_a_jpg_bytes(path):
    """
    Aborda archivos que pueden ser:
    - imagen (png, webp, jpg, etc)
    - pdf (cada página se convierte a una lista de bytes JPEG)
    Retorna:
      (is_pdf, list_of_jpg_bytes, error_message_or_None)
    Si is_pdf == False -> list_of_jpg_bytes contiene 1 elemento
    """
    ext = os.path.splitext(path)[1].lower()
    if ext == ".pdf":
        pages_bytes = []
        if PDF2IMAGE_AVAILABLE:
            try:
                pil_pages = convert_from_path(
                    path,
                    poppler_path=r"C:\Users\blakd\Downloads\poppler\Library\bin"
                )
                for p in pil_pages:
                    buf = BytesIO()
                    p_rgb = p.convert("RGB")
                    p_rgb.save(buf, format="JPEG", quality=90)
                    pages_bytes.append(buf.getvalue())
                return True, pages_bytes, None
            except Exception as e:
                return False, None, f"Error con pdf2image: {e}"
        else:
            try:
                with Image.open(path) as doc:
                    i = 0
                    while True:
                        try:
                            doc.seek(i)
                            frame = doc.convert("RGB")
                            buf = BytesIO()
                            frame.save(buf, format="JPEG", quality=90)
                            pages_bytes.append(buf.getvalue())
                            i += 1
                        except EOFError:
                            break
                if pages_bytes:
                    return True, pages_bytes, None
                else:
                    return False, None, "No se pudieron extraer páginas del PDF."
            except UnidentifiedImageError as e:
                return False, None, f"PIL no admite PDF en este entorno: {e}"
            except Exception as e:
                return False, None, f"Error leyendo PDF con PIL: {e}"
    else:
        # Imagen single -> convertir a jpg bytes
        try:
            with Image.open(path) as img:
                rgb = img.convert("RGB")
                buf = BytesIO()
                rgb.save(buf, format="JPEG", quality=90)
                return False, [buf.getvalue()], None
        except Exception as e:
            return False, None, f"Error leyendo imagen: {e}"

# D. Llamada a Gemini: función que admite JPG bytes directamente

def call_gemini_with_jpg_bytes(jpg_bytes, instruction, schema, filename_hint="", retries=3, sleep_between=1.5):
    """
    jpg_bytes: bytes de la imagen JPG lista para codificar base64
    instruction: prompt/instrucciones
    schema: esquema JSON para generationConfig.responseSchema
    filename_hint: opcional, nombre de archivo para anexar al resultado
    """
    base64_image = base64.b64encode(jpg_bytes).decode()
    payload = {
        "contents": [{
            "parts": [
                {"text": instruction},
                {"inlineData": {"mimeType": "image/jpeg", "data": base64_image}}
            ]
        }],
        "generationConfig": {
            "responseMimeType": "application/json",
            "responseSchema": schema
        }
    }

    last_exc = None
    for attempt in range(1, retries+1):
        try:
            resp = requests.post(API_URL, json=payload, headers={"Content-Type": "application/json"})
            resp.raise_for_status()
            data = resp.json()
            # Extraer el JSON retornado por Gemini
            raw = data["candidates"][0]["content"]["parts"][0]["text"]
            parsed = json.loads(raw)
            if filename_hint:
                parsed["ARCHIVO"] = filename_hint
            return parsed
        except requests.exceptions.HTTPError as he:
            status = getattr(he.response, "status_code", None)
            last_exc = he
            if status == 503 and attempt < retries:
                time.sleep(sleep_between)
                continue
            else:
                print(f"ERROR HTTP (status={status}): {he}")
                break
        except Exception as e:
            last_exc = e
            print("Error llamando a Gemini:", e)
            break

    # En caso de fallo total regresamos un objeto de error coherente
    return {"ES_DOCUMENTO_VALIDO": False, "TIPO_DE_DOCUMENTO": "ERROR_API", "ERROR": str(last_exc)}

# E. Procesar archivo (imagen o PDF): lógica de páginas + regla PDF

def procesar_archivo_con_schema(path, instruction, schema, store_list, label):
    """
    Convierte el archivo a JPG(s), llama a Gemini por cada JPG(page),
    y aplica la regla de validación de PDF: si al menos UNA página tiene ES_DOCUMENTO_VALIDO = True,
    consideramos el archivo válido.
    Retorna un dict con resumen:
    {
      "ARCHIVO": "filename",
      "IS_PDF": True/False,
      "PAGES": [ {page_result}, ... ],
      "ES_DOCUMENTO_VALIDO": True/False
    }
    """
    is_pdf, pages_bytes, err = convertir_archivo_a_jpg_bytes(path)
    filename = os.path.basename(path)
    if err:
        return {"ARCHIVO": filename, "ES_DOCUMENTO_VALIDO": False, "TIPO_DE_DOCUMENTO": "ERROR_CONVERSION", "PAGES": [], "LABEL": label}

    pages_results = []
    any_valid = False

    for idx, jpg_b in enumerate(pages_bytes, start=1):
        parsed = call_gemini_with_jpg_bytes(jpg_b, instruction, schema, filename_hint=f"{filename}-page{idx}")
        # Guardamos el resultado de la página (raw)
        pages_results.append(parsed)
        if parsed.get("ES_DOCUMENTO_VALIDO") is True:
            any_valid = True

    # Si es PDF y rule: valida si ANY valid
    overall = {
        "ARCHIVO": filename,
        "IS_PDF": bool(is_pdf),
        "PAGES": pages_results,
        "ES_DOCUMENTO_VALIDO": bool(any_valid),
        "LABEL": label
    }
    # También añadir al store_list el resumen (para histórico)
    store_list.append(overall)
    return overall

# F. Flujo principal: procesar INE y CV

def procesar_todos_los_documentos(rutas):
    results = {}
    # INE
    path_ine = rutas.get("INE")
    results["INE"] = procesar_archivo_con_schema(path_ine, INE_INSTRUCCION, INE_VALIDATION_SCHEMA, INE, "INE")

    # CV (recuerda: validación general realizada por la IA)
    path_cv = rutas.get("CV")
    results["CV"] = procesar_archivo_con_schema(path_cv, CV_INSTRUCCION, CV_VALIDATION_SCHEMA, CV, "CV")

    return results

# G. Comparación interdocumental con Gemini (usando los DATOS_EXTRAIDOS de la página/s que pasaron)

def comparar_con_gemini_interdocumental(res_summary):
    """
    Construye un payload con los DATOS_EXTRAIDOS de los documentos válidos
    Si un documento fue PDF con varias páginas: toma la primera página valida (si hubo),
    o la primera página cualquiera si no hay valida.
    Llama a Gemini para que compare y devuelva consistencia.
    """
    def elegir_datos_para_comparacion(entry):
        # entry es el summary devuelto por procesar_archivo_con_schema
        # buscamos la primera página con ES_DOCUMENTO_VALIDO=True y usamos su DATOS_EXTRAIDOS
        for p in entry.get("PAGES", []):
            if isinstance(p, dict) and p.get("ES_DOCUMENTO_VALIDO") is True:
                return p.get("DATOS_EXTRAIDOS", p)  # si Gemini devolvió DATOS_EXTRAIDOS lo usamos, si no devolvemos p completo
        # fallback: usar la primera página
        if entry.get("PAGES"):
            return entry["PAGES"][0].get("DATOS_EXTRAIDOS", entry["PAGES"][0])
        return {}

    ine_data = elegir_datos_para_comparacion(res_summary["INE"])
    cv_data = elegir_datos_para_comparacion(res_summary["CV"])

    instruccion = (
    "Eres un analizador de datos personales. "
    "Tu tarea es determinar si los datos extraídos de la INE y del CV "
    "pertenecen a la MISMA persona. "
    "Reglas de decisión:\n"
    "1. Si el CV contiene texto, simplemente verifica si el nombre extraído de la INE "
    "aparece parcial o totalmente dentro del texto del CV.\n"
    "2. Si el CV contiene muy poco texto o OCR incompleto, NO lo consideres vacío; "
    "haz tu mejor esfuerzo por determinar si existe coincidencia.\n"
    "Responde SOLO JSON con este formato: "
    "{ 'CONSISTENTES': true/false, 'RAZON': 'explicación breve' }"
    )

    payload = {
        "contents": [{
            "parts": [
                {"text": instruccion},
                {"text": json.dumps({"INE": ine_data, "CV": cv_data})}
            ]
        }],
        "generationConfig": {"responseMimeType": "application/json"}
    }

    try:
        resp = requests.post(API_URL, json=payload)
        resp.raise_for_status()
        raw = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
        return json.loads(raw)
    except Exception as e:
        print("Error pidiendo consistencia a Gemini:", e)
        return {"CONSISTENTES": False, "RAZON": "Error al solicitar comparación."}

# H. Extraer información personal consolidada

def extraer_informacion_personal(res_summary):
    """
    Extrae y consolida la información personal de los documentos válidos
    """
    def obtener_datos_validos(entry):
        for p in entry.get("PAGES", []):
            if isinstance(p, dict) and p.get("ES_DOCUMENTO_VALIDO") is True:
                return p.get("DATOS_EXTRAIDOS", {})
        return {}

    ine_data = obtener_datos_validos(res_summary["INE"])
    cv_data = obtener_datos_validos(res_summary["CV"])

    informacion_personal = {
        "curp": ine_data.get("CURP", ""),
        "nombre": ine_data.get("NOMBRE", ""),
        "primerApellido": ine_data.get("PRIMER_APELLIDO", ""),
        "segundoApellido": ine_data.get("SEGUNDO_APELLIDO", ""),
        "genero": ine_data.get("GENERO", ""),
        "desc": cv_data.get("DESCRIPCION", ""),
        "keywords": cv_data.get("HABILIDADES_KEYWORDS", "")
    }

    return informacion_personal

# I. Mostrar reporte final legible

def mostrar_reporte_final(res):
    print("\n" + "="*60)
    print("REPORTE FINAL")
    print("="*60)

    # Extraer información personal primero (sin importar si son válidos o no)
    informacion = extraer_informacion_personal(res)
    
    print("📄 INFORMACIÓN PERSONAL EXTRAÍDA:")
    print("="*40)
    print(json.dumps(informacion, ensure_ascii=False, indent=2))
    
    # Mostrar en formato más legible
    print("\n--- RESUMEN DE INFORMACIÓN ---")
    print(f"CURP: {informacion['curp']}")
    print(f"Nombre completo: {informacion['nombre']} {informacion['primerApellido']} {informacion['segundoApellido']}")
    print(f"Género: {informacion['genero']}")
    print(f"Descripción profesional: {informacion['desc']}")
    print(f"Habilidades y keywords: {informacion['keywords']}")
    print("")

    invalidos = [k for k, v in res.items() if not v.get("ES_DOCUMENTO_VALIDO")]
    if invalidos:
        print("❌ DOCUMENTOS NO VÁLIDOS:")
        for d in invalidos:
            print(f"  - {d} (archivo: {res[d].get('ARCHIVO')})")
            # si es PDF mostrar qué páginas pasaron/ fallaron
            if res[d].get("IS_PDF"):
                for idx, page in enumerate(res[d].get("PAGES", []), start=1):
                    status = page.get("ES_DOCUMENTO_VALIDO")
                    print(f"      Página {idx}: {'✅ válido' if status else '❌ no válido'}")
        print("\n⚠️ No se ejecutará la comparación interdocumental cuando haya documentos inválidos.")
        return

    # todos válidos (al menos una página válida en cada)
    print("✅ Todos los documentos tienen al menos una página válida individualmente.\n")

    # Ejecutar comparación interdocumental
    consist = comparar_con_gemini_interdocumental(res)
    print("===== RESULTADO DE CONSISTENCIA INTERDOCUMENTAL (IA) =====")
    print(json.dumps(consist, ensure_ascii=False, indent=2))

    # Mostrar advertencia si no son consistentes
    if not consist.get("CONSISTENTES"):
        print("\n⚠️ ADVERTENCIA: Los documentos no son consistentes entre sí.")
        print(f"Razón: {consist.get('RAZON', 'No especificada')}")


if __name__ == "__main__":
    print("Iniciando procesamiento de documentos...")
    results = procesar_todos_los_documentos(RUTAS_DOCUMENTOS)
    mostrar_reporte_final(results)
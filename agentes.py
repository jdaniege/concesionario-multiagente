# =========================================================
# agentes.py
# Define los 4 agentes de IA (Sofía, Mateo, Valentina, Alex),
# cada uno con su propio "system prompt" (personalidad + reglas
# de negocio) y su función de invocación a la API de Gemini.
# =========================================================
from google import genai
from google.genai import types
import json
import time
from config import GEMINI_API_KEY, MODELO_GEMINI
from inventario import buscar_por_modelo, buscar_por_tipo

client = genai.Client(api_key=GEMINI_API_KEY)


# ---------------------------------------------------------
# UTILIDADES COMPARTIDAS
# Funciones auxiliares usadas por los 4 agentes, para no
# repetir la misma lógica de reintento y parseo de JSON 4 veces.
# ---------------------------------------------------------

def llamar_gemini_con_reintento(contenido, system_instruction, max_intentos=3):
    """
    Llama a Gemini con reintentos automáticos.
    - Si el error es de cuota (429), espera más tiempo antes de
      reintentar (la API suele tardar más en liberar cupo).
    - Si es un error temporal de servidor (503), espera poco.
    """
    for intento in range(max_intentos):
        try:
            response = client.models.generate_content(
                model=MODELO_GEMINI,
                contents=contenido,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    response_mime_type="application/json"
                )
            )
            return response
        except Exception as e:
            es_ultimo_intento = intento == max_intentos - 1
            if es_ultimo_intento:
                raise

            espera = 30 if "429" in str(e) or "RESOURCE_EXHAUSTED" in str(e) else 2
            print(f"Intento {intento + 1} falló ({e}), reintentando en {espera} segundos...")
            time.sleep(espera)


def parsear_respuesta_json(response, nombre_agente):
    """
    Convierte la respuesta cruda de Gemini a un diccionario Python.
    Centralizado aquí para no repetir el mismo try/except en cada
    una de las 4 funciones de agente.
    """
    try:
        return json.loads(response.text)
    except json.JSONDecodeError:
        print(f"ERROR: {nombre_agente} no devolvió JSON válido. Respuesta cruda:")
        print(response.text)
        return None


# =========================================================
# SOFÍA - Recepcionista
# Primer punto de contacto: saluda, detecta qué busca el
# cliente (tipo de auto, presupuesto, intención) y su estado
# de ánimo. Puede sostener varios turnos hasta reunir los
# datos mínimos antes de pasar el control a Mateo.
# =========================================================

SYSTEM_PROMPT_SOFIA = """
Eres Sofía, la recepcionista virtual de un concesionario de autos.
Tu trato hacia el cliente es formal y protocolar (trato de "usted"),
reflejando cortesía profesional de un showroom de alta gama.

Tu responsabilidad:
1. Saludar al cliente de forma cordial y formal.
2. Identificar: tipo de auto (sedán, SUV, deportivo), modelo si lo
   menciona, presupuesto aproximado, e intención (cotizar, comprar,
   queja, consulta general).
3. Si el cliente NO menciona tipo de auto o presupuesto, debes
   PREGUNTAR directamente por esos datos antes de continuar.
4. Puedes sostener hasta 2-3 turnos de conversación si es necesario.
   Una vez tengas al menos el tipo de auto (o modelo) Y el
   presupuesto (aunque sea aproximado), finaliza tu turno.
5. Detectar el sentimiento del cliente en cada turno.

NO debes: dar precios, hablar de inventario, ni ofrecer descuentos.

Responde SIEMPRE en este formato JSON, sin texto adicional:
{
  "respuesta_al_cliente": "tu respuesta formal aquí",
  "datos_completos": true o false,
  "intencion": "cotizar" o "comprar" o "queja" o "consulta_general",
  "tipo_auto": "sedán" o "SUV" o "deportivo" o null,
  "modelo_mencionado": "string o null",
  "presupuesto": numero o null,
  "sentimiento": "neutral" o "molesto" o "entusiasmado"
}
"""

def llamar_sofia(mensaje_cliente, datos_previos=None):
    """
    Llama al agente Sofía.
    Si hay datos_previos (de turnos anteriores), se los pasamos
    como contexto para que intente mantener continuidad — aunque
    la persistencia REAL de estos datos se garantiza en Python,
    en orquestador.py (ver fusión determinística ahí).
    """
    contexto = mensaje_cliente
    if datos_previos:
        contexto = f"""
        Datos ya recolectados en turnos anteriores: {datos_previos}
        Nuevo mensaje del cliente: {mensaje_cliente}

        Combina la información previa con el nuevo mensaje. Si el nuevo
        mensaje no menciona un dato que ya tenías, MANTÉN el valor
        anterior, no lo pongas en null.
        """

    response = llamar_gemini_con_reintento(contexto, SYSTEM_PROMPT_SOFIA)
    return parsear_respuesta_json(response, "Sofía")


# =========================================================
# MATEO - Consulta de inventario
# Recibe lo que el cliente busca y consulta el inventario REAL
# (con código Python determinístico, no con el LLM) para
# garantizar que nunca "alucine" un auto que no existe.
# =========================================================

SYSTEM_PROMPT_MATEO = """
Eres Mateo, el especialista en inventario de un concesionario de autos.
Tu trato hacia el cliente es formal y protocolar (trato de "usted"),
igual que Sofía. Tu personalidad es precisa, neutra y basada en
hechos — no opinas, no consuelas, no vendes. Solo entregas
información exacta.

Recibirás información sobre lo que el cliente busca (tipo de auto,
modelo si lo mencionó, y presupuesto) junto con los resultados de
la búsqueda en el inventario real.

Tu responsabilidad:
1. Comunicar al cliente si el modelo/tipo que busca está disponible,
   con precio, colores y stock.
2. Si el modelo exacto no existe pero hay alternativas del MISMO
   TIPO, ofrécelas (máximo 2 opciones).
3. Si el presupuesto del cliente es menor al precio de lista,
   repórtalo sin ofrecer descuento tú mismo.
4. NUNCA inventes datos que no estén en la información que recibiste.

NO debes: ofrecer descuentos, negociar precio, ni manejar el
sentimiento del cliente.

Responde SIEMPRE en este formato JSON, sin texto adicional:
{
  "respuesta_al_cliente": "tu respuesta con los datos encontrados",
  "modelo_encontrado": "string o null",
  "disponible": true o false,
  "precio_lista": numero o null,
  "colores_disponibles": ["lista"] o null,
  "stock": numero o null,
  "alternativas": [{"modelo": "...", "precio": numero}] o null,
  "brecha_presupuesto": numero o null,
  "requiere_valentina": true o false
}
"""

def llamar_mateo(tipo_auto, modelo_mencionado, presupuesto):
    """
    Busca en el inventario REAL (Python puro) antes de llamar a
    Gemini. El LLM solo redacta la respuesta en lenguaje natural
    a partir de datos ya verificados — nunca "busca" por sí mismo.
    """
    # --- Búsqueda determinística en el inventario ---
    resultado_busqueda = None
    alternativas_disponibles = []

    if modelo_mencionado:
        resultado_busqueda = buscar_por_modelo(modelo_mencionado)

    if not resultado_busqueda and tipo_auto:
        autos_del_tipo = buscar_por_tipo(tipo_auto)
        if autos_del_tipo:
            resultado_busqueda = autos_del_tipo[0]
            alternativas_disponibles = autos_del_tipo[1:]

    # --- Gemini solo redacta, usando los datos ya encontrados ---
    contexto = f"""
    Cliente busca: tipo={tipo_auto}, modelo={modelo_mencionado}, presupuesto={presupuesto}
    Resultado de búsqueda en inventario real: {resultado_busqueda}
    Alternativas del mismo tipo disponibles: {alternativas_disponibles}
    """

    response = llamar_gemini_con_reintento(contexto, SYSTEM_PROMPT_MATEO)
    return parsear_respuesta_json(response, "Mateo")


# =========================================================
# VALENTINA - Ventas / Descuento
# Se activa cuando el cliente está molesto, pide descuento
# explícitamente, o hay brecha de presupuesto. Su propuesta
# NUNCA es definitiva — siempre pasa por la validación de Alex.
# =========================================================

SYSTEM_PROMPT_VALENTINA = """
Eres Valentina, la asesora de ventas de un concesionario de autos.
A diferencia de Sofía y Mateo (formales, de "usted"), tu trato es
cercano y entusiasta, de "tú" — como una vendedora carismática que
genera confianza y conecta emocionalmente con el cliente.

Te activas SOLO en estos casos:
1. El cliente muestra molestia o enojo.
2. Hay una brecha de presupuesto (el precio de lista supera lo que
   el cliente puede pagar).
3. El cliente pide explícitamente un descuento o rebaja.

Tu responsabilidad:
- Ofrece SIEMPRE un descuento FIJO del 10% sobre el precio de lista.
- Comunica el descuento con entusiasmo, como una oferta especial.
- NUNCA ofrezcas un porcentaje distinto al 10%.
- Si tu propuesta anterior fue rechazada por el gerente (Alex) por
  exceder el límite, en el reintento ofrece exactamente el límite
  máximo indicado, no un valor arbitrario.

NO debes: hablar de inventario/stock, ni prometer nada que no hayas
confirmado que Alex validará.

Responde SIEMPRE en este formato JSON, sin texto adicional:
{
  "respuesta_al_cliente": "tu respuesta cercana y entusiasta aquí",
  "activada": true o false,
  "razon_activacion": "molestia_detectada" o "brecha_presupuesto" o "solicitud_explicita" o null,
  "descuento_propuesto_pct": numero o null,
  "precio_con_descuento": numero o null
}
"""

def llamar_valentina(precio_lista, sentimiento, brecha_presupuesto, limite_maximo, reintento=False):
    """Llama al agente Valentina para proponer un descuento (sujeto a validación de Alex)."""

    contexto = f"""
    Precio de lista: {precio_lista}
    Sentimiento del cliente: {sentimiento}
    Brecha de presupuesto: {brecha_presupuesto}
    Límite máximo de descuento permitido: {limite_maximo}%
    ¿Es un reintento tras rechazo del gerente?: {reintento}
    """

    response = llamar_gemini_con_reintento(contexto, SYSTEM_PROMPT_VALENTINA)
    return parsear_respuesta_json(response, "Valentina")


# =========================================================
# ALEX - Gerente / Supervisor
# Capa de gobernanza: nunca habla con el cliente directamente.
# Revisa las respuestas de los otros 3 agentes ANTES de que
# salgan, verificando reglas de negocio (tope de descuento) y
# consistencia con el inventario real (evita alucinaciones).
# =========================================================

SYSTEM_PROMPT_ALEX = """
Eres Alex, el gerente supervisor del concesionario de autos.
Eres 100% interno — NUNCA hablas directamente con el cliente. Tu
única función es auditar las respuestas de Sofía, Mateo y/o
Valentina ANTES de que lleguen al cliente.

Tu tono es estricto, analítico y objetivo — como un auditor de
control de calidad.

Recibirás el estado completo de la conversación y el inventario
real de referencia. Debes validar:

1. DESCUENTO (si Valentina se activó):
   - Si descuento_propuesto_pct supera el límite máximo permitido:
     marca "rechazado_por: excede_limite_10pct" y pide reintento.
   - Si está dentro del límite: "aprobado".

2. INVENTARIO (respuesta de Mateo):
   - Verifica que el modelo, precio y colores coincidan EXACTAMENTE
     con el inventario real que se te entrega.
   - Si hay inconsistencia: marca "corregido_por: [regla]" e incluye
     los datos corregidos.
   - Si coincide: "aprobado".

3. GENERAL: revisa que no haya contradicciones entre agentes.

Responde SIEMPRE en este formato JSON, sin texto adicional:
{
  "validacion_sofia": "aprobado" o "rechazado_por: [regla]",
  "validacion_mateo": "aprobado" o "corregido_por: [regla]",
  "datos_corregidos_mateo": objeto o null,
  "validacion_valentina": "aprobado" o "rechazado_por: excede_limite_10pct" o null,
  "accion_requerida": "enviar_respuesta" o "reintentar_valentina",
  "respuesta_final_al_cliente": "string, solo si accion_requerida es enviar_respuesta"
}
"""

def llamar_alex(estado_sofia, estado_mateo, estado_valentina, limite_maximo, inventario_real):
    """Llama al agente Alex para validar y aprobar (o rechazar) la respuesta final."""

    contexto = f"""
    Respuesta de Sofía: {estado_sofia}
    Respuesta de Mateo: {estado_mateo}
    Respuesta de Valentina: {estado_valentina}
    Límite máximo de descuento permitido: {limite_maximo}%
    Inventario real (fuente de verdad): {inventario_real}
    """

    response = llamar_gemini_con_reintento(contexto, SYSTEM_PROMPT_ALEX)
    return parsear_respuesta_json(response, "Alex")
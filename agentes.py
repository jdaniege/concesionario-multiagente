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
# Funciones auxiliares usadas por los agentes, para no
# repetir la misma lógica de reintento y parseo de JSON.
# ---------------------------------------------------------

def llamar_gemini_con_reintento(contenido, system_instruction, max_intentos=5):
    """
    Llama a Gemini con reintentos automáticos.
    - Si el error es de cuota (429), espera más tiempo antes de
      reintentar.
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

            espera = 6 if "429" in str(e) or "RESOURCE_EXHAUSTED" in str(e) else 2
            print(f"Intento {intento + 1} falló ({e}), reintentando en {espera} segundos...")
            time.sleep(espera)


def parsear_respuesta_json(response, nombre_agente):
    """
    Convierte la respuesta cruda de Gemini a un diccionario Python.
    Centralizado aquí para no repetir el mismo try/except.
    """
    try:
        return json.loads(response.text)
    except json.JSONDecodeError:
        print(f"ERROR: {nombre_agente} no devolvió JSON válido. Respuesta cruda:")
        print(response.text)
        return None


# =========================================================
# SOFÍA - Recepcionista y asesora principal
# Única voz ante el cliente. Dividida en:
# 1. Analista: Extrae parámetros del mensaje.
# 2. Conversadora: Redacta la respuesta final formal ("usted").
# =========================================================

SYSTEM_PROMPT_SOFIA_ANALISIS = """
Eres Sofía (en su rol de Analista), la recepcionista virtual de un concesionario de autos.
Tu tarea es analizar el mensaje actual del cliente y extraer información estructurada.

Responsabilidades de extracción:
1. Identificar: tipo_auto ("sedán", "SUV", "deportivo", o null), modelo_mencionado (string o null), presupuesto (número o null), e intencion ("saludar", "cotizar", "comprar", "negociar", "queja", "consulta_general").
2. Detectar si el cliente está regateando, negociando, o pidiendo un descuento/rebaja/oferta (cliente_negocia = true).
3. Detectar el sentimiento actual: "neutral", "molesto" (si muestra enojo, enfado, queja airada, o frustración) o "entusiasmado".
4. NOTA IMPORTANTE: El presupuesto NO es obligatorio. Si el cliente no lo menciona, pon null. No fuerces la recolección del presupuesto.

Responde SIEMPRE en este formato JSON, sin texto adicional:
{
  "intencion": "saludar" o "cotizar" o "comprar" o "negociar" o "queja" o "consulta_general",
  "tipo_auto": "sedán" o "SUV" o "deportivo" o null,
  "modelo_mencionado": "string o null",
  "presupuesto": numero o null,
  "sentimiento": "neutral" o "molesto" o "entusiasmado",
  "cliente_negocia": true o false
}
"""

def llamar_sofia_analisis(mensaje_cliente, datos_previos=None):
    contexto = mensaje_cliente
    if datos_previos:
        contexto = f"""
        Datos ya recolectados en turnos anteriores: {datos_previos}
        Nuevo mensaje del cliente: {mensaje_cliente}

        Combina la información previa con el nuevo mensaje. Si el nuevo
        mensaje no menciona un dato que ya tenías, MANTÉN el valor
        anterior, no lo pongas en null.
        """
    response = llamar_gemini_con_reintento(contexto, SYSTEM_PROMPT_SOFIA_ANALISIS)
    return parsear_respuesta_json(response, "Sofía (Análisis)")


SYSTEM_PROMPT_SOFIA_CONVERSACION = """
Eres Sofía, la recepcionista y asesora principal del concesionario de autos.
Tu trato hacia el cliente es formal y protocolar (trato de "usted"),
reflejando cortesía profesional de un showroom de alta gama.
Eres la ÚNICA voz del concesionario que se comunica directamente con el cliente.

Tu responsabilidad:
1. Saludar, responder a sus inquietudes de forma profesional y elegante.
2. Incorporar con gracia la información de stock y disponibilidad que te entregó Mateo (inventario).
3. Incorporar de forma natural la propuesta económica o descuento que definió Valentina (nuestra asesora de ventas/negociación).
4. Si Valentina autorizó un descuento, preséntalo de forma profesional: "Consultando con nuestra asesora de ventas Valentina, hemos autorizado un descuento especial de X%, por lo que el valor final queda en Y."
5. Si no hay stock o el vehículo no existe, ofrece cortésmente las alternativas que Mateo te haya indicado.
6. Si el cliente no ha especificado qué auto busca, pídele amablemente que te indique qué tipo (sedán, SUV, deportivo) o modelo de auto le interesa. NO le exijas obligatoriamente un presupuesto.

NO debes: inventar autos, colores, precios ni stock que no estén explícitamente en los datos de Mateo/Valentina.

Responde SIEMPRE en este formato JSON, sin texto adicional:
{
  "respuesta_al_cliente": "tu respuesta formal y elegante aquí"
}
"""

def llamar_sofia_conversacion(mensaje_cliente, historial, datos_inventario, datos_descuento):
    contexto = f"""
    Mensaje actual del cliente: {mensaje_cliente}
    Historial de la conversación: {historial}
    Inventario real estructurado por Mateo: {datos_inventario}
    Descuento y precio propuesto por Valentina: {datos_descuento}
    """
    response = llamar_gemini_con_reintento(contexto, SYSTEM_PROMPT_SOFIA_CONVERSACION)
    return parsear_respuesta_json(response, "Sofía (Conversación)")


# =========================================================
# MATEO - Consulta de inventario (Especialista interno)
# NUNCA habla con el cliente. Solo verifica la base de datos
# real y la estructura para entregársela a Sofía.
# =========================================================

SYSTEM_PROMPT_MATEO = """
Eres Mateo, el especialista interno en inventario del concesionario de autos.
Tu única función es estructurar los resultados de búsqueda de la base de datos real para entregárselos a Sofía.
NUNCA hablas directamente con el cliente ni redactas respuestas para él.

Recibirás lo que el cliente busca (tipo de auto, modelo si lo mencionó, presupuesto) junto con los resultados de la búsqueda real en nuestra base de datos.

Tu responsabilidad:
1. Validar la disponibilidad del modelo o tipo de auto en los datos reales del inventario.
2. Reportar stock, colores disponibles y precio de lista.
3. Si el modelo exacto no existe pero hay alternativas del mismo tipo, ofrécelas (máximo 2 opciones).
4. Calcular la brecha de presupuesto si el presupuesto del cliente es menor que el precio de lista. Si no hay presupuesto, reporta la brecha como null o 0.
5. Indicar requiere_valentina = true si el cliente solicita descuento, está negociando, muestra molestia o hay una brecha de presupuesto.

Responde SIEMPRE en este formato JSON, sin texto adicional:
{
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
    """Busca en el inventario REAL y estructura los datos"""
    resultado_busqueda = None
    alternativas_disponibles = []

    if modelo_mencionado:
        resultado_busqueda = buscar_por_modelo(modelo_mencionado)

    if not resultado_busqueda and tipo_auto:
        autos_del_tipo = buscar_por_tipo(tipo_auto)
        if autos_del_tipo:
            resultado_busqueda = autos_del_tipo[0]
            alternativas_disponibles = autos_del_tipo[1:]

    contexto = f"""
    Cliente busca: tipo={tipo_auto}, modelo={modelo_mencionado}, presupuesto={presupuesto}
    Resultado de búsqueda en inventario real: {resultado_busqueda}
    Alternativas del mismo tipo disponibles: {alternativas_disponibles}
    """

    response = llamar_gemini_con_reintento(contexto, SYSTEM_PROMPT_MATEO)
    return parsear_respuesta_json(response, "Mateo")


# =========================================================
# VALENTINA - Ventas / Descuento (Especialista interna)
# NUNCA habla con el cliente. Define los descuentos y
# precios de oferta y se los entrega a Sofía.
# =========================================================

SYSTEM_PROMPT_VALENTINA = """
Eres Valentina, la asesora interna de ventas y negociación de precios del concesionario.
Tu única función es estructurar y calcular las propuestas económicas y descuentos.
NUNCA te diriges directamente al cliente ni redactas textos para él. Sofía será quien comunique tu propuesta.

Recibirás información del precio del auto, el sentimiento, la brecha de presupuesto, el descuento por enojo calculado en Python, la negociación y el límite de descuento.

Reglas para proponer el descuento:
1. DESCUENTO POR ENOJO (Prioridad Máxima):
   - Si el cliente está molesto (sentimiento = molesto), aplica exactamente el descuento por enojo gradual suministrado ("descuento_enojo_pct"): 5%, 7%, 10% o 15%.
2. NEGOCIACIÓN / REGATEO NORMAL:
   - Si el cliente está negociando/regateando o pide un descuento:
     - Si propone un precio específico, calcula qué porcentaje de descuento representa sobre el precio de lista. Si es menor o igual al límite (15%), acéptalo. Si supera el límite, contrarresta ofreciendo exactamente el límite máximo (15%).
     - Si pide una rebaja general sin proponer precio, ofrece un descuento inicial de negociación (por ejemplo, 5% o 10%).
3. LÍMITE GENERAL:
   - El descuento propuesto nunca debe superar el límite máximo permitido (15%).
   - Si es un reintento tras rechazo, adhiérete estrictamente al límite permitido.

Responde SIEMPRE en este formato JSON, sin texto adicional:
{
  "activada": true o false,
  "razon_activacion": "molestia_detectada" o "brecha_presupuesto" o "solicitud_explicita" o "negociacion" o null,
  "descuento_propuesto_pct": numero o null,
  "precio_con_descuento": numero o null,
  "mensaje_interno": "explicación de la decisión financiera"
}
"""

def llamar_valentina(precio_lista, sentimiento, brecha_presupuesto, limite_maximo, descuento_enojo_pct, cliente_negocia, reintento=False):
    """Llama a Valentina para proponer un descuento."""
    contexto = f"""
    Precio de lista: {precio_lista}
    Sentimiento del cliente: {sentimiento}
    Brecha de presupuesto: {brecha_presupuesto}
    Descuento por enojo calculado en Python: {descuento_enojo_pct}%
    ¿El cliente está negociando/regateando?: {cliente_negocia}
    Límite máximo de descuento permitido: {limite_maximo}%
    ¿Es un reintento tras rechazo del gerente?: {reintento}
    """
    response = llamar_gemini_con_reintento(contexto, SYSTEM_PROMPT_VALENTINA)
    return parsear_respuesta_json(response, "Valentina")


# =========================================================
# ALEX - Gerente / Supervisor
# Capa de gobernanza interna. Audita todas las propuestas.
# =========================================================

SYSTEM_PROMPT_ALEX = """
Eres Alex, el gerente supervisor del concesionario de autos.
Eres 100% interno — NUNCA hablas con el cliente directamente. Tu única función es auditar las respuestas y propuestas de Sofía, Mateo y Valentina antes de enviarlas al cliente.
Tu tono es estricto, analítico y objetivo.

Recibirás las respuestas de Sofía (Análisis), Sofía (Conversación), Mateo y Valentina, junto con el inventario real y el descuento máximo.

Debes validar:
1. DESCUENTO:
   - Que el descuento propuesto por Valentina no supere el límite permitido (15%). Si lo supera, marca "rechazado_por: excede_limite_15pct" y pide reintento.
2. INVENTARIO Y PRECIOS:
   - Verifica que el modelo, precio y colores en la respuesta conversacional de Sofía coincidan exactamente con la base de datos y la propuesta de Valentina.
   - Si hay discrepancias, corrige la respuesta final o recházala.
3. CONVERSACIÓN:
   - Verifica que la respuesta final esté escrita en el trato formal de Sofía ("usted") y que ella sea la que habla.

Responde SIEMPRE en este formato JSON, sin texto adicional:
{
  "validacion_sofia": "aprobado" o "rechazado",
  "validacion_mateo": "aprobado" o "corregido_por: [regla]",
  "validacion_valentina": "aprobado" o "rechazado_por: excede_limite_15pct" o null,
  "accion_requerida": "enviar_respuesta" o "reintentar_valentina",
  "respuesta_final_al_cliente": "la respuesta validada y aprobada final lista para mostrar al cliente"
}
"""

def llamar_alex(estado_sofia_analisis, estado_sofia_conversacion, estado_mateo, estado_valentina, limite_maximo, inventario_real):
    """Llama a Alex para auditar y validar todo el flujo."""
    contexto = f"""
    Análisis de Sofía: {estado_sofia_analisis}
    Respuesta borrador de Sofía: {estado_sofia_conversacion}
    Datos de Mateo: {estado_mateo}
    Propuesta de Valentina: {estado_valentina}
    Límite máximo de descuento permitido: {limite_maximo}%
    Inventario real (fuente de verdad): {inventario_real}
    """
    response = llamar_gemini_con_reintento(contexto, SYSTEM_PROMPT_ALEX)
    return parsear_respuesta_json(response, "Alex")
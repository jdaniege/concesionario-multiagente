# =========================================================
# app.py
# Interfaz del sistema multiagente en Streamlit. Combina:
#   - Un chat donde el cliente conversa con el "equipo" de
#     agentes (Sofía, Mateo, Valentina, Alex).
#   - Un panel de explicabilidad que muestra en tiempo real
#     qué hizo cada agente en cada turno (historial_agentes).
# =========================================================
import streamlit as st
from orquestador import procesar_mensaje

st.set_page_config(page_title="Concesionario IA - Multiagente", layout="wide")

# ---------------------------------------------------------
# ESTADO DE SESIÓN
# Streamlit reinicia las variables normales en cada interacción,
# así que usamos st.session_state para persistir el estado de
# la conversación (historial de agentes, mensajes de chat) entre
# un mensaje y el siguiente.
# ---------------------------------------------------------
if "estado" not in st.session_state:
    st.session_state.estado = {"historial_agentes": []}
if "mensajes_chat" not in st.session_state:
    st.session_state.mensajes_chat = []


def resumir_paso(paso):
    """
    Convierte el JSON crudo de un agente en un resumen visual y
    legible para el panel de explicabilidad (en vez de mostrar
    el diccionario completo, que sería ilegible para el jurado).
    """
    agente = paso["agente"]
    datos = paso["datos"]

    if datos is None:
        return f"⚠️ **{agente}**: no respondió correctamente."

    if "Sofía" in agente:
        return (f"👋 **Sofía**: intención=`{datos.get('intencion')}` · "
                f"tipo=`{datos.get('tipo_auto')}` · presupuesto=`{datos.get('presupuesto')}` · "
                f"sentimiento=`{datos.get('sentimiento')}`")

    if "Mateo" in agente:
        return (f"🔍 **Mateo**: modelo=`{datos.get('modelo_encontrado')}` · "
                f"disponible=`{datos.get('disponible')}` · precio=`{datos.get('precio_lista')}` · "
                f"requiere descuento=`{datos.get('requiere_valentina')}`")

    if "Valentina" in agente:
        return (f"💰 **{agente}**: activada=`{datos.get('activada')}` · "
                f"descuento=`{datos.get('descuento_propuesto_pct')}%` · "
                f"precio final=`{datos.get('precio_con_descuento')}`")

    if "Alex" in agente:
        return (f"🛡️ **{agente}**: Sofía=`{datos.get('validacion_sofia')}` · "
                f"Mateo=`{datos.get('validacion_mateo')}` · "
                f"Valentina=`{datos.get('validacion_valentina')}` · "
                f"acción=`{datos.get('accion_requerida')}`")

    return f"**{agente}**: {datos}"


# ---------------------------------------------------------
# LAYOUT: 2 columnas — chat a la izquierda, panel de
# explicabilidad a la derecha (proporción 2:1).
# ---------------------------------------------------------
col_chat, col_panel = st.columns([2, 1])

with col_chat:
    st.title("🚗 Asistente Virtual - Concesionario")
    st.caption("Sofía, Mateo, Valentina y Alex trabajando en equipo para atenderte")

    # --- Mostrar historial de mensajes ya intercambiados ---
    for msg in st.session_state.mensajes_chat:
        with st.chat_message(msg["rol"]):
            st.write(msg["contenido"])

    # --- Input del cliente ---
    mensaje_cliente = st.chat_input("Escribe tu mensaje...")

    if mensaje_cliente:
        # Mostrar el mensaje del cliente inmediatamente en el chat
        st.session_state.mensajes_chat.append({"rol": "user", "contenido": mensaje_cliente})
        with st.chat_message("user"):
            st.write(mensaje_cliente)

        # Procesar el mensaje a través del sistema multiagente
        with st.spinner("Sofía, Mateo, Valentina y Alex están conversando..."):
            estado_actualizado, respuesta = procesar_mensaje(mensaje_cliente, st.session_state.estado)
            st.session_state.estado = estado_actualizado

        # Mostrar la respuesta final ya aprobada por Alex
        st.session_state.mensajes_chat.append({"rol": "assistant", "contenido": respuesta})
        with st.chat_message("assistant"):
            st.write(respuesta)

with col_panel:
    # -----------------------------------------------------
    # PANEL DE EXPLICABILIDAD
    # Muestra, en orden cronológico inverso (más reciente
    # primero), qué hizo cada agente en cada paso del flujo.
    # -----------------------------------------------------
    st.subheader("🔎 Panel de Explicabilidad")
    st.caption("Qué hizo cada agente, en tiempo real")

    historial = st.session_state.estado.get("historial_agentes", [])

    if not historial:
        st.info("Aún no hay actividad. Escribe un mensaje para comenzar.")
    else:
        for paso in reversed(historial):
            st.markdown(resumir_paso(paso))
            st.divider()
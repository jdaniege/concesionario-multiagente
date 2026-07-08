# =========================================================
# app.py
# Interfaz del sistema multiagente en Streamlit.
# Chat donde el cliente conversa con el "equipo" de agentes
# (Sofía, Mateo, Valentina, Alex) con un spinner de carga.
# =========================================================
import streamlit as st
from orquestador import procesar_mensaje

st.set_page_config(page_title="Concesionario IA - Multiagente", layout="centered")

# ---------------------------------------------------------
# ESTADO DE SESIÓN
# Streamlit reinicia las variables normales en cada interacción,
# así que usamos st.session_state para persistir el estado de
# la conversación entre un mensaje y el siguiente.
# ---------------------------------------------------------
if "estado" not in st.session_state:
    st.session_state.estado = {"historial_agentes": []}
if "mensajes_chat" not in st.session_state:
    st.session_state.mensajes_chat = []

# ---------------------------------------------------------
# CABECERA
# ---------------------------------------------------------
st.title("🚗 Concesionario IA")
st.caption("Sofía te atiende con el apoyo de Mateo, Valentina y Alex")

# ---------------------------------------------------------
# HISTORIAL DE MENSAJES
# ---------------------------------------------------------
for msg in st.session_state.mensajes_chat:
    with st.chat_message(msg["rol"]):
        st.write(msg["contenido"])

# ---------------------------------------------------------
# INPUT Y PROCESAMIENTO
# ---------------------------------------------------------
mensaje_cliente = st.chat_input("Escribe tu mensaje...")

if mensaje_cliente:
    # Mostrar el mensaje del cliente inmediatamente
    st.session_state.mensajes_chat.append({"rol": "user", "contenido": mensaje_cliente})
    with st.chat_message("user"):
        st.write(mensaje_cliente)

    # Procesar con el sistema multiagente mostrando solo el spinner
    with st.spinner("Cargando..."):
        estado_actualizado, respuesta = procesar_mensaje(
            mensaje_cliente,
            st.session_state.estado,
            callback_status=None
        )
        st.session_state.estado = estado_actualizado

    # Mostrar la respuesta final aprobada por Alex
    st.session_state.mensajes_chat.append({"rol": "assistant", "contenido": respuesta})
    with st.chat_message("assistant"):
        st.write(respuesta)
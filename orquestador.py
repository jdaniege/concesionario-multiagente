# orquestador.py
from agentes import (
    llamar_sofia_analisis,
    llamar_sofia_conversacion,
    llamar_mateo,
    llamar_valentina,
    llamar_alex
)
from inventario import INVENTARIO
from config import LIMITE_DESCUENTO_PCT


def procesar_mensaje(mensaje_cliente, estado, callback_status=None):
    """
    Recibe el mensaje del cliente y el estado actual de la conversación.
    Devuelve el estado actualizado y la respuesta final a mostrar.
    """
    historial = estado.get("historial_agentes", [])
    datos_previos_sofia = estado.get("datos_sofia_acumulados")
    
    # Inicializar contadores si no existen en el estado
    consecutive_angry_turns = estado.get("consecutive_angry_turns", 0)
    descuento_ofrecido_pct = estado.get("descuento_ofrecido_pct", 0)

    # --- PASO 1: Sofía Análisis ---
    if callback_status:
        callback_status("👋 **Sofía (Analista)** está analizando tu mensaje...")
    resultado_sofia_analisis = llamar_sofia_analisis(mensaje_cliente, datos_previos=datos_previos_sofia)
    historial.append({"agente": "Sofía (Análisis)", "datos": resultado_sofia_analisis})

    # --- FUSIÓN DETERMINÍSTICA (Python) ---
    # Combinamos datos para persistencia temporal
    if datos_previos_sofia:
        campos_persistentes = ["tipo_auto", "modelo_mencionado", "presupuesto"]
        for campo in campos_persistentes:
            if not resultado_sofia_analisis.get(campo) and datos_previos_sofia.get(campo):
                resultado_sofia_analisis[campo] = datos_previos_sofia[campo]

    # Guardamos los datos analizados acumulados
    estado["datos_sofia_acumulados"] = resultado_sofia_analisis

    # --- Lógica de enojo y descuento gradual ---
    sentimiento = resultado_sofia_analisis.get("sentimiento", "neutral")
    if sentimiento == "molesto":
        consecutive_angry_turns += 1
    else:
        consecutive_angry_turns = 0

    estado["consecutive_angry_turns"] = consecutive_angry_turns

    # Calcular descuento por enojo según la cantidad de turnos consecutivos: 5%, 7%, 10%, 15%
    descuentos_enojo = [0, 5, 7, 10, 15]
    indice_enojo = min(consecutive_angry_turns, len(descuentos_enojo) - 1)
    descuento_enojo_pct = descuentos_enojo[indice_enojo]

    # --- PASO 2: Mateo (Especialista de Inventario) ---
    if callback_status:
        callback_status("🔍 **Mateo (Inventario)** está consultando el catálogo de vehículos...")
    resultado_mateo = llamar_mateo(
        tipo_auto=resultado_sofia_analisis.get("tipo_auto"),
        modelo_mencionado=resultado_sofia_analisis.get("modelo_mencionado"),
        presupuesto=resultado_sofia_analisis.get("presupuesto")
    )
    historial.append({"agente": "Mateo", "datos": resultado_mateo})

    # --- PASO 3: Valentina (Negociadora/Ventas) ---
    resultado_valentina = None
    
    cliente_negocia = resultado_sofia_analisis.get("cliente_negocia", False)
    requiere_valentina = (
        resultado_mateo.get("requiere_valentina", False) or 
        sentimiento == "molesto" or 
        cliente_negocia
    )

    if requiere_valentina and resultado_mateo.get("disponible", False):
        # Mantenemos el mayor descuento aplicable
        descuento_enojo_pct = max(descuento_enojo_pct, descuento_ofrecido_pct)

        if callback_status:
            callback_status("💰 **Valentina (Negociación)** está evaluando alternativas de descuento...")
        resultado_valentina = llamar_valentina(
            precio_lista=resultado_mateo.get("precio_lista"),
            sentimiento=sentimiento,
            brecha_presupuesto=resultado_mateo.get("brecha_presupuesto"),
            limite_maximo=LIMITE_DESCUENTO_PCT,
            descuento_enojo_pct=descuento_enojo_pct,
            cliente_negocia=cliente_negocia,
            reintento=False
        )
        historial.append({"agente": "Valentina", "datos": resultado_valentina})
        
        # Guardamos el descuento ofrecido para no perderlo
        if resultado_valentina and resultado_valentina.get("descuento_propuesto_pct"):
            descuento_ofrecido_pct = max(
                descuento_ofrecido_pct, 
                resultado_valentina.get("descuento_propuesto_pct", 0)
            )
            estado["descuento_ofrecido_pct"] = descuento_ofrecido_pct

    # --- PASO 4: Sofía (Conversadora) ---
    if callback_status:
        callback_status("💬 **Sofía (Conversadora)** está redactando la respuesta formal...")
    resultado_sofia_conversacion = llamar_sofia_conversacion(
        mensaje_cliente=mensaje_cliente,
        historial=historial[:-2] if resultado_valentina else historial[:-1],
        datos_inventario=resultado_mateo,
        datos_descuento=resultado_valentina
    )
    historial.append({"agente": "Sofía (Conversación)", "datos": resultado_sofia_conversacion})

    # --- PASO 5: Alex valida todo ---
    if callback_status:
        callback_status("🛡️ **Alex (Gerente)** está supervisando las decisiones financieras y comerciales...")
    resultado_alex = llamar_alex(
        estado_sofia_analisis=resultado_sofia_analisis,
        estado_sofia_conversacion=resultado_sofia_conversacion,
        estado_mateo=resultado_mateo,
        estado_valentina=resultado_valentina,
        limite_maximo=LIMITE_DESCUENTO_PCT,
        inventario_real=INVENTARIO
    )
    historial.append({"agente": "Alex", "datos": resultado_alex})

    # --- PASO 6: Ciclo de reintento si Alex rechaza a Valentina ---
    intentos = 0
    while resultado_alex.get("accion_requerida") == "reintentar_valentina" and intentos < 2:
        if callback_status:
            callback_status("🔁 **Alex** solicitó un ajuste económico a **Valentina**...")
        resultado_valentina = llamar_valentina(
            precio_lista=resultado_mateo.get("precio_lista"),
            sentimiento=sentimiento,
            brecha_presupuesto=resultado_mateo.get("brecha_presupuesto"),
            limite_maximo=LIMITE_DESCUENTO_PCT,
            descuento_enojo_pct=descuento_enojo_pct,
            cliente_negocia=cliente_negocia,
            reintento=True
        )
        historial.append({"agente": "Valentina (reintento)", "datos": resultado_valentina})

        if callback_status:
            callback_status("💬 **Sofía** está re-redactando la propuesta formal...")
        resultado_sofia_conversacion = llamar_sofia_conversacion(
            mensaje_cliente=mensaje_cliente,
            historial=historial[:-3],
            datos_inventario=resultado_mateo,
            datos_descuento=resultado_valentina
        )
        historial.append({"agente": "Sofía (Conversación reintento)", "datos": resultado_sofia_conversacion})

        if callback_status:
            callback_status("🛡️ **Alex** está validando la contrapropuesta...")
        resultado_alex = llamar_alex(
            estado_sofia_analisis=resultado_sofia_analisis,
            estado_sofia_conversacion=resultado_sofia_conversacion,
            estado_mateo=resultado_mateo,
            estado_valentina=resultado_valentina,
            limite_maximo=LIMITE_DESCUENTO_PCT,
            inventario_real=INVENTARIO
        )
        historial.append({"agente": "Alex (revalidación)", "datos": resultado_alex})
        intentos += 1

    estado["historial_agentes"] = historial
    estado["respuesta_final"] = resultado_alex.get("respuesta_final_al_cliente")

    return estado, resultado_alex.get("respuesta_final_al_cliente", "Lo siento, hubo un problema procesando su solicitud.")
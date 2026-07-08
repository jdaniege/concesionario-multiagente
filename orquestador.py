# orquestador.py
from agentes import llamar_sofia, llamar_mateo, llamar_valentina, llamar_alex
from inventario import INVENTARIO
from config import LIMITE_DESCUENTO_PCT


def procesar_mensaje(mensaje_cliente, estado):
    """
    Recibe el mensaje del cliente y el estado actual de la conversación.
    Devuelve el estado actualizado y la respuesta final a mostrar.
    """
    historial = estado.get("historial_agentes", [])
    datos_previos_sofia = estado.get("datos_sofia_acumulados")

    # --- PASO 1: Sofía ---
    resultado_sofia = llamar_sofia(mensaje_cliente, datos_previos=datos_previos_sofia)
    historial.append({"agente": "Sofía", "datos": resultado_sofia})

    # --- FUSIÓN DETERMINÍSTICA (Python, no el LLM) ---
    # Si el nuevo resultado no trae un campo pero ya lo teníamos antes, lo conservamos
    if datos_previos_sofia:
        campos_persistentes = ["tipo_auto", "modelo_mencionado", "presupuesto"]
        for campo in campos_persistentes:
            if not resultado_sofia.get(campo) and datos_previos_sofia.get(campo):
                resultado_sofia[campo] = datos_previos_sofia[campo]

        # Recalculamos datos_completos nosotros mismos, sin depender del LLM
        tiene_auto = bool(resultado_sofia.get("tipo_auto") or resultado_sofia.get("modelo_mencionado"))
        tiene_presupuesto = bool(resultado_sofia.get("presupuesto"))
        resultado_sofia["datos_completos"] = tiene_auto and tiene_presupuesto

    estado["datos_sofia_acumulados"] = resultado_sofia

    if not resultado_sofia["datos_completos"]:
        estado["historial_agentes"] = historial
        return estado, resultado_sofia["respuesta_al_cliente"]

    # --- PASO 2: Mateo ---
    resultado_mateo = llamar_mateo(
        tipo_auto=resultado_sofia["tipo_auto"],
        modelo_mencionado=resultado_sofia["modelo_mencionado"],
        presupuesto=resultado_sofia["presupuesto"]
    )
    historial.append({"agente": "Mateo", "datos": resultado_mateo})

    # --- PASO 3: Valentina (solo si Mateo lo requiere) ---
    resultado_valentina = None
    if resultado_mateo["requiere_valentina"]:
        resultado_valentina = llamar_valentina(
            precio_lista=resultado_mateo["precio_lista"],
            sentimiento=resultado_sofia["sentimiento"],
            brecha_presupuesto=resultado_mateo["brecha_presupuesto"],
            limite_maximo=LIMITE_DESCUENTO_PCT,
            reintento=False
        )
        historial.append({"agente": "Valentina", "datos": resultado_valentina})

    # --- PASO 4: Alex valida todo ---
    resultado_alex = llamar_alex(
        estado_sofia=resultado_sofia,
        estado_mateo=resultado_mateo,
        estado_valentina=resultado_valentina,
        limite_maximo=LIMITE_DESCUENTO_PCT,
        inventario_real=INVENTARIO
    )
    historial.append({"agente": "Alex", "datos": resultado_alex})

    # --- PASO 5: Ciclo de reintento si Alex rechaza a Valentina ---
    intentos = 0
    while resultado_alex["accion_requerida"] == "reintentar_valentina" and intentos < 2:
        resultado_valentina = llamar_valentina(
            precio_lista=resultado_mateo["precio_lista"],
            sentimiento=resultado_sofia["sentimiento"],
            brecha_presupuesto=resultado_mateo["brecha_presupuesto"],
            limite_maximo=LIMITE_DESCUENTO_PCT,
            reintento=True
        )
        historial.append({"agente": "Valentina (reintento)", "datos": resultado_valentina})

        resultado_alex = llamar_alex(
            estado_sofia=resultado_sofia,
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
# 🚗 Asistente Virtual Multiagente — Concesionario de Autos

Prototipo desarrollado para el Caso 4: Multiagente Conversacional.

Sistema de atención al cliente para un concesionario de autos, donde 4 agentes de IA especializados colaboran entre sí —cada uno con una responsabilidad única— compartiendo memoria de la conversación para resolver la solicitud del cliente de principio a fin.

---

## 📋 Contexto y problema de negocio

Un concesionario necesita un asistente que se comporte como un equipo humano: alguien que reciba al cliente y redacte las respuestas, otro que consulte el inventario real, otro que negocie un descuento de forma gradual si el cliente está molesto o pide una rebaja, y una figura de supervisión que garantice que ninguna decisión (ej. un descuento excesivo) salga sin control.

---

## 🧠 Arquitectura: 4 agentes especializados

| Agente        | Rol                                                                                                                                                                          | Personalidad                          |
| ------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------- |
| **Sofía**     | Única voz ante el cliente. Dividida en **Analista** (extrae intención, tipo de auto, presupuesto y sentimiento) y **Conversadora** (redacta la respuesta formal al cliente)  | Formal, protocolar (trato de "usted") |
| **Mateo**     | Consulta de inventario **interno**. Busca en la base de datos real y entrega los datos estructurados a Sofía. Nunca habla directamente con el cliente                        | Formal, preciso, neutro               |
| **Valentina** | Negociación de precios **interna**. Propone descuentos graduales según el nivel de enojo o solicitud de regateo del cliente (5% → 7% → 10% → 15%, tope máximo: 15%)          | Cercana, entusiasta                   |
| **Alex**      | Gerente supervisor **interno**. Audita las propuestas de los demás agentes antes de que lleguen al cliente; valida el tope de descuento y la coherencia con el catálogo real | Estricto, analítico, 100% interno     |

### 💡 Decisión de diseño: Sofía como interlocutora única

Para dar coherencia comercial al sistema, Mateo y Valentina operan como servicios internos de back-office que devuelven datos estructurados (JSON), sin redactar respuestas directas al cliente. **Sofía es la única voz del concesionario**, lo que garantiza un tono consistente y formal en toda la conversación.

### 💰 Descuento gradual por enojo

Cuando Sofía detecta que el cliente está molesto, Valentina activa una escala progresiva de descuento por turnos enojados consecutivos:

| Turnos consecutivos enojado | Descuento activado |
| --------------------------- | ------------------ |
| 1                           | 5%                 |
| 2                           | 7%                 |
| 3                           | 10%                |
| 4 o más                     | 15% (tope máximo)  |

Si el cliente se calma, el descuento más alto ya ofrecido se mantiene (no se retira una oferta ya presentada).

### 🔁 Memoria compartida — por qué no confiamos solo en el LLM

Para asegurar que el estado del enojo (`consecutive_angry_turns`) y el descuento máximo ofrecido (`descuento_ofrecido_pct`) se mantengan estables entre turnos, la persistencia de datos se resuelve con **código Python determinístico** en `orquestador.py`. El LLM se usa solo para lo que hace bien —clasificación y redacción en lenguaje natural— y el estado de la conversación se garantiza con código, no con IA.

---

## 🛠️ Stack tecnológico

- **Python 3.13**
- **Streamlit** — interfaz de chat conversacional
- **Google Gemini API** (SDK `google-genai`, no el `google-generativeai` deprecado) — modelo `gemini-2.5-flash`
- **python-dotenv** — manejo seguro de credenciales

---

## 📂 Estructura del proyecto

```
concesionario-multiagente/
│
├── app.py              # Interfaz Streamlit (chat con spinner de carga)
├── agentes.py          # Lógica de los 4 agentes (prompts + llamadas a Gemini)
├── orquestador.py      # Flujo completo entre agentes + lógica de enojo/descuento
├── inventario.py       # Base de datos real del concesionario
├── config.py           # Configuración (modelo, límite de descuento 15%)
├── assets/             # Imágenes del proyecto
├── .env                # Credenciales
├── .gitignore
└── requirements.txt
```

---

## ⚙️ Instalación

### 1. Clonar el repositorio

```bash
git clone https://github.com/jdaniege/concesionario-multiagente.git
cd concesionario-multiagente
```

### 2. Instalar dependencias

```bash
pip install google-genai streamlit python-dotenv
```

### 3. Configurar tu API Key de Gemini

Obtén una clave gratuita en [Google AI Studio](https://aistudio.google.com/apikey), luego agrégala a `.env` en la raíz del proyecto:

```
GEMINI_API_KEY=tu_clave_aqui
```

> ⚠️ **Nota sobre cuota gratuita:** el límite gratuito de Gemini es por **proyecto de Google Cloud**, no por API key. Cada mensaje del cliente consume ~4–5 solicitudes (una por agente). Si se agota la cuota, crea un proyecto nuevo en [console.cloud.google.com](https://console.cloud.google.com) y genera una clave desde ahí.

### 4. Ejecutar la aplicación

```bash
py -m streamlit run app.py
```

Esto abrirá la interfaz en `http://localhost:8501` (o el puerto disponible).

---

## 🖼️ Captura de la interfaz

![Captura de la interfaz](assets/image.png)

---

## 🧪 Cómo probar el sistema

El presupuesto **no es obligatorio**. Puedes iniciar la conversación directamente:

```
Cliente: Hola, ¿qué sedanes tienen disponibles?
```

Para ver el flujo de negociación y descuento gradual, prueba con:

```
Cliente: Ese precio está muy caro, no me parece justo
(repite el enojo en varios turnos para ver cómo escala el descuento)
```

Flujo que se activa: **Sofía (Analista)** detecta enojo → **Mateo** busca el inventario → **Valentina** escala el descuento → **Alex** valida que no supere el 15% → **Sofía (Conversadora)** redacta la respuesta final al cliente.

---

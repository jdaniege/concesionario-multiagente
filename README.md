# 🚗 Asistente Virtual Multiagente — Concesionario de Autos

Prototipo desarrollado para el **Assessment Center de Spark Next Talent Lab (BRM)** — Caso 4: Multiagente Conversacional.

Sistema de atención al cliente para un concesionario de autos, donde 4 agentes de IA especializados colaboran entre sí —cada uno con una responsabilidad única— compartiendo memoria de la conversación para resolver la solicitud del cliente de principio a fin.

---

## 📋 Contexto y problema de negocio

Un concesionario necesita un asistente que se comporte como un equipo humano: alguien que reciba al cliente, otro que consulte el inventario real, otro que negocie un descuento si el cliente está molesto o pide una rebaja, y una figura de supervisión que garantice que ninguna decisión (ej. un descuento excesivo) salga sin control.

---

## 🧠 Arquitectura: 4 agentes especializados

| Agente | Rol | Personalidad |
|---|---|---|
| **Sofía** | Recepcionista — saluda, detecta intención, tipo de auto, presupuesto y sentimiento del cliente | Formal, protocolar (trato de "usted") |
| **Mateo** | Consulta de inventario — busca en la base de datos real, nunca inventa autos que no existen | Formal, preciso, neutro |
| **Valentina** | Ventas/Descuento — propone un descuento fijo del 10% si detecta molestia, brecha de presupuesto, o solicitud explícita | Cercana, entusiasta (trato de "tú") |
| **Alex** | Gerente/Supervisor — audita las respuestas de los otros 3 agentes antes de enviarlas al cliente; valida el tope de descuento y la coherencia con el inventario real | Estricto, analítico, 100% interno (nunca habla con el cliente) |

El diagrama completo del flujo (incluyendo el ciclo de reintento cuando Alex rechaza un descuento) está disponible por separado en `diagrama_flujo.png`.

### 💡 Decisión de diseño destacada: Alex como capa de gobernanza

Más allá de lo pedido en el reto original, se incorporó a **Alex** como una capa adicional de control de calidad —no solo orquestación funcional, sino **gobernanza sobre decisiones de IA que afectan dinero**. Esto resuelve un problema real de sistemas de IA en producción: evitar que un agente "regale" un descuento fuera de política, o que "alucine" datos de inventario que no existen.

### 🔁 Memoria compartida — por qué no confiamos solo en el LLM

En vez de depender de que Gemini "recuerde" perfectamente el contexto entre turnos (poco confiable en la práctica), la persistencia de datos entre mensajes se resuelve con **fusión determinística en Python** (`orquestador.py`). El LLM se usa solo para lo que hace bien —lenguaje natural, clasificación, redacción— y el estado de la conversación se garantiza con código, no con IA.

---

## 🛠️ Stack tecnológico

- **Python 3.13**
- **Streamlit** — interfaz de chat + panel de explicabilidad en tiempo real
- **Google Gemini API** (SDK `google-genai`, no el `google-generativeai` deprecado) — modelo `gemini-2.5-flash`
- **python-dotenv** — manejo seguro de credenciales

---

## 📂 Estructura del proyecto

```
concesionario-multiagente/
│
├── app.py              # Interfaz Streamlit (chat + panel de explicabilidad)
├── agentes.py          # Lógica de los 4 agentes (prompts + llamadas a Gemini)
├── orquestador.py       # Flujo completo entre agentes + ciclo de reintento
├── inventario.py        # Base de datos simulada del concesionario
├── config.py            # Configuración (modelo, límite de descuento)
├── .env                 # Credenciales (NO se sube al repositorio)
├── .gitignore
└── requirements.txt
```

---

## ⚙️ Instalación

### 1. Clonar el repositorio e instalar dependencias

```bash
pip install google-genai streamlit python-dotenv
```

### 2. Configurar tu API Key de Gemini

Obtén una clave gratuita en [Google AI Studio](https://aistudio.google.com/apikey), luego crea un archivo `.env` en la raíz del proyecto:

```
GEMINI_API_KEY=tu_clave_aqui
```

> ⚠️ **Nota sobre cuota gratuita:** el límite gratuito de Gemini es por **proyecto de Google Cloud**, no por API key. Cada mensaje del cliente consume ~4 solicitudes (una por agente). Si se agota la cuota, es necesario crear un proyecto nuevo en [console.cloud.google.com](https://console.cloud.google.com) y generar una clave desde ahí — no basta con generar otra clave dentro del mismo proyecto.

### 3. Ejecutar la aplicación

```bash
streamlit run app.py
```

Esto abrirá la interfaz en `http://localhost:8501` (o el puerto disponible).

---

## 🖼️ Capturas de la interfaz

*(Espacio reservado para 1-2 capturas de pantalla de la app corriendo: el chat en funcionamiento y el panel de explicabilidad mostrando el historial de agentes.)*

---

## 🧪 Cómo probar el sistema

Ejemplo de conversación para ver el flujo completo activarse (incluyendo el descuento):

```
Cliente: Hola, busco un carro deportivo, presupuesto 175000000, está muy caro necesito un descuento
```

Esto debería activar: Sofía (detecta datos) → Mateo (encuentra el Camaro) → Valentina (propone 10%) → Alex (aprueba o rechaza según el límite configurado en `config.py`).

---

## 📊 Rúbrica de evaluación — cómo se cubre cada criterio

| Criterio | Cómo se cubre |
|---|---|
| Investigación y Propuesta | Arquitectura documentada con justificación de cada decisión (ver sección de arquitectura arriba) |
| Claridad y Comunicación | Código comentado por secciones, este README, diagrama de flujo por separado |
| Ejecución y Funcionalidad | Flujo end-to-end probado: detección de intención → consulta de inventario → negociación → aprobación |
| Calidad de código | Separación de responsabilidades, sin duplicación de lógica de parseo, manejo de errores con reintentos |
| Creatividad (bonus) | Alex como agente de gobernanza, no solo de orquestación |

---

## 👤 Autor

Desarrollado por **Jesús Daniel Gallo Espitia** para el proceso de selección de Spark Next Talent Lab (BRM).


import os
from dotenv import load_dotenv

load_dotenv()  # Carga las variables definidas en el archivo .env

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
MODELO_GEMINI = "gemini-2.5-flash"

# Regla de negocio: descuento máximo que Alex permitirá aprobar
LIMITE_DESCUENTO_PCT = 10
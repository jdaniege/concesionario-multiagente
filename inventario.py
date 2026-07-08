# =========================================================
# inventario.py
# Fuente de verdad del catálogo de autos. Toda consulta de
# disponibilidad/precio pasa por aquí (código determinístico,
# NUNCA por el LLM) para garantizar que Mateo jamás invente datos.
# =========================================================

INVENTARIO = [
    {
        "modelo": "Toyota Corolla",
        "tipo": "sedán",
        "precio": 95000000,
        "colores": ["blanco", "negro", "gris"],
        "stock": 4
    },
    {
        "modelo": "Renault Logan",
        "tipo": "sedán",
        "precio": 62000000,
        "colores": ["blanco", "gris"],
        "stock": 3
    },
    {
        "modelo": "Nissan Sentra",
        "tipo": "sedán",
        "precio": 88000000,
        "colores": ["negro", "azul", "blanco"],
        "stock": 3
    },
    {
        "modelo": "Mazda CX-5",
        "tipo": "SUV",
        "precio": 130000000,
        "colores": ["azul"],
        "stock": 1
    },
    {
        "modelo": "Kia Sportage",
        "tipo": "SUV",
        "precio": 145000000,
        "colores": ["negro", "blanco", "gris"],
        "stock": 3
    },
    {
        "modelo": "Hyundai Tucson",
        "tipo": "SUV",
        "precio": 138000000,
        "colores": ["gris", "blanco"],
        "stock": 2
    },
    {
        "modelo": "Chevrolet Camaro",
        "tipo": "deportivo",
        "precio": 180000000,
        "colores": ["negro", "rojo"],
        "stock": 2
    },
    {
        "modelo": "Ford Mustang",
        "tipo": "deportivo",
        "precio": 220000000,
        "colores": ["rojo"],
        "stock": 1
    },
    {
        "modelo": "Dodge Challenger",
        "tipo": "deportivo",
        "precio": 210000000,
        "colores": ["negro", "amarillo"],
        "stock": 2
    },
    {
        "modelo": "BMW Serie 4",
        "tipo": "deportivo",
        "precio": 260000000,
        "colores": ["blanco", "negro", "gris"],
        "stock": 3
    },
]


def buscar_por_modelo(nombre_modelo):
    """Busca un auto exacto por nombre de modelo (coincidencia parcial, sin distinguir mayúsculas)."""
    for auto in INVENTARIO:
        if nombre_modelo.lower() in auto["modelo"].lower():
            return auto
    return None


def buscar_por_tipo(tipo):
    """Devuelve todos los autos que coinciden con un tipo (sedán, SUV, deportivo)."""
    return [auto for auto in INVENTARIO if auto["tipo"] == tipo]
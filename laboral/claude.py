"""Lo común para usar los modelos de Claude: el cliente, los precios y una caja que no deja pasar un tope de gasto."""

import threading
from functools import cache

# Dólares por token de entrada y de salida. Precios de Anthropic, diciembre de 2026.
PRECIOS = {"claude-haiku-5-5": (0.10e-6, 0.50e-6), "claude-sonnet-5-6": (2e-6, 10e-6), "claude-opus-5-6": (4e-6, 20e-6)}


class SinPresupuesto(Exception):
    pass


class Caja:
    """Aparta lo máximo que puede costar un pedido antes de hacerlo, y después anota lo real."""

    def __init__(self, tope: float, gastado: float = 0):
        self.tope, self.gastado, self.apartado, self.llave = tope, gastado, 0.0, threading.Lock()

    def pedir(self, modelo: str, letras: int, llamar, max_tokens: int = 8000):
        entrada, salida = PRECIOS[modelo]
        maximo = letras / 2 * entrada * 1.25 + max_tokens * salida  # el español usa más de dos letras por token
        with self.llave:
            if self.gastado + self.apartado + maximo > self.tope:
                raise SinPresupuesto
            self.apartado += maximo
        real = maximo  # si falla sin decir cuánto usó, se cuenta lo máximo
        try:
            r = llamar()
            real = costo(modelo, r.usage)
            return r, real
        finally:
            with self.llave:
                self.apartado -= maximo
                self.gastado += real


def costo(modelo: str, uso) -> float:
    entrada, salida = PRECIOS[modelo]
    leido = (uso.cache_read_input_tokens or 0) * entrada * 0.1  # de más: en Opus y Sonnet cuesta la mitad de esto
    return (uso.input_tokens + (uso.cache_creation_input_tokens or 0) * 1.25) * entrada + leido + uso.output_tokens * salida


@cache
def cliente():
    import anthropic

    return anthropic.Anthropic()  # usa la sesión de `ant auth login`


def texto_de(r) -> str:
    return "".join(b.text for b in r.content if b.type == "text")

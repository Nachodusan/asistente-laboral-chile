"""Los totales de la medición, sin textos: esto sí va a git y lo muestra la página."""


def resumir(resultado: dict[str, list[dict]]) -> dict:
    def hasta(casos, n):
        return sum(1 for c in casos if c["puesto"] and c["puesto"] <= n)
    return {"preguntas": len(next(iter(resultado.values()))),
            "busquedas": [{"nombre": k, "primero": hasta(c, 1), "primeros_5": hasta(c, 5), "primeros_20": hasta(c, 20)}
                          for k, c in resultado.items()]}

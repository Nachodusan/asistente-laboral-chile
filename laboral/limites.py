"""Cuánto puede usar cada persona por día y cuánto se puede gastar en total.

La cuenta vive en la base: sobrevive a un reinicio y sirve aunque haya varios servidores.
De cada persona se guarda solo un código que cambia todos los días, nunca su dirección de internet.
"""

import hashlib
import hmac
import ipaddress
import os
import secrets
from decimal import Decimal

from asistente.base import conectar

HOY = "(now() AT TIME ZONE 'America/Santiago')::date"
TABLAS = """
CREATE TABLE IF NOT EXISTS uso_sal (dia date PRIMARY KEY, sal text NOT NULL);
CREATE TABLE IF NOT EXISTS uso_personas (
    dia date, persona text, tipo text, cantidad int NOT NULL, PRIMARY KEY (dia, persona, tipo));
CREATE TABLE IF NOT EXISTS uso_gasto (dia date PRIMARY KEY, dolares numeric NOT NULL, respuestas int NOT NULL)"""

# Dólares por token de Qwen/Qwen4-Max en DeepInfra. Si se cambia de modelo, hay que cambiarlos.
PRECIO_ENTRADA, PRECIO_SALIDA = Decimal("0.000001413"), Decimal("0.00000424")
LETRAS_POR_TOKEN = 2.5  # en español son más de 3: a propósito calcula de más


def tope(tipo: str) -> int:
    """Buscar no cuesta plata, así que se permite más que redactar."""
    return int(os.environ.get("RESPUESTAS_POR_PERSONA", 10)) * (3 if tipo == "buscar" else 1)


def gasto_diario() -> Decimal:
    return Decimal(os.environ.get("GASTO_DIARIO_USD", "0.50"))


class SinCupo(Exception):
    """La persona llegó a su límite del día."""


class SinPresupuesto(Exception):
    """Entre todos se llegó al tope de gasto del día."""


def preparar() -> None:
    with conectar() as con:
        con.execute(TABLAS)


def codigo(con, direccion: str) -> str:
    """El código de hoy de una dirección. Al cambiar el día se borra la sal, y con ella el vínculo."""
    fila = con.execute(f"SELECT sal FROM uso_sal WHERE dia = {HOY}").fetchone()
    if not fila:
        con.execute(f"DELETE FROM uso_sal WHERE dia < {HOY}")
        con.execute(f"DELETE FROM uso_personas WHERE dia < {HOY}")
        con.execute(f"INSERT INTO uso_sal VALUES ({HOY}, %s) ON CONFLICT DO NOTHING", (secrets.token_hex(32),))
        fila = con.execute(f"SELECT sal FROM uso_sal WHERE dia = {HOY}").fetchone()
    try:
        ip = ipaddress.ip_address(direccion)
        if ip.version == 6:  # una casa recibe miles de direcciones IPv6: cuenta la red
            direccion = str(ipaddress.ip_network(f"{ip}/64", strict=False))
    except ValueError:
        pass
    return hmac.new(fila[0].encode(), direccion.encode(), hashlib.sha256).hexdigest()[:32]


def contar(direccion: str, tipo: str) -> str:
    """Suma una consulta en una sola orden: dos pedidos a la vez no pueden pasar el tope. Devuelve el código."""
    with conectar() as con:
        persona = codigo(con, direccion)
        sumada = con.execute(
            f"""INSERT INTO uso_personas AS u VALUES ({HOY}, %s, %s, 1)
                ON CONFLICT (dia, persona, tipo) DO UPDATE SET cantidad = u.cantidad + 1 WHERE u.cantidad < %s
                RETURNING cantidad""", (persona, tipo, tope(tipo))).fetchone()
    if not sumada:
        raise SinCupo
    return persona


def devolver(persona: str, tipo: str) -> None:
    """Si no hubo respuesta, la consulta no se le descuenta a la persona."""
    with conectar() as con:
        con.execute(f"UPDATE uso_personas SET cantidad = cantidad - 1 WHERE dia = {HOY} AND persona = %s AND tipo = %s AND cantidad > 0",
                    (persona, tipo))


def costo(entrada: int, salida: int) -> Decimal:
    return entrada * PRECIO_ENTRADA + salida * PRECIO_SALIDA


def costo_maximo(mensajes: list[dict], salida: int) -> Decimal:
    return costo(int(sum(len(m["content"]) for m in mensajes) / LETRAS_POR_TOKEN) + 100, salida)


def apartar(maximo: Decimal) -> object:
    """Aparta lo más que puede costar una respuesta, antes de pedirla. Devuelve el día en que se anotó."""
    if maximo <= gasto_diario():
        with conectar() as con:
            fila = con.execute(
                f"""INSERT INTO uso_gasto AS g VALUES ({HOY}, %s, 1)
                    ON CONFLICT (dia) DO UPDATE SET dolares = g.dolares + EXCLUDED.dolares, respuestas = g.respuestas + 1
                    WHERE g.dolares + EXCLUDED.dolares <= %s RETURNING dia""", (maximo, gasto_diario())).fetchone()
        if fila:
            return fila[0]
    raise SinPresupuesto


def ajustar(dia, maximo: Decimal, real: Decimal) -> None:
    """Cambia lo apartado por lo que costó de verdad. Con 0, tampoco cuenta como respuesta."""
    with conectar() as con:
        con.execute("UPDATE uso_gasto SET dolares = dolares - %s + %s, respuestas = respuestas - %s WHERE dia = %s",
                    (maximo, real, 0 if real else 1, dia))

"""De qué trata cada artículo del seguro de cesantía, en palabras de todos los días.

Solo sirve para encontrar el artículo: el modelo que responde y la página muestran siempre el texto de la ley.
Lo escribió Claude leyendo cada artículo. Si la ley cambia, hay que revisarlo.
"""

CESANTIA = {
    "1": "Qué es el seguro de cesantía, si es obligatorio y quién lo administra (la AFC).",
    "2": "Quiénes tienen seguro de cesantía y quiénes quedan fuera: aprendices, menores de 18 años y pensionados, salvo invalidez parcial o casa particular.",
    "4": "El seguro de cesantía es compatible con la indemnización por años de servicio: se pueden recibir los dos.",
    "5": "Cuánto se cotiza o se descuenta del sueldo para el seguro de cesantía, qué parte pone el trabajador y cuál el empleador, según sea contrato indefinido, a plazo fijo o casa particular.",
    "6": "Sobre qué sueldo se calcula la cotización del seguro de cesantía y cuál es el tope imponible.",
    "7": "Qué pasa con el seguro de cesantía si tengo dos trabajos o más de un empleador, y si pierdo solo uno.",
    "8": "Quién paga la cotización del seguro de cesantía mientras estoy con licencia médica.",
    "9": "Cuánto va a mi cuenta individual de cesantía y por cuántos años se cotiza: el máximo es once.",
    "10": "Cuándo y cómo debe pagar el empleador las cotizaciones del seguro de cesantía, y qué multa tiene si no las declara.",
    "11": "Deuda de cotizaciones del seguro de cesantía: intereses, cobranza al empleador que no pagó y plazo para demandar.",
    "12": "Requisitos para cobrar el seguro de cesantía cuando me quedo sin trabajo: cuántas cotizaciones necesito y por qué motivos debe haber terminado el contrato.",
    "13": "Si me despiden por necesidades de la empresa, el empleador puede descontar de la indemnización lo que él puso en el seguro de cesantía.",
    "14": "Si renuncié, si terminé de común acuerdo o si me despidieron por una falta grave, como robo o inasistencias, igual puedo retirar lo ahorrado en la cuenta individual de cesantía.",
    "15": "Cuánto me pagan cada mes de mi cuenta individual cuando me quedo sin trabajo, en cuántos giros y desde cuándo.",
    "16": "Qué pasa con el seguro de cesantía si encuentro otro trabajo mientras lo cobro: retirar ese mes o dejar el saldo guardado.",
    "17": "Mi empleador no pagó las cotizaciones y por eso no puedo cobrar el seguro de cesantía: puedo exigirle que me pague lo que perdí.",
    "18": "Si el trabajador muere, quién cobra la plata de su seguro de cesantía: la persona designada o la familia, como cónyuge, hijos o padres.",
    "19": "Si me pensiono, por vejez, anticipadamente o por invalidez, puedo retirar todo el seguro de cesantía de una vez o pasarlo a la AFP.",
    "20": "Salud y asignación familiar mientras cobro el seguro de cesantía.",
    "23": "Qué parte de la cotización y del aporte del Estado va al Fondo de Cesantía Solidario.",
    "24": "Requisitos para usar el Fondo de Cesantía Solidario cuando me despiden y mi cuenta no alcanza, y cuántas veces se puede usar en cinco años.",
    "25": "Cuánto paga cada mes el Fondo de Cesantía Solidario cuando me quedo sin trabajo y por cuántos meses.",
    "27": "Castigo por cobrar el seguro de cesantía con engaño o fraude, por ejemplo si trabajo y digo que estoy cesante.",
    "28": "Cuándo pierdo el Fondo de Cesantía Solidario: si no busco empleo, rechazo una oferta o una capacitación, o no voy a las entrevistas.",
    "29": "El seguro de cesantía se paga cada mes, no paga impuestos ni cotizaciones, y no se puede cobrar trabajando.",
    "47": "Se puede recibir el Fondo de Cesantía Solidario junto con ayudas de la municipalidad.",
    "48": "Seguro de cesantía y contrato colectivo con indemnización pactada por término de contrato.",
    "49": "No se puede tener el antiguo subsidio de cesantía del Estado y el seguro de cesantía a la vez.",
    "50": "Si me pueden embargar el seguro de cesantía por deudas o pensión de alimentos, y si paga impuestos.",
    "51": "Qué papeles debo presentar para cobrar el seguro de cesantía: finiquito, carta de renuncia o aviso de despido, y cómo elegir el Fondo Solidario.",
    "52": "Si demandé por despido injustificado o me autodespedí, puedo retirar el seguro de cesantía mientras dura el juicio.",
    "54": "Si la empresa quiebra, qué prioridad tiene el pago de lo que me debe el empleador.",
}

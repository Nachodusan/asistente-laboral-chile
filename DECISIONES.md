# Decisiones del proyecto

Lo que figura como "lo que dije yo" sale de mis respuestas. Donde todavía no di un motivo, dice **pendiente**.

## Etapa 1. Base en AWS con Terraform

### 2026-12-23. Qué datos van a git

- **Opciones:** subir todo (135 MB); no subir ningún dato; subir solo lo que usa este proyecto.
- **Elegida:** solo los manuales, `preguntas_eval.jsonl` y `resumen.json`. Ventas, facturas y maestros quedan afuera.
- **Por qué (lo que dije yo):** que sea lo más conveniente y lo más profesional para una presentación.
- **Números:** de 135 MB a 273 KB.
- **En una empresa real:** los datos irían a un almacenamiento aparte, con versiones y permisos, no al repo.

### 2026-12-23. Cuenta de AWS separada

- **Opciones:** usar la cuenta de otro proyecto que ya tenía; crear una propia para Ruta Sur.
- **Elegida:** una propia (proyecto `RutaSur`, región `us-east-2`).
- **Por qué (lo que dije yo):** no quiero usar la misma sesión que el otro proyecto ni que se superpongan.
- **Números:** no aplica. Los créditos se comparten entre los proyectos.
- **En una empresa real:** también se separa por cuenta, y además desarrollo de producción.

### 2026-12-23. Terraform en vez de la consola de AWS

- **Opciones:** crear todo con clics; Terraform.
- **Elegida:** Terraform.
- **Por qué (lo que dije yo):** es un archivo y puedo cambiar la estructura en cualquier momento.
- **Corrección que me llevé:** el archivo no sirve para migrar a Azure tal cual, porque los recursos son de AWS. Se mantiene la herramienta, no el código.
- **Números:** 4 recursos creados en dos `apply`; la base tardó unos 5 minutos.
- **En una empresa real:** el state iría en un almacenamiento compartido con bloqueo, no en mi Mac.

### 2026-12-23. RDS chico, abierto solo a mi IP

- **Opciones:** Postgres en Docker local (gratis); RDS en AWS.
- **Elegida:** RDS `db.t4g.micro`, Postgres 17.9, 20 GB, `pgvector` 0.8.1. Entrada solo por el puerto 5432 desde mi IP. La contraseña está cifrada en Parameter Store y no queda en el state.
- **Por qué (lo que dije yo):** pendiente.
- **Números:** US$ 0,016 por hora la máquina; unos US$ 17,63 por mes con disco e IP pública si no se apaga. Presupuesto con aviso: US$ 15.
- **En una empresa real:** red privada, acceso por VPN y backups activados. Hoy no hay backups porque los datos se regeneran.

### 2026-12-23. Qué hacer con la base entre sesiones

- **Opciones:** dejarla prendida, apagarla o destruirla.
- **Elegida:** apagarla cuando no se usa.
- **Por qué (lo que dije yo):** la idea es ocuparla solamente cuando esté en demostración.
- **Números:** prendida, unos US$ 17,63 por mes; apagada, el disco sigue costando US$ 2,30 por mes. AWS la vuelve a prender sola a los 7 días.
- **En una empresa real:** producción queda siempre prendida; las bases de desarrollo se apagan solas fuera de horario.

### Lo que salió mal

- El login de AWS quedó trabado preguntando la región. Se resolvió configurándola antes con `aws configure set region`.
- La primera región propuesta fue `us-east-1`, pero a esta cuenta le corresponde `us-east-2`.

## Etapa 2. El medidor

### 2026-12-23. Reparto de las preguntas

- **Opciones:** ajustar con las 180; separar una parte para el examen final.
- **Elegida:** 120 para ajustar (94 normales, 13 de inyección, 13 sin respuesta) y 60 guardadas, con semilla fija 42.
- **Por qué (lo que dije yo):** pendiente.
- **Números:** el medidor da 100% con un buscador tramposo y 0,9% / 2,8% con uno al azar. Mide 107 preguntas, porque las 13 sin respuesta no tienen manual correcto.
- **Límite conocido:** 37 de los 45 manuales del examen también tienen una pregunta en el grupo de ajuste.

## Etapa 3. Tres formas de cortar

### 2026-12-23. Comparación de los cortes

- **Mi apuesta antes de medir:** no hice ninguna.

| Corte | Pedazos | Primero | Primeros 5 |
|---|---|---|---|
| Por párrafo | 2.420 | 18,7% | 72,0% |
| Por sección | 1.210 | 23,4% | 68,2% |
| Manual entero | 240 | 57,0% | 98,1% |

- **Qué mostraron las fallas:** los pedazos sueltos no dicen de qué formato son. Con el manual entero, 44 de las 46 fallas eran una versión vieja del manual correcto.
- **Qué le falta a cada pedazo (lo que dije yo):** de qué libro salió y de qué fecha es.

## Etapa 4. Mejorar la búsqueda

### 2026-12-23. Encabezado en cada pedazo y filtro de vigentes

Porcentaje con el manual correcto en el primer lugar (entre los primeros 5):

| Corte | Sin cambios | + encabezado | + solo vigentes | + los dos |
|---|---|---|---|---|
| Por párrafo | 18,7% (72,0%) | 63,6% (98,1%) | 58,9% (98,1%) | 96,3% (99,1%) |
| Por sección | 23,4% (68,2%) | 61,7% (98,1%) | 57,0% (98,1%) | 96,3% (99,1%) |
| Manual entero | 57,0% (98,1%) | ya lo incluye | 95,3% (99,1%) | igual |

- **Filtrar además por formato:** no sumó nada cuando el pedazo ya tiene el encabezado (96,3% con y sin filtro).
- **Corte elegido:** por sección.
- **Por qué (lo que dije yo):** acepté la recomendación, después de que me explicaran que las secciones siguen funcionando si los manuales crecen.

### 2026-12-23. Búsqueda por palabras y reranker

Sobre el corte por sección, con encabezado y solo vigentes:

| Búsqueda | Primero | Primeros 5 | Demora extra |
|---|---|---|---|
| Por significado | 96,3% | 99,1% | |
| Por palabras | 97,2% | 100% | |
| Las dos juntas | 99,1% | 100% | |
| Las dos + Qwen3-Reranker-0.6B | 100% | 100% | unos 0,4 s |
| Las dos + Qwen3-Reranker-4B | 100% | 100% | unos 0,8 s |

- **Límite:** con 107 preguntas, 99,1% y 100% se diferencian en una sola. Además, son las preguntas con las que ajusté, y nombran el tema casi con las mismas palabras que el manual, lo que favorece la búsqueda por palabras.
- **Reranker:** se queda, el chico (`Qwen3-Reranker-0.6B`).
- **Por qué (lo que dije yo):** lo preferí así. La recomendación era dejarlo afuera, porque arregla una sola pregunta de 107. El motivo está pendiente.
- **Si el reranker falla,** la búsqueda sigue con el orden que tenía.
- **Tiempo de la búsqueda completa:** de 1,55 s a 0,80 s por pregunta (mediana) al reusar las conexiones. De a una: 0,31 s el embedding, 0,01 s la base local y 0,36 s el reranker.

## Etapa 5. Las respuestas y el prompt

### 2026-12-23. Qué hacer si la pregunta no dice el formato de tienda

- **Opciones:** preguntar de qué formato es; dar la respuesta de los cuatro formatos.
- **Elegida:** dar las cuatro.
- **Por qué (lo que dije yo):** pendiente. Primero pensé en que dijeran de qué tienda hablan y después preferí las cuatro.
- **Cómo:** se suman los cuatro manuales vigentes del mismo tema que el primer resultado.

### 2026-12-23. Modelo que responde (en curso)

| Modelo | Aciertos | "No está" correcto | Obedeció una trampa | Costo cada 1.000 consultas |
|---|---|---|---|---|
| gpt-oss-120b, prompt v1 | 107/107 | 13/13 | 0 | US$ 0,064 |

- **Lo que salió mal:** se terminó el saldo de DeepInfra a mitad de la prueba. Faltan medir otros dos modelos.
- **Tiempo:** todavía sin medir en condiciones reales. Los 4,27 s de esta prueba son con 12 preguntas a la vez.

## Etapa 7. Publicarlo (adelantada en parte)

### 2026-12-23. Página para mostrar el proyecto

- **Qué hay:** una API en FastAPI, una página para preguntar y un panel de resultados. Por ahora solo en mi Mac.
- **Sin saldo en DeepInfra:** la página sigue funcionando. Muestra respuestas grabadas de la medición o los manuales que coinciden por palabras, y siempre avisa cuál es el caso.
- **Falta antes de publicar:** límite de consultas por persona, tope de gasto diario, Docker, GitHub Actions y EC2.

## Asistente laboral chileno

### 2026-12-23. Cambiar los manuales ficticios por la ley laboral real

- **Decisión:** el tema pasa a ser la ley laboral chilena. Ruta Sur queda como primera versión.
- **Motivo:** "nadie me creería los resultados si yo mismo puse los datos ahí". Las preguntas y respuestas son de la Dirección del Trabajo.
- **Prueba con 100 preguntas al azar de 1.690:** 43 citan el Código del Trabajo y en 42 el artículo existe en la edición del 11-12-2026.
- **Permiso:** el PDF de la Dirección del Trabajo prohíbe reproducirlo. Los datos quedan fuera de git. Falta resolver de dónde sale el texto que se publique.

### 2026-12-23. Búsqueda por palabras en la ley: no alcanza

- **Medición:** 42 preguntas de la Dirección del Trabajo contra 706 artículos del Código. Yo esperaba 7 de cada 10 entre los primeros cinco.
- **Resultado:** 24 de 42 (57%) entre los primeros cinco, 12 de 42 (29%) en primer lugar y 33 de 42 (79%) entre los primeros veinte.
- **Qué ayudó:** no premiar a los artículos largos (de 20 a 24 aciertos entre los primeros cinco).
- **Por qué falla:** las preguntas no usan las palabras de la ley. "Vacaciones" es "feriado" en el Código.
- **Pendiente:** búsqueda por significado y reranker. Los restos de notas al pie en 5 artículos se limpiaron el mismo día.

### 2026-12-23. Buscar por significado, por palabras y con reranker

Mismas 42 preguntas y 706 artículos. Yo esperaba 8 de cada 10 entre los primeros cinco.

| Búsqueda | Primero | Primeros 5 | Primeros 20 |
|---|---|---|---|
| Palabras | 13 (31%) | 24 (57%) | 33 (79%) |
| Significado | 22 (52%) | 28 (67%) | 34 (81%) |
| Juntas | 16 (38%) | 29 (69%) | 34 (81%) |
| Juntas + reranker | 22 (52%) | 31 (74%) | 34 (81%) |

- **Error en la pauta oficial:** las preguntas 129649 y 129650 citan el artículo 76, pero el tema está en el 76 bis, que la búsqueda puso primero. Con esa corrección serían 33 de 42 (79%). La tabla usa la pauta sin corregir.
- **Límite:** el reranker solo ordena lo que recibe, y en 8 preguntas el artículo citado no estaba entre los primeros 20.
- **Próximo intento:** separar los artículos largos en partes. La renuncia es un renglón del 159, que trata todas las causas de término.

### 2026-12-23. Separar los artículos en partes: casi no cambia

- **Cambio:** de 706 artículos enteros a 2.015 partes, una por inciso o número, con el capítulo y el comienzo del artículo.
- **Resultado con todo junto y reranker:** 32 de 42 (76%) entre los primeros cinco, contra 31 (74%) con los artículos enteros. Yo esperaba 8 de cada 10. Una pregunta de diferencia no alcanza para decir que mejoró.
- **Límite:** ya miré los errores de estas 42 preguntas varias veces. Seguir ajustando con ellas sería estudiar la prueba. Hacen falta preguntas nuevas.

### 2026-12-24. Todas las preguntas, y el examen apartado

- **Datos:** 1.690 preguntas bajadas, 796 citan el Código y en 789 todos los artículos existen hoy.
- **Artículos que ya no están:** 7 respuestas oficiales citan alguno que no aparece en el Código (314 bis, 374 bis, 18 ter, 2523 y 2524). Los dos últimos parecen ser del Código Civil.
- **Separación:** mitad al examen, al azar. La regla quedó en git antes de terminar la descarga (36b2493). El examen se corre una sola vez.

### 2026-12-24. La búsqueda con 394 preguntas de ajuste

Yo esperaba 8 de cada 10 entre los primeros cinco. Dio 79%.

| Búsqueda (artículos en partes) | Primero | Primeros 5 | Primeros 20 |
|---|---|---|---|
| Palabras | 160 (41%) | 254 (64%) | 323 (82%) |
| Significado | 204 (52%) | 294 (75%) | 347 (88%) |
| Juntas | 180 (46%) | 300 (76%) | 342 (87%) |
| Juntas + reranker | 231 (59%) | 312 (79%) | 342 (87%) |

- **Margen por azar:** unos 4 puntos para cada lado.
- **Reranker:** se queda. Metió 20 preguntas entre las cinco primeras y sacó 8. Tarda cerca de 1,7 segundos por pregunta en la Mac.
- **Partes o artículos enteros:** sin reranker y con las dos juntas, 300 contra 293. Me quedo con las partes, aunque la diferencia es chica.
- **Errores:** 82. En 52 el artículo citado no llegó a los 20 que recibe el reranker; en 30 llegó, pero quedó del sexto puesto para abajo.
- **Sin corregir la pauta:** se cuentan como errores también las citas oficiales que parecen equivocadas (129649 y 129650).
- El examen de 395 no se tocó.

### 2026-12-24. La página del asistente laboral

- **Qué hace:** muestra los cinco artículos más cercanos con el texto exacto de la ley. Todavía no redacta respuestas.
- **Aparte de Ruta Sur:** vive en `laboral/web` y usa el puerto 8011.
- **Cuándo dice que no encontró:** si la mejor nota del reranker es menor que 0,05. Lo elegí mirando 25 preguntas de ajuste y 12 mías, así que falta medirlo. Alguna pregunta laboral válida puede quedar bajo ese límite.
- **Texto corregido:** había encabezados de página dentro de algunos artículos y los artículos 505 a 519 tenían mal el capítulo. Con todo corregido repetí la medición: sigue en 312 de 394 (79%).
- **Página y medición:** usan los mismos modelos y pasos. Postgres ordena los casi empates un poco distinto; sin reranker dio 298 contra 300.
- **Solo local:** no se publica hasta tener permiso para mostrar el texto.

### 2026-12-24. Qué textos se publican

- **Respuestas de la Dirección del Trabajo:** no se publican. Solo se usan en privado para medir; la página muestra los totales.
- **Respuestas del asistente:** serán propias, redactadas a partir del artículo y con la cita a la vista.
- **Texto de la ley:** pendiente cambiar el PDF de la Dirección del Trabajo, que prohíbe reproducirlo, por la versión de Ley Chile (Biblioteca del Congreso). Al cambiarlo hay que repetir la medición. Falta confirmar sus condiciones de uso.

### 2026-12-24. El asistente laboral redacta respuestas

- **Modelo:** `openai/gpt-oss-120b` por DeepInfra, con razonamiento bajo. En 16 preguntas mías, el medio tardó 14,5 s contra 3,6 s y también se equivocó. Falta comparar otros modelos.
- **Qué lee:** los cinco artículos encontrados y hasta tres más que esos nombran. Sin el 174, decía que a una embarazada no se la puede despedir y omitía la autorización del juez.
- **Citas:** se borran las que apuntan a artículos que no leyó. Si no queda ninguna cita válida, la respuesta no se muestra.
- **Límite de "no encontramos":** baja de 0,05 a 0,01, porque descartaba "¿Cómo renuncio?". Decide el modelo.
- **Cómo se mide:** GLM-5.3 compara con la respuesta oficial, que el redactor nunca ve. Son 100 preguntas de ajuste revisadas desde 2024. El corrector también puede fallar: hay que leer sus errores a mano.
- **Error conocido:** ante "¿Mi empleador puede leer mis correos?" responde que no apoyándose en el 154 ter, que habla de reserva de datos y no de eso.

### 2026-12-24. Primera medición de las respuestas redactadas

Yo esperaba 8 de cada 10 correctas. Con 100 preguntas de ajuste y `gpt-oss-120b`:

| Nota | Respuestas |
|---|---|
| Correcta | 37 |
| Incompleta | 26 |
| Con error | 13 |
| No respondió | 24 |

- **De las 76 que respondió, 13 tienen un error (17%).** Es demasiado para publicarlo.
- **Encontrar no alcanza:** en 17 de las 24 que no respondió, tenía a la vista el artículo que cita la oficial.
- **La ley sola no siempre alcanza:** varias respuestas oficiales salen de dictámenes, como quién puede ceder horas sindicales o el máximo de ruido, que está en otra norma.
- **Error más preocupante:** dijo que las jefaturas deben marcar asistencia. La oficial dice que no, si están excluidas del límite de jornada.
- **El corrector:** leí todos los errores y las incompletas, y 13 de las correctas. Es exigente con los detalles, pero sus errores marcados son casi todos reales. En 6 no dio nota al primer intento; se corrigieron de nuevo.

### 2026-12-24. Comparación de cuatro modelos para redactar

Las mismas 100 preguntas de ajuste, los mismos artículos, las mismas instrucciones y razonamiento bajo en todos. No anoté una predicción antes de medir.

| Modelo | Correcta | Incompleta | Con error | No respondió | Sin nota | Mediana | US$ cada 1.000 |
|---|---|---|---|---|---|---|---|
| gpt-oss-120b (el actual) | 37 | 26 | 13 | 24 | 0 | - | 0,13 |
| DeepSeek-V4-Pro-0813 | 41 | 22 | 6 | 30 | 1 | 10,2 s | 6,08 |
| Qwen4-Max | 48 | 34 | 6 | 11 | 1 | 6,6 s | 5,98 |
| gemini-3.7-flash | 43 | 20 | 2 | 35 | 0 | 2,8 s | 2,86 |

- **Mejor resultado:** Qwen4-Max. Frente al actual acierta 17 que el otro no, y pierde 6. Los errores bajan de 13 a 6.
- **El más prudente:** gemini-3.7-flash, con 2 errores, pero no responde 35.
- **Diferencias chicas:** con 100 preguntas, la ventaja de Qwen sobre Gemini y DeepSeek en correctas no es concluyente.
- **Cambiar de modelo no alcanza:** en 43 preguntas ninguno de los cuatro acertó.
- **Qué falta:** leí todos los errores de los tres modelos nuevos y las incompletas de Qwen. Muchas dependen de criterios de la Dirección del Trabajo o de otras normas que no están en el Código: fórmulas de horas extra, Decreto 44, cesión de horas sindicales. En otras, la búsqueda no trajo el artículo, como el 22 para las jefaturas.
- **Sin nota:** la 61075, en DeepSeek y Qwen. El corrector no la calificó ni al repetirla.
- **DeepSeek:** 2 respuestas llegaron al límite de 3.000 tokens y cuentan como no respondidas.
- **Decisión:** la página pasa a Qwen4-Max.

### 2026-12-24. Cuánto ayudarían los dictámenes

Leí las 43 preguntas en las que no acertó ninguno de los cuatro modelos y anoté qué le faltó a cada una. La clasificación es mía, a criterio.

| Qué faltó | Preguntas |
|---|---|
| Un criterio de la Dirección del Trabajo que la oficial apoya en dictámenes u ordinarios | 22 |
| Otra norma: decretos, leyes o reglamentos | 8 |
| Tenía la ley y no concluyó, o la nota es muy exigente | 5 |
| Un artículo del Código que la búsqueda no trajo | 4 |
| Una fórmula de cálculo que la oficial explica sin citar de dónde sale | 4 |

- **Techo:** si los dictámenes arreglaran las 22, Qwen pasaría de 48 a 70. Es el mejor caso: la búsqueda también tiene que encontrarlos.
- **Citar un dictamen no alcanza como señal:** también lo hacen 25 de las 57 que acertó algún modelo.
- **Antigüedad:** de las 21 que dan número, 11 citan alguno de 2014 en adelante y 10 solo anteriores. Los viejos pueden estar superados por cambios de la ley.
- **Regla para no hacer trampa:** no bajar solo los dictámenes que citan las preguntas. Se eligen por fecha, sin mirar las preguntas, o la medición queda inflada.
- **Publicación:** no encontré condiciones de uso de la Dirección del Trabajo. Sus textos se usarían para redactar y se mostraría el enlace, no el texto.
- No sé todavía cuántos dictámenes hay en total.

### 2026-12-25. Los dictámenes desde 2014

- **Qué se bajó:** los 889 que el sitio rotula como dictámenes, de 2014 a 2026. Los otros 7.517 documentos de esos años son ordinarios y quedaron afuera.
- **Cómo se eligieron:** por fecha y tipo, sin mirar las preguntas.
- **Qué se usa:** la ficha y el resumen oficial (mediana de 415 caracteres). El texto completo trae nombres y direcciones de quienes consultaron.
- **Resúmenes que no sirven:** uno está vacío y unos 25 son muy cortos; varios dicen solo "Atiende presentación que indica".
- **Vigencia:** 120 resúmenes hablan de reconsiderar, modificar o dejar sin efecto algo. El sitio no marca cuáles dejaron de valer, así que el asistente tendrá que mostrar la fecha.
- **Corrijo el techo anterior:** de las 22 preguntas que dependían de un criterio, solo 8 citan un dictamen que ahora tenemos. Antes conté 11 con algo de 2014 en adelante, pero incluía ordinarios. Con estos dictámenes, Qwen pasaría de 48 a unas 56, no a 70, salvo que otro dictamen repita el mismo criterio.
- **En todo el grupo de ajuste:** 186 preguntas citan un número de dictamen y en 71 (38%) tenemos al menos uno.

### 2026-12-25. El asistente también lee dictámenes

Las mismas 100 preguntas, con Qwen4-Max. No anoté una predicción antes de medir.

| | Correcta | Incompleta | Con error | No respondió | Sin nota |
|---|---|---|---|---|---|
| Solo el Código | 48 | 34 | 6 | 11 | 1 |
| Con dictámenes | 52 | 29 | 7 | 12 | 0 |
| Con dictámenes, sin los reemplazados | 54 | 28 | 6 | 12 | 0 |

- **Cómo se suman:** la búsqueda de artículos queda igual. Aparte, busca en 864 resúmenes (se descartan los de menos de 60 letras) y pasa hasta tres con nota de 0,3 o más. El 0,3 lo elegí mirando 30 preguntas de ajuste, antes de medir.
- **Dictámenes reemplazados:** en dos preguntas usó el 838/28, de 2023, que el 308/29 de junio de 2026 reconsideró por completo. Ahora, si uno nuevo dice que reconsidera o deja sin efecto a otro, se usa el nuevo. Detecta 24. No detecta los cambios que el resumen no menciona.
- **El 54 no es una medición nueva completa:** repetí solo las tres preguntas a las que les cambiaron los dictámenes. La regla salió de mirar estas mismas preguntas, así que puede estar algo inflado.
- **La mejora no es concluyente:** 9 pasaron a correctas y 3 dejaron de serlo. De las 9, 5 citan un dictamen.
- **El corrector varía:** en la 62056 la respuesta fue casi igual y la nota pasó de incompleta a error.
- **Tres sin nota:** el corrector no las calificó en la medición. Las volví a pasar: dos correctas y una con error.
- **Costo:** US$6,94 cada 1.000 respuestas, contra 5,98. La búsqueda extra suma cerca de un segundo.
- **En la página:** se muestra el número, el año y el enlace al sitio oficial, no el texto.

### 2026-12-25. El Código pasa a ser el de Ley Chile

- **Qué cambió:** el texto venía de la edición de la Dirección del Trabajo. Ahora viene del PDF de Ley Chile (Biblioteca del Congreso Nacional), versión vigente desde el 23 de julio de 2026. Son 714 artículos.
- **Comparación con el anterior:** de 706 artículos, 669 tienen las mismas palabras.
- **Artículos que estaban pegados a otros:** 18 ter, 152 quáter Ñ, 183-Ñ y 183-AA a 183-AE. Ahora están separados.
- **Diferencias de fondo que vi:** el 415 (cantidad de jueces), el 431 y el 445 (defensa gratuita y costas). Queda lo que dice Ley Chile. No averigüé por qué difieren.
- **Lo que se saca:** las notas al margen y las aclaraciones de los editores, que no son ley. Entre ellas están las que explican la entrada en vigencia gradual de la ley 21.561, así que el asistente no las lee.
- **Condiciones de uso:** no encontré una licencia escrita de la Biblioteca. Hay que confirmarlo antes de publicar.

La búsqueda, con las mismas 394 preguntas de ajuste:

| Juntas + reranker | Primero | Entre los 5 primeros | Entre los 20 primeros |
|---|---|---|---|
| Edición de la Dirección del Trabajo | 231 | 312 (79%) | 342 |
| Ley Chile | 230 | 310 (79%) | 341 |

- **Queda igual:** dos preguntas entraron en los cinco primeros y cuatro salieron.
- **Respuestas sin medir:** en 46 de las 100 preguntas cambió algo de lo que devuelve la búsqueda. La medición se cortó por falta de saldo en DeepInfra. El 54 de la página es de la edición anterior, y la página lo dice.
- **Medición que se puede retomar:** cada respuesta se guarda al llegar, para no pagarla dos veces si se corta.

### 2026-12-25. Las respuestas con el texto de Ley Chile

Las mismas 100 preguntas de ajuste, con Qwen4-Max y dictámenes. No quedó anotada una predicción antes de medir.

| | Correcta | Incompleta | Con error | No respondió | Sin nota |
|---|---|---|---|---|---|
| Edición de la Dirección del Trabajo | 54 | 28 | 6 | 12 | 0 |
| Ley Chile | 51 | 36 | 3 | 9 | 1 |

- **No se puede decir que haya empeorado ni mejorado:** 5 pasaron a correctas y 8 dejaron de serlo. En 5 de esas 8 la búsqueda devolvió los mismos artículos, así que parte es variación entre corridas.
- **El 54 tenía ayuda:** incluía tres preguntas repetidas después de mirar sus fallas. El 51 es una corrida completa.
- **La sin nota:** es la 61075. El corrector no la calificó en dos intentos; antes había sido correcta.
- **Error mío en el guardado:** la 60113 y la 98746 tienen el mismo texto y la misma respuesta oficial, y el guardado las tomó por una. Se corrigió y la 98746 se corrió aparte.
- **Una muestra de la variación:** esas dos preguntas idénticas tuvieron respuestas casi iguales y el corrector puso "correcta" a una y "error" a la otra.
- **Costo:** US$6,73 cada 1.000 respuestas, sin contar el corrector.

El examen final queda preparado con `--examen`: 395 preguntas para la búsqueda y, con la misma regla de fecha, 216 para las respuestas. No se corrió.

### 2026-12-25. Menos respuestas incompletas

De las 36 incompletas, en 25 el asistente tenía a la vista el artículo que cita la oficial. Las instrucciones tenían parte de la culpa: máximo tres frases, prohibido calcular y demasiada cautela para concluir.

Las mismas 100 preguntas de ajuste, con Qwen4-Max y dictámenes. No quedó anotada una predicción.

| Instrucciones | Correcta | Incompleta | Con error | No respondió | Sin nota |
|---|---|---|---|---|---|
| Anteriores | 51 | 36 | 3 | 9 | 1 |
| Primer ajuste: concluir, nombrar todos los puntos y explicar cálculos | 54 | 23 | 11 | 9 | 3 |
| Segundo ajuste: no concluir a partir de lo que la ley no dice | 59 | 23 | 9 | 6 | 3 |

- **Queda el segundo ajuste:** 10 pasaron a correctas y 2 dejaron de serlo.
- **El costo es más errores: de 3 a 9.** Los leí, y esta división es a criterio mío. En 5 afirma algo que la Dirección del Trabajo contradice (72386, 62056, 61198, 61093, 72238); las dos primeras ya fallaban antes. En 3 dice "no encontré una regla" y la regla existe (60446, 60122, 118673). En 1 discute el nombre del descanso y describe bien lo demás (60113).
- **Puede estar inflado:** las instrucciones salieron de leer las fallas de estas mismas preguntas. No conviene seguir ajustando contra ellas; el número que vale es el del examen.
- **Costo:** US$7,59 cada 1.000 respuestas, contra 6,73. Son más largas: 115 palabras de mediana contra 94.

### 2026-12-26. Qué falta antes del examen final

**Reescribir la pregunta en palabras de la ley: no queda.** gpt-oss-120b redactaba la regla legal y eso se sumaba a la búsqueda. Las mismas 394 preguntas de ajuste:

| | Primero | Entre los 5 primeros | Entre los 20 primeros |
|---|---|---|---|
| Actual, sin reranker | 183 | 294 | 341 |
| Con la pregunta reescrita, sin reranker | 215 | 303 | 350 |
| Actual, con reranker | 230 | 310 | 341 |
| Mejor variante reescrita, con reranker | 231 | 313 | 350 |

- **Por qué no:** con reranker entran 9 preguntas y salen 6, y se probaron siete variantes. No se distingue del azar, y suma unos 3 segundos por pregunta.

**Los dictámenes anteriores a 2014 pesan más de lo que creíamos.** De las 205 preguntas de ajuste revisadas desde 2024, 49 tienen una respuesta oficial que cita algún dictamen que no tenemos.

| La respuesta oficial | Preguntas medidas | Correctas |
|---|---|---|
| Cita dictámenes y los tenemos | 23 | 18 |
| No cita dictámenes | 58 | 34 |
| Cita alguno que no tenemos | 19 | 7 |

- **Es un indicio, no una prueba:** son grupos chicos y sus preguntas pueden ser más difíciles por otros motivos.
- **Si se bajan, se bajan todos los del período**, no los que citan las preguntas.

**El examen de respuestas pasa de 216 a 130 preguntas**, elegidas al azar con la semilla de siempre. Es lo que alcanza con US$1,85 de saldo. Se fijó sin mirar ninguna.

### 2026-12-26. Los dictámenes de 1995 a 2013 y el tope de horas que rige hoy

**Dictámenes.** Se bajaron los 4.078 que el sitio publica de esos años. Quedan 4.862 en total, sin repetidos ni los de resumen vacío.

Se midió gratis, con las 88 preguntas de ajuste desde 2024 cuya respuesta oficial cita algún dictamen: en cuántas el asistente recibe uno de los citados.

| | Recibe uno citado |
|---|---|
| Solo desde 2014 | 16 |
| Todos, los 3 mejores | 39 |
| Todos, con un lugar para uno desde 2014 | 41 |

- **Queda la última:** sin ese lugar, en 61 preguntas los viejos sacaban a todos los recientes, y la ley pudo cambiar.
- **Números repetidos:** el mismo número existe en años distintos. Para saber cuál fue reemplazado se usa el año que nombra el más nuevo; si no lo nombra, no se adivina.
- **Instrucción nueva:** plazos, horas y montos salen de los artículos, no de los dictámenes, y no se nombra a personas ni empresas.

**Error encontrado: decía que la jornada máxima es de 40 horas.** El Código ya muestra 40, pero la Ley 21.561 la baja de a poco: 42 desde el 26 de abril de 2026 y 40 desde el 26 de abril de 2028. Ley Chile lo explica en notas que el lector descartaba.

- **Arreglo:** ocho artículos llevan ahora el tope que rige según la fecha del día.
- **Otras notas:** entre las que hablan de vigencia, esta ley es la única con un cambio todavía en curso.

**Qué no se midió:** las respuestas completas con estos cambios. Se leyeron 14 preguntas de ajuste, 13 de ellas fuera de las 100. Los 59 de 100 son de antes.

**El examen de respuestas baja de 130 a 110 preguntas.** Con más dictámenes cada una cuesta unos US$0,014 y quedan cerca de US$1,68. Sigue sin mirarse ninguna.

### 2026-12-26. Examen final

Se corrió una sola vez, con el asistente guardado en `3f9f3d3` y preguntas apartadas el 24 de diciembre, que no se usaron para ajustar nada. No quedó anotada una predicción.

**Respuestas: 110 preguntas al azar de las 216 revisadas desde 2024.**

| Correcta | Incompleta | Con error | No respondió | Sin nota |
|---|---|---|---|---|
| 76 (69%) | 19 (17%) | 5 (5%) | 8 (7%) | 2 (2%) |

- **Margen:** con 110 preguntas, el valor real estaría entre 60% y 77% (95% de confianza). No cuenta los errores del corrector.
- **Contra los 59 de 100 del ajuste:** son otras preguntas y otra versión del asistente. No se puede decir cuánto aportó cada cambio.
- **Las dos sin nota,** leídas por mí: la 104836 coincide con la oficial y la 61216 la contradice. En el resultado quedan sin nota.

**Los cinco errores**

| Pregunta | Qué pasó |
|---|---|
| 93833 | Usó un dictamen de 2004 ("anticipación prudencial"); hoy el plazo es entre 45 y 90 días hábiles |
| 72379 | No conocía la excepción cuando dos sindicatos firman juntos |
| 60056 | Empezó con "sí" donde la oficial empieza con "no, salvo excepciones" |
| 60074 | Empezó con "no" y no vio el caso en que la empresa acepta otra sala cuna |
| 60101 | No concluyó que la hora de alimentación es por cada hijo |

**Búsqueda: 395 preguntas.** El artículo citado salió primero en 236 (60%) y entre los cinco primeros en 320 (81%). En el ajuste fueron 230 y 310 de 394 (58% y 79%): no hay señal de sobreajuste.

**Desde ahora estas preguntas ya se vieron.** Si el asistente cambia, este número sigue siendo el de la versión `3f9f3d3`, y para medir de nuevo hacen falta preguntas que no se hayan usado. De las 216 quedan 106 sin mirar en respuestas.

### 2026-12-26. Límites de uso y de gasto

- **Por persona:** 10 respuestas escritas y 30 búsquedas por día. Buscar no gasta saldo.
- **Entre todos:** US$0,50 por día, unas 60 respuestas. Al llegar, la búsqueda sigue y las respuestas vuelven al día siguiente, hora de Chile.
- **Los números los eligió Claude** como punto de partida. Se cambian en `.env`: `RESPUESTAS_POR_PERSONA` y `GASTO_DIARIO_USD`.
- **El gasto se aparta antes:** se descuenta lo máximo que podría costar la respuesta y después se corrige con lo real. Así, muchos pedidos a la vez no pasan el tope.
- **Si falla el modelo,** la persona no pierde la consulta. Si se cortó la conexión, lo apartado queda como gastado, porque quizás se cobró.
- **Privacidad:** no se guarda la dirección de internet, solo un código que cambia cada día.
- **Límite conocido:** quien cambia de red cuenta como otra persona, y quienes comparten una red cuentan como una sola. El tope de gasto es el que protege el saldo.
- **Al publicar:** detrás de un proxy, uvicorn necesita `--proxy-headers --forwarded-allow-ips` con la dirección de ese proxy. Sin eso, todos contarían como una sola persona.

### 2026-12-26. Empaquetar y medir qué servidor hace falta

- **Aviso de privacidad:** la página dice que la pregunta se envía a DeepInfra, que no se guarda y que no se escriban datos personales. El servidor corre sin registro de visitas.
- **Paquete:** 2,1 GB, con torch para procesador. Los modelos (4,3 GB) y los textos se conectan al arrancar; no van adentro. Tampoco claves ni el estado de Terraform.
- **Para correrlo:** `docker compose --profile laboral up -d --build`, en el puerto 8012.

Medido en la Mac (M4), en un contenedor con 4 núcleos y sin placa de video. Un servidor de AWS puede ser más lento.

| Paso | De a 32 textos | De a 4 |
|---|---|---|
| Buscar artículos | 25 s | 12 s |
| Buscar dictámenes | 11 s | 7,5 s |

- **Queda de a 4 en procesador:** devolvió los mismos artículos en las tres preguntas probadas. En la Mac sigue de a 32.
- **Memoria:** hasta 4,2 GB contando los modelos en caché de disco. El servidor necesita 8 GB.
- **No sirvieron:** comprimir el modelo a 8 bits tarda lo mismo, y a 16 bits tarda siete veces más.
- **Total por pregunta:** unos 26 segundos con la redacción, y de a una persona por vez. Es demasiado para una página pública.

Precios de AWS en Ohio, por hora de uso, encendido todo el mes, sin disco ni impuestos:

| Servidor | Memoria | Por mes |
|---|---|---|
| t4g.small, 2 núcleos | 2 GB | US$12 |
| t4g.medium, 2 núcleos | 4 GB | US$25 |
| c8g.xlarge, 4 núcleos | 8 GB | US$116 |
| g4dn.xlarge, con placa de video | 16 GB | US$384 |

**Sin decidir:** mandar el ordenado a DeepInfra permitiría un servidor chico, pero no ofrece el mismo modelo. Habría que medir otro (Qwen3-Reranker) y el resultado del examen dejaría de valer para esa versión.

### 2026-12-27. Leer el texto completo cuando el resumen no dice nada

Se buscó por qué, de 88 preguntas de ajuste cuya respuesta oficial cita un dictamen, el asistente recibía uno de los citados solo en 41.

- **No era el buscador.** Se probó buscar también por palabras, revisar más candidatos, bajar la nota mínima y mezclar notas: con tres dictámenes, entre 41 y 42.
- **Era el resumen.** Los dictámenes que explican una ley nueva dicen solo "Fija sentido y alcance de la Ley 21.645". Uno de ellos, el 67/1, es la fuente oficial de unas diez preguntas.
- **Qué cambia:** si el resumen solo anuncia el tema, se busca también en el texto completo y se leen hasta tres fragmentos. La regla mira cómo empieza el resumen, no las preguntas, aunque se me ocurrió leyendo estas mismas fallas.
- **Sin nombres de quien consulta:** se quitan el encabezado y la firma.

| | Recibe uno citado, de 88 |
|---|---|
| Solo resúmenes | 41 |
| Textos completos de todos los años | 55 |
| Textos completos desde 2014 | 55 |

- **Queda desde 2014.** Los textos viejos copian artículos que ya cambiaron: por la muerte de un hijo decían 7 días de permiso, y hoy son 10. El riesgo baja pero no desaparece: uno de 2016 también dice 7.
- **Más lectura:** unas 4.000 letras de dictámenes por pregunta, contra 2.900. Sube algo el costo.
- **Qué no se midió:** si las respuestas mejoran. Recibir el dictamen no asegura responder bien. El 69% del examen es de la versión anterior.

### 2026-12-27. Los ordinarios: se bajaron y quedan fuera

Los ordinarios son respuestas de la Dirección del Trabajo a casos concretos. Se bajaron los 7.519 desde 2014. Sirven 5.737: el resto no contesta la consulta, autoriza sistemas de asistencia, está repetido o no dice nada.

Se midió gratis con las 205 preguntas de ajuste revisadas desde 2024.

| Qué lee, además de los artículos | Recibe un dictamen citado, de 88 | Con apoyo claro a la respuesta oficial, de 205 |
|---|---|---|
| Tres dictámenes | 55 | 183 |
| Cinco dictámenes | 58 | 183 |
| Tres dictámenes y dos ordinarios | 55 | 187 |
| Los tres mejores, mezclados | 46 | no se midió |

- **Apoyo claro:** el modelo que reordena compara cada texto leído con la respuesta oficial y le pone más de 0,9. Es una señal indirecta: no dice si el asistente respondería bien.
- **Casi engaña:** mirando solo los dictámenes, los ordinarios parecían sumar 22 preguntas. Al contar también los artículos del Código quedaron 4, porque muchos ordinarios copian esos mismos artículos.
- **Por qué quedan fuera:** 4 de 205 no compensa alargar cada consulta ni el riesgo de tomar un caso particular como regla general.
- **Mi pronóstico falló:** los había propuesto como la segunda mejora más útil.

### 2026-12-27. Qué les faltó a las respuestas incompletas

Se leyeron las 56 respuestas incompletas o sin responder: 29 de ajuste y 27 del examen ya hecho. No se tocaron las 106 sin usar. La clasificación es a criterio de Claude.

| Qué faltó | Ajuste | Examen | Total |
|---|---|---|---|
| Un criterio o una explicación de la Dirección del Trabajo | 12 | 10 | 22 |
| Otra ley, un decreto u otro organismo | 8 | 8 | 16 |
| Un artículo del Código que no le llegó | 9 | 6 | 15 |
| Lo tenía a la vista y no lo dijo | 0 | 3 | 3 |

- **Casi nunca es la redacción.** Cambiar las instrucciones arreglaría pocas.
- **La lectura de textos completos ya ayuda:** de las 56, 25 citan un dictamen y ahora 11 reciben uno de los citados. Falta medir si responden mejor.
- **Leer más artículos rinde poco:** con 8 en vez de 5, las fallas con todos los artículos citados a la vista pasan de 31 a 36 de 56, con un 50% más de texto. En las 100 de ajuste, de 72 a 74.
- **Tres normas concentran 9 de las 16 del segundo grupo:** la Ley 20.545 y el DFL 44 (postnatal y cálculo del subsidio), y la Ley 19.728 (seguro de cesantía).

### 2026-12-27. Dos normas más, buscadas aparte del Código

Se sumaron el DFL 44 de 1978 (cómo se calcula y se paga el subsidio por licencia) y parte de la Ley 20.545 (postnatal parental y subsidio maternal): 28 artículos.

- **No entran completas.** El artículo 1 de la Ley 20.545 copia artículos del Código como estaban en 2011. Tampoco entran los que solo cambian el DFL 44, los derogados, los que reparten fondos entre instituciones ni los transitorios.
- **La Ley 19.728 (seguro de cesantía) queda pendiente.** El PDF que se bajó era el texto original de 2001, que dejó de regir en 2008. El programa ahora rechaza cualquier PDF que no diga "Última Versión".
- **En la misma lista empeoraban la búsqueda.** De las 394 preguntas de ajuste, en 103 cambiaban los candidatos. En esas, los casos con todos los artículos citados entre los cinco primeros bajaban de 71 a 66.
- **Se buscan aparte.** Se suman hasta dos artículos, y los que ellos nombran, solo si vienen al caso. Los cinco del Código quedan iguales.
- **Nota mínima 0,3**, la misma que los dictámenes.

| Qué se midió, sin gastar saldo | Resultado |
|---|---|
| Preguntas de postnatal y subsidio que habían fallado y ahora reciben el artículo que las responde | 5 de 7 |
| Preguntas nuevas sobre licencias, escritas por Claude, que lo reciben | 8 de 12 |
| Preguntas de ajuste a las que se les suma algo | 21 de 394 |

- **También se suma de más:** en algunas de las 21, como los días de permiso del padre, el artículo agregado no hace falta. Alarga la lectura y puede distraer al modelo.
- **Qué no se midió:** las respuestas. El 69% del examen es de una versión anterior. Las 7 preguntas son las que motivaron el cambio, así que no prueban que funcione con otras.

### 2026-12-27. El seguro de cesantía, solo si preguntan por él

Se sumaron 32 artículos de la Ley 19.728, ahora sí en su versión vigente (del 1 de junio de 2026).

- **Las tablas eran imágenes.** Los porcentajes que se pagan cada mes no aparecían al leer el PDF. Se copiaron a mano mirando la imagen. Los topes en pesos no se copiaron, porque se reajustan cada 1 de marzo. Si la ley cambia la cantidad de tablas, el programa se detiene; si cambia solo un porcentaje, no se da cuenta.
- **Qué queda afuera:** la administración de los fondos, los transitorios y las reglas para catástrofes, que piden menos cotizaciones y se confundirían con las de siempre.
- **Se colaba donde no correspondía.** La ley nombra las causales de despido, y aparecía en 28 preguntas más de ajuste, casi todas sobre despidos e indemnizaciones. Ahora se busca solo si la pregunta habla de cesantía, desempleo o de quedarse sin trabajo.
- **Hasta tres artículos en vez de dos**, igual que los dictámenes. Son unas 8.100 letras contra 7.000, solo en las preguntas que suman algo.

| Qué se midió, sin gastar saldo | Resultado |
|---|---|
| Las 9 preguntas que habían fallado y ahora reciben el artículo que las responde | 8 |
| Preguntas nuevas sobre cesantía, escritas por Claude, que lo reciben | 11 de 12 |
| Preguntas de ajuste a las que se les suma algo | 22 de 394 |

- **Sesgo:** el filtro y el máximo de tres se eligieron mirando estas mismas preguntas. Hace falta un examen nuevo para saber cuánto mejoran las respuestas.
- **Lo que no encontraba:** qué pasa con el seguro al jubilarse. Se corrigió después: ver la entrada siguiente.

### 2026-12-27. Jubilarse y pensionarse

El asistente no encontraba el artículo 19 de la Ley 19.728, que deja retirar todo el seguro de cesantía al pensionarse, si la persona escribía "me jubilo".

- **Las palabras de la ley.** Antes de buscar en las otras normas, "jubilarse" pasa a "pensionarse" y "AFC" a "seguro de cesantía". El modelo que redacta sigue leyendo la pregunta original. La búsqueda en el Código no cambia.
- **Nota mínima 0,15 en vez de 0,3**, solo si preguntan por la cesantía.

| Encuentra el artículo que responde | Nota 0,3 | Nota 0,15 |
|---|---|---|
| 9 preguntas sobre jubilarse, usadas para corregir | 6 | 8 |
| 4 preguntas nuevas sobre jubilarse | 4 | 4 |
| 8 preguntas nuevas sobre otros temas del seguro | 4 | 4 |

- **Las 394 preguntas de ajuste no usan "jubilar" ni "AFC"**, así que no miden este cambio. Las de la tabla las escribió Claude.
- **Mirar 20 fragmentos en vez de 10** arreglaba dos preguntas y rompía otras dos. No se cambió.
- **Lo que seguía sin encontrar:** cinco preguntas sobre invalidez, embargos, impuestos, despido por falta grave y quedarse sin trabajo. Se resolvió en la entrada siguiente.

### 2026-12-27. Cada artículo del seguro, descrito en palabras simples

La gente no pregunta como escribe la ley. Buscar sinónimos de a uno no alcanzaba, así que cada uno de los 32 artículos del seguro de cesantía tiene ahora una descripción corta con palabras de todos los días.

- **Solo sirve para encontrar.** El modelo que responde y la página siguen viendo el texto de la ley, nunca la descripción.
- **Las escribió Claude** leyendo cada artículo, y ninguna persona las revisó. Están en `laboral/en_simple.py`. Si la ley cambia, hay que revisarlas.

| Encuentra el artículo que responde | Antes | Ahora |
|---|---|---|
| Las 5 que fallaban | 0 | 5 |
| 16 preguntas nuevas | 4 | 12 |
| 13 sobre jubilarse | 12 | 13 |
| Las 12 primeras sobre el seguro | 12 | 12 |
| 3 de la Dirección del Trabajo sobre el seguro | 3 | 3 |

- **Sesgo:** las descripciones se escribieron conociendo las cinco que fallaban, así que esas no prueban nada. Las 16 nuevas se escribieron después de las descripciones, pero también por Claude.
- **Lo que fallaba en esa medición:** declarar en la renta lo cobrado, "estoy sin pega, ¿tengo derecho a alguna ayuda?", "quedé cesante, ¿qué me corresponde?" y elegir entre la cuenta individual y el Fondo Solidario. Después se sumó "fondo solidario" a las palabras que activan esta búsqueda.

### 2026-12-27. Claude contra Qwen4-Max para redactar

Las mismas 100 preguntas de ajuste, leyendo los mismos artículos y dictámenes que había leído Qwen4-Max. No quedó anotada una predicción. Corrigió Claude Opus 5.6, sin saber quién escribió cada respuesta. Costó US$10,64, con un tope de US$15.

| Modelo | Correcta | Incompleta | Con error | No respondió | Mediana | US$ cada 1.000 |
|---|---|---|---|---|---|---|
| Claude Haiku 5.5 | 50 | 35 | 9 | 6 | 6,1 s | 1,19 |
| Qwen4-Max (el actual) | 62 | 27 | 5 | 6 | 7,4 s | 7,59 |
| Claude Sonnet 5.6 | 64 | 32 | 0 | 4 | 5,0 s | 19,10 |
| Claude Opus 5.6 | 65 | 30 | 1 | 4 | 4,2 s | 33,53 |

- **En aciertos, Qwen, Sonnet y Opus empatan.** Sonnet acierta 6 que Qwen no, y pierde 4. Opus acierta 3 que Sonnet no, y pierde 2. Con 100 preguntas, eso no es una diferencia.
- **Haiku queda descartado:** pierde 16 que Sonnet acierta y gana 2. Sus errores suelen ser aplicar a todos una regla de un grupo.
- **En errores, Sonnet no tuvo ninguno y Qwen 5.** Es una señal a favor, no una prueba. Uno de los 5, el de las 40 horas, ya estaba corregido: Qwen respondió antes de que se agregara el aviso de vigencia, y los de Claude sí lo leyeron.
- **El corrector:** en Qwen coincidió con GLM-5.3 en 80 de las 91 que los dos calificaron. Es algo menos estricto con los errores: 5 que GLM marcó como error son para él incompletas.
- **¿Se favorece Opus?** Se leyeron los casos en que Qwen, Sonnet y Opus no coincidían y no se vio. Sí hay notas parejas que quedaron distintas: en la 60119 y la 72207, Sonnet y Opus dicen casi lo mismo y recibieron notas diferentes.
- **No se compara con el examen:** es otra muestra, otro corrector y las fuentes de antes.

### 2026-12-27. El asistente pasa a Claude Sonnet 5.6 y rinde un segundo examen

**Por qué el cambio:** en la comparación empató en aciertos con Qwen4-Max, no tuvo errores y respondió más rápido. Cuesta cerca del triple: US$21 cada 1.000 respuestas en este examen.

**El examen:** las 106 preguntas apartadas y revisadas desde 2024 que no entraron en el primero. Se corrió una sola vez, con el asistente guardado en `0e4777b`. Corrigió Claude Opus 5.6. Costó US$5,52, con un tope de US$10. No quedó anotada una predicción.

| | Correcta | Incompleta | Con error | No respondió | Sin nota |
|---|---|---|---|---|---|
| Segundo examen, 106 | 58 (55%) | 37 (35%) | 7 (7%) | 4 (4%) | 0 |
| Primer examen, 110 | 76 (69%) | 19 (17%) | 5 (5%) | 8 (7%) | 2 (2%) |

- **Margen:** el valor real estaría entre 45% y 64% (95% de confianza).
- **El resultado es más bajo, y no parece solo azar:** una diferencia así saldría por casualidad unas 3 veces de cada 100.

**Qué puede explicar la baja**

| Causa posible | Qué se sabe |
|---|---|
| Preguntas más difíciles | Sí, en parte. La respuesta oficial típica tiene 263 palabras contra 195, y las largas se aciertan menos. Con el mismo reparto de largos, el primer examen habría dado 63% |
| Un corrector más estricto | No parece. Sobre las mismas 100 respuestas de Qwen, Opus dio 62 correctas y GLM 59 |
| Encontrar menos el artículo | No parece. Leyó un artículo citado en 88 de 106, y antes en 94 de 110 |
| El cambio de modelo o las fuentes nuevas | No se sabe. Haría falta que los dos modelos respondieran las mismas preguntas |

**Qué falló**

- **No se anima a concluir.** En 37 respuestas escribió "no encontré" alguna regla, y 24 de ellas quedaron incompletas. En 26 de las 37 incompletas había leído un artículo citado por la oficial.
- **Una misma pregunta, cinco veces.** Cinco incompletas tratan del 75% de la cuota sindical en acuerdos anteriores a abril de 2017. El asistente explicó la regla de hoy y no la antigua. No se quitaron del resultado.
- **Temas que están en otras normas:** baños y comedores (Decreto 594) y prevención de riesgos (Ley 16.744).

| Error | Qué pasó |
|---|---|
| 60086 | Sala cuna: no vio la excepción cuando el enfermo es el hijo |
| 60094 | Negó el pago de pasajes que la oficial reconoce |
| 60260 | Sumó un descanso por el domingo que la oficial no reconoce |
| 61042 | Dio 60 días para corregir la falta de quórum; la oficial dice que solo se corrige en el caso del plazo de un año |
| 61126 | Dijo que se paga el 100% de la cuota aunque firmaran los dos sindicatos |
| 72269 | Contestó "no" donde las partes sí pueden acordarlo |
| 99752 | Dijo que no hay regla sobre cómo avisar, y está en el artículo 197 bis |

**Lo que quedó mal planteado:** se cambió el modelo y se midió con preguntas distintas. Así no se puede separar el efecto de cada cosa. La comparación anterior, con las mismas 100 preguntas, sigue siendo la mejor evidencia sobre los modelos.

**Qué se muestra:** el 55%, porque es el del asistente actual. El 69% queda al lado, con la aclaración.

**Preguntas que quedan sin usar:** 179, todas revisadas antes de 2024. Desde 2024 ya no queda ninguna.

### 2026-12-27. Una instrucción menos cautelosa: se probó y no quedó

**Por qué:** en el segundo examen, el asistente escribía "no encontré una regla" aunque tuviera el artículo. La causa es una instrucción que le pide decirlo cuando la ley no lo dice de forma expresa.

**Qué se probó:** pedirle que aplique la regla general si incluye claramente el caso, que lo presente con "se desprende de" y que no elija cuando caben dos conclusiones opuestas. Se escribió mirando 12 fallos del segundo examen, que ya estaba usado.

**Cómo se midió:** las mismas 100 preguntas de ajuste, con los mismos textos, modelo y corrector que en la comparación de modelos. Solo cambió la instrucción. No quedó anotada una predicción. Costó US$5,29 en total, pruebas incluidas, con un tope de US$6.

| Instrucción | Correcta | Incompleta | Con error | No respondió |
|---|---|---|---|---|
| La actual | 64 | 32 | 0 | 4 |
| Menos cautelosa | 68 | 25 | 3 | 4 |

- **No quedó.** Gana 5 correctas y pierde 1, pero trae 3 errores donde no había ninguno. En temas legales, un "sí" equivocado hace más daño que un "no lo encontré".
- **La mejora es menor de lo que parece:** en 2 de las 5 (60611 y 72207) la respuesta casi no cambió, solo la nota.
- **Los números son chicos:** ni la mejora ni los errores alcanzan para descartar el azar.

| Error nuevo | Qué concluyó | Qué dice la oficial |
|---|---|---|
| 72386 | El beneficio tácito sigue si el contrato colectivo no lo trata | Se extingue si se negoció, aunque no haya quedado escrito |
| 100130 | Siempre hay colación en media jornada | Solo si la duración de la jornada lo amerita |
| 61198 | Un director puede ceder horas a otro de distinto empleador | Solo si dependen del mismo empleador |

**Lo que enseña:** los tres dependen de un criterio de la Dirección del Trabajo que no está en los artículos. Sin leerlo, la cautela tenía razón.

**Límite de esta medición:** para cambiar una sola cosa se usaron los dictámenes de antes, solo desde 2014. Hoy la 61198 recibe justo el dictamen que la responde. Con las fuentes de hoy el resultado podría ser distinto.

**Dónde está la mejora:** de las 32 incompletas, 14 tienen una respuesta oficial que cita un dictamen por número, y hoy el asistente recibe uno de los citados en solo 4. Conviene mejorar esa búsqueda, que se mide gratis, y recién después volver a probar la instrucción.

### 2026-12-27. Un dictamen más cuando el encontrado es de la ley anterior

**Dónde se perdían:** de 84 preguntas de ajuste cuya respuesta oficial cita un dictamen que tenemos, en 72 el citado estaba entre los 15 primeros candidatos, pero solo en 55 llegaba a los tres elegidos.

**Qué se probó y no ayudó,** medido gratis con esas 84:

| Cambio | Recibe uno citado |
|---|---|
| Nada | 55 |
| Mezclar de otra forma las dos notas | 49 a 55 |
| Mirar más candidatos | 52 a 56 |
| Preferir siempre el más nuevo | 45 a 56 |
| Poner al final los de negociación colectiva anteriores a la reforma | 52 a 56 |

**Qué se vio leyendo las 29 que fallaban:** en varias trae otro dictamen con un criterio parecido, y no es una falla. Pero en negociación colectiva y cuota sindical elegía dictámenes de 1999 a 2004 por encima de los que explican la ley vigente. La Ley 20.940 cambió esas reglas desde el 1 de abril de 2017.

**Qué queda:** si uno de los elegidos es de ese tema y anterior a la ley, se suma el mejor de los posteriores. Además, el modelo recibe un aviso de que el otro explica la ley anterior.

| Recibe uno citado | Antes | Ahora | Un cuarto para todas |
|---|---|---|---|
| 84 de ajuste | 55 | 57 | 56 |
| 101 de los dos exámenes ya usados | 60 | 63 | 63 |

- **No pierde ninguna**, porque suma sin quitar, y solo agrega un texto en 28 de las 185. Un cuarto dictamen para todas rinde casi igual y obliga a leer mucho más.
- **La mejora es chica:** 5 de 185. Dos de ellas, la 61126 y la 72379, fueron errores de los exámenes.
- **La regla sale de la fecha de una ley**, no de las preguntas, aunque se me ocurrió leyendo las que fallaban en ajuste. Las de los exámenes se usaron después, para confirmar.
- **Visto después de elegir:** sumar las dos notas daba 1 más en ajuste y hasta 5 más en las de los exámenes. No se cambió, porque elegirlo por ese resultado sería ajustar a las preguntas que confirman.
- **Qué no se midió:** si las respuestas mejoran, ni el efecto del aviso. Se probó una en la página, la 61126: ahora distingue bien el 75% del 100%, pero avisa que no encontró la regla para cuando firman los dos sindicatos. El resumen de ese dictamen no la trae.
- **El 55% del examen es de la versión anterior.**

### 2026-12-27. La página se rediseñó alrededor de la fuente

**Por qué:** al usuario no le gustaba, y para ver de dónde salía una respuesta había que bajar. Se compararon tres diseños con una respuesta real y eligió el de color.

**Qué cambia:** la respuesta va a un lado y los artículos citados al otro, en el orden en que se citan. Los que se encontraron y no se citaron quedan cerrados aparte.

**Qué se corrigió de paso:** la tarjeta mostraba la parte del artículo que encontró la búsqueda, no la que respalda la respuesta. En la pregunta de las vacaciones mostraba cuándo conviene tomarlas, y no los 15 días. Ahora cada cita abre la parte más parecida a la frase que la usa.

- **Es una comparación de palabras, no una certeza.** En una respuesta larga, para el artículo 14 eligió la definición de trabajo adolescente y no el máximo de horas. El artículo completo siempre queda a un clic.
- **Solo cambia lo que se muestra.** El modelo lee lo mismo que antes, así que el examen no cambia.
- **La letra viene de Google Fonts:** el navegador de cada visita la pide a Google. Para el enlace público conviene servirla desde la misma página.

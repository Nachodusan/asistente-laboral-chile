# Asistente de ley laboral chilena

Le preguntas con tus palabras y responde con el Código del Trabajo, las leyes sobre licencias, postnatal y seguro de cesantía, y los dictámenes de la Dirección del Trabajo, citando de dónde sacó cada cosa.

**En el último examen respondió bien 58 de 106 preguntas reales (55%).** Son preguntas que publica la Dirección del Trabajo, apartadas y no usadas para ajustar nada. El examen se corrió una sola vez.

<img src="docs/respuesta.jpg" alt="Respuesta sobre el máximo de horas semanales, con los artículos citados" width="380">

> Proyecto personal de aprendizaje. No es asesoría legal ni pertenece a la Dirección del Trabajo o a la Biblioteca del Congreso Nacional.

## Resultados

| | Segundo examen, 27 de diciembre | Primer examen, 26 de diciembre |
|---|---|---|
| Preguntas | 106 | 110 |
| Correctas | 58 (55%) | 76 (69%) |
| Incompletas | 37 (35%) | 19 (17%) |
| Dijo que no encontraba la respuesta | 4 (4%) | 8 (7%) |
| Con algún error | 7 (7%) | 5 (5%) |
| Sin nota | 0 | 2 (2%) |
| Margen de las correctas | 45% a 64% | 60% a 77% |
| Redactó | Claude Sonnet 5.6 | Qwen4-Max |
| Corrigió | Claude Opus 5.6 | GLM-5.3 |

**No son comparables directamente:** cambiaron las preguntas, el modelo que redacta, las fuentes y el corrector. Las preguntas nuevas eran más difíciles, lo que explica una parte de la baja, no toda. El análisis está en [DECISIONES.md](DECISIONES.md).

El que redacta nunca ve la respuesta oficial. El corrector compara con ella y también puede equivocarse. En el segundo examen, los dos modelos son de la misma empresa.

Después del segundo examen mejoró un poco la búsqueda de dictámenes, y las respuestas no se volvieron a medir.

La búsqueda se midió aparte, con 395 preguntas. Acierta si un artículo citado por la Dirección sale entre los cinco primeros, de 714 posibles:

| Búsqueda | Entre los 5 primeros |
|---|---|
| Por palabras | 246 (62%) |
| Las dos juntas | 288 (73%) |
| Por significado | 303 (77%) |
| Las dos juntas y reordenar | **320 (81%)** |

<img src="docs/examen.jpg" alt="Página con los resultados del examen" width="620">

## Cómo funciona

1. **Busca** en el Código por palabras y por significado, y junta las dos listas.
2. **Reordena** los 20 mejores artículos con un segundo modelo y se queda con cinco.
3. **Suma** hasta tres artículos que esos nombran, donde suelen estar las excepciones, hasta cuatro dictámenes y, si vienen al caso, hasta tres artículos del DFL 44, la Ley 20.545 o la Ley 19.728.
4. **Redacta** con un modelo de lenguaje que solo puede usar esos textos.
5. **Revisa las citas:** borra las que apuntan a algo que el modelo no leyó. Si no queda ninguna, no muestra la respuesta.

| Parte | Herramienta |
|---|---|
| Búsqueda | PostgreSQL con pgvector, bge-m3 |
| Reordenar | bge-reranker-v2-m3 |
| Redacción | Claude Sonnet 5.6 |
| Corrección del examen | Claude Opus 5.6 |
| Página | FastAPI, HTML y JavaScript sin framework |
| Infraestructura | Docker; Terraform para una base en AWS |

## Lo que aprendí midiendo

- **La ley escrita no siempre es la que rige hoy.** El Código ya dice 40 horas semanales, pero la Ley 21.561 las baja de a poco y hoy son 42. El asistente respondía 40. Ahora calcula el tope según la fecha.
- **Más cauteloso no es mejor.** Las primeras instrucciones casi no producían errores, pero dejaban incompletas 36 de cada 100 respuestas. Al soltarlas subieron las correctas y también los errores.
- **Faltaban fuentes, no trucos.** Reescribir la pregunta en lenguaje legal no mejoró el resultado final. Sumar los dictámenes de 1995 a 2013 subió de 16 a 41, de 88, las preguntas en que recibe un dictamen citado por la oficial. Leer el texto completo de los que tienen un resumen vacío la subió a 55.
- **Más fuentes tampoco siempre ayudan.** Bajé 7.519 respuestas oficiales más y las dejé fuera: repetían casi todo lo que el asistente ya leía.
- **La cautela a veces tiene razón.** Pedirle que se anime a concluir subió las correctas de 64 a 68 de 100, pero trajo 3 errores donde no había ninguno. No quedó.
- **Una mejora puede traer un error nuevo.** Uno de los cinco errores del primer examen viene de un dictamen de 2004 que ya no vale.

Cada decisión, con sus números y lo que salió mal, está en [DECISIONES.md](DECISIONES.md).

## Dónde falla

- Cuando la ley no lo dice con todas sus letras: encuentra el artículo, pero escribe que no halló una regla en vez de sacar la conclusión. Es lo que más respuestas deja incompletas.
- Cuando la respuesta está en otra ley o en un reglamento: solo lee el Código, los dictámenes y tres normas sobre licencias, postnatal y seguro de cesantía. Falta, por ejemplo, el estatuto de los profesores.
- Cuando sale de una regla muy general, que no nombra el tema de la pregunta.
- Con dictámenes antiguos que la ley o un criterio posterior dejaron atrás.
- Sin placa de video tarda unos 26 segundos por pregunta. Por eso, y porque falta confirmar el permiso para mostrar el texto de Ley Chile, todavía no hay un enlace público.

## Uso responsable

- Cada persona tiene un límite de consultas por día, y hay un tope de gasto diario entre todas.
- La página no guarda las preguntas ni las direcciones de internet, y avisa que la pregunta se envía a Anthropic.
- Las preguntas del examen están separadas por número en [separacion.json](laboral/separacion.json).

## Correrlo

Hace falta [uv](https://docs.astral.sh/uv/), Docker, acceso a la API de Claude y unos 5 GB para los modelos.

Los textos de la ley y de la Dirección del Trabajo **no están en este repositorio**: hay que bajarlos de sus sitios. El PDF del Código se baja a mano desde [Ley Chile](https://www.leychile.cl) y se guarda en `laboral/datos/codigo_leychile.pdf`. Igual con el DFL 44 de 1978 del Ministerio del Trabajo (`dfl44.pdf`), la Ley 20.545 (`ley20545.pdf`) y la Ley 19.728 (`ley19728.pdf`), en su última versión.

```bash
cp .env.example .env
ant auth login   # o poner ANTHROPIC_API_KEY en .env; programa ant: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
docker compose up -d --wait                                  # la base local
uv run --with pypdf python -m laboral.articulos              # separa el Código en artículos
uv run python -m laboral.dictamenes lista
uv run python -m laboral.dictamenes bajar                    # cerca de una hora: va despacio para no cargar el sitio
uv run python -m laboral.dictamenes leer
uv run --group local python -m laboral.vectores partes
uv run --group local python -m laboral.criterios
uv run --with pypdf --group local python -m laboral.otras     # licencias, postnatal y cesantía
uv run --group local python -m laboral.buscador              # carga la ley en la base
uv run --group local uvicorn laboral.web.app:app --port 8011
```

Las pruebas no necesitan los textos ni gastan saldo:

```bash
uv run pytest
```

## Qué hay en cada carpeta

| Carpeta | Contenido |
|---|---|
| `laboral/` | El asistente de ley laboral: lectura de fuentes, búsqueda, redacción, medición y página |
| `asistente/`, `web/`, `evaluacion/`, `datos_ruta_sur/` | La primera versión, con manuales de una empresa ficticia |
| `infra/` | La base en AWS con Terraform |
| `tests/` | Las pruebas |

Empecé con los manuales ficticios y cambié a la ley porque los resultados sobre datos inventados por uno mismo no convencen a nadie.

El código se escribió con ayuda de Claude, de Anthropic.

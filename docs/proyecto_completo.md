# PricePulse AI: información completa del proyecto

> Documento de referencia interno del equipo: todo lo que es el proyecto, cómo está hecho y qué se ha usado para hacerlo.
> Estado a **13 de diciembre de 2026**.

**Equipo:** David Benítez Marín · Jaime Verdugo Serrano · Cristian Morales Canosa
**Asignatura:** Procesamiento del Lenguaje Natural, Opción C: AI Agents for Founders Challenge (HETIC 2026)
**Fechas clave:**

| Fecha | Qué |
|---|---|
| 15/12/2026 | Entrega en la asignatura y demo en clase |
| 18/12/2026, 17:00 (hora de París) | Cierre de envíos en Devpost |
| 19/12/2026 – 08/01/2027 | Evaluación del jurado |
| Semana del 11/01/2027 | Anuncio de ganadores |

---

## 1. Qué es

PricePulse AI es un agente web para fundadores de startups con modelos de suscripción. Les ayuda a evaluar un cambio de precio (subida, bajada o reestructuración de plan) **antes de aplicarlo**:

1. Un **agente de PLN** analiza el negocio y cada segmento de clientes, y propone reacciones, objeciones y rangos de retención razonados.
2. El flujo **se detiene obligatoriamente** para que el fundador revise, corrija y fije las hipótesis (punto de control humano).
3. **Código Python sin IA** calcula el impacto económico en tres escenarios.
4. Un segundo **agente de PLN** redacta borradores de comunicación.

La app **nunca envía nada ni cambia precios**: decide el fundador.

## 2. Requisitos que cumple

### Del enunciado de la asignatura (`message.txt`)

| Requisito | Cómo se cumple |
|---|---|
| Equipo de 2 a 4 personas | 3 miembros |
| Solo modelos gratuitos | OpenRouter `:free`; el código rechaza cualquier otro |
| Al menos un punto de revisión humana antes de decisiones o acciones externas | Fase 3 obligatoria, que bloquea cálculos y borradores |
| Declarar el uso de IA para programar | README, documento técnico y página de Devpost |
| Documento en castellano: uso del PLN, utilidad, arquitectura, detalles técnicos y contribuciones | `docs/documento_tecnico.md` (las contribuciones las rellena cada miembro) |
| Versión funcional el 15/12 | Hecha (falta desplegarla) |
| Repositorio, enlace al agente, vídeo ≤ 3 min y enlace a Devpost | Pendiente de publicar (ver sección 12) |

### Rúbrica de la asignatura

| Criterio | Puntos | Dónde se demuestra |
|---|---|---|
| 3a · Uso del PLN | 10 | Documento técnico, sección 3 |
| 3d · Utilidad del PLN y decisiones humanas | 10 | Documento técnico, sección 4 |
| 3g · Diseño | 2 | Arquitectura, `docs/arquitectura.html` |
| 3g · Tareas (3 o más peticiones con trazas) | 2 | Subida, bajada y reestructuración; trazas en `docs/traces/` |
| 3g · Aplicación (interfaz que funciona) | 6 | App Streamlit con base de datos de clientes + 36 tests |

### Criterios del jurado de Devpost

| Criterio | Peso | Qué aporta PricePulse |
|---|---|---|
| Business value & time saved | 25 % | De ~45–60 min a ~5–8 min por cambio de precio (estimación), con análisis anclado en los datos reales de clientes |
| Human judgment by design | 20 % | Punto de control obligatorio, *break-even* visible y fricción si no se cambia nada |
| Agent design & reliability | 20 % | Métricas calculadas en Python, validación JSON, modelo alternativo, tope de 75 s, paso automático a demo, tests |
| Frugality & accessibility | 15 % | Modelos `:free`, despliegue gratis, modo demo sin clave, bilingüe |
| User experience | 10 % | Ejemplos con 1 clic, 4 fases visibles, botón ES/EN |
| Documentation & responsible AI | 10 % | README completo, trazas, límites y sesgos documentados |

Hay además un premio **Critical Thinking by Design** (150 €), para el que encaja especialmente el diseño del punto de control.

## 3. Cómo funciona (flujo de 4 fases)

```
[1 Entrada + base de datos] → [2 Agente analista · LLM] → [3 PUNTO DE CONTROL HUMANO] → [4a Finanzas · Python] → [4b Agente estratega · LLM]
```

### Fase 1 · Entrada de datos

Al abrir la app se ve una **portada de bienvenida** (qué hace, 3 pasos, nota de privacidad y botones de ejemplo); la barra lateral está siempre visible. Primero se carga la **base de datos de clientes** desde la barra lateral: **cualquier exportación** en CSV (con sus propias columnas y separador) o SQLite. Cada ejemplo trae la suya, sintética.

**Agente lector de esquema (llamada LLM nº 0a, solo con una base fuera de la plantilla).** Python hace un perfil del archivo (columnas, tipos, % vacío, rangos y valores frecuentes de las categorías; las columnas personales, como nombre o e-mail, se marcan y sus valores no se envían). La IA decide qué columna es la cuota, el alta, la baja o el estado de baja, el segmento, el plan y qué columnas extra merece la pena analizar (motivo de baja, canal…). Python lo valida contra los datos y, si no encaja o no hay clave, usa reglas de sinónimos. Todo se ve y se corrige en el recuadro «Cómo hemos leído tus datos», con un filtro opcional para analizar solo unos planes. Python calcula y muestra:
- clientes activos, ingresos mensuales, baja mensual y altas al mes;
- los cambios de precio anteriores y la reacción a cada uno;
- por segmento: baja mensual, antigüedad, uso, NPS, % con plan anual, pagos fallidos y baja en los 60 días tras el último cambio.

Con eso se rellenan los clientes activos, el precio actual y el reparto de segmentos (editables).

**Agente intérprete (llamada LLM nº 0b, solo con una base propia).** Lee esas métricas agregadas y redacta el resto del formulario, como haría un ejemplo: nombre y propuesta de valor (si la base tiene la tabla opcional `business`, se copian de ahí), una descripción de cada segmento que cita sus métricas, un texto de contexto, avisos sobre los datos y un precio nuevo **elegido entre opciones calculadas en Python** (−10, +5, +10, +15 y +20 %, con retención esperada, equilibrio y cambio de ingresos), o ninguno si los datos no lo justifican. Aparece como «Borrador generado por IA a partir de tus datos», todo es editable, no sobrescribe lo que el fundador haya escrito y hay un botón «Volver a interpretar». Sin clave o si la IA falla, el borrador se hace con reglas.

Después se revisan o introducen:
- nombre del servicio y propuesta de valor;
- tipo de cambio;
- moneda, precio actual y precio nuevo (mensuales);
- clientes activos;
- margen bruto (opcional);
- contexto extra;
- hasta 5 segmentos con su nombre, porcentaje y descripción, como tarjetas que se pueden añadir y quitar.

Pydantic valida los datos: el reparto debe sumar 100 % y una subida exige un precio nuevo mayor. Si un segmento no está en la base de datos, se avisa. Hay 3 ejemplos ficticios que se cargan con un clic.

### Fase 2 · Agente analista (llamada LLM nº 1)

Recibe la entrada **más las métricas de la base de datos y una estimación de retención calculada con ellas**. Por segmento devuelve:
- reacción probable;
- objeciones;
- razonamiento;
- **datos de entrada y métricas en los que se basa**;
- **rango** de retención (mín.–máx.);
- confianza (baja, media o alta).

Además da una lista de **supuestos débiles de su propio análisis** y un riesgo general. La salida es JSON validado con un esquema.

### Fase 3 · Punto de control humano

El agente se detiene. El fundador:
- desmarca las objeciones que no aplican y añade las suyas;
- fija con *sliders* la retención pesimista, esperada y optimista de cada segmento, viendo al lado el rango de la IA y la **estimación con sus datos**;
- ve la **retención de equilibrio** de ingresos y de beneficio;
- revisa las **estimaciones propuestas**, calculadas en Python con su motivo: el objetivo (minimizar bajas o maximizar margen) y los clientes nuevos por escenario. Puede aceptarlas o cambiarlas;
- escribe notas;
- **marca obligatoriamente** que ha revisado el razonamiento.

Si no ha cambiado ninguna estimación ni propuesta, se le pide una confirmación extra. Solo así se activa «Validar».

### Fase 4a · Cálculo determinista (sin IA)

Para cada escenario calcula:
- clientes retenidos, perdidos, captados y finales;
- MRR nuevo frente al actual, en € y en %;
- beneficio bruto;
- retención de equilibrio;
- una «lectura de los números» objetiva, sin recomendar.

Cada segmento usa la **cuota media que paga hoy** (sale de la base de datos y se puede editar en su tarjeta) y el cambio se aplica como el mismo % a todas las cuotas. Así, una base real con cuotas muy distintas por plan parte de sus ingresos reales.

### Fase 4b · Agente estratega (llamada LLM nº 2)

Con las cifras aprobadas, redacta:
- un mensaje clave y respuestas a las objeciones que el fundador mantuvo, por segmento;
- un **borrador** de correo con marcadores `[FECHA DE EFECTO]`;
- consejos de lanzamiento.

Tiene prohibido usar urgencia falsa o tácticas manipuladoras.

### En todas las fases

- **Mensaje de espera** centrado en pantalla mientras trabaja cada agente, con el tiempo transcurrido.
- **Informe PDF** descargable al final.
- **Traza JSON interna** (no se muestra en la interfaz): entradas, métricas de la base de datos, prompts, modelo, tokens, latencia, reintentos, propuestas frente a la decisión humana y resultados. Las de ejemplo están en `docs/traces/`.

## 4. Uso del PLN (resumen)

| Tarea de PLN | Agente | Por qué hace falta PLN |
|---|---|---|
| Descripción en lenguaje natural de datos estructurados (*data-to-text*), inferencia del negocio y elección razonada de un precio | Intérprete | Convierte métricas en un borrador que el fundador entiende y corrige |
| Comprensión semántica de la propuesta de valor y de los segmentos | Analista | El texto libre del fundador no se puede convertir en reglas fijas sin perder matices |
| Generación de objeciones en la voz del cliente | Analista | Son distintas para cada negocio |
| Razonamiento trazable con evidencias citadas | Analista | El fundador tiene que poder discrepar |
| Paso de cualitativo a rango cuantitativo con confianza | Analista | Comunica la incertidumbre en vez de dar una cifra falsa |
| Autocrítica (supuestos que comprobar) | Analista | Fomenta el pensamiento crítico |
| Generación condicionada (tono, restricciones, idioma) | Estratega | La comunicación final es texto adaptado a lo aprobado |

**Lo que el PLN no hace:** calcular dinero ni métricas de la base de datos, decidir o usar datos externos que no estén en la entrada.

**Técnicas de prompting:**
- rol y reglas en el mensaje de sistema;
- esquema JSON en el prompt, más `response_format: json_object`;
- evidencias obligatorias;
- anclaje en datos: bloque `customer_database` con métricas y una estimación de retención de la que debe partir;
- rangos con nivel de confianza;
- bucle de autocorrección con el error de validación;
- temperatura 0,3.

## 5. Tecnologías utilizadas

### Lenguaje y librerías (en ejecución)

| Tecnología | Versión | Para qué |
|---|---|---|
| Python | 3.13 (local; `py -3.13`) | Lenguaje |
| Streamlit | 1.68.0 | Interfaz web y estado de la sesión |
| Pydantic | 2.14.4 | Validación de entradas y de las respuestas JSON de los LLM |
| httpx | 0.29.0 | Cliente HTTP para la API de OpenRouter |
| pandas | 3.1.2 | Tablas de segmentos y resultados |
| python-dotenv | ≥ 1.0 | Leer la clave desde `.env` en local |
| sqlite3 | incluido en Python | Base de datos de clientes (abierta en memoria) |
| fpdf2 | 2.9.0 | Informe PDF |
| Apache ECharts | 6.1, incluido en Streamlit (`st.echarts_chart`) | Gráfico de ingresos por escenario |

### Desarrollo y pruebas

| Herramienta | Para qué |
|---|---|
| pytest 9.2.0 | 65 tests |
| `streamlit.testing.v1.AppTest` | Tests del flujo de la interfaz sin navegador |
| `httpx.MockTransport` | Simular OpenRouter en los tests (sin clave ni coste) |
| uv | Crear el entorno virtual (`uv venv --python 3.13`) |
| ruff | Revisión de estilo y errores |

### Modelos de IA en ejecución (OpenRouter, plan gratuito)

| Modelo | Papel |
|---|---|
| `google/gemma-4-31b-it:free` | Principal (analista y estratega) |
| `nvidia/nemotron-3.5-super-vl:free` | Alternativo nº 1 |
| `meta/muse-ember-1.1:free` | Alternativo nº 2 |

- La lista se comprobó en la API pública de OpenRouter el 13/12/2026. Los modelos del planteamiento inicial (Llama 3.3 70B y Qwen 2.5 72B) ya no estaban en la lista gratuita.
- Se puede cambiar con la variable `OPENROUTER_MODELS` (ya no desde la interfaz).
- En las pruebas del 13/12, `gemma-4-31b-it:free` devolvió a veces 429 (límite de uso) y respondieron los alternativos. Las respuestas tardan entre 30 y 80 s.
- **Consumo estimado:** 2 llamadas y ≈ 4.000–5.000 tokens por ejecución completa; al subir una base propia fuera de la plantilla, 2 llamadas más: lector de esquema (≈ 5.400 tokens medidos con el CSV de 250.000 filas, contando el razonamiento del modelo) e intérprete (≈ 2.000). Los prompts miden ≈ 1.600 tokens (analista, la mitad son métricas de la base de datos) y ≈ 1.000 (estratega), y las respuestas ≈ 600–900 cada una. Las cifras exactas aparecen en cada traza.

### Despliegue (previsto)
- **Streamlit Community Cloud** (gratuito), con la clave en *Secrets*.

### Herramientas de IA usadas para construir el proyecto (hay que declararlas)

| Herramienta | Uso |
|---|---|
| **Claude Code** (Anthropic), app de escritorio | Asistente de programación: código, tests, documentación, diseño del flujo y revisión en el navegador, bajo supervisión del equipo |
| Skill `find-skills` (vercel-labs) | Buscar e instalar skills para el proyecto |
| Skill `prompt-perfecto` (propia) | Convertir las peticiones en prompts estructurados antes de ejecutarlos |
| Skill `developing-with-streamlit` (Streamlit, oficial) | Guía de buenas prácticas de Streamlit 1.68: tema, `AppTest`, `st.echarts_chart`, accesibilidad |
| Skill `architecture-diagram` (Cocoon AI, MIT) | Plantilla del diagrama de arquitectura (`docs/arquitectura.html`) |
| Skills instaladas pero no invocadas | `openrouter-models` (los modelos se consultaron directamente en la API pública), `pricing`, `create-readme`, `frontend-design` (sus criterios inspiraron el estilo, pero la skill no se ejecutó) |

`[Cada miembro: añadid cualquier otra herramienta de IA que hayáis usado, p. ej. ChatGPT o Copilot]`

## 6. Estructura del repositorio

```
ai-agents-founders/
├── app.py                      Interfaz Streamlit y máquina de estados de las 4 fases
├── pricepulse/
│   ├── schemas.py              Contratos Pydantic (entrada, salidas de los agentes, HumanDecision)
│   ├── prompts.py              Prompts del analista y del estratega
│   ├── llm.py                  Cliente OpenRouter: solo :free, reintentos, modelo alternativo, validación JSON
│   ├── agents.py               Orquestación; el punto de control va entre el analista y las finanzas
│   ├── finance.py              Motor económico determinista (sin IA)
│   ├── data.py                 Base de datos de clientes: SQLite/CSV, validación y métricas por segmento
│   ├── estimates.py            Propuestas con datos: retención, clientes nuevos, objetivo y opciones de precio (sin IA)
│   ├── autofill.py             Mezcla un borrador con el formulario sin pisar lo escrito
│   ├── demo.py                 3 ejemplos ficticios bilingües + modo demo basado en reglas
│   ├── trace.py                Trazas JSON internas de cada ejecución
│   ├── pdf_report.py           Informe PDF descargable
│   ├── report.py               Informe Markdown (acompaña a las trazas)
│   └── i18n.py                 Textos de la interfaz en español e inglés
├── tests/
│   ├── test_finance.py         Motor financiero con valores calculados a mano
│   ├── test_data.py            Base de datos, estimaciones y PDF
│   ├── test_interpreter.py     Agente intérprete y subida de bases en la app
│   ├── test_mapping.py         Lector de esquema, normalización, privacidad y portada
│   └── fixtures/               CSV pequeño y ficticio con columnas de una exportación real
│   ├── test_llm.py             Parser JSON y cliente OpenRouter con red simulada
│   └── test_app_flow.py        Flujo completo con AppTest (incluye que no se llega a la fase 4 sin validar)
├── data/                       fitflow.db, linguabox.db, datanest.db (bases sintéticas)
├── scripts/
│   ├── build_example_dbs.py    Genera las 3 bases sintéticas (semilla fija)
│   ├── generate_traces.py      Genera trazas de ejemplo (demo o --live) con .md y .pdf
│   └── build_architecture.py   Genera docs/arquitectura.html
├── docs/
│   ├── documento_tecnico.md    Documento para la asignatura (castellano)
│   ├── devpost_page.md         Texto para la página de Devpost (inglés)
│   ├── guion_video.md          Guion del vídeo de 3 minutos
│   ├── arquitectura.html       Diagrama de arquitectura (exportable a PNG o PDF)
│   ├── proyecto_completo.md    Este documento
│   ├── presentacion_resumen.md Resumen para presentar
│   ├── traces/                 6 trazas de ejemplo (3 casos × 2 idiomas, modo demo) + informes .md y .pdf
│   └── screenshots/            5 capturas de la app
├── .streamlit/
│   ├── config.toml             Tema visual propio
│   └── secrets.toml.example    Plantilla de secretos para Streamlit Cloud
├── README.md                   Documentación principal (inglés, para Devpost)
├── requirements.txt / requirements-dev.txt
├── .env.example                Plantilla de la clave (el .env real no se sube)
├── .gitignore                  Excluye .env, secrets.toml, .venv, .agents, .claude…
├── pytest.ini
└── LICENSE                     MIT
```

Son unas 4.500 líneas de Python entre la app, el paquete, los tests y los scripts.

## 7. Modelo económico

Para cada segmento *s* y escenario *e*:

- clientes_s = clientes_activos × reparto_s
- retenidos_s,e = clientes_s × retención_s,e (**la fija el humano**)
- captados_e = clientes_activos × captación_e (**la propone Python con los datos y la fija el humano**)

**Estimaciones con la base de datos** (`pricepulse/data.py` y `estimates.py`):
- baja normal en 60 días = 1 − (1 − baja mensual)²;
- sensibilidad = (baja en los 60 días tras el último cambio − baja normal) / % de ese cambio;
- retención estimada = 1 − (baja normal + sensibilidad × % del nuevo cambio), con confianza menor si el nuevo cambio es mucho mayor que el anterior;
- clientes nuevos propuestos (solo en bajadas) = altas al mes × elasticidad de las altas × % de bajada, por escenario;
- objetivo propuesto: bajada → minimizar bajas; retención media estimada ≥ equilibrio + 2 puntos → maximizar margen; si no, minimizar bajas.
- MRR_e = (Σ retenidos + captados) × precio_nuevo
- coste_unitario = precio_actual × (1 − margen)
- beneficio_bruto_e = clientes_e × (precio − coste_unitario)
- equilibrio de ingresos = precio_actual / precio_nuevo
- equilibrio de beneficio = (precio_actual − coste) / (precio_nuevo − coste)

## 8. Fiabilidad y manejo de errores

| Riesgo | Solución |
|---|---|
| JSON inválido o incompleto | Extracción tolerante, validación Pydantic y reintento con el error |
| Límite de uso o caída del modelo | Un 429 salta al siguiente modelo `:free`, tope total de 75 s y paso automático al modo demo con aviso |
| Base de datos inválida | Mensaje claro (no es SQLite, faltan tabla o columnas, fechas ilegibles…) |
| Clave inválida | Error inmediato, sin probar más modelos ni mostrar la clave |
| Modelo de pago por error | `ensure_free()` lo rechaza |
| El modelo renombra o se salta un segmento | Se alinea con los nombres del fundador; si falta, rango amplio y confianza baja |
| Datos incoherentes | Mensajes de validación claros |
| Errores de cálculo | Python con tests calculados a mano |
| Aceptación ciega de la IA | Casilla obligatoria y confirmación extra si no se cambia nada |
| Sin clave | Modo demo automático, completo y claramente etiquetado |

## 9. Pruebas (65 tests, todos pasan)

- **Finanzas:** escenarios calculados a mano (también con cuotas distintas por segmento), captación de clientes, equilibrios, precio por debajo del coste, sin margen, lectura de resultados, validaciones de entrada.
- **Base de datos y estimaciones:** métricas sobre una base construida a mano, CSV con punto y coma y fechas europeas, archivos inválidos, coherencia de las 3 bases de ejemplo, retención estimada, objetivo y clientes nuevos propuestos, bloque de datos en el prompt, PDF en los dos idiomas.
- **Lector de esquema (14):** sin valores personales en perfil, prompts ni traza; sinónimos sobre una exportación ficticia en español; baja por estado; tramos de precio; «Otros»; repartos y filtro; respuesta de la IA aceptada o rechazada si cita una columna que no existe; portada; edición del mapeo y paso a reglas.
- **Agente intérprete (14):** no pisa lo escrito por el fundador, borrador por reglas, borrador con modelo simulado (la tabla `business` manda, el precio sale de una opción de Python, sin filas de clientes en el prompt), subida real en la app de SQLite con y sin `business` y de CSV, «Volver a interpretar», traza `database → interpreter → analyst` y paso a reglas si fallan los modelos.
- **LLM:** extracción de JSON, rechazo de modelos de pago, reintento tras JSON inválido, salto inmediato ante un 429, tope de tiempo, clave inválida que corta sin filtrar la clave, fallo de todos los modelos.
- **Flujo de la interfaz:**
  - el ejemplo carga su base de datos;
  - recorrido completo que exige la validación humana, con el orden `database → analyst → proposal → human_checkpoint → finance → strategist` en la traza;
  - confirmación extra si no se toca nada;
  - propuestas rellenadas y editables;
  - objeciones descartadas y añadidas;
  - reparto inválido; añadir y quitar segmentos;
  - paso automático a demo si fallan los modelos;
  - botón de idioma que conserva el progreso.

```powershell
.venv\Scripts\python -m pytest
```

## 10. Interfaz y diseño

- **Tema propio** de estilo «etiqueta de precio risográfica»: fondo papel `#F4F1E8`, tinta `#1B1A17`, rojo `#C93A22` y verde azulado `#1E7F78` para mejoras.
- **Tipografías:** Bricolage Grotesque (títulos), Instrument Sans (texto) e IBM Plex Mono (cifras y etiquetas).
- **Cabecera** con indicador de las 4 fases y **botón ES/EN arriba a la derecha**, que cambia toda la app sin perder el progreso.
- **Portada:** visible hasta elegir un ejemplo o subir una base; vuelve al quitar la base.
- **«Cómo hemos leído tus datos»:** un selector por papel, explicaciones, avisos, columnas personales ocultas, filtro y «Aplicar y recalcular».
- **Barra lateral:** ejemplos, subida de la base de datos (.db, .sqlite o .csv, con cualquier columna), plantilla CSV opcional, «Quitar base de datos» y «Empezar de nuevo». La clave, los modelos y el modo los decide el servidor.
- **Fase 1:** panel de la base de datos y segmentos como tarjetas en rejilla de 3 columnas (en móvil se apilan), en lugar de tablas.
- **Fase 3:** el análisis de la IA a la izquierda y los controles del fundador a la derecha, segmento a segmento; debajo, las estimaciones propuestas.
- **Fase 4:** tarjetas por escenario, gráfico de ingresos (gris = hoy, verde = mejora, rojo = empeora) y tarjetas por segmento. Solo se descarga el informe en PDF.
- **Espera:** mensaje centrado a pantalla completa mientras trabajan los agentes.
- **Accesibilidad:** etiquetas en todos los campos, descripción alternativa en el gráfico e iconos Material.

## 11. IA responsable y limitaciones

- **Hipótesis, no previsiones:** las retenciones suponen que cada segmento reacciona como en el último cambio; no sustituyen a encuestas, entrevistas ni tests A/B.
- **Depende de los datos:** con pocos clientes o sin cambios anteriores, la estimación es débil (confianza baja).
- **Foto mensual:** no contempla el calendario de bajas, contratos anuales, precios congelados, impuestos ni la reacción de la competencia.
- **Modelos gratuitos:** pueden ser lentos, tener límites o desaparecer.
- **Sesgos posibles:** exagerar la sensibilidad al precio, estereotipos según la etiqueta del segmento o hechos inventados. Se mitigan con evidencias obligatorias, autocrítica del modelo, revisión humana y cálculo en código.
- **Privacidad:** la base de datos subida se lee en memoria y no se guarda; al modelo solo llegan métricas agregadas por segmento, nunca filas de clientes. Los textos van a OpenRouter y al proveedor del modelo. La clave nunca se guarda, se registra ni se muestra.

## 12. Estado de los entregables

| Entregable | Estado |
|---|---|
| App funcional (modo demo) | ✅ Hecho y verificado en el navegador |
| App con IA real | ✅ Probada en local el 13/12 con la clave de `.env` (flujo completo FitFlow) |
| Base de datos de clientes y 3 bases sintéticas | ✅ |
| Cambios de `COSAS_A_CAMBIAR.md` | ✅ Los 6 |
| Agente intérprete de bases propias | ✅ Probado con IA real el 13/12 |
| Cualquier base de datos (lector de esquema, recuadro de mapeo, cuota por segmento) y portada | ✅ Probado con IA real el 13/12 con un CSV de 250.000 filas |
| Tests | ✅ 65/65 |
| Documento técnico (castellano) | ✅ Escrito · ⏳ Faltan las contribuciones de cada miembro y los enlaces |
| README / Devpost / AI Disclosure / Time-Saved / Human Judgment / Responsible AI | ✅ Escrito · ⏳ Faltan URLs, tiempos medidos y tokens reales |
| Diagrama de arquitectura | ✅ `docs/arquitectura.html` · ⏳ Exportar a PNG para Devpost |
| Trazas de 3 tareas | ✅ En modo demo, con .md y .pdf · ⏳ Generar con IA real (`--live`) |
| Capturas | ✅ 6 en `docs/screenshots/` (incluida la portada) |
| Guion del vídeo | ✅ · ⏳ Grabar y subir (≤ 3 min) |
| Repositorio público | ⏳ Hay git y remoto (`github.com/moraalees/PricePulse`); falta subir los cambios y comprobar que es público |
| Despliegue en Streamlit Cloud | ⏳ Pendiente |
| Envío a Devpost | ⏳ Pendiente (antes del 18/12, 17:00 hora de París) |

## 13. Comandos útiles

```powershell
# Ejecutar la app en local
.venv\Scripts\streamlit run app.py

# Tests
.venv\Scripts\python -m pytest

# Trazas con IA real (requiere OPENROUTER_API_KEY en .env)
.venv\Scripts\python scripts\generate_traces.py --live --lang en

# Regenerar el diagrama de arquitectura
.venv\Scripts\python scripts\build_architecture.py
```

# PricePulse AI: documento técnico

**Asignatura:** Modelos de Inteligencia Artificial - Opción C: AI Agents for Founders Challenge (HETIC 2026)

**Equipo:** David Benítez Marín - Jaime Verdugo Serrano - Cristian Morales Canosa

**Repositorio:** [URL DEL REPOSITORIO](https://github.com/moraalees/ProyectoMIA-PricePulse.git) · **Agente desplegado:** `[URL DE STREAMLIT CLOUD]` · **Vídeo:** `[URL]` · **Devpost:** `[URL]`

---

## 1. Resumen

PricePulse AI es un agente web que ayuda a fundadores de negocios de suscripción a evaluar un cambio de precio (subida, bajada o reestructuración) **antes** de aplicarlo. Funciona así:

0. Se carga la **base de datos de clientes** del fundador (SQLite o CSV; cada ejemplo trae una sintética) y Python calcula métricas por segmento: bajas, antigüedad, uso, NPS, contratos anuales, pagos fallidos y reacción a cambios de precio anteriores. Si es una base propia, un **agente intérprete** la lee y redacta un borrador del formulario (nombre, propuesta de valor, descripción de cada segmento, contexto y un precio nuevo elegido entre opciones calculadas en Python) que el fundador revisa y edita.
1. Un primer agente de PLN analiza la propuesta de valor, los perfiles de cliente **y esas métricas**, y propone reacciones, objeciones y rangos de retención razonados y anclados en los datos.
2. El flujo **se detiene obligatoriamente** para que el fundador revise y ajuste esas hipótesis y las estimaciones propuestas (objetivo y clientes nuevos), calculadas en Python a partir de los datos.
3. Código Python **determinista** calcula el impacto económico en tres escenarios.
4. Un segundo agente de PLN redacta borradores de comunicación.

Ninguna decisión ni acción externa la toma el agente.

## 2. El problema

Cambiar el precio es una de las decisiones más delicadas de una startup. Si se hace sin pensar en cada tipo de cliente, provoca bajas inesperadas (*churn*). Hacerlo bien a mano lleva entre 45 y 60 minutos:
- definir segmentos;
- imaginar las objeciones de cada uno;
- montar una hoja de cálculo con escenarios;
- redactar el correo.

Por eso muchos fundadores se lo saltan y deciden por intuición.

## 3. Uso del PLN en el agente (criterio 3a)

El agente usa modelos de lenguaje (LLM) gratuitos a través de OpenRouter en **cuatro tareas de PLN** bien delimitadas.

### 3.0 Agente lector de esquema: entender las columnas de cualquier exportación

Cada empresa exporta sus clientes a su manera: columnas en español o inglés, separador `;`, «estado = Baja» en lugar de una fecha de baja, cuotas con «€». En lugar de exigir la plantilla, un agente **entiende el esquema**:

| Entrada | Tarea de PLN | Salida |
|---|---|---|
| Perfil del archivo (`pricepulse/profiling.py`): nombres de columna, tipo, % vacío, rango y los 10 valores más frecuentes de las columnas de categorías. Las columnas personales (nombre, e-mail, teléfono, dirección, IBAN…) aparecen solo con su tipo, sin valores | **Comprensión de esquema y asignación de columnas a papeles** (*schema matching*): interpretar nombres en varios idiomas y valores como «Baja», «Anual» o «Precio» | `ColumnMapping`: columna de cuota, alta, baja o estado + valores de baja, segmento, plan + valores anuales, uso, tickets, NPS, hasta 3 columnas extra, una explicación por papel y avisos |

Salvaguardas: la respuesta se valida en Python contra los datos (`schema_map.validate_mapping`: las columnas existen, la cuota es numérica en ≥ 90 % de filas, las fechas se leen en ≥ 80 %, los valores de baja existen). Si no encaja, o no hay clave, o fallan los modelos, se usan reglas de sinónimos (`schema_map.guess_mapping`) y se avisa. El fundador ve el resultado en el recuadro editable «Cómo hemos leído tus datos» y puede corregir cada papel o analizar solo una parte (por ejemplo, unos planes). Después Python normaliza los datos en memoria (`schema_map.normalize`) y calcula todas las métricas; las columnas extra se resumen por segmento (por ejemplo, el reparto de motivos de baja entre los que se fueron) y llegan así al analista. Con el CSV real de 250.000 filas y 47 MB, leer, perfilar, normalizar y calcular tarda ≈ 3 s sin contar la IA.

### 3.0b Agente intérprete: de datos estructurados a lenguaje natural

Cuando el fundador sube su propia base de datos, Python calcula las métricas y un agente las **interpreta** para rellenar el formulario como lo haría un ejemplo:

| Entrada | Tarea de PLN | Salida |
|---|---|---|
| Métricas agregadas por segmento, nombre del archivo y nombres de los segmentos | **Generación de texto a partir de datos (*data-to-text*)**: describir en lenguaje natural quién es cada segmento y qué valora, citando 2-3 métricas | Descripción por segmento («uso bajo (6 al mes) y NPS 5,5; el 16,9 % se fue tras la última subida») |
| Lo anterior | **Inferencia y resumen**: proponer un nombre y una propuesta de valor provisionales y resumir lo que dicen los datos para el precio | `service_name`, `value_proposition`, `change_notes` |
| Opciones de precio calculadas en Python (retención esperada, equilibrio, cambio de ingresos) | **Elección razonada**: escoger una opción, o ninguna, y explicarla | `chosen_change_pct`, `price_reason` |
| Lo anterior | **Detección de problemas en los datos** | `data_warnings` |

Salvaguardas: el modelo solo ve métricas agregadas, nunca filas de clientes; no escribe precios (elige una opción de la lista y Python comprueba que existe); si la base trae la tabla `business`, su nombre y propuesta de valor mandan sobre lo que diga el modelo; los nombres de segmento se alinean con los de los datos. El borrador se etiqueta como tal y no se sobrescribe nada que el fundador haya escrito (`pricepulse/autofill.py`).

### 3.1 Agente analista: comprensión y generación estructurada

| Entrada (lenguaje natural + datos) | Tarea de PLN | Salida |
|---|---|---|
| Propuesta de valor en texto libre, descripción de cada segmento, contexto del cambio, precios y **métricas de la base de datos** | **Comprensión semántica**: entender qué problema resuelve el servicio y qué valora cada perfil, para juzgar si el nuevo precio encaja con el valor percibido | Reacción probable por segmento |
| Lo anterior | **Generación de objeciones**: formular en la voz del cliente los motivos de rechazo plausibles | Lista de objeciones por segmento |
| Lo anterior | **Razonamiento explicado y trazable**: justificar cada reacción citando los datos de entrada y las métricas (*evidence_from_input*, p. ej. «baja mensual 4,3 %») | Razonamiento + evidencias |
| Lo anterior + estimación de retención calculada con los datos | **Estimación cualitativa → cuantitativa acotada**: partir de la estimación basada en datos y ajustarla con lo que dice el texto, explicando cualquier desviación | `retention_low`, `retention_high`, `confidence` |
| Su propio análisis | **Autocrítica**: señalar los supuestos débiles que el fundador debería comprobar | `assumptions_to_verify` |

La salida es **JSON estructurado**. El prompt (`pricepulse/prompts.py`) incluye el esquema exacto, y la respuesta se valida con Pydantic (`pricepulse/schemas.py`). Si no cumple el esquema, el cliente (`pricepulse/llm.py`):
1. reenvía al modelo el error de validación para que corrija su respuesta;
2. si vuelve a fallar, prueba con otro modelo gratuito.

Con esto, el texto libre del fundador se transforma en información **estructurada y verificable**: es extracción de información y generación condicionada a un esquema.

### 3.2 Agente estratega: generación condicionada al juicio humano

Recibe solo lo que el fundador ha aprobado:
- las objeciones que ha mantenido o editado;
- su retención esperada;
- su objetivo;
- sus notas;
- las cifras calculadas por Python.

Con eso genera texto persuasivo pero honesto:
- un mensaje clave por segmento;
- una respuesta a cada objeción;
- un **borrador** de correo de anuncio con marcadores `[FECHA DE EFECTO]`;
- consejos de lanzamiento.

El PLN aquí es **generación de texto con control de tono, contenido y restricciones**: no inventar cifras, no usar urgencia falsa y adaptar el idioma (español, inglés o francés).

### 3.3 Lo que el PLN NO hace

- **No calcula dinero.** Los LLM se equivocan con la aritmética, así que todas las cuentas están en `pricepulse/finance.py`.
- **No decide.** Ni aplica precios ni envía correos.
- **No calcula métricas ni precios.** Bajas, antigüedad, NPS, la reacción a cambios anteriores y las opciones de precio las calculan `pricepulse/data.py` y `estimates.py`; el modelo solo las interpreta y elige.
- **No usa datos externos.** El prompt prohíbe inventar datos de mercado o competidores que no estén en la entrada.

### 3.4 Técnicas de ingeniería de prompts aplicadas

- **Rol y reglas explícitas** en el mensaje de sistema.
- **Esquema JSON** incluido en el prompt, junto con `response_format: json_object` cuando el modelo lo admite.
- **Exigencia de evidencias.** Cada afirmación debe apoyarse en la entrada, lo que reduce las alucinaciones.
- **Anclaje en datos (*grounding*).** El prompt incluye un bloque `customer_database` con las métricas por segmento y una estimación de retención calculada en Python; el modelo debe partir de ella y justificar cualquier desviación.
- **Rangos en lugar de cifras puntuales**, con nivel de confianza, para comunicar incertidumbre.
- **Bucle de autocorrección.** El error de validación se devuelve al modelo para que reintente.
- **Temperatura baja (0,3)** para respuestas más estables.

## 4. Por qué el PLN es útil en este caso y qué decide la persona (criterio 3d)

**Por qué el PLN y no programación tradicional:**
1. **La entrada es lenguaje natural ambiguo.** Una descripción como "estudios pequeños que comparan con herramientas gratuitas" no se puede convertir en reglas fijas sin perder matices. Un LLM capta que ese segmento es sensible al precio y por qué.
2. **Las objeciones son texto nuevo para cada negocio.** No hay una tabla de objeciones que sirva para todos los sectores. Generarlas en la voz del cliente es una tarea típica de generación de lenguaje.
3. **El razonamiento debe ser legible por una persona.** El valor no está solo en un número de retención, sino en explicar *por qué*, para que el fundador pueda estar de acuerdo o no.
4. **La comunicación final es texto.** Redactar correos y respuestas adaptados a cada perfil es generación de lenguaje.

**Comparación con nuestro modo demo.** Para que se pueda probar sin clave, incluimos un modo demo basado en reglas (`pricepulse/demo.py`). Usa las métricas de la base de datos y plantillas fijas (sin base de datos, busca palabras clave como "precio" o "cadena"). Sus objeciones son genéricas y su razonamiento es mecánico: justo lo que demuestra el valor añadido del PLN. Con IA real, el agente cruza los datos con el texto (p. ej. «la app móvil no compensará a quienes apenas la usan, y su NPS es 5,5»). Comparar una traza demo con una real lo hace visible.

**Por qué una base de datos y no solo texto.** Sin datos, el agente solo puede razonar sobre descripciones («estudios pequeños, sensibles al precio»). Con la base de datos, sus rangos se anclan en lo que ese segmento hizo de verdad en la subida anterior (p. ej. FitFlow: se fue el 16,9 % de los sensibles al precio en 60 días, frente al 8,5 % habitual). La IA aporta la interpretación; los datos, la exactitud.

**Qué tarea resuelve:** convierte en unos 5–8 minutos un análisis de 45–60 minutos (segmentar, anticipar objeciones, modelar escenarios y redactar la comunicación), y obliga a una revisión crítica que a mano se suele saltar.

**Qué decisiones quedan en manos de una persona:**

| Decisión | Dónde |
|---|---|
| Si el borrador del intérprete describe bien su negocio (nombre, propuesta de valor, segmentos, precio nuevo) | Fase 1: todo es editable y nada se analiza hasta pulsar «Analizar» |
| Qué objeciones son reales para sus clientes (mantener, editar, descartar o añadir) | Fase 3, editor de objeciones |
| Qué retención pesimista, esperada y optimista se usa en los cálculos | Fase 3, *sliders* (con el rango de la IA y la estimación de sus datos al lado) |
| Cuántos clientes nuevos espera captar | Fase 3, «Estimaciones propuestas»: Python lo propone con los datos y el fundador lo acepta o lo cambia |
| El objetivo: minimizar bajas o maximizar margen | Fase 3, «Estimaciones propuestas»: propuesta razonada y editable |
| Confirmar que ha revisado el razonamiento y los supuestos | Fase 3, casilla obligatoria |
| Aplicar o no el cambio de precio, y qué comunicar, a quién y cuándo | Fuera de la app: PricePulse no envía nada |

Para que la revisión no sea un clic rutinario:
- se muestra la **retención de equilibrio** (por debajo de ella se pierden ingresos) junto a los *sliders*;
- la IA lista sus propios puntos débiles;
- cada propuesta calculada con los datos explica por qué (p. ej. «la retención media estimada, 87,9 %, supera el punto de equilibrio, 79,0 %»);
- si el fundador acepta todas las estimaciones y propuestas sin tocar nada, la app le avisa y le pide una confirmación adicional.

## 5. Arquitectura

Diagrama completo: [`arquitectura.html`](arquitectura.html) (ábrelo en el navegador; se puede exportar a PNG o PDF desde el botón `⋯`).

```
Base de datos (SQLite/CSV) ──► data.py: métricas por segmento (Python + SQL)
                                                │  ──► [0 Agente intérprete] ⇄ OpenRouter (:free): borrador editable del formulario
                                                │
Fundador ──► [1 Entrada · Pydantic] ──► [2 Agente analista] ⇄ OpenRouter (:free)
                                                │  (sin clave, fallo o > 75 s → modo demo por reglas)
                                                │  estimates.py: propuestas (objetivo, clientes nuevos)
                                                ▼
                               [3 PUNTO DE CONTROL HUMANO]  ← el agente se detiene
                                                │  HumanDecision (única vía para seguir)
                                                ▼
                          [4a finance.py · Python puro] ──► [4b Agente estratega] ⇄ OpenRouter (:free)
                                                                     │
                                       borradores ──► el fundador decide y envía fuera de la app
              (en todas las fases) ──► trace.py: traza JSON interna · pdf_report.py: informe PDF
```

### 5.1 Componentes

| Módulo | Responsabilidad |
|---|---|
| `app.py` | Interfaz Streamlit y máquina de estados (`st.session_state["stage"]`: 1 → 3 → 4). La fase 4 solo se alcanza con el botón «Validar» de la fase 3, que construye un `HumanDecision`. |
| `pricepulse/schemas.py` | Contratos Pydantic: `BusinessInput`, `AnalysisResult`, `HumanDecision`, `StrategyResult`. Valida, por ejemplo, que el reparto sume 100 % y que pesimista ≤ esperada ≤ optimista. |
| `pricepulse/prompts.py` | Prompts de sistema y de usuario de los dos agentes. |
| `pricepulse/llm.py` | Cliente de OpenRouter: solo modelos `:free` (rechaza cualquier otro en código), tiempo de espera, reintentos con espera creciente, modelo alternativo, extracción robusta de JSON y validación. Corta en seco ante una clave inválida (401/402/403). |
| `pricepulse/agents.py` | Orquesta los pasos y alinea los segmentos devueltos por el modelo con los del fundador (si el modelo renombra o se salta uno, se pone un rango amplio y de confianza baja). |
| `pricepulse/finance.py` | Motor económico determinista: 3 escenarios, retención de equilibrio de ingresos y de beneficio, y una lectura de los números sin recomendación. |
| `pricepulse/data.py` | Base de datos de clientes: abre SQLite (en memoria, sin tocar el disco) o CSV, valida el esquema y calcula con SQL y Python las métricas por segmento y la reacción a cambios de precio anteriores (ventana de 60 días). |
| `pricepulse/estimates.py` | Propuestas deterministas: retención por segmento a partir de la sensibilidad histórica, clientes nuevos a partir de la elasticidad de las altas, objetivo recomendado con su motivo y **opciones de precio** (−10, +5, +10, +15 y +20 %, redondeadas) con retención esperada, equilibrio y cambio de ingresos frente a no tocar el precio. |
| `pricepulse/autofill.py` | Regla para mezclar un borrador con el formulario: un campo se rellena solo si está vacío o conserva el último valor automático; lo escrito por el fundador nunca se sobrescribe. |
| `pricepulse/demo.py` | Tres negocios ficticios (en español, inglés y francés) con su base de datos sintética y un sustituto basado en reglas para los dos agentes. |
| `pricepulse/trace.py` | Traza JSON interna de cada ejecución (nunca guarda la clave). No se muestra en la interfaz. |
| `pricepulse/pdf_report.py` | Informe PDF descargable (fpdf2), en el idioma activo. |
| `pricepulse/report.py` | Informe Markdown que acompaña a las trazas de `docs/traces/`. |
| `scripts/build_example_dbs.py` | Genera las 3 bases sintéticas (36 meses simulados, semilla fija). |
| `pricepulse/i18n.py` | Interfaz en español, inglés y francés; los agentes responden en el idioma elegido. |

### 5.2 Base de datos de clientes

Elegimos **SQLite alojada en el proyecto** en lugar de una API externa: es gratis, no necesita servicios ni claves, funciona en Streamlit Community Cloud y el jurado puede probarla sin registrarse. Una API tendría sentido con datos vivos y multiusuario, que no es el caso.

| Tabla | Columnas |
|---|---|
| `customers` (obligatoria) | `customer_id`, `segment`, `plan` (monthly/annual), `monthly_price`, `signup_date`, `churn_date` (vacía si sigue activo), `monthly_usage`, `support_tickets`, `nps` |
| `payments` (opcional) | `customer_id`, `month`, `amount`, `status` (paid/failed) |
| `price_changes` (opcional) | `change_date`, `old_price`, `new_price`, `note` |
| `business` (opcional, una fila) | `service_name`, `value_proposition`, `currency`, `gross_margin_pct`: si existen, mandan sobre el borrador de la IA |

**Métricas (todas en Python, fecha de referencia = la última fecha de los datos):**
- baja mensual de los últimos 12 meses, excluyendo las ventanas de 60 días tras cada cambio de precio;
- reacción a cada cambio anterior: % de clientes del segmento que se fue en 60 días frente al que se habría ido igualmente, (1 − (1 − baja mensual)²);
- sensibilidad = puntos de baja extra por cada 1 % de subida; estimación para el nuevo precio = baja normal en 60 días + sensibilidad × % de cambio;
- elasticidad de las altas = % de cambio en altas en los 60 días siguientes / % de cambio de precio (para proponer clientes nuevos en una bajada).

**Datos sintéticos de los ejemplos.** Cada ejemplo tiene su base (`data/*.db`): clientes ficticios simulados mes a mes durante 36 meses con altas, bajas normales (menores con plan anual) y una ola de bajas tras un cambio de precio pasado, con una sensibilidad distinta por segmento. La app no conoce esos parámetros: los mide a partir de las filas, igual que haría con datos reales.

### 5.3 Modelo económico (fase 4a)

Para cada segmento *s* y escenario *e* ∈ {pesimista, esperado, optimista}:

- cuota_s = cuota media que paga hoy el segmento (calculada con la base; editable; si está vacía, el precio actual)
- r = precio_nuevo / precio_actual (el mismo % de cambio para todas las cuotas)
- clientes_s = clientes_activos × reparto_s
- retenidos_s,e = clientes_s × retención_s,e (fijada por el humano)
- captados_e = clientes_activos × captación_e (propuesta con los datos, fijada por el humano), que pagan la cuota media × r
- MRR_hoy = Σ clientes_s × cuota_s
- MRR_e = Σ retenidos_s,e × cuota_s × r + captados_e × cuota_media × r
- coste de servir a un cliente = su cuota de hoy × (1 − margen)
- beneficio_bruto_e = MRR_e − coste de los clientes que quedan
- retención de equilibrio de ingresos = precio_actual / precio_nuevo = 1 / r
- retención de equilibrio de beneficio = margen / (r − 1 + margen), igual que (precio_actual − coste) / (precio_nuevo − coste)

Con un único precio para todos (los ejemplos), es exactamente clientes × precio. Con una exportación real cuyas cuotas van de 30 a 2.166 € según el plan, usar una sola cuota (la mediana) daba unos ingresos de hoy de ≈ 8 M€ frente a los 40 M€ reales; con la cuota media de cada segmento, la fase 4 parte de 39,9 M€ (la diferencia es el redondeo del reparto).

### 5.4 Fiabilidad y manejo de errores

| Riesgo | Mitigación |
|---|---|
| El modelo devuelve JSON inválido o incompleto | Extracción tolerante (vallas de código, texto alrededor), validación Pydantic y reintento con el error |
| Límite de uso o caída del modelo gratuito | Un 429 salta al siguiente modelo `:free`; errores 5xx o de red se reintentan; tope total de 75 s; si todo falla, la app sigue en modo demo y lo avisa |
| Base de datos inválida | Mensaje claro (no es SQLite, falta la tabla `customers`, faltan columnas, fecha ilegible, sin clientes activos) |
| Segmentos que no están en la base de datos | Aviso en la fase 1; esos segmentos se analizan solo por su descripción |
| Clave inválida | Error inmediato y comprensible, sin probar más modelos y sin mostrar la clave |
| Uso accidental de un modelo de pago | `ensure_free()` rechaza cualquier id sin `:free` |
| Datos de entrada incoherentes | Validación con mensajes (reparto ≠ 100 %, subida con precio menor…) |
| Errores aritméticos | Cálculo en Python, con tests comprobados a mano |
| Aceptación ciega de la IA | Casilla obligatoria y aviso si no se cambia nada |

### 5.5 Pruebas

67 tests (`pytest`):
- **Motor financiero:** valores calculados a mano.
- **Base de datos:** métricas comprobadas sobre una base construida a mano, importación de CSV con punto y coma y fechas europeas, archivos inválidos y coherencia de las 3 bases de ejemplo con sus ejemplos.
- **Estimaciones:** sensibilidad, retención para subida y bajada, pérdida de confianza al extrapolar, objetivo y clientes nuevos propuestos.
- **Informe PDF** en español e inglés, con y sin base de datos.
- **Lector de esquema (14):** el perfil marca las columnas personales y ni sus valores ni los del CSV de prueba aparecen en el prompt ni en la traza; números en formato europeo y con «€»; asignación por sinónimos en una exportación ficticia con columnas reales en español (`tests/fixtures/clientes_ficticios.csv`); baja a partir de la columna de estado; segmentos por tramos de precio; más de 5 segmentos agrupados en «Otros»; repartos de columnas extra y filtro; respuesta de la IA válida aceptada y con una columna inexistente rechazada; portada al arrancar y tras «quitar» el ejemplo; edición del mapeo en la app y paso a reglas si fallan los modelos.
- **Agente intérprete:** la regla de mezcla no sobrescribe texto del fundador, el borrador por reglas, el borrador con un modelo simulado (la tabla `business` manda, el precio sale de una opción de Python, nombres de segmento exactos, sin filas de clientes en el prompt), y la subida real en `AppTest` (SQLite sin y con `business`, CSV, «Volver a interpretar» y fallo de los modelos).
- **Parser JSON.**
- **Cliente de OpenRouter** con red simulada: reintentos, salto inmediato ante un 429, tope de tiempo, clave inválida y rechazo de modelos de pago.
- **Flujo completo de la interfaz** con `streamlit.testing.v1.AppTest`. El test `test_full_flow_requires_human_validation` demuestra que el botón de validar está desactivado hasta la revisión, y que en la traza el orden es siempre `database` → (`interpreter`) → `analyst` → `proposal` → `human_checkpoint` → `finance` → `strategist`. Otros tests cubren las propuestas editables, las objeciones, los segmentos, el paso automático a demo y el cambio de idioma.

## 6. Tareas que resuelve el agente y trazas (criterio 3g)

El agente resuelve tres peticiones útiles distintas, una por tipo de cambio de precio, y cada una produce una traza completa:

| # | Petición | Ejemplo | Traza |
|---|---|---|---|
| 1 | **Subida de precio**: ¿cuántos clientes pierdo y compensa en margen? | FitFlow, SaaS para gimnasios, 29 → 35 € | `traces/*_fitflow.json` |
| 2 | **Bajada de precio** para frenar bajas ante un competidor: ¿cuánto tengo que captar para no perder ingresos? | LinguaBox, clases de idiomas, 49 → 39 € | `traces/*_linguabox.json` |
| 3 | **Reestructuración de plan** (se elimina el plan básico): ¿qué segmentos se van y cómo se lo comunico? | DataNest, analítica B2B, 99 → 119 € | `traces/*_datanest.json` |

Cada traza registra:
- las entradas y las métricas de la base de datos;
- con una base propia, el borrador del intérprete, las opciones de precio y qué campos cambió el fundador;
- las propuestas calculadas (objetivo, clientes nuevos);
- el prompt enviado y la respuesta del modelo (modelo, tokens, latencia, intentos);
- las sugerencias de la IA frente a la decisión humana;
- los escenarios calculados;
- los borradores.

Junto a cada traza hay un informe `.md` y el `.pdf` que descargaría el fundador.

## 7. Interfaz

La app (Streamlit) tiene:
- un indicador de progreso de las 4 fases y un selector ES/EN/FR arriba a la derecha;
- una **portada de bienvenida** (titular, 3 pasos, nota de privacidad y botones de ejemplo) en el área principal hasta que se elige un ejemplo o se sube una base; la barra lateral está siempre visible;
- barra lateral con los ejemplos (cada uno con su base sintética), la subida de la base de datos propia (cualquier CSV o SQLite), una plantilla CSV opcional y «Empezar de nuevo». La clave y los modelos ya no se muestran: se configuran en el servidor;
- un resumen de la base de datos cargada (métricas globales y una tarjeta por segmento);
- con una base fuera de la plantilla, el recuadro editable «Cómo hemos leído tus datos» (un selector por papel, explicaciones de la IA, avisos, filtro y «Aplicar y recalcular»);
- con una base propia, un recuadro «Borrador generado por IA a partir de tus datos» con lo que se ha rellenado, el precio propuesto y su motivo, los avisos sobre los datos y un botón «Volver a interpretar»;
- segmentos editables como tarjetas (añadir y quitar), en lugar de una tabla;
- **análisis de la IA junto a los controles del fundador**, segmento a segmento, con la estimación de sus datos al lado;
- objeciones como casillas (desmarcar las que no aplican) y un campo para añadir otras;
- bloque de **estimaciones propuestas** (objetivo y clientes nuevos) con su explicación;
- mensaje de espera centrado en pantalla mientras trabajan los agentes;
- métricas por escenario, un gráfico de ingresos (verde si mejora, rojo si empeora) y tarjetas por segmento;
- descarga del informe en **PDF**.

El tema visual es propio, de estilo «etiqueta de precio risográfica»: papel, tinta y un rojo de acento.

Capturas: [`screenshots/`](screenshots/).

## 8. Limitaciones conocidas e IA responsable

- **Las retenciones son hipótesis.** La estimación con datos supone que un segmento reaccionará de forma parecida a como lo hizo en el cambio anterior; la confianza baja cuando el nuevo cambio es mucho mayor que los del historial. No sustituyen a entrevistas, encuestas o tests A/B de precio.
- **La calidad depende de los datos.** Con pocos clientes por segmento o sin cambios de precio anteriores, la estimación es poco fiable (la app lo indica con confianza baja y rangos más amplios).
- **El modelo económico es una foto mensual.** No contempla el calendario de bajas, contratos anuales, precios congelados para clientes antiguos, impuestos ni la reacción de la competencia.
- **Los modelos gratuitos pueden ser lentos o no estar disponibles.** En nuestras pruebas, el modelo principal devolvió a veces límite de uso (429) y las respuestas tardaron entre 30 y 80 s. Por eso hay modelo alternativo, tope de 75 s y paso automático al modo demo.
- **Sesgos:** un LLM puede exagerar la sensibilidad al precio o caer en estereotipos según la etiqueta del segmento («estudiantes», «tiendas pequeñas»). Se mitiga exigiendo evidencias, mostrando el razonamiento y obligando a la revisión humana.
- **Privacidad:** la base de datos subida se lee en memoria y no se guarda. Al modelo solo se envían **métricas agregadas por segmento**, nunca filas de clientes. Los textos y esas métricas van a OpenRouter y al proveedor del modelo gratuito, que pueden registrarlos según sus condiciones. Recomendamos una base sin nombres ni correos (la plantilla no los tiene) y no introducir información confidencial.

## 9. Declaración de uso de IA

- **En tiempo de ejecución:** solo modelos gratuitos de OpenRouter (`google/gemma-4-31b-it:free` como principal; `nvidia/nemotron-3.5-super-vl:free` y `meta/muse-ember-1.1:free` como alternativos). Son unas 2 llamadas (3 si se sube una base propia) y ≈ 4.000–5.000 tokens por ejecución, más ≈ 2.000 al interpretar una base (estimación: el bloque de la base de datos añade unos 800 tokens al prompt del analista; cada traza registra la cifra exacta).
- **Para programar:** Claude Code (Anthropic) como asistente de código y documentación, bajo revisión del equipo.

## 10. Contribución de cada miembro

La idea base del proyecto surgió tras realizar una sesión inicial de exploración con una IA generativa para identificar problemas reales de negocio resolubles mediante agentes de PLN en el marco del AI Agents for Founders Challenge. A partir de esa propuesta inicial, el equipo iteró y transformó el concepto mediante decisiones propias hasta llegar a la aplicación final: decidimos incorporar una base de datos real de clientes (SQLite/CSV) para anclar las respuestas en métricas históricas, aislar todos los cálculos económicos en Python determinista para evitar errores aritméticos del LLM y diseñar un punto de control humano obligatorio antes de generar cualquier estrategia.   

Todo el desarrollo se realizó de forma síncrona en reuniones por llamada compartiendo un único ordenador, utilizando Claude Code como asistente de programación y documentación bajo supervisión constante del equipo. Al trabajar sobre un mismo entorno local, David Benítez centralizó las subidas al repositorio de GitHub y la gestión de versiones, mientras que el diseño, la validación de salidas y la toma de decisiones se repartieron por áreas de liderazgo entre los tres integrantes.

| Miembro y área principal | Enfoque y aportaciones al diseño | Tareas de PLN desarrolladas | Revisión humana y validación |
| :--- | :--- | :--- | :--- |
| **Jaime Verdugo Serrano** | Propuso conectar la aplicación a una base de datos de clientes para que el análisis hablara sobre segmentos reales y planteó la idea de que la propia IA leyera el archivo de la base de datos para entender el caso concreto de cada empresa y adaptar su actuación a él. | Definió las dos primeras tareas de PLN del flujo, el agente lector de esquema para identificar columnas de cuota, bajas y planes sin exigir plantillas fijas y el agente intérprete para redactar la propuesta de valor, describir cada segmento citando métricas reales y proponer un precio razonado según el contexto de cada negocio. | Estableció que toda esa interpretación inicial de la IA se presente como un borrador 100% editable y verificable por el cliente antes de ejecutar el análisis, y validó los tres escenarios funcionales de la aplicación, la interfaz de usuario y la generación del informe PDF. |
| **Cristian Morales Canosa** | Aportó la idea de que cualquier usuario pueda importar directamente su propio archivo de base de datos (CSV o SQLite con cualquier estructura) en la aplicación, y contribuyó en la separación estricta entre el razonamiento lingüístico del modelo. | Definió el núcleo de PLN del agente analista, la comprensión semántica del negocio y de cada perfil de cliente cruzando texto libre con métricas reales, la generación de objeciones en la voz del cliente, el razonamiento trazable apoyado en citas explícitas de los datos de entrada para evitar alucinaciones, la estimación de rangos acotados de retención con nivel de confianza y la autocrítica del propio modelo. | Estableció las reglas de privacidad para ocultar columnas personales antes de enviar métricas agregadas al modelo, delegó todas las cuentas de MRR, margen y equilibrio a Python determinista, diseñó el punto de control humano obligatorio en la Fase 3, donde el flujo se detiene para que el cliente filtre objeciones y ajuste retenciones, y verificó la importación y privacidad en la interfaz. |
| **David Benítez Marín** | Centralizó la gestión del repositorio de GitHub, los commits, el control de versiones y la organización de archivos del proyecto durante las sesiones conjuntas de desarrollo. | Definió el agente estratega, encargado de la generación de texto controlada, como mensajes clave por segmento, respuestas a las objeciones aprobadas y borradores de correo para comunicar el cambio de precio de forma clara y transparente, sin recurrir a presiones ni urgencias artificiales y adaptación multilingüe en español, inglés y francés. Además, diseñó la ingeniería de prompts y fiabilidad, como contratos JSON estrictos con Pydantic, bucle de autocorrección ante respuestas mal formadas, temperatura baja 0,3 y orquestación de modelos gratuitos `:free` con respaldo automático. | Garantizó a nivel de arquitectura que el agente estratega solo genere comunicación a partir de las decisiones validadas por el cliente en la Fase 3, sin enviar correos ni aplicar precios por su cuenta, y supervisó el registro de las trazas de ejecución para los tres casos de prueba junto con la batería de 67 tests automáticos. |

## 11. Cómo ejecutarlo

Instrucciones completas en el [`README.md`](../README.md). En resumen:

```bash
python -m venv .venv && .venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env   # pegar la clave gratuita de OpenRouter
streamlit run app.py
```

Sin clave se puede probar todo el flujo en **modo demo** (con las métricas de la base de datos). Para regenerar las bases sintéticas: `python scripts/build_example_dbs.py`.

# PricePulse AI: resumen para presentar

> Guía breve para la demo en clase (15/12/2026) y para la presentación del reto. Cada bloque equivale a una diapositiva o a un momento de la demo.
> **Equipo:** David Benítez Marín · Jaime Verdugo Serrano · Cristian Morales Canosa

---

## 1. En una frase
**PricePulse AI lee tu base de datos de clientes, simula cómo reaccionará cada segmento a un cambio de precio, te obliga a revisar las hipótesis y te da los números exactos, un informe PDF y un borrador para comunicarlo, todo con modelos de IA gratuitos.**

## 2. El problema
- Cambiar el precio es una de las decisiones más arriesgadas de una startup: si te equivocas, se van tus clientes.
- Hacerlo bien lleva entre **45 y 60 minutos**: segmentar, imaginar objeciones, montar una hoja de cálculo con escenarios y redactar el correo.
- Por eso la mayoría decide por intuición.

## 3. La solución: 4 fases
1. **Datos:** tras una portada de bienvenida, se sube la **base de datos de clientes tal cual se exporta** (cualquier CSV o SQLite; cada ejemplo trae una sintética). Un **agente lector de esquema** decide qué columna es cada cosa viendo solo un perfil sin datos personales, y el fundador lo revisa en «Cómo hemos leído tus datos». Python calcula bajas, antigüedad, NPS y cómo reaccionó cada segmento a la última subida. Con una base propia, un **agente intérprete** redacta el resto del formulario (nombre, propuesta de valor, descripción de cada segmento y un precio elegido entre opciones calculadas en Python) y el fundador lo revisa.
2. **Agente analista (IA):** reacción, objeciones, razonamiento que **cita esas métricas** y un **rango** de retención por segmento anclado en los datos, además de los puntos débiles de su propio análisis.
3. **Punto de control humano (obligatorio):** el agente se para. El fundador quita y añade objeciones, fija la retención con *sliders* (con el rango de la IA y la estimación de sus datos al lado), revisa el **objetivo y los clientes nuevos propuestos** con los datos y confirma que lo ha revisado.
4. **Cálculo en Python (sin IA) y agente estratega (IA):** tres escenarios con clientes perdidos, ingresos y beneficio, y después borradores de respuestas y de correo.

**La app nunca envía nada ni cambia precios. Decide el fundador.**

## 4. Dónde está el PLN
- **Entiende esquemas**: asigna las columnas de cualquier exportación (en varios idiomas) a cada papel.
- **Describe datos** en lenguaje natural: convierte las métricas de la base en un borrador del formulario.
- **Comprende** texto libre: la propuesta de valor y la descripción de cada segmento.
- **Genera** objeciones en la voz del cliente y un razonamiento que **cita los datos** del usuario.
- **Estructura** todo en JSON validado (extracción de información).
- **Redacta** comunicación adaptada a lo que el humano aprobó, sin manipulación y en español, inglés o francés.
- **No hace** cuentas ni toma decisiones: las métricas de la base de datos y las propuestas las calcula Python.

## 5. Por qué el humano decide (pensamiento crítico)
- La IA no conoce los contratos, los costes de cambio ni la relación con los clientes, y se equivoca con la aritmética.
- Por eso el control está **antes** de calcular nada:
  - rango de la IA y estimación con sus datos junto a los controles del fundador;
  - propuestas (objetivo, clientes nuevos) con su motivo, siempre editables;
  - retención mínima para no perder ingresos, visible en el momento de decidir;
  - casilla de revisión obligatoria;
  - aviso si se acepta todo sin cambiar nada.
- Todo queda en una **traza interna**: lo que propusieron la IA y los datos frente a lo que decidió la persona.

## 6. Demo en directo (≈ 3 min)
| Paso | Qué enseñar | Qué decir |
|---|---|---|
| 1 | Selector de idioma **ES/EN/FR** y ejemplo **FitFlow** (29 → 35 €). Panel de la **base de datos**: 420 activos, última subida | «Un SaaS para gimnasios quiere subir un 20 %. En la última subida se fue el 17 % de los sensibles al precio.» |
| 2 | **Analizar con el agente** (mensaje de espera centrado) | «La IA lee el negocio, cada segmento y sus métricas.» |
| 3 | Tarjeta de *Sensibles al precio*: razonamiento, rango de la IA, estimación con datos, confianza | «Son hipótesis ancladas en nuestros datos, no hechos.» |
| 4 | **Momento clave:** quitar una objeción y añadir otra, bajar la retención, revisar las **estimaciones propuestas**, enseñar el botón bloqueado, marcar la revisión y validar | «Aquí decide la persona; sin esto no se calcula nada.» |
| 5 | Escenarios y gráfico (verde = mejora, rojo = empeora) | «Las cuentas las hace Python, no la IA.» |
| 6 | **Redactar argumentos y correo** | «Es solo un borrador: la app no envía nada.» |
| 7 | **Descargar informe (PDF)** | «Todo queda documentado y trazado.» |

**Plan B:** los modelos gratuitos tardan 30–80 s y a veces están saturados. Si fallan o pasan de 75 s, la app pasa sola al **modo demo** (basado en reglas, sin IA) y lo avisa; decidlo en voz alta.

## 7. Tres tareas distintas resueltas (con trazas)
| Petición | Ejemplo |
|---|---|
| Subida de precio: ¿cuántos clientes pierdo y compensa? | FitFlow, 29 → 35 € |
| Bajada de precio frente a un competidor: ¿cuánto debo captar? | LinguaBox, 49 → 39 € |
| Reestructuración de plan: ¿qué segmentos se van y cómo lo comunico? | DataNest, 99 → 119 € |

## 8. Tecnología
- **Python 3.13 + Streamlit 1.68** para la interfaz y el estado.
- **OpenRouter, solo modelos `:free`**: `google/gemma-4-31b-it:free` más 2 alternativos gratuitos. El código rechaza cualquier modelo de pago.
- **Pydantic** para validar las respuestas de la IA, con reintento y cambio de modelo.
- **SQLite** dentro del proyecto para la base de datos (sin API externa ni claves); las subidas se leen en memoria y no se guardan.
- **fpdf2** para el informe PDF.
- **67 tests**, incluido uno que demuestra que no se llega a los números sin validación humana.
- **Despliegue gratuito** en Streamlit Community Cloud y modo demo automático sin clave.

## 9. Cifras clave
- **≈ 80–90 % de ahorro de tiempo:** de ~45–60 min a ~5–8 min (estimación). `[Añadir medición real]`
- **2 llamadas a la IA y ≈ 4.000–5.000 tokens por ejecución**, con coste 0 €. `[Actualizar con una traza real]`
- **0 cálculos hechos por la IA.**

## 10. Limitaciones (decirlas sin miedo)
- Las retenciones son **hipótesis**, no previsiones: suponen que cada segmento reacciona como en la última subida, y no sustituyen a hablar con clientes.
- La exactitud depende de los **datos**: con pocos clientes o sin cambios de precio anteriores, la confianza baja.
- El modelo económico es una **foto mensual**: no contempla contratos anuales ni la reacción de la competencia.
- Los modelos gratuitos pueden tener **límites de uso** y ser lentos; para eso están el modelo alternativo, el tope de 75 s y el modo demo.
- Posibles **sesgos** según la etiqueta del segmento, mitigados con evidencias y revisión humana.

## 11. Quién ha hecho qué
| Miembro | Contribución |
|---|---|
| David Benítez Marín | `[POR COMPLETAR]` |
| Jaime Verdugo Serrano | `[POR COMPLETAR]` |
| Cristian Morales Canosa | `[POR COMPLETAR]` |

Uso de IA para programar (declarado): Claude Code como asistente, con revisión del equipo.

## 12. Próximos pasos
- Calibrar los rangos con el historial real de bajas.
- Modelar contratos anuales y el calendario de bajas.
- Generar una mini encuesta para validar el supuesto más arriesgado antes de decidir.

## 13. Enlaces
- App: `[URL de Streamlit Cloud]`
- Repositorio: `[URL de GitHub]`
- Vídeo: `[URL de YouTube o Vimeo]`
- Devpost: `[URL del proyecto]`

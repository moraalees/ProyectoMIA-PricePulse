# Guion del vídeo de demostración (máximo 3:00)

**Requisitos de Devpost:** máximo 3 minutos, en YouTube o Vimeo, mostrando **una ejecución completa con el punto de control humano**.
**Recomendación:** grabar en inglés (los jueces son internacionales) con la interfaz en inglés. Si queréis una versión para clase, la misma toma con la interfaz en español.

**Antes de grabar:**
- Clave configurada en el servidor (`.env` en local o *Secrets* en Streamlit Cloud). La interfaz ya no muestra campo de clave.
- Los modelos gratuitos tardan entre 30 y 80 s por agente: recortad la espera en la edición (el mensaje centrado «El agente analista está leyendo tu negocio…» queda bien como transición).
- Probad la ejecución justo antes: los modelos gratuitos pueden tener límites de uso.
- Si la IA real falla el día de la grabación, grabad en modo demo y decidlo explícitamente en el vídeo.
- Zoom del navegador al 110–125 %.
- Ocultad marcadores y pestañas personales del navegador.

| Tiempo | Pantalla | Voz en off (EN) |
|---|---|---|
| 0:00–0:15 | **Portada de bienvenida** (titular, 3 pasos, nota de privacidad; barra lateral visible) | "Changing your price is one of the riskiest calls a founder makes. Doing it properly takes about an hour, so most founders just guess. PricePulse AI turns that into minutes, without taking the decision away from you." |
| 0:15–0:35 | Botón de idioma arriba a la derecha (ES ↔ EN). Clic en el botón **FitFlow** de la portada (o en la barra lateral): desaparece la portada y aparece la app. Enseñar el panel **Your customer database**: 420 activos, cambio de precio de 2024, tarjetas por segmento | "Let's load a fictional gym SaaS raising its price from 29 to 35 euros. It comes with its own synthetic customer database: you could upload your own export, CSV or SQLite with any columns: an agent works out what each column means without ever seeing names or e-mails. Python reads it and measures each segment, including how many price-sensitive customers left after the last price rise: 17%, double the usual." |
| 0:35–0:45 | Clic en **Analyse with the agent** (mensaje de espera centrado) | "The analyst agent, on a free OpenRouter model, reads the value proposition, each segment and those metrics." |
| 0:45–1:20 | Fase 3: tarjeta de *Price-sensitive*. Señalar reacción, razonamiento que cita los datos, rango de la IA y **estimación con tus datos**, confianza. Luego la lista de supuestos a comprobar | "For each segment we get a likely reaction, objections in the customer's voice, reasoning that cites our real churn and NPS, and a retention range next to the estimate from our own data. It even lists the weak points of its own analysis. And the agent has now stopped." |
| 1:20–2:00 | **Momento clave HITL:** <ul><li>desmarcar una objeción y añadir otra;</li><li>bajar la retención esperada de *Price-sensitive*;</li><li>mostrar el aviso de break-even;</li><li>**Proposed estimates**: objetivo propuesto con su motivo y clientes nuevos por escenario; cambiar uno;</li><li>enseñar el botón bloqueado y marcar la casilla de revisión;</li><li>**Validate**.</li></ul> | "This is the human checkpoint. I know my small studios better than the model: I drop an objection that doesn't apply and lower their expected retention. The break-even, 83% retention, is right where I decide. Python also proposes my objective and new customers from my data, with the reason, and I can change them. Validation stays locked until I confirm I reviewed the reasoning." |
| 2:00–2:25 | Fase 4: tarjetas de escenarios, gráfico verde/rojo, tabla por segmento | "Now plain Python, with no AI, computes three scenarios from *my* numbers: customers lost, new monthly revenue, gross profit. The model never does the arithmetic." |
| 2:25–2:45 | **Draft arguments and email**: respuestas por segmento y borrador de correo | "Only then does the strategist agent draft objection responses and an announcement email, using the approved figures. It's a draft: PricePulse never sends anything or changes a price." |
| 2:45–3:00 | Clic en **Download report (PDF)** y abrir el PDF un segundo | "I download the full report as a PDF, and every run is traced internally: prompts, models, tokens, and my edits versus the proposals. PricePulse AI: the data and the agent do the legwork, the founder makes the call." |

**Checklist de grabación**
- [ ] Ninguna clave visible en pantalla.
- [ ] Se ve claramente el punto de control humano y una edición humana real.
- [ ] Duración ≤ 3:00.
- [ ] Subido a YouTube (oculto o público) o Vimeo, con enlace en el README y en Devpost.

# PricePulse AI · DataNest

- Precio actual (mensual): 99 EUR → Precio nuevo (mensual): 119 EUR (+20.2%)
- Clientes activos: 120
- Objetivo prioritario: Maximizar margen
- Modo: live · run `2eaa3308e971`

## 4 · Impacto económico

| | Hoy | Pesimista | Esperado | Optimista |
|---|---|---|---|---|
| Ingresos mensuales | 11,880 EUR | 11,645 EUR (-2.0%) | 12,217 EUR (+2.8%) | 13,116 EUR (+10.4%) |
| Clientes perdidos | 0 | 22 | 17 | 10 |
| Beneficio bruto mensual | 9,742 EUR | 9,901 EUR | 10,387 EUR | 11,152 EUR |

## 3 · Punto de control humano

- **Tiendas pequeñas** (35%): 65% / **69%** / 80%
  - No vendo lo suficiente como para justificar pagar 20 € más al mes solo por el panel de ventas.
  - No me interesan los informes semanales automáticos; solo quiero ver mis ventas.
  - Antes tenía un plan básico a 99 €; ahora no hay una opción más barata.
- **Equipos de marketing** (50%): 90% / **94%** / 98%
  - 20 € más al mes es mucho si el informe semanal ya lo puedo hacer a mano.
  - Necesito convencer a dirección de que el aumento de precio vale la pena.
  - Si sube el precio, busco una alternativa que incluya más tiendas sin encarecerse.
  - El informe automático no me sirve si no puedo personalizarlo para mis presentaciones.
- **Agencias** (15%): 92% / **96%** / 99%
  - Gestiono varias tiendas de clientes y el encarecimiento se multiplica por cada cuenta.
  - Si me suben el precio, tendré que subirlo a mis clientes y podría perderlos.
  - Los informes automáticos son útiles, pero no quiero pagar por funciones que no uso en todas las cuentas.
  - Prefiero un plan por volumen o por cliente, no una tarifa única más cara.

> Scripted checkpoint for the example trace.

## 2 · Lo que propone el agente

### Tiendas pequeñas
- Reacción probable: Es el segmento más sensible: solo usan el panel de ventas y no ven utilidad en los informes semanales automáticos, por lo que una subida del 20,2 % sin plan básico más barato puede provocar bajas notables.
- Razonamiento: En la subida anterior del 11,2 %, el 13,6 % de este segmento se dio de baja en 60 días y el 6,6 % lo habría hecho de todas formas. Ahora el aumento es casi el doble y desaparece el plan básico de 99 €, mientras que su uso es bajo (8,7 al mes) y su NPS es de 6,5. La estimación basada en el historial sitúa la retención entre el 72,6 % y el 85,6 %, pero como el nuevo incremento es mayor y no hay alternativa económica, espero un rango algo más bajo.
- Retención propuesta por la IA: 65–80% (Confianza: media)

### Equipos de marketing
- Reacción probable: Valoran los informes semanales automáticos porque los presentan a dirección, por lo que es probable que acepten la subida, aunque algunos cuestionarán si el encarecimiento está justificado.
- Razonamiento: Este segmento usa los informes de anuncios cada semana y tiene la mayor antigüedad media (28,2 meses) y un NPS de 7,7. En la subida anterior del 11,2 % solo el 2,3 % se fue en 60 días, casi igual que la tasa natural de abandono. La estimación histórica es muy alta (entre el 94,7 % y el 99,2 %), pero al ser un aumento del 20,2 % dejo un margen pequeño de rechazo por presión de presupuestos.
- Retención propuesta por la IA: 90–98% (Confianza: media)

### Agencias
- Reacción probable: Gestionan varias tiendas y revenden los informes, así que pueden absorber o traspasar el coste; es probable que se queden, aunque revisarán su rentabilidad por cliente.
- Razonamiento: Tienen el uso más intensivo (53,9 al mes), un NPS de 8,0 y el 50 % está en plan anual, lo que frena salidas inmediatas. En la subida anterior del 11,2 % nadie se dio de baja en 60 días. La estimación histórica es muy alta (entre el 95,2 % y el 99,7 %), pero un encarecimiento del 20,2 % por cada cuenta gestionada puede hacer que algunas agencias negocien o busquen alternativas.
- Retención propuesta por la IA: 92–99% (Confianza: media)

**Supuestos que deberías comprobar**
- Si las agencias pueden traspasar los 20 € extra a sus clientes finales o si tendrán que absorber el coste.
- Cuántas tiendas pequeñas están en contratos anuales y cuándo vencen, ya que solo el 14,3 % tiene plan anual.
- Si el informe semanal automático es realmente valorado por los equipos de marketing o solo es un añadido que no justifica la subida.
- Si la sensibilidad a un aumento del 20,2 % es comparable a la experiencia previa del 11,2 % o si existe un umbral de rechazo mayor.

## Plan de comunicación (borrador)

_Borrador para que lo edites. PricePulse no envía nada ni aplica precios: la decisión es tuya._

### Tiendas pequeñas
Pasamos a un plan único de 119 € al mes que incluye el panel de ventas y nuevos informes semanales automáticos. La retención esperada para este segmento es del 69 %.

- *No vendo lo suficiente como para justificar pagar 20 € más al mes solo por el panel de ventas.* → Entendemos que si solo usas el panel de ventas, los 20 € adicionales pueden no parecer justificados por tu volumen. El nuevo precio incluye informes semanales automáticos, pero si no te resultan útiles, escríbenos antes de [FECHA DE EFECTO].
- *No me interesan los informes semanales automáticos; solo quiero ver mis ventas.* → Lamentamos que el plan único no se ajuste a lo que buscas. Es correcto que no haya una opción más barata: eliminamos el plan básico de 99 €. Puedes contactarnos para hablar de tu situación.
- *Antes tenía un plan básico a 99 €; ahora no hay una opción más barata.* → Es correcto. Eliminamos el plan básico de 99 € y pasamos a una tarifa única de 119 €. No ofrecemos descuentos ni opciones que no existan en el nuevo modelo.

### Equipos de marketing
El plan único de 119 € incluye informes semanales automáticos listos para presentar a dirección, con una retención esperada del 94 % en este segmento.

- *20 € más al mes es mucho si el informe semanal ya lo puedo hacer a mano.* → El informe automático ahorra tiempo cada semana, pero entendemos que si ya lo haces a mano el aumento puede no parecer justificado. El nuevo precio refleja el plan único con informes incluidos.
- *Necesito convencer a dirección de que el aumento de precio vale la pena.* → Puedes destacar que los informes semanales se generan automáticamente y unifican ventas, anuncios e inventario, listos para presentar sin trabajo manual adicional.
- *Si sube el precio, busco una alternativa que incluya más tiendas sin encarecerse.* → No tenemos información sobre planes alternativos con más tiendas a este precio. El nuevo modelo es una tarifa única de 119 €.
- *El informe automático no me sirve si no puedo personalizarlo para mis presentaciones.* → Si la personalización es imprescindible para ti, avísanos para saber si el plan único cubre tu necesidad antes de [FECHA DE EFECTO].

### Agencias
Pasamos a una tarifa única de 119 € por cuenta con informes automáticos, esperando retener al 96 % de las agencias.

- *Gestiono varias tiendas de clientes y el encarecimiento se multiplica por cada cuenta.* → Es cierto: con varias cuentas el incremento se acumula. No tenemos un plan por volumen anunciado, pero puedes escribirnos para explicarnos tu caso.
- *Si me suben el precio, tendré que subirlo a mis clientes y podría perderlos.* → Entendemos el impacto en tu modelo de revenda. El cambio a 119 € es aplicable a todas las cuentas por igual.
- *Los informes automáticos son útiles, pero no quiero pagar por funciones que no uso en todas las cuentas.* → El plan único incluye los informes para todas las cuentas; no podemos desactivar funciones por cuenta en este modelo.
- *Prefiero un plan por volumen o por cliente, no una tarifa única más cara.* → No contamos con un plan por volumen ni por cliente en la nueva estructura; la tarifa es única de 119 €.

### Borrador de correo
**Asunto:** Cambio de precio en DataNest: plan único a 119 € a partir de [FECHA DE EFECTO]

Hola [NOMBRE CLIENTE],

Te escribemos para informarte de un cambio en DataNest. A partir del [FECHA DE EFECTO], pasamos a un plan único de 119 € al mes (IVA no incluido). Eliminamos el plan básico de 99 €.

El nuevo plan incluye el panel de analítica que ya usas y añade informes semanales generados automáticamente con ventas, anuncios e inventario, para que ahorres tiempo y tomes decisiones más rápido.

¿Qué puedes hacer?
- Revisar el nuevo precio en tu área de cliente antes del [FECHA DE EFECTO].
- Contactarnos si tienes dudas sobre cómo afecta a tu cuenta o si gestionas varias tiendas.

El cargo se actualizará automáticamente en tu próxima factura tras la fecha efectiva.

Puedes responder a este correo o escribir a [EMAIL CONTACTO] para cualquier consulta.

Gracias por confiar en DataNest.

Equipo DataNest

### Consejos para el lanzamiento
- Notificar el cambio con antelación a [FECHA DE EFECTO] para dar tiempo a los clientes y proteger el MRR.
- Priorizar la atención a tiendas pequeñas (retención esperada 69 %) antes de la fecha efectiva para reducir bajas.
- Responder con honestidad a las objeciones registradas sin prometer descuentos ni planes por volumen que no estén aprobados.
- Monitorizar el MRR tras el cambio y compararlo con los escenarios calculados (-2,0 %, +2,8 % y +10,4 %).
- Mantener el foco en el valor del plan único (informes semanales automáticos) para justificar el precio de 119 € y maximizar el margen neto.

---
PricePulse AI · Hecho con modelos gratuitos para el AI Agents for Founders Challenge (HETIC 2026). Las cifras de la IA son hipótesis: valídalas con datos reales.
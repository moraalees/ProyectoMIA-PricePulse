# PricePulse AI · LinguaBox

- Precio actual (mensual): 49 EUR → Precio nuevo (mensual): 39 EUR (-20.4%)
- Clientes activos: 260
- Objetivo prioritario: Minimizar bajas
- Modo: live · run `fdf768b670c4`

## 4 · Impacto económico

| | Hoy | Pesimista | Esperado | Optimista |
|---|---|---|---|---|
| Ingresos mensuales | 12,740 EUR | 9,511 EUR (-25.3%) | 9,613 EUR (-24.5%) | 9,968 EUR (-21.8%) |
| Clientes perdidos | 0 | 17 | 16 | 8 |
| Beneficio bruto mensual | 7,007 EUR | 4,134 EUR | 4,178 EUR | 4,332 EUR |

## 3 · Punto de control humano

- **Estudiantes** (50%): 91% / **91%** / 95%
  - Sigo pagando más que la academia de la esquina que cuesta 35 €.
  - Aunque baje el precio, en época de exámenes no puedo asistir y prefiero darme de baja.
  - No quiero comprometerme a un plan anual solo por ahorrar unos euros.
- **Profesionales** (35%): 95% / **96%** / 98%
  - Si bajan el precio, ¿han reducido la calidad de los profesores nativos o el tamaño del grupo?
  - Mi empresa paga la suscripción, así que pagar 39 € en lugar de 49 € no cambia nada para mí.
  - Tengo un plan anual y no notaré el cambio hasta que me renueven.
  - Prefiero seguir pagando 49 € si eso garantiza que el servicio no se resiente.
- **Fieles** (15%): 97% / **98%** / 100%
  - ¿Por qué bajan el precio ahora? ¿Hay algún problema con el negocio que no nos cuentan?
  - No quiero que mi grupo cambie de profesor o de horario por una rebaja de precios.
  - Pago anual y no me interesa gestionar ajustes o reembolsos por los meses ya pagados.
  - Si el precio es más bajo, ¿habrá más alumnos en mi grupo y perderemos atención personalizada?

> Scripted checkpoint for the example trace.

## 2 · Lo que propone el agente

### Estudiantes
- Reacción probable: Acogerán bien la rebaja porque tienen presupuesto ajustado, aunque algunos seguirán comparando con el plan de 35 € del competidor y muchos se darán de baja en épocas de exámenes independientemente del precio.
- Razonamiento: La estimación histórica sitúa la retención entre el 90,8 % y el 94,2 % tras una subida de precios; como ahora es una bajada, no esperamos más churn que entonces, pero el segmento es mayoritariamente mensual (solo el 3,1 % tiene plan anual), con un churn mensual del 6,06 % y fallos de pago del 8,8 %, lo que limita el techo de retención. Además, el competidor a 35 € sigue siendo más barato, por lo que el límite alto se sitúa ligeramente por encima de la estimación histórica sin llegar a eliminar esa presión competitiva.
- Retención propuesta por la IA: 90.8–95% (Confianza: alta)

### Profesionales
- Reacción probable: Verán la rebaja como un beneficio, pero como muchos pagan con cargo a la empresa o tienen planes anuales, el efecto inmediato en la retención será limitado y algunos podrían dudar si el precio más bajo implica recortes en calidad.
- Razonamiento: Históricamente, tras la subida del 8,9 % solo el 7,7 % se dio de baja en 60 días y el 5,5 % se habría ido de todas formas; con una bajada, la retención debería ser al menos igual o mejor. El segmento tiene baja rotación (2,8 % mensual), permanencia media de 22,9 meses y un 24,2 % en planes anuales, lo que amortigua cualquier reacción inmediata.
- Retención propuesta por la IA: 94.7–98% (Confianza: alta)

### Fieles
- Reacción probable: Valoran más a su profesor y grupo que el precio, por lo que es muy improbable que se vayan; la rebaja puede generar alguna sospecha inicial, pero no debería traducirse en bajas.
- Razonamiento: Este segmento tiene el churn más bajo (0,44 % mensual), una permanencia media de 35 meses y un NPS de 8,7; tras la subida anterior nadie se dio de baja y solo el 0,9 % se habría ido de todas formas. Una bajada de precio no debería provocar churn, aunque el tamaño pequeño del segmento (39 clientes) y la confianza media de la estimación histórica aconsejan cautela.
- Retención propuesta por la IA: 96.7–100% (Confianza: media)

**Supuestos que deberías comprobar**
- No sabemos si los clientes perciben una relación entre precio más bajo y menor calidad, ya que no hay datos sobre sensibilidad precio-calidad de este servicio.
- No conocemos las características exactas del plan de 35 € del competidor (tamaño de grupo, profesores nativos, flexibilidad), por lo que no podemos calcular cuántos estudiantes podrían seguir cambiándose.
- Los clientes con plan anual (especialmente Fieles y Profesionales) no sentirán la bajada hasta la renovación, por lo que la retención a corto plazo podría verse mejor de lo que será a medio plazo.
- No disponemos de datos sobre cómo afectará la bajada a las nuevas altas ni si algunos clientes mensuales pasarán a anual o harán pausas, lo que podría distorsionar la retención real.

## Plan de comunicación (borrador)

_Borrador para que lo edites. PricePulse no envía nada ni aplica precios: la decisión es tuya._

### Estudiantes
Bajamos la cuota mensual de 49 € a 39 € para que seguir practicando inglés en grupos reducidos con profesores nativos sea más accesible para tu presupuesto.

- *Sigo pagando más que la academia de la esquina que cuesta 35 €.* → Entendemos que 35 € es menos, pero en LinguaBox mantienes grupos de 4 personas con profesor nativo y horarios flexibles, no clases masivas ni grabadas.
- *Aunque baje el precio, en época de exámenes no puedo asistir y prefiero darme de baja.* → Los horarios flexibles te permiten cambiar de grupo o pausar según tu calendario académico; no tienes que darte de baja si se ajusta a tus exámenes.
- *No quiero comprometerme a un plan anual solo por ahorrar unos euros.* → La rebaja se aplica a la suscripción mensual sin exigirte un compromiso anual; puedes seguir pagando mes a mes.

### Profesionales
Reducimos el precio a 39 € manteniendo el mismo servicio: grupos de 4, profesores nativos y horarios flexibles, pensado para quienes necesitan inglés para trabajar.

- *Si bajan el precio, ¿han reducido la calidad de los profesores nativos o el tamaño del grupo?* → No. Seguimos con profesores nativos y grupos de 4 personas; la bajada de precio no afecta a la calidad ni al formato.
- *Mi empresa paga la suscripción, así que pagar 39 € en lugar de 49 € no cambia nada para mí.* → Si tu empresa gestiona el pago, la factura reflejará el nuevo importe de 39 € a partir de [FECHA DE EFECTO].
- *Tengo un plan anual y no notaré el cambio hasta que me renueven.* → El nuevo precio se aplicará en tu próxima renovación anual; no necesitas hacer nada ahora.
- *Prefiero seguir pagando 49 € si eso garantiza que el servicio no se resiente.* → No es necesario pagar más para mantener la calidad: seguimos con los mismos profesores nativos y grupos de 4 personas.

### Fieles
Agradecemos tu confianza durante más de un año y bajamos la cuota a 39 € sin cambiar lo que valoras: tu profesor, tu grupo y tus horarios.

- *¿Por qué bajan el precio ahora? ¿Hay algún problema con el negocio que no nos cuentan?* → No hay problema. Ajustamos el precio para ser más competitivos y seguir creciendo con clientes como tú.
- *No quiero que mi grupo cambie de profesor o de horario por una rebaja de precios.* → Tu grupo, profesor y horario se mantienen igual; la rebaja de precio no implica cambios en tu clase.
- *Pago anual y no me interesa gestionar ajustes o reembolsos por los meses ya pagados.* → No tendrás que gestionar nada: el nuevo precio se aplicará en tu próxima renovación anual, sin reembolsos ni ajustes retroactivos.
- *Si el precio es más bajo, ¿habrá más alumnos en mi grupo y perderemos atención personalizada?* → No. Seguimos con grupos de 4 personas, independientemente del precio.

### Borrador de correo
**Asunto:** LinguaBox: tu suscripción baja de 49 € a 39 € a partir de [FECHA DE EFECTO]

Hola,

Tenemos una buena noticia: a partir del [FECHA DE EFECTO], el precio de tu suscripción mensual a LinguaBox pasa de 49 € a 39 €.

¿Por qué lo hacemos? Queremos que seguir practicando inglés en grupos de 4 personas, con profesores nativos y horarios flexibles, siga siendo accesible para ti y para nuevos estudiantes. No cambiamos la calidad ni el formato de las clases.

¿Qué debes hacer? No necesitas hacer nada. El nuevo importe se aplicará automáticamente en tu próximo cobro. Si tienes un plan anual, el cambio se reflejará en tu próxima renovación.

Si tienes cualquier duda, escríbenos a [EMAIL DE CONTACTO] o llámanos al [TELÉFONO DE CONTACTO].

Gracias por confiar en LinguaBox.

El equipo de LinguaBox

### Consejos para el lanzamiento
- Notificar con al menos 30 días de antelación a [FECHA DE EFECTO] para que los clientes actuales no se sientan sorprendidos.
- Enfatizar en la comunicación que grupos de 4 y profesores nativos se mantienen, para evitar que los fieles asuman pérdida de calidad.
- Ofrecer a estudiantes la opción de pausar o cambiar de grupo en épocas de exámenes en lugar de darse de baja.
- Enviar recordatorio a profesionales con facturación empresarial para que su departamento de contabilidad actualice el importe de 39 €.
- No exigir compromiso anual para acceder al precio reducido, respetando la preferencia de pago mensual.

---
PricePulse AI · Hecho con modelos gratuitos para el AI Agents for Founders Challenge (HETIC 2026). Las cifras de la IA son hipótesis: valídalas con datos reales.
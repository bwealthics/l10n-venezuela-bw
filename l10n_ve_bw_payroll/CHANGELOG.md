# Changelog — Venezuela: Nómina (BWEALTHICS)

Todas las modificaciones relevantes de este módulo. El formato sigue
[Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y el versionado es
el de Odoo: `19.0.MAJOR.MINOR.PATCH`, donde `19.0` es la serie de Odoo.

## [19.0.6.0.0] - 2026-12-11

### Añadido

- **Beneficios sociales del art. 105 LOTTT** como tipos de Ajuste salarial
  (Nómina > Ajustes salariales) con su regla en la estructura Regular:
  Ayuda de Transporte (`VE_TRANSP_NS`), Útiles Escolares (`VE_UTILES_NS`),
  Juguetes (`VE_JUGUETES_NS`), Ropa de Trabajo (`VE_ROPA_NS`) y Becas y
  Capacitación (`VE_BECA_NS`). Mismo tratamiento que el Bono No Salarial:
  suman al neto, no cotizan IVSS/RPE/FAOV ni integran salario normal,
  INCES, prestaciones, vacaciones ni utilidades; gravan ISLR (dirección
  conservadora) e integran la base CEPP cuando la compañía incluye lo no
  salarial. Cuentas: 610204 (transporte, útiles, juguetes), 610202 (ropa)
  y 610203 (becas); se crean si la compañía no las tiene.
- **Moneda del sueldo base** en el contrato (`l10n_ve_wage_currency`):
  moneda de la compañía (por defecto, sin cambios) o Bolívares, con el
  monto en `l10n_ve_wage_ves`. En Bs el recibo convierte con su tasa BCV
  congelada; provisiones, utilidades y declaraciones usan la tasa de su
  fecha y fallan si no hay tasa. Solo contratos de sueldo fijo. El recibo
  impreso muestra el sueldo pactado en Bs.

### Corregido

- El Ajuste salarial de **Anticipo de Sueldo** no se cerraba al pagar el
  recibo: su tipo de input tenía el código `ANTICIPO` y la regla
  `VE_ANTICIPO`, y el core registra el pago buscando la línea con el código
  del input. El input pasa a `VE_ANTICIPO` (la regla y el histórico de
  recibos no cambian; los ajustes existentes siguen vinculados por id).

## [19.0.5.0.0] - 2026-12-08

### Añadido

- **Reparto de utilidades** (Nómina > Venezuela > Reparto de utilidades,
  modelo `l10n.ve.utilidades.reparto`). Con el beneficio líquido del
  ejercicio y el % a repartir (mínimo 15 %, art. 131 LOTTT) calcula por
  trabajador la participación proporcional a su salario normal, con piso en
  los días de utilidades de la compañía y tope de 120 días, ambos por meses
  completos (art. 132). Descuenta los anticipos ya pagados en el ejercicio
  y crea los recibos de ajuste en borrador. Opcional: asiento borrador al
  31-dic que lleva 210601 al total del ejercicio (Dr 610403 / Cr 210601, o
  al revés).
- Input `UTIL_MONTO` en la estructura Utilidades: monto directo del ajuste
  (lo carga el reparto). El recibo de utilidades lo identifica y muestra los
  anticipos descontados.
- **Finiquito con la misma base de utilidades** (con la provisión en cada
  recibo activa): utilidades fraccionadas = promedio diario del salario
  normal de los recibos del ejercicio × días × meses completos / 12, menos
  lo ya pagado en el ejercicio. La regla nueva `VE_LIQ_UTIL_AJ` cierra la
  provisión 210601 del trabajador: lleva a 610403 lo que faltaba provisionar
  o libera el exceso. Sin la opción, el finiquito no cambia.
- Las reglas que mueven 210601 (`VE_PROV_UTIL`, `VE_UTIL`, `VE_LIQ_UTIL`,
  `VE_LIQ_UTIL_AJ`) llevan el contacto del trabajador en el apunte, para
  llevar la provisión por trabajador.
- Campo **Ejercicio de utilidades** (`l10n_ve_util_year`) en el recibo: el
  ajuste pagado en enero o febrero se imputa al ejercicio anterior; el
  promedio de `VE_UTIL` y los reportes usan ese ejercicio.

## [19.0.4.8.0] - 2026-12-08

### Añadido

- **Recibo de Utilidades** (Imprimir en el recibo de la estructura
  Utilidades): salario normal mes a mes, promedio, salario diario, días
  pagados contra días que corresponden por meses completos, deducciones y
  neto. Bs como monto principal (tasa BCV del pago) y la moneda de la
  compañía como referencia; «Recibí conforme» con C.I., fecha y huella
  (art. 106 LOTTT).
- **Estado de Cuenta de Utilidades** por trabajador (Imprimir en la ficha
  o desde el asistente): provisión de cada recibo con su tasa y acumulado,
  cálculo del ejercicio, pagos y diferencia provisión − pagado.
- **Resumen de Utilidades** del ejercicio (Nómina > Venezuela >
  Utilidades): PDF y Excel con una fila por trabajador (meses, promedio,
  diario, días sugeridos para `UTIL_D`, estimado, provisionado, pagado,
  neto en Bs) y hoja de detalle por recibo. Excluye egresados salvo que se
  pida.

## [19.0.4.7.0] - 2026-12-08

### Añadido

- **Provisión de utilidades en cada recibo** (opción de compañía
  `l10n_ve_util_accrual_payslip`, Ajustes > Nómina Venezuela, apagada por
  defecto). La regla `VE_PROV_UTIL` de Nómina Regular devenga días de
  utilidades / 360 sobre el salario normal del recibo (sueldo base, bono
  nocturno, comisiones), muestra base y tasa en la línea y contabiliza
  Dr 610403 / Cr 210601. No afecta el neto ni las bases de cotización. Lo
  devengado en el ejercicio aproxima el pago del art. 131 LOTTT; el
  residual contra el pago real se reclasifica al cierre.
- El recibo PDF muestra las provisiones del patrono en un bloque aparte,
  informativo, después del neto.

### Cambiado

- Con la opción activa, la corrida mensual de provisiones no devenga
  utilidades (sigue con vacaciones, bono vacacional y prestaciones).
- La post-migración re-mapea las cuentas (regla nueva en `RULE_ACCOUNTS`).

## [19.0.4.6.0] - 2026-10-25

### Añadido

- **Anticipo de sueldo** (input `ANTICIPO`, regla `VE_ANTICIPO`, Nómina
  Regular). Recupera en el recibo un adelanto pagado fuera de él (débito en
  210501 al pagarlo desde el banco). Disponible en Ajustes salariales: se
  registra una vez y entra solo al siguiente recibo. Descuenta el neto sin
  tocar el bruto ni las cotizaciones, y acredita 210501 con el contacto del
  empleado para cruzarlo contra el anticipo.
- La pre-migración adopta con su XML-ID el input y la regla creados a mano
  en una base en producción el 2026-10-25, para no duplicarlos.

## [19.0.4.5.0] - 2026-10-16

### Añadido

- **Días de trabajo y cesta pendientes en el finiquito**: inputs
  `LIQ_DIAS_D` y `LIQ_CESTA_D` (en días) en la estructura Liquidación. Los
  días se pagan al salario diario de la base de prestaciones de la compañía
  (sueldo del contrato o sueldo base en Bs) y la cesta al parámetro legal /
  30. Ambos entran al neto del finiquito (210508), con gasto en 610101 y
  610201.

## [19.0.4.4.0] - 2026-10-16

### Añadido

- **Base de prestaciones y liquidación** (`l10n_ve_benefits_base`, Ajustes >
  Nómina Venezuela). «Sueldo base en Bs (salario mínimo)» calcula las
  prestaciones, vacaciones, bono vacacional y utilidades (provisiones y
  finiquito) sobre el salario mínimo vigente en Bs a la tasa BCV de la
  fecha, en vez del sueldo del contrato en USD. Para empresas cuyo salario
  pactado es el sueldo base y pagan el resto como bonos no salariales. Por
  defecto sigue el sueldo del contrato.

## [19.0.4.3.0] - 2026-10-15

### Añadido

- **Opción «Cesta ticket pagada con el sueldo»** (Ajustes > Localización
  Venezuela > Nómina, `l10n_ve_cesta_in_net`, apagada por defecto). Cuando la
  cesta se transfiere junto con el sueldo, el Neto a Pagar del recibo, del
  lote y del dashboard incluye la cesta (lo transferido) y su pasivo va a
  210501 en vez de 210502. Reemplaza el ajuste manual por quincena que
  movía la cesta de 210502 a 210501. La cesta sigue fuera del salario bruto.

### Corregido

- **Costo del empleador en 0** en el lote y el dashboard: ninguna regla
  estaba marcada como «Contributes to Employer Cost». Ahora suman el bruto,
  la cesta y los aportes patronales (Regular, Vacaciones y Utilidades).

## [19.0.4.2.1] - 2026-10-15

### Corregido

- **Recibo PDF: la cesta ticket descuadraba la suma a la vista.** Se imprimía
  entre el sueldo y el salario bruto, pero no integra el bruto ni el neto (no
  es salario), así que «sueldo + cesta − FAOV» no daba el neto. Ahora va en un
  bloque «Beneficio de alimentación (no salarial)» después del neto, con una
  línea «Total a recibir» = neto + cesta, que es lo que se transfiere. El
  cálculo y la contabilidad no cambian.

## [19.0.4.2.0] - 2026-10-15

### Añadido

- **Descanso semanal remunerado en los días del recibo** (art. 173 LOTTT). Las
  entradas de trabajo solo traen los días laborados, así que la quincena
  mostraba 11-13 días trabajados aunque el BASIC ya pagara los 15. Nueva línea
  de días `VEDESC` «Descanso semanal remunerado» que completa los días
  cubiertos por el contrato (15 en la quincena completa, menos en ingresos o
  egresos a mitad de período). Solo estructura Regular y sueldo fijo; no
  cambia montos. El contrato por hora no la lleva.

## [19.0.4.1.1] - 2026-10-13

### Corregido

- **Contratos por hora**: el prorrateo por días de 19.0.4.1.0 multiplicaba el
  sueldo fijo del contrato, que en un contrato por hora es 0, y dejaba el
  BASIC en 0. Ahora el contrato por hora sigue al motor de worked days
  (tarifa × horas trabajadas), como antes. Ninguna base en producción tenía
  contratos por hora.

## [19.0.4.1.0] - 2026-10-13

### Cambiado

- **Sueldo y cesta se prorratean por días calendario, no por horas.** En
  Venezuela el salario se causa por día (diario = mensual / 30): un ingreso o
  egreso a mitad de período devenga días del contrato en el período / 15
  (quincena) o / 30 (mes), y la quincena completa paga el sueldo íntegro
  aunque tenga 16 o 13 días. Antes el BASIC tomaba el monto del motor de
  worked days (sueldo × horas trabajadas / horas del período según el
  calendario), que en jornadas rotativas y en ingresos a mitad de quincena no
  da el salario por días (caso real: ingreso el 25/08 pagado 7/15 del sueldo;
  Odoo calculaba 6,8/15). La cesta ticket y su complemento, que no se
  prorrateaban, siguen la misma fracción. Las ausencias sin goce (worked days
  no pagados) descuentan días.

## [19.0.4.0.1] - 2026-10-10

### Seguridad

- **Inyección de fórmulas en el XLSX**: el libro se escribe con
  `strings_to_formulas=False`. Un tercero o una etiqueta cuyo texto empiece
  con «=» quedaba como fórmula y se ejecutaba al abrir el archivo.

## [19.0.4.0.0] - 2026-08-23

Adaptación a la sentencia **SCS/TSJ N° 523 del 13-11-2025** (Bencomo vs.
INDULAC): bonos periódicos en divisas con fin social = carácter social **no
remunerativo** (art. 105.2 LOTTT) aunque sean regulares y desproporcionados
frente al salario básico; y los pagos extraordinarios al cese son
**compensables** contra las acreencias laborales.

### Añadido

- **Complemento de Cestaticket** (`VE_CESTA_COMP`, estructura Regular):
  monto mensual en el contrato (`hr.version.l10n_ve_cesta_complement_usd`,
  prorrateado por período como la cesta legal) y/o input puntual
  `CESTA_COMP`. Categoría CESTA (fuera del GROSS y del NET), cuentas
  610201/210502, sin ISLR ni cotización ni salario normal; solo integra la
  base CEPP (respeta `l10n_ve_cepp_include_nonsalarial`). Cubre el patrón
  validado por la 523 (complemento del beneficio de alimentación en USD) sin
  pasar por `BONO_NS`, que grava ISLR.
- **Compensación de pagos recibidos en el finiquito** (`VE_LIQ_COMP` +
  input `LIQ_COMP`): campo nuevo en el asistente de liquidación para
  anticipos de liquidación o bonificación especial ya pagados al cese.
  Deducción que acredita **110202 Cuentas por Cobrar Empleados** (donde debe
  estar debitado el pago). La compensación opera **hasta la concurrencia**:
  el neto del recibo no puede quedar negativo —el excedente no es
  recuperable por nómina (irrenunciabilidad, art. 19 LOTTT)— validado tras
  el cálculo en el wizard y también en `action_payslip_done` de todo recibo
  VELIQ (cubre el input cargado a mano; un `LIQ_COMP` negativo se ignora en
  la regla). El wizard exige además fecha de ingreso antes de crear nada y
  rechaza compensaciones negativas. 110202 se marca conciliable y se agrega
  a `MISSING_ACCOUNTS` para compañías donde falte.
- Constraint `l10n_ve_cesta_complement_usd >= 0`: un signo equivocado
  pasaría inadvertido (la categoría CESTA no toca el neto) reduciendo
  610201/210502 y la base CEPP en silencio.
- `migrations/19.0.4.0.0/post-migration.py`: re-mapea cuentas por las
  entradas nuevas de `RULE_ACCOUNTS` (`rule_ve_reg_cesta_comp`,
  `rule_ve_liq_comp`). `post_init_hook` cubre desde esta versión también las
  compañías VE con chart distinto de `ve_bw` ya mapeadas a mano
  (p. ej. generic_coa — señal: la regla básica con cuenta de débito
  asignada): sin esto, cada upgrade dejaba las reglas nuevas sin cuentas en
  esas bases y las líneas se omitían o caían al Adjustment Entry en
  silencio.
- Pruebas: complemento recurrente (bases salariales intactas, CEPP con y sin
  no salariales, prorrateo quincenal, contabilidad 610201/210502, constraint
  de negativos), input puntual, compensación en el finiquito (neto, ISLR
  intacto, crédito a 110202), topes (bruto y neto negativo), wizard sin
  fecha de ingreso, input `LIQ_COMP` directo (negativo ignorado y bloqueo al
  confirmar con neto negativo) y Forma 19 con base salarial.

### Corregido

- **Forma 19 DPP ignoraba `l10n_ve_cepp_include_nonsalarial`** (preexistente
  desde v3, material con el complemento): `_cepp_rows` sumaba siempre la
  base `l10n_ve_in_pension_base` aunque el recibo cotizara sobre la base
  salarial, inflando la cuota declarada y la columna de diferencia. Ahora
  usa el mismo switch que `_ve_cepp_employer`.

### Cambiado

- Comentario y documentación de `VE_BONO_NS`: la 523 respalda el carácter no
  cotizable de los bonos con fin social; **se mantiene** el gravamen ISLR y
  CEPP como dirección conservadora (la 523 es doctrina laboral, no
  tributaria). El fin social del bono debe quedar documentado: sin causa
  social comprobable, el riesgo de recalificación del art. 104 sigue vivo.
- README: la sección de workflows n8n pierde el rótulo «v4» (no es una
  versión del módulo); «v4» pasa a ser esta adaptación jurisprudencial.

## [19.0.3.2.0] - 2026-08-23

Frecuencia semanal y base del CEPP configurable, ambas pedidas por una
empresa de construcción al preparar su primer cierre en Odoo.

### Añadido

- **Frecuencia de pago semanal** (`schedule_pay = weekly`). La tabla de
  fracciones de mes pasa a ser una constante única, `PERIOD_RATIOS` en
  `models/hr_payslip.py`, con la regla explícita **ratio = 12 / pagos_al_año**:
  mensual 1,0 (12 pagos), quincenal 0,5 (24) y semanal **12/52** (52). Con eso
  `ratio × pagos_al_año == 12` y los topes legales, la cesta ticket y el CEPP
  mensualizados cierran el año exacto. Se descartó el 7/30 que usan muchas
  hojas de cálculo: anualiza 12,13 meses y sobrepaga ~1,1 %.
- `res.company.l10n_ve_cepp_include_nonsalarial` (Ajustes → Localización
  Venezuela → Nómina Venezuela): decide si la base de la Contribución Especial
  de Pensiones incluye los pagos **no salariales** (bonos, ayuda
  complementaria, cesta ticket). **Default `True`**, que preserva el
  comportamiento anterior; al desmarcarlo el CEPP usa la base salarial del
  art. 104 LOTTT, la misma de IVSS/RPE/FAOV. Es una interpretación legal y
  ahora la decide cada empresa con su asesor, en vez de venir fija en el código.

### Cambiado

- `payroll_provision.py` y `wizards/declaraciones_export.py` dejan de tener su
  propia copia de las fracciones de período y consumen `PERIOD_RATIOS`. Antes
  el wizard de declaraciones traía el diccionario en línea con un
  `.get(..., 1.0)` que **degradaba en silencio a mensual** cualquier frecuencia
  desconocida, mientras el recibo fallaba fuerte con la misma versión: el
  devengo de pasivos y la declaración podían divergir del recibo.
- El mensaje de error de frecuencia no soportada ahora nombra las tres válidas.
  `bi-weekly` sigue sin soportarse a propósito (son 26 pagos/año, no 24);
  añadirlo es una línea en `PERIOD_RATIOS`.

## [19.0.3.1.0] - 2026-08-01

Correcciones de los pasivos laborales en el borde del egreso: la fracción del
finiquito y el devengo mensual daban resultados distintos para el mismo
trabajador.

### Añadido

- Campo `date` en la línea de provisión (`l10n.ve.payroll.provision.line`): los
  abonos de garantía trimestral y de días adicionales se asientan en el libro
  con la **fecha del aniversario que los causa**, no con el último día de la
  corrida. Sin fecha, se mantiene el fin de mes. Es lo que permite que un
  egreso intramensual incluya solo los depósitos ya cumplidos.

### Cambiado

- El campo del asistente de finiquito «Garantía trimestre en curso» pasa a
  llamarse **«Garantía no depositada»** y suma dos cosas: los 15 días del
  trimestre iniciado y no completado (el derecho al depósito nace al iniciar el
  trimestre, art. 142.a LOTTT) **más** los abonos del mes de egreso —trimestral
  y días adicionales— que todavía no tengan línea en el libro, porque el
  finiquito se paga dentro de los cinco días del egreso (art. 142.f) y la
  corrida del mes suele postearse después. El barrido se limita **a propósito**
  al mes de egreso: los saldos de apertura se cargan como una línea manual
  única, y contar trimestres de toda la antigüedad contra el libro pagaría dos
  veces.
- El saldo de garantía e intereses del finiquito se corta a **fin del mes de
  egreso** y no a la fecha exacta: las corridas anteriores a esta versión
  fechan sus depósitos al último día del mes, y el cierre del libro que hace
  `action_create_payslip` los compensa igual.

### Corregido

- **Días de bono vacacional del año de servicio en curso**: son `15 + años
  cumplidos` con tope 30 (art. 192 LOTTT), no `15 + (años − 1)`. La fórmula
  anterior subestimaba en un día la alícuota del bono vacacional, y con ella la
  base integral del FAOV (`_ve_bono_vacacional_days`) y el salario integral
  diario de las provisiones (`_employee_integral_daily`). Ambos quedan alineados
  con la fracción que ya calculaba el asistente de finiquito.
- La corrida de provisiones **excluye a los trabajadores ya liquidados**: si
  existe un recibo de liquidación (`VELIQ`) no cancelado dentro del empleo
  vigente, el trabajador no se provisiona; el finiquito ya pagó en efectivo
  fracciones, trimestre en curso e intereses, y volver a devengarlos dejaba
  saldos huérfanos en el libro de garantía. Un reingreso posterior a la
  liquidación sí vuelve a contar.
- Los **aniversarios posteriores a la fecha de egreso ya no devengan**: el
  cómputo de garantía trimestral y de días adicionales se corta en
  `contract_date_end` en lugar del fin del período de la corrida.
- `action_post` **vuelve a filtrar los empleados al contabilizar** y elimina las
  líneas de quien dejó de calificar. El cron genera el borrador el día 1, así
  que un finiquito firmado a mitad de mes cerraba al trabajador después del
  cálculo y sus líneas se posteaban igual.
- Pruebas actualizadas al nuevo criterio: días adicionales del segundo año con
  bono vacacional de 17 días, y egreso a exactamente seis meses cuando el
  aniversario trimestral cae en el mes de egreso y aún no está depositado.

## [19.0.3.0.0] - 2026-07-31

Primera versión publicada en el repositorio (commit `e10a611`); el árbol nace
ya en `19.0.3.0.0`. Lo que sigue es el delta frente a `19.0.2.0.0`, reconstruido
del comentario del script de migración de esta versión y de la sección «v3» del
README.

### Añadido

- Asistente **«Declaraciones VE»** (`l10n.ve.declaraciones.wizard`): un XLSX de
  siete hojas calculado desde los recibos validados del período, con los montos
  en bolívares a la **tasa BCV congelada de cada recibo** (no a la del día de
  impresión), de modo que reimprimir un período cerrado da el mismo resultado.
  Cada recibo se atribuye a un solo período por contención de `date_to`, y un
  recibo sin tasa congelada aborta la generación con `UserError` en vez de
  declarar un cero.
  - **IVSS-TIUNA**: por trabajador, con las cotizaciones de los recibos
    regulares **y** de los de vacaciones (el pago de vacaciones también cotiza),
    contando los lunes solo del recibo regular porque el de vacaciones solapa
    las mismas semanas. El salario semanal se reconstruye de los propios
    agregados de la fila, de forma que semanal × 4 % × lunes reproduce el IVSS
    retenido.
  - **FAOV**: salario integral en Bs, ahorro obligatorio del 1 % del trabajador,
    aporte patronal del 2 % y el 3 % total.
  - **INCES**: por mes, base de salario normal, 2 % patronal y ½ % retenido
    sobre utilidades, incluida la retención practicada en un finiquito.
  - **CEPP Forma 19 DPP**: agregación exacta por **trabajador y mes de pago**,
    con el piso IMI aplicado una sola vez al mes y una columna de diferencia
    contra lo devengado recibo a recibo. Cierra el hueco que dejaba el cálculo
    por recibo, que aplica el piso prorrateado y sobre-declara en un mes con
    nómina regular bajo el piso más pago de utilidades.
  - **Headcount CEPP** mensual para el informe trimestral y **RNET** con altas y
    bajas del período; el salario del RNET nunca baja del contractual
    mensualizado, para no sub-declarar por recibos prorrateados por ausencias o
    por egreso a mitad de mes.
  - **Libro de horas extra** por trabajador y año, con acumulado y alerta al
    superar las 100 h anuales (art. 178 LOTTT). El límite semanal de diez horas
    no es derivable de inputs mensuales y se controla al capturar.
- **AR-C anual** (Decreto 1.808 art. 24): informe PDF por trabajador con las
  remuneraciones gravables y el ISLR retenido mes a mes, en bolívares y en
  moneda de la compañía, para entregarlo antes del 31 de enero. Sigue el
  criterio de lo **pagado** —el ejercicio es el de `l10n_ve_payment_date`, que
  es cuando se retiene— y el asistente, sin selección explícita, toma a todos
  los trabajadores con nómina en el ejercicio.
- Aporte patronal **INCES del 2 % en la estructura de Vacaciones**
  (`rule_ve_vac_inces_pat`), mapeado a 610304 / 210506.
- `migrations/19.0.3.0.0/post-migration.py`, que reejecuta el mapeo de cuentas
  en el upgrade porque el `post_init_hook` solo corre al instalar. Es la regla
  del módulo: todo cambio de `RULE_ACCOUNTS` exige subir la versión y traer su
  script de migración.
- ACL de ambos asistentes para el grupo de usuario de nómina, con sus menús bajo
  Nómina › Venezuela.
- Pruebas de las siete hojas: filas de TIUNA, FAOV, INCES y CEPP, agregación del
  piso IMI por trabajador-mes, inclusión del recibo de vacaciones en TIUNA,
  atribución única de un recibo que cruza de mes, headcount y RNET, libro de
  horas extra, generación del XLSX y valores del AR-C.

**Alcance**: no se generan los TXT oficiales de los portales (Banavih/TIUNA).
Los portales cambian de formato sin aviso, así que se emite el soporte con los
montos exactos para transcribir; los TXT se añadirán cuando haya una planilla
real contra la cual validar el layout.

## [19.0.2.0.0]

Pasivos laborales. Versión anterior a la publicación del repositorio, sin fecha
de release registrada; se documenta a partir del script
`migrations/19.0.2.0.0/post-migration.py` —cuyo comentario la identifica como el
«upgrade v1→v2»— y de la sección «v2» del README.

### Añadido

- **Corrida mensual de provisiones** (`l10n.ve.payroll.provision` y sus líneas),
  restringida a un mes calendario exacto y sin solapes por compañía, incluso al
  reactivar una corrida cancelada. Devenga por mes las alícuotas de utilidades
  (2,5 días, art. 131), vacaciones (1,25 días, art. 190) y bono vacacional
  (1,25 días, art. 192) sobre el salario **normal** diario; la garantía de
  prestaciones de 15 días por trimestre de servicio —contado desde el
  aniversario de ingreso, no por trimestre natural— y los 2 días por año desde
  el segundo, sobre el salario **integral** diario (art. 142).
- **Intereses mensuales sobre prestaciones** (art. 143) con la tasa
  `l10n_ve_prestaciones_bcv_rate`, calculados sobre el saldo de garantía al
  **inicio** del mes y sin prorrateo intramensual. Solo se acumulan en el modo
  «contabilidad del patrono»: en fideicomiso los genera el fondo, así que la
  corrida no los devenga.
- Contabilización de la corrida en **un asiento borrador** por conceptos
  (Dr 6104xx / Cr 2106xx-2201xx) más la alimentación del libro de garantía.
  Cancelar elimina el asiento borrador y las líneas del libro que creó; si el
  asiento ya está publicado, exige reversarlo primero, y una corrida
  contabilizada no se puede eliminar.
- **Libro de garantía de prestaciones** (`l10n.ve.prestaciones.line`,
  arts. 142-144): garantía trimestral, días adicionales, intereses, anticipos y
  liquidación, con el saldo de garantía separado del de intereses porque estos
  se pagan aparte. Los anticipos deben ser negativos y no pueden exceder el
  **75 % del saldo** (art. 144); garantía y días adicionales no admiten montos
  negativos, pero los intereses sí, que es como se registra su pago anual o en
  el finiquito. Estado de cuenta imprimible desde la ficha del trabajador.
- Estructura **«Venezuela: Vacaciones»** (`VEVAC`) con los inputs de días de
  vacaciones y de bono vacacional, pagada sobre el **salario normal del mes
  anterior** al disfrute (art. 121, tomado del último recibo regular validado) y
  debitando las provisiones 210602 y 210603 en lugar de un gasto.
- Estructura **«Venezuela: Liquidación»** (`VELIQ`), con el neto a la cuenta
  210508 (Liquidaciones por Pagar) y sus inputs de finiquito.
- **Asistente de finiquito**, que aplica el art. 142.d de forma literal: el
  mayor entre la garantía depositada más el trimestre en curso y el retroactivo
  de 30 días por año —con la fracción **superior** a seis meses contada como año
  completo (art. 142.c)—, **más** los intereses, que se pagan además y no
  compiten en el máximo, más las fracciones de vacaciones, bono vacacional
  (arts. 190/192) y utilidades del ejercicio (art. 131). Crea el recibo `VELIQ`,
  cierra el contrato y el libro de garantía, y trae un guard que impide una
  segunda corrida cuando ya existe un recibo de liquidación vigente o un cierre
  de libro en el mismo período de empleo.
- **Utilidades sobre el promedio del salario normal del ejercicio** (art. 131),
  agrupando por mes los recibos regulares validados del año calendario; sin
  historial, cae al sueldo del contrato.
- **Cron mensual de provisiones, inactivo de fábrica**: solo crea el borrador
  del mes por compañía con chart `ve_bw`, nunca contabiliza. Lo activa el
  usuario cuando el flujo está validado.
- Reglas de registro multicompañía y ACL de los modelos nuevos (lectura para el
  usuario de nómina, escritura para el gerente).
- `migrations/19.0.2.0.0/post-migration.py`, que reejecuta el mapeo de cuentas
  del chart `ve_bw` sobre las reglas salariales tras cargar los XML nuevos de
  vacaciones y liquidación, porque el `post_init_hook` no corre en un `-u`.
- Pruebas de la corrida con y sin trimestre cumplido, intereses y modo
  fideicomiso, días adicionales del segundo año, las restricciones de período,
  el tope del anticipo, los montos del finiquito en sus dos ramas del art. 142.d,
  el borde de los seis meses, el cierre de libro con su contabilización y el
  guard de doble corrida.

### Cambiado

- El **pago de utilidades debita la provisión 210601** en vez del gasto 610403:
  el gasto ya se devengó mes a mes en la corrida. Si se pagan utilidades sin
  provisiones corridas, la cuenta queda temporalmente deudora hasta la corrida
  de diciembre.

---

Las versiones anteriores a la primera listada aquí no tienen registro detallado:
el módulo se desarrolló antes de adoptar este changelog. De la línea inicial
—«v1» en el README— no consta el número exacto de versión en ningún archivo
conservado; solo queda constancia indirecta en el comentario del script
`migrations/19.0.2.0.0/post-migration.py`, que la nombra como el punto de
partida del «upgrade v1→v2», y en la tabla «Qué cubre (v1)» del README:
estructuras de Nómina Regular y Utilidades, deducciones y aportes de IVSS, RPE,
FAOV e INCES, retención de ISLR según el porcentaje del AR-I (Decreto 1.808),
Contribución Especial de Protección de las Pensiones al 9 % con piso IMI, cesta
ticket indexado fuera del neto, los parámetros legales como `hr.rule.parameter`
versionados por fecha, el recibo bimonetario del art. 106 LOTTT y el
`post_init_hook` que mapea las cuentas del chart `ve_bw` por código.

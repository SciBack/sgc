# Cambios

Qué cambia en cada versión del SGC **para quien lo usa y para quien lo administra**.
El criterio de numeración está en [`docs/desarrollo/versionado.md`](docs/desarrollo/versionado.md).

Cada entrada dice si la versión **requiere migrar** (`bench --site <sitio> migrate`). En este
producto la respuesta casi siempre es sí: Frappe aplica en la migración los permisos, flujos y
avisos que trae la app, y saltársela deja la instancia a medias aunque el sitio responda.

## [Sin publicar]

## [1.28.1] - 2026-12-30

**Requiere migrar:** sí (menús).

Menús agrupados por tema en cuatro áreas.

### Cambiado
- Los menús de **Mejora continua, Indicadores, Dirección y partes interesadas y Configuración** agrupan sus entradas por
  tema, como ya lo hacía Auditoría. Son las mismas entradas y llevan a las mismas pantallas; cada grupo se abre y se cierra.

## [1.28.0] - 2026-12-29

**Requiere migrar:** sí (el flujo del informe y de la auditoría, y campos nuevos en el informe).

Auditoría: se elige qué se evalúa en cada una, y el informe puede salir sin que lo apruebe otra persona.

### Añadido
- **Qué se evalúa**: al programar auditorías se eligen las evidencias y los indicadores que entran, en cuáles la evidencia
  es obligatoria y la meta de cada indicador. Lo que se quita no le aparece al auditor, y la ficha no cambia. También se
  puede cambiar después, mientras la auditoría no empiece.
- **Informe directo**, para la institución que no tiene quien apruebe el informe (`sgc_auditoria_aprobacion_informe: 0`).
  La dirección de calidad revisa y cierra en un paso, el informe se genera solo y quien auditó lo **confirma** o lo
  **observa**. Si la auditó quien la cierra, queda oficial en el acto. Sin declarar el ajuste, todo sigue como estaba.
- Al cerrar así se ofrece crear los hallazgos que falten, porque con la auditoría cerrada ya no se puede.

### Corregido
- Las auditorías programadas desde la pantalla nacían sin **criterio de auditoría** y el auditor no podía iniciarlas. Ahora
  su criterio es el procedimiento que se audita; las que ya existen lo reciben al iniciarlas.

## [1.27.0] - 2026-12-28

**Requiere migrar:** sí (una tabla nueva en la valoración de criterio y una pantalla).

La matriz de autoevaluación de cada programa, en una pantalla de Acreditación.

### Añadido
- **Evidencias por estándar**: una fila por evidencia que pide el modelo, con su avance, sus archivos y su brecha. Se
  sube el archivo en la misma fila, sin crear antes la evidencia ni vincularla al criterio. Sirve para cualquier modelo
  con evidencias esperadas.
- **Varios archivos o enlaces por evidencia** (antes, uno).
- **Subir una carpeta entera**: propone a qué criterio y evidencia va cada archivo por el nombre de sus carpetas
  («C1.2. EV2. Hoja de vida») y deja corregirlo antes de subir.

### Corregido
- Las listas desplegables de los paneles laterales (Programación, Seguimiento de acciones) se abrían detrás del panel.
- El informe de autoevaluación listaba evidencias de otros programas que sustentaban el mismo criterio. Ahora trae las del
  programa y las institucionales, con la dirección de las que son un enlace.
- **Seguimiento de acciones** cuenta también los indicadores fuera de meta entre lo que no tiene hallazgo, y ahora lo dice.
- La publicación de la imagen reintenta la subida cuando el registro la corta («unknown blob»).

## [1.26.0] - 2026-12-22

**Requiere migrar:** sí (campos nuevos en la auditoría y en la acción de mejora, sus flujos y tres pantallas).

Auditoría gana tres pantallas en su menú: la programación, el seguimiento de las acciones de mejora y el historial.

### Añadido
- **Programación** (dirección de calidad): todo lo programado con su auditor y su plazo. **Programar auditorías** crea
  una o muchas por procedimiento y programa o sede, reparte entre varios auditores según su carga y enseña antes qué se
  crea. En cada fila: asignar o reasignar, cambiar las fechas y anular, con su motivo. Auditorías **extraordinarias**,
  fuera del plan.
- **Seguimiento de acciones**: cada hallazgo de una auditoría con el informe aprobado recorre acción de mejora,
  evidencias y revisión. El responsable de calidad la registra y la presenta; la dirección de calidad la da por atendida
  o la observa. Plazo de 30 días sin acción registrada (`sgc_auditoria_dias_seguimiento`).
- **Historial de auditorías** (dirección de calidad): buscador y filtros sobre todos los periodos, y descarga en Excel.
- En la **acción de mejora**: el hallazgo de auditoría del que sale, la observación de la revisión, la fecha de
  presentación y el paso **Observar**, que la devuelve a su responsable con lo que falta.
- API v1 `programacion`, `seguimiento` e `historial`.

### Cambiado
- El **Miembro de Comité de Calidad** puede iniciar y marcar ejecutada una acción de mejora.
- **Hallazgos de auditoría** pasa a **Fichas y reportes**: el trabajo diario con ellos está en el seguimiento.

### Corregido
- **Quien programaba una auditoría no podía verificarla ni cerrarla**, aunque no la hubiera auditado: el flujo miraba
  quién creó el registro. Ahora lo impide a quien está en el equipo **o completó sus listas**, también al cerrar.

## [1.25.0] - 2026-12-22

**Requiere migrar:** sí (campo nuevo en el informe, menú de Auditoría y sus pantallas).

Auditoría tiene un solo menú, el de la izquierda, y los informes se redactan, aprueban y distribuyen en su propia
pantalla.

### Añadido
- **Informes de auditoría:** los informes **por redactar**, **por aprobar** y **aprobados**, con su resultado y el botón
  del siguiente paso. Cada informe empieza con una **propuesta** hecha con las cifras y las notas del auditor (sin
  inteligencia artificial), que se revisa, se guarda y se envía. La dirección de calidad lo aprueba, lo devuelve, lo
  distribuye y cierra la auditoría desde ahí. La DPGC ve todos; el auditor, los suyos; los demás, los aprobados.
- **Informe consolidado** de un periodo y un proceso, en pantalla y en PDF: cobertura, resultado global, por proceso,
  tipo, facultad, campus, modalidad y programa, indicadores e incumplimientos, con su sello de oficial o preliminar.
- **Recomendaciones** en el informe de auditoría.
- API v1 `informes`: `informes`, `redaccion`, `guardar`, `enviar`, `distribuir`, `consolidado`, `pdf` y `consolidado_pdf`.

### Cambiado
- **Un solo menú de Auditoría.** Las pantallas que estaban en pestañas dentro de la portada pasan al menú de la
  izquierda, en el orden del trabajo: programas, auditorías, verificación y cierre, informes, hallazgos, resultados y
  carga. Cada una tiene su dirección y queda marcada en el menú. Las listas del sistema quedan en **Fichas y reportes**.
- «Resultados de auditoría» se llama ahora **Reporte de hallazgos**, y «Consolidado de auditoría», **Reporte
  consolidado**.
- El **PDF del informe** trae cada registro e indicador con la nota del auditor, las recomendaciones y el sello «Borrador
  – no oficial» hasta su aprobación. De un punto con datos sensibles sale el resultado, no la nota.

### Corregido
- En **Verificación y cierre**, dentro de la portada, los botones del panel lateral podían quedar fuera de la vista.

## [1.24.0] - 2026-12-22

**Requiere migrar:** sí (cambian la portada de Auditoría y su bloque).

La portada de Auditoría resume todo el módulo a lo ancho de la pantalla, con gráficos que se filtran entre sí, y las
auditorías se programan con el formato propio de la institución.

### Añadido
- **Resumen interactivo** en la portada de Auditoría (panel de la DPGC): el cumplimiento con cuántos puntos de cuántos
  y cuántos indicadores en meta, cómo salieron los registros, en qué paso está cada auditoría, lo que pide atención con
  su botón, el cumplimiento por facultad, campus, programa o modalidad, los registros en que más se falla, los
  indicadores frente a su meta, la verificación por auditor y la lista de auditorías. Pulsar un estado o una barra
  filtra todo lo demás; pulsarlo otra vez lo suelta. Incluye lo que aún no tiene el informe aprobado, con su sello
  **Preliminar**.
- **Menú del módulo** en todas sus pantallas: inicio, auditorías, verificación y cierre (con cuántas esperan),
  resultados por proceso, carga de auditores, programación, informes y hallazgos.
- **Programar auditorías usa la plantilla del procedimiento** si existe (una lista de verificación sin auditoría con ese
  procedimiento; la más reciente), y si no, la ficha. La vista previa dice cuál se va a usar.
- API v1 `auditoria.tablero`: cada registro trae su `tipo` y sus `observaciones`; una auditoría sin programa toma la sede
  de su unidad orgánica si es una sede.

### Cambiado
- La portada de Auditoría ocupa el ancho de la pantalla (las portadas de Frappe miden 900 px) y ya no repite debajo las
  cifras y el gráfico que muestra el resumen.
- Al usar una plantilla en una auditoría, la lista nace asignada al **auditor líder**.

### Corregido
- Texto naranja sobre fondo naranja en los filtros de la bandeja y la ejecución y en los pasos de la verificación.

## [1.23.0] - 2026-12-21

**Requiere migrar:** no (pantallas y métodos de lectura nuevos; `actualizar.sh` migra igual).

Resultados por proceso y carga de los auditores, como en el sistema de auditoría de la DPGC (cuarta entrega).

### Añadido
- **Resultados por proceso** en `/sgc/auditoria/resultados` (botón en el inicio de la DPGC): se elige el tipo de
  proceso, el proceso y el periodo, y se ven el cumplimiento del proceso (suma de puntos de sus auditorías, no
  promedio de porcentajes), cuántas auditorías tiene y cuántos indicadores alcanzan su meta; el cumplimiento de cada
  auditoría terminada **por programa o por campus** con las líneas de los cortes; los **indicadores del proceso en cada
  programa o campus** frente a su meta; y el detalle de cada auditoría con su sello Oficial o Preliminar. Los procesos
  que se auditan por campus (auditorías sin programa) se agrupan por lo que dice el título tras «·».
- **Carga de los auditores** en `/sgc/auditoria/carga` (botón en el inicio de la DPGC): por periodo, cuántas
  auditorías tiene cada miembro de un equipo (pendientes, en curso con las devueltas, finalizadas, vencidas) y una
  barra para comparar; la DPGC ve también a los auditores sin auditorías.
- API de solo lectura `sgc.api.v1.resultados` (`por_proceso`, `carga`), con los permisos de quien llama.

## [1.22.0] - 2026-12-21

**Requiere migrar:** no (pantallas y métodos nuevos; `actualizar.sh` migra igual).

Verificación y cierre de auditorías como en el sistema de auditoría de la DPGC (tercera entrega).

### Añadido
- **Verificación y cierre** en `/sgc/auditoria/verificacion` (botón en el inicio de la DPGC; las cifras
  Finalizadas, Verificadas y Cerradas abren su pestaña): los tres pasos del SGC (verificar, aprobar el informe,
  cerrar), pestañas **Pendientes de verificación**, **Verificadas**, **Devueltas** y **Cerradas**, y un panel
  lateral por acción: **verificar** con los cinco puntos y un comentario, **devolver** con el motivo, los puntos a
  corregir y un nuevo plazo opcional, **revisar el informe** (aprobarlo o devolverlo con observaciones),
  **cerrar** y **reabrir** con justificación. Cada fila ofrece solo lo que el flujo permite a quien la mira;
  «Cerrar» aparece con el informe aprobado.
- **Informe desde la pantalla de ejecución:** verificada la auditoría, el auditor escribe las conclusiones y
  **envía el informe a la DPGC** (crea el informe, lo pasa a revisión y emite la auditoría); si se lo devuelven,
  ve las observaciones y lo reenvía.
- API `sgc.api.v1.verificacion` (`verificacion` por GET; `verificar`, `devolver`, `aprobar_informe`,
  `devolver_informe`, `cerrar` y `reabrir` por POST) y `sgc.api.v1.ejecucion.enviar_informe`: todo por
  `apply_workflow`, con las reglas del flujo (verificador fuera del equipo, motivo, aprobador independiente,
  informe aprobado para cerrar).

## [1.21.0] - 2026-12-21

**Requiere migrar:** sí (el Auditor Interno puede crear evidencias).

La pantalla de ejecución de la auditoría, como en el sistema de auditoría de la DPGC (segunda entrega).

### Añadido
- **Pantalla de ejecución** en `/sgc/auditoria/<auditoría>/ejecutar`, a la que llevan **Iniciar** y
  **Continuar** del inicio y de la bandeja: barra fija con estado, plazo, equipo, avance y **Finalizar**
  (desactivado mientras falte algo); aviso de devolución con los puntos a corregir; pestañas **Registros**,
  **Indicadores**, **Hallazgos** y **Resumen y finalización**; índice con filtros (pendientes, con observación,
  sin evidencia); tarjeta por punto con Cumple / Cumple parcialmente / No cumple / No aplica (teclas 1 a 4),
  observación con contador, V1/V2 con el valor calculado frente a la meta, evidencia (archivo o enlace) y
  **Guardar y siguiente**; hallazgos precargados de los puntos parciales o no conformes; aviso de cambios sin
  guardar.
- API `sgc.api.v1.ejecucion`: `ejecucion` (GET) y `iniciar`, `guardar_punto`, `registrar_evidencia`,
  `generar_hallazgos`, `crear_hallazgo` y `finalizar` (POST). Las escrituras pasan por el núcleo (`save()` de la
  lista y `apply_workflow`): las reglas de la lista y del flujo no cambian.

### Cambiado
- **Evidencia:** el rol «Auditor Interno» puede crearla (para enlazar la evidencia de un punto).

## [1.20.0] - 2026-12-21

**Requiere migrar:** no (pantallas y lecturas nuevas; `actualizar.sh` migra igual).

El inicio de Auditoría como lo usa la DPGC en su sistema de auditoría (primera entrega para que lo deje).

### Añadido
- **Inicio de Auditoría por perfil** en la portada del área: saludo, **alertas** (por vencer, vencidas, devueltas
  con su motivo, finalizadas que esperan verificación) y un panel por perfil, con pestañas si hay varios:
  - **DPGC:** filtros periodo, programa y modalidad; seis cifras por estado que abren la bandeja filtrada;
    auditorías por vencer; verificación por auditor; resultados oficiales por programa, tipo de proceso y
    modalidad; seguimiento de hallazgos.
  - **Auditor:** asignadas, en ejecución, devueltas y vencidas, y los próximos plazos con Iniciar/Continuar/Ver.
  - **Responsable de calidad:** informes aprobados de su programa, resultados y seguimiento.
- **Bandeja de auditorías** con los grupos Por atender, En verificación, Cerradas y Todas, búsqueda, periodo,
  auditor (DPGC), plazo («Faltan N d», «Vencida hace N d») y el botón del siguiente paso.
- API `sgc.api.v1.auditoria.inicio` y `.bandeja` (solo lectura, con los permisos de quien llama). Cada fila del
  tablero añade `periodo`, `dias`, `devuelta`, `motivo_devolucion` y `procedimientos`.
- Parámetro `sgc_auditoria_dias_aviso` (3 por defecto): días del aviso «por vencer».

### Corregido
- **Falsa alarma «las tareas programadas no están corriendo»** con las tareas Cron: Frappe no deja registro de
  ellas, así que salían como «nunca ha terminado bien». Ahora se lee su última ejecución, y una Cron semanal
  (p. ej. el aviso de los lunes) se espera cada semana, no cada día.

## [1.19.1] - 2026-12-17

**Requiere migrar:** sí (tipo de un campo).

### Corregido
- El nombre de un registro de la ficha del procedimiento admite texto largo: algunas fichas de la DPGC describen el
  registro con lo que hay que revisar (hasta ~360 caracteres) y el campo cortaba en 140.

## [1.19.0] - 2026-12-17

**Requiere migrar:** sí (campos nuevos en la ficha del procedimiento y en los puntos de la lista).

Lo que faltaba del sistema de auditoría de la DPGC para dejar de usarlo y trabajar en el SGC.

### Añadido
- **Programar auditorías** en el programa de auditoría: alta masiva procedimiento por programa-sede (o por sede),
  con auditor líder y fecha límite; vista previa, sin repetir lo ya programado, y cada auditoría nace con su lista
  generada desde la ficha.
- Indicadores de la ficha con **nivel de aplicación** (programa, sede o institucional: la lista solo trae los del
  ámbito auditado) y **cálculo «Porcentaje (V1/V2)»**: el auditor anota V1 y V2 y el sistema calcula el valor y el
  resultado frente a la meta.
- **Nota mínima del auditor** configurable (`sgc_auditoria_nota_minima`, por defecto basta con que haya nota).

## [1.18.2] - 2026-12-16

**Requiere migrar:** sí (portada y menú de Auditoría).

### Cambiado
- **La portada de Auditoría es el tablero de auditoría completo** (filtros, cifras, estado, registros que más fallan,
  ranking, dependencias, mapa, auditores y lista). En la 1.18.1 solo había un resumen y el tablero vivía aparte; sale
  la entrada «Tablero de auditoría» del menú. El detalle de cada auditoría se abre en otra pestaña.

## [1.18.1] - 2026-12-16

**Requiere migrar:** sí (portada de Auditoría y bloque HTML nuevo).

### Cambiado
- **El tablero de auditoría, dentro de la portada de Auditoría** (antes solo un atajo que lo abría en otra pestaña):
  bajo «Cómo va la auditoría» salen las auditorías, el cumplimiento, las vencidas y las que esperan verificación, el
  estado del programa y las diez auditorías con menor cumplimiento. Es la vista `/sgc/auditoria/resumen` de la capa
  de presentación, incrustada con el Custom HTML Block «SGC - Tablero de auditoría» (misma excepción que el ranking
  de Acreditación, `docs/desarrollo/nativo-frappe.md`). Sigue el enlace al tablero completo.

### Corregido
- La portada de Auditoría tenía dos bloques con el mismo id (`b16`).

## [1.18.0] - 2026-12-16

**Requiere migrar:** sí (campos y tablas nuevas, estados del flujo de auditoría, informe y formato de impresión,
parche de datos).

Las entregas comprometidas en el acta de la reunión con la DPGC del 15-dic-2026 (auditoría interna de procesos).

### Añadido
- **Ficha del procedimiento**: registros (código, responsable, nivel de aplicación programa/sede/institucional,
  evidencia obligatoria, sensible) e indicadores con su meta, con **versión**. *Nueva version* sube el número; una
  versión ya usada en una auditoría no cambia de contenido.
- **Lista de verificación generada desde la ficha** (botón *Generar lista desde la ficha* en la auditoría
  planificada): un punto por registro del nivel de la auditoría y uno por indicador, con la versión de la ficha.
  La lista queda **congelada** al iniciar la auditoría: solo se anotan resultados.
- **Indicadores contra su meta**: el auditor anota el valor obtenido y el sistema pone el resultado; no suman
  puntos y la lista dice cuántos están en meta.
- **Verificación del trabajo de campo** por la DPGC: «Ejecutada» pasa a «Verificada» con cinco puntos revisados y
  el sello de quien verifica (que no es del equipo), o se **devuelve al auditor** con motivo y los puntos marcados;
  solo los puntos devueltos se pueden corregir.
- Estado **«Anulada»** con motivo; el programa se cierra con sus auditorías cerradas o anuladas.
- **Fecha límite** de la auditoría con el estado del plazo de siempre (*Vencido* si pasa sin ejecutarse), recalculado
  cada día.
- **Reasignar auditor** (DPGC), con motivo en el historial.
- **Independencia por escuela**: nadie audita la escuela o unidad a la que pertenece (campo *Unidad a la que
  pertenece* en el usuario).
- **Modalidad** en Programa-Sede (presencial, semipresencial, a distancia), visible en la auditoría y como filtro.
- Informe **Consolidado de auditoría** (menú de Auditoría): por auditoría o agrupado por dependencia dueña del
  proceso, sede, facultad o modalidad, sumando puntos; filtro *Solo resultados oficiales*.
- Formato de impresión **Informe de Auditoria** con el **bloque de conformidad de dos firmas** (elaboró y aprobó),
  que solo se imprimen cuando el acto ocurrió en el sistema; la imagen es la *Firma digitalizada* del usuario.
- Tablero: panel **Cumplimiento por dependencia**, filtro de modalidad, estados nuevos, indicadores en meta y atajo
  **Tablero de auditoría** en la portada del área. La API `sgc.api.v1.auditoria` solo añade claves.

### Cambiado
- «No aplica» exige una nota, como el parcial y el no conforme. Un punto con evidencia obligatoria que se da por
  cumplido exige la evidencia registrada.
- Un programa no se aprueba con auditorías sin auditor, ni admite auditorías nuevas sin él una vez aprobado.
- *Marcar ejecutada* exige las listas completadas. *Emitir informe* sale de «Verificada».
- El aviso de la auditoría va a la DPGC al quedar ejecutada (para verificarla) y al equipo al verificarse o anularse.
- El botón *Ver en el tablero* aparece en toda auditoría guardada.

### Corregido
- **La huella de las evidencias era MD5**: `Evidencia.hash_sha256` guardaba el `content_hash` de Frappe. Ahora es el
  SHA-256 de los bytes del archivo; el parche recalcula las existentes y la carga masiva compara con SHA-256.

## [1.17.0] - 2026-12-15

**Requiere migrar:** sí (resultado nuevo y campos de puntaje en la lista de verificación, entrada de menú).

### Añadido
- **Tablero de auditoría** en `/sgc/auditoria` (menú de Auditoría y botón «Ver en el tablero» en cada auditoría
  iniciada), al estilo del de acreditación: cumplimiento del programa, estado de las auditorías, registros que más
  fallan, del hallazgo a la mejora, ranking por auditoría con los cortes medio y alto, mapa programas × registros,
  carga de los auditores y la lista con las vencidas primero. Cada auditoría tiene su vista con el cumplimiento en
  puntos, el sello preliminar u oficial y una casilla por punto. API de solo lectura `sgc.api.v1.auditoria`
  (`tablero`, `detalle`) con los permisos de quien llama.
- **Resultado «Conforme parcialmente»** en los puntos de la lista de verificación, y **puntaje** de la lista:
  conforme 1, parcial ½, no conforme 0 (la observación cuenta como conforme; «no aplica» fuera). La lista guarda sus
  puntos, los posibles y el cumplimiento. Cortes en `site_config`: `sgc_auditoria_umbral_alto` (90) y
  `sgc_auditoria_umbral_medio` (70).

### Cambiado
- Completar una lista exige una **nota** en cada punto parcial o no conforme.
- **Generar hallazgos** también crea una observación por cada punto parcial, y lleva la nota del auditor a la
  descripción del hallazgo.

## [1.16.0] - 2026-12-15

**Requiere migrar:** sí (pestaña y tabla nuevas en Proceso, informe y entrada de menú).

### Añadido
- **Requisitos que atiende cada proceso.** El proceso tiene una pestaña «Requisitos»: los elementos de un marco
  normativo (indicadores de las CBC, criterios de acreditación, pantallas del IAC) que atiende, cada uno como
  *Principal* (responde por él) o *Apoyo*. Un requisito se anota una sola vez por proceso. Hasta ahora el único
  vínculo era la Trazabilidad, que exige una evidencia: no había dónde decir qué proceso responde a qué requisito.
- **Informe «Cobertura de requisitos»** (menú de Procesos): por cada requisito del marco elegido, el proceso que
  responde, los de apoyo y su estado (con proceso, solo apoyo, sin proceso); avisa si el proceso que responde no
  está vigente. Filtros por estado y por proceso. Lo abre quien lee los marcos normativos.

## [1.15.0] - 2026-12-14

**Requiere migrar:** sí (campos nuevos en Comité y en Usuario, y dos tareas programadas).

### Añadido
- **Responsable de calidad por programa y sede** (reunión del 11-dic con la DPGC; comité de calidad del modelo
  SINEACE). El presidente del Comité de tipo «Autoevaluación de programa» es el responsable de calidad: al guardar
  el comité recibe el rol «Miembro de Comité de Calidad» y la vista acotada a su Programa-Sede; si se le reemplaza,
  se desactiva el comité o vence su fecha «Responsable hasta» (tarea diaria `sgc.responsables.retirar_vencidos`),
  lo pierde. A quien tiene un rol amplio (DPGC, analistas, lectores…) no se le acota. Un programa tiene un solo
  comité de autoevaluación activo. Botón **Nuevo responsable de calidad** en el comité: crea la cuenta con el
  correo institucional, sin correo de bienvenida. `sgc_dominios_institucionales` en `site_config` fija los dominios
  admitidos.
- **Aviso de los lunes** (8:00, `sgc.responsables.avisar_estandares_atrasados`): al responsable de calidad, los
  estándares de su autoevaluación en curso o en revisión por debajo de la brecha básica. Pasa por el modo y la lista
  blanca; se apaga con `sgc_aviso_estandar_atrasado: 0`.
- **Preferencia de correo de avisos** en cada cuenta (sección «Avisos del SGC»): correo institucional (por
  defecto), un correo secundario de la institución o ambos. El secundario solo recibe avisos: el inicio de sesión
  y los correos de la propia cuenta siguen en el institucional. Se aplica en la cola de correo a todos los avisos.
- **Tablero:** la vista de una autoevaluación muestra su responsable de calidad
  (`sgc.api.v1.acreditacion.detalle` añade `responsable_calidad`; lo demás no cambia).

### Cambiado
- `sgc.permissions.otorgar_programa` reparte su trabajo con `crear_permisos_programa`, que usa también el comité.

## [1.14.1] - 2026-12-14

**Requiere migrar:** no (solo la capa de presentación y el manual).

- **Tablero:** cuando el nombre del programa no cabe en el eje del ranking o del mapa de calor, se recorta
  el nombre y no la sede («Contabilidad, Gesti… · Juliaca»). Antes se cortaba por el final y las tres sedes
  de un programa de nombre largo salían iguales. El nombre completo sigue en el tooltip.
- **Manual:** el tablero de acreditación explica el filtro «Periodo» (1.13.0) y la evolución del programa
  por las vueltas del ciclo (1.14.0).

## [1.14.0] - 2026-12-03

**Requiere migrar:** no (cambia la API de solo lectura del tablero y la capa de presentación).

### Añadido
- **Evolución del programa por las vueltas del ciclo** (acta del 3-dic con la DPGC). Al elegir un programa en el
  tablero aparece su avance en cada autoevaluación iniciada, de la más antigua a la más reciente, con cada punto del
  color de su fase y las líneas del 50 % y el 75 %. Con una sola autoevaluación lo dice y espera a la siguiente.
  `sgc.api.v1.acreditacion.tablero` añade `evolucion` (por programa y sede; respeta los filtros salvo el de periodo,
  porque muestra todos los ciclos) y `programa_sede` en cada programa; lo demás no cambia.

## [1.13.0] - 2026-12-03

**Requiere migrar:** no (cambia la API de solo lectura del tablero y la capa de presentación).

### Añadido
- **Filtro «Periodo» en el tablero de acreditación** (acta del 3-dic con la DPGC: el ciclo va por semestres). Acota
  el tablero a las autoevaluaciones de un periodo académico; por defecto «Todos», como hasta ahora. La lista ofrece
  los periodos con alguna autoevaluación que el usuario puede leer, del más reciente al más antiguo, y no cambia al
  elegir uno. `sgc.api.v1.acreditacion.tablero` acepta `periodo` y devuelve `filtros.periodos`; lo demás no cambia.

## [1.12.4] - 2026-12-03

**Requiere migrar:** no (cambia la API de solo lectura del tablero y la capa de presentación).

### Corregido
- **La API del tablero ya no redondea el avance a un decimal.** Lo hacía antes de que la pantalla lo viera, así que 49,96
  llegaba como 50,0 y la corrección de la 1.12.3 no tenía efecto en producción (Administración · Juliaca y · Tarapoto
  seguían saliendo «50 %» en rojo). `sgc.api.v1.acreditacion` manda ahora el avance con 4 decimales y la pantalla
  decide cómo mostrarlo; las claves y los tipos de la respuesta no cambian.
- «Faltan N puntos» ya no dice 0,0 cuando falta algo (0,04 se muestra como 0.04), y el avance por estándar de la vista
  de una autoevaluación y las etiquetas de sus barras usan la misma regla que el resto.

## [1.12.3] - 2026-12-03

**Requiere migrar:** no (solo cambia la capa de presentación; `actualizar.sh` migra igual, sin efecto).

### Corregido
- **Las cifras del tablero ya no se redondean hasta un corte que no alcanzan.** Un programa con 49,96 % salía en rojo
  con la etiqueta «50 %», justo la cifra de la brecha básica; ahora dice «49.96 %». La regla vale para el ranking, sus
  globos y el velocímetro: cuando el redondeo subiría la cifra a un número entero, se muestra un decimal más.
- **El mapa de calor colorea cada celda con el valor real**, no con el redondeado: un estándar con 74,96 % salía verde
  («logrado») sin llegar al 75 %. Sus celdas muestran el entero hacia abajo y la cifra exacta en el globo.
- La lista de estándares del tablero muestra el avance con un decimal, como el resto (antes, el entero redondeado).

## [1.12.2] - 2026-12-03

**Requiere migrar:** sí (lo hace `actualizar.sh`): cambia la portada de Acreditación e instala su bloque.

### Cambiado
- **La portada de Acreditación muestra el ranking del tablero**, con su mismo aspecto, en lugar del gráfico nativo de
  Frappe, que se veía pobre: colores por fase, las dos líneas y los nombres completos. Al pulsar un programa se abre su
  vista del tablero en otra pestaña. Es una vista nueva de la capa (`/sgc/acreditacion/ranking`) incrustada con un
  Custom HTML Block; excepción documentada a la regla «solo bloques nativos» (`docs/desarrollo/nativo-frappe.md`).

## [1.12.1] - 2026-12-03

**Requiere migrar:** sí (lo hace `actualizar.sh`): añade un campo a la autoevaluación.

### Añadido
- **Tipo de autoevaluación: Formal o Diagnóstica.** La diagnóstica es el trabajo previo interno del ciclo (diagnóstico
  y cierre de brechas, que se repite hasta llegar al umbral); la formal, la que se presenta ante el ente. Por defecto,
  Formal. El informe «Avance de autoevaluaciones» filtra por tipo y por periodo y los muestra; en el tablero, el
  ranking dice «Diagnóstico 2026-II» al pasar el ratón. API v1: `tipo` y `periodo` en cada programa (solo añade claves).

### Corregido
- El subtítulo del tablero ya no repite la versión cuando el nombre del modelo la lleva («… (2025) · 2025»).

## [1.12.0] - 2026-12-03

**Requiere migrar:** sí (lo hace `actualizar.sh`): añade un gráfico a la portada de Acreditación.

### Añadido
- **Fase de cada programa en el ciclo de acreditación** (reunión con la DPGC del 3-dic): *Cerrando brechas*
  (por debajo del 50 %), *Brecha básica superada* (desde el 50 %) y *Lista para presentarse*. El corte del 50 % es
  configurable (`sgc_umbral_brecha_basica`), como el de la evaluación externa.
- **El ranking de programas, coloreado por fase** (rojo, ámbar, verde), con las dos líneas: la brecha básica y la
  evaluación externa. En el tablero, una tarjeta nueva cuenta los programas con la brecha básica superada; en el
  informe «Avance de autoevaluaciones», una columna «Fase».
- **El ranking en la portada del área de Acreditación**, para ver de un vistazo qué programas están listos sin abrir
  el tablero (gráfico estándar del propio informe).
- **El tablero nombra el modelo**: «Tablero de autoevaluaciones SINEACE» y, debajo, el nombre y la versión del modelo.
  API v1: `fase` en cada programa, `modelos`, `resumen.brecha_superada` y los dos cortes en `umbrales` (solo añade
  claves).

### Cambiado
- **«Lista para la evaluación externa» exige que todos los estándares lleguen al 75 %**, no solo el promedio: el ente
  rechaza al programa que falla un estándar. Con un estándar elegido en el filtro, cuenta solo ese.

## [1.11.4] - 2026-12-03

**Requiere migrar:** sí (lo hace `actualizar.sh`): instala la columna de iconos del SGC.

### Añadido
- **Columna de iconos a la izquierda (el «dock» de Frappe 16.61, como ERPNext).** Con un clic se va al Inicio
  (la casa) o a cualquiera de las 9 áreas desde cualquier pantalla; al pasar el ratón sale el nombre. Es un
  fichero estándar (`sgc/dock/sgc/sgc.json`) que el `migrate` instala. Con ella, Frappe quita de la cabecera el
  submenú «Módulos», que era el único camino para cambiar de área (pedido de Alberto, 3-dic).

## [1.11.3] - 2026-12-03

**Requiere migrar:** sí (lo hace `actualizar.sh`): cambian los menús de las 9 áreas.

### Cambiado
- **El menú de cada área ya no tiene «Inicio».** Desde la 1.7.22 era su primera entrada, pero dentro de un
  área parecía un enlace más del módulo (pedido de Alberto, 3-dic). Al Inicio se vuelve con el selector de
  arriba a la izquierda → **Módulos** → **Inicio**, que es la primera opción. El menú del propio Inicio no cambia.

## [1.11.2] - 2026-12-02

**Requiere migrar:** sí (lo hace `actualizar.sh`): cambia el menú del área de Acreditación.

### Cambiado
- **El tablero de acreditación se abre desde el menú y desde la autoevaluación.** Hasta ahora solo salía en un
  atajo de la portada del área: el menú lateral llevaba al informe «Avance de autoevaluaciones» y el botón de la
  autoevaluación al informe «Avance por estándar», así que por el camino habitual se veían los informes
  antiguos. Ahora el menú tiene **«Tablero de acreditación»** (Frappe lo abre en otra pestaña) y el botón de la
  autoevaluación se llama **«Ver en el tablero»** y abre la vista de esa autoevaluación. Los dos informes siguen
  existiendo y la vista de cada autoevaluación enlaza al suyo con «Informe en el Desk».

## [1.11.1] - 2026-12-02

**Requiere migrar:** sí (lo hace `actualizar.sh`): cambia la ayuda de un campo.

### Corregido
- La ayuda de «Avance (%)» en la autoevaluación explica el cálculo real desde la 1.8.0: el promedio del % de
  avance de las evidencias esperadas que aplican (una pendiente cuenta 0) y, si el marco no trae evidencias
  esperadas, los criterios valorados sobre el total del marco. Antes seguía diciendo solo lo segundo.

## [1.11.0] - 2026-12-02

**Requiere migrar:** no. Solo la imagen.

### Añadido
- El tablero de acreditación completa las piezas del Power BI de la dirección de calidad:
  - **Valoración diagnóstica de criterios** en barras, con sus contadores (logrados, en proceso, no logrados
    y, aparte, sin valorar). Sustituye a la dona.
  - **Avance del estándar** de mayor a menor con su semáforo (✓ logrado, ⚠ en proceso, ✗ no logrado); al pulsar
    uno se filtra por él.
  - **Tabla de criterios** (E1-C1…) con su nombre y cuántos programas tienen cada uno logrado, en proceso, no
    logrado o sin valorar; con un programa elegido, la valoración de cada criterio en él.
  - Filtro **Programa de estudio** en un desplegable (además de pulsar su barra).
- `sgc.api.v1.acreditacion.tablero` añade `criterios` (del modelo, con su conteo) y `por_criterio` en cada
  programa. Probado en el contrato.

### Corregido
- Concordancia de número: «promedio de la autoevaluación en curso», «1 planificada», «del programa en curso»
  cuando hay una sola (antes decía «de las 1 autoevaluaciones en curso»).

## [1.10.0] - 2026-12-02

**Requiere migrar:** no. Solo la imagen (cambian la capa de presentación y su API, que solo añade datos).

### Cambiado
- **El tablero de acreditación pasa a gráficos**, como el Power BI que usa hoy la dirección de calidad:
  cifras del modelo (estándares, criterios, autoevaluaciones en curso y listas para la evaluación externa),
  **velocímetro** del avance con lo que falta para la evaluación externa, **avance por estándar**, **avance
  por programa**, **valoración de los criterios** y un **mapa de calor programa × estándar**. Nuevo filtro
  por facultad. Es interactivo: pulsar un programa enfoca los gráficos en él, pulsar un estándar filtra por
  él y pulsar una celda abre la autoevaluación, que también trae su velocímetro y sus criterios por estándar.
- **Siempre en tema claro**, como el Desk. Antes seguía el modo oscuro del sistema y salía en negro.
- Gráficos con Apache ECharts, el mismo motor de los gráficos nuevos de Frappe, coloreado con los tokens
  del design system.

### Añadido
- `sgc.api.v1.acreditacion.tablero` añade (sin cambiar lo que ya daba) la facultad de cada programa, su
  avance por estándar, el promedio de cada estándar, el tamaño del modelo, los criterios por juicio, la
  valoración del promedio, los cortes de la valoración (`umbrales`) y el filtro `facultad`; `detalle` añade
  `umbrales`. Probado en el contrato.

## [1.9.0] - 2026-12-01

**Requiere migrar:** sí (la portada de Acreditación gana un atajo). Sin cambios de datos.

### Añadido
- **Primera vista de la capa de presentación: el tablero de acreditación** (`/sgc/acreditacion`). Una barra
  por programa con la línea de la evaluación externa y su estado escrito, el estándar más bajo, cifras de
  conjunto y filtros por sede y estándar. Al pulsar un programa se ve su avance por estándar, con enlaces
  para trabajarlo en el Desk. Se abre desde el atajo «Tablero de acreditación» de la portada del área.
- Funciona en el móvil y en modo noche.
- Cumple la política de la capa: solo lee por la API nueva `sgc.api.v1.acreditacion` (con los permisos de
  quien mira y los mismos cálculos que los informes del Desk), vive en su propia ruta y el Desk sigue
  igual. Hecha con el stack del design system de SciBack (Vue + Nuxt UI + Reicon).
- La imagen compila la capa y pasa los verificadores del design system; el CI la prueba en un trabajo
  propio.

## [1.8.7] - 2026-12-01

**Requiere migrar:** no. Solo la imagen (cambian dos informes).

### Cambiado
- **Los gráficos de los tableros de acreditación se leen por estado.** «Avance de autoevaluaciones» y «Avance
  por estándar» pasan a barras horizontales, cada una con el color de su estado (verde logrado, naranja en
  proceso, rojo no logrado), con la línea de la evaluación externa y el nombre completo del programa o del
  estándar. El ranking deja fuera del gráfico las autoevaluaciones planificadas (salían todas en 0).
- **Ranking: filtro «Estándar» y columna «Estándar más bajo».** El SINEACE acredita solo si todos los
  estándares están logrados: el más bajo dice cuál frena a cada programa aunque el promedio sea bueno.
- **Cifras del resumen con color solo cuando hay algo** («No logrados 0» ya no sale en rojo). «En proceso» va
  en azul: Frappe no pinta en naranja las cifras de un informe. Sale «Le falta para la evaluación externa»:
  se lee en la línea del gráfico.
- Encabezados de las tablas que ya no se cortan.

### Política
- **Reglas de la capa de presentación** en `docs/desarrollo/nativo-frappe.md`. El núcleo sigue siendo nativo. Una capa
  propia para mostrar y gestionar datos y documentos se permite con cuatro condiciones:
  1. Solo usa la API: REST y `sgc.api.v<n>`, cada método con su prueba de contrato.
  2. No rehace flujos ni permisos: los cambios de estado van por `apply_workflow`.
  3. Vive en su propia ruta (`/sgc/`) sin tocar el Desk.
  4. El Desk funciona sin ella.

  `tests/test_politica_nativa.py` ya las vigila, aunque la capa aún no existe. No cambia nada para quien usa el SGC.

## [1.8.6] - 2026-12-01

**Requiere migrar:** sí (módulo nuevo «SGC» y la portada general cambia de módulo). Sin cambios de datos.

### Cambiado
- **Inicio general, sin ningún módulo preseleccionado.** Al entrar al SGC el menú de la izquierda ya no es el de
  Mejora continua: es el menú «Inicio», con la portada general y, debajo, los 9 módulos. Al elegir uno se abre su
  menú; la entrada «Inicio» de cada módulo vuelve aquí. Es nativo: Frappe pone el menú según el módulo de la
  portada, y la portada general pasó de «SGC Nucleo» a un módulo propio, «SGC». Las direcciones no cambian
  (`/desk/sgc`).

## [1.8.5] - 2026-11-30

**Requiere migrar:** no. Solo la imagen.

### Corregido
- **El PDF del informe de autoevaluación fallaba en producción** con «Chromium not executable»: Frappe descarga
  Chromium la primera vez sin darle permiso de ejecución. La imagen lo trae ya descargado, ejecutable y probado
  (`deploy/instalar_chromium.py`). Sin esto, el archivado del informe al cerrar (1.8.4) habría dejado un Error Log
  en lugar del PDF.

## [1.8.4] - 2026-11-30

**Requiere migrar:** sí (Autoevaluación protege sus adjuntos). Sin cambios de datos.

### Añadido
- **Al cerrar una autoevaluación, su informe se archiva como PDF adjunto** («Informe-Autoevaluacion-<código>-cierre.pdf»,
  privado), en cola y sin frenar el cierre. Si el PDF falla queda un Error Log; se puede volver a generar desde la
  autoevaluación. Conservación documental: los adjuntos van al almacenamiento de ficheros, que no caduca como las
  copias de la base.
- **Los adjuntos de una autoevaluación cerrada no se pueden borrar ni cambiar** (`protect_attached_files`, nativo de
  Frappe).

## [1.8.3] - 2026-11-30

**Requiere migrar:** sí (lo pide la versión nueva de Frappe). Sin cambios de datos del SGC.

### Cambiado
- **Frappe 16.60.2 → 16.61.0.** Lo que nota quien usa el SGC: durante una actualización se puede seguir
  **consultando** (solo se bloquean los cambios), el mensaje de «sin conexión» ya no culpa a internet, y los PDF
  respetan el tamaño y la orientación del formato. Seguridad: los permisos de enviar, cancelar o renombrar se
  comprueban contra el registro guardado, un adjunto no se mueve a otro registro sin permiso de escritura sobre
  él, los Web Form solo cargan su propio tipo de documento y las exportaciones CSV neutralizan fórmulas.
- **Pendiente en Frappe:** los campos JSON de Flow siguen sin leerse bien en PostgreSQL; las instancias que
  usan el asistente conservan su ajuste propio.

## [1.8.2] - 2026-11-30

**Requiere migrar:** no (solo código y pantalla). Sin cambios de datos.

### Añadido
- **Botón «Confirmar niveles»** en la autoevaluación consolidada (DPGC, Responsable de Calidad de Programa y
  System Manager): un diálogo con cada estándar, el nivel que propone el sistema y el que se confirma (NL / L /
  LP). Cambiar lo propuesto exige un comentario, que queda como justificación. Todo o nada.
  `sgc.confirmacion.niveles_por_confirmar` y `confirmar_niveles`.

### Corregido
- **La autoevaluación no se podía cerrar desde la pantalla:** «Cerrar» exige los niveles confirmados y confirmar
  solo existía por API («faltan 10 estándares por confirmar»). Visto al recorrer el flujo completo el 30-nov-2026.

## [1.8.1] - 2026-11-25

**Requiere migrar:** no (solo informes). Sin cambios de datos.

### Cambiado
- **«Avance por estándar»:** un estándar que nadie ha empezado sale **«Sin empezar»** en gris, no «No logrado» en
  rojo. El rojo queda para lo valorado que no se logra.
- **Las cifras de los tableros salen en %** con un decimal («8,8 %»), no como número con tres decimales
  («8.820»). «Le falta para la evaluación externa» nombra el umbral.

## [1.8.0] - 2026-11-25

**Requiere migrar:** sí. Dos DocTypes nuevos (tablas hijas), campos nuevos en Elemento Marco y Valoración de
criterio, permiso «report» en Autoevaluación, dos informes y una entrada de menú. Sin cambios de datos.

Sale de la reunión del módulo de Acreditación con la dirección de calidad de la institución piloto (25-nov-2026):
su autoevaluación vive en una hoja de cálculo por programa que valora **cada evidencia con un % de avance**, y
su tablero en una herramienta externa. Esta versión lo trae al SGC.

### Añadido
- **Valoración por evidencia.** Un criterio puede tener sus **evidencias esperadas** (tabla en el elemento del
  marco). La valoración del criterio las trae como filas: % de avance, evidencia aportada, responsable, plazo,
  brecha y acción de mejora. Cada evidencia se valora sola (≥ 75 % logrado, > 25 % en proceso; umbrales en
  `site_config`: `sgc_umbral_logrado`, `sgc_umbral_en_proceso`) y, con todas valoradas, el criterio pasa a
  Cumple / Cumple parcial / No cumple. Una evidencia en 0 % sin brecha escrita cuenta como pendiente.
- **Avance por evidencias:** si la autoevaluación se valora por evidencias, su avance es el promedio del % de
  sus evidencias (la que no aplica no cuenta). Sin evidencias esperadas, todo sigue como antes.
- **Tableros:** informe **«Avance de autoevaluaciones»** (menú del área; ranking con el umbral de la evaluación
  externa, `sgc_umbral_evaluacion_externa`, 75 % por defecto) e informe **«Avance por estándar»** (botón en la
  autoevaluación; semáforo por estándar, criterios por estado y cuánto falta para la evaluación externa).
- La evidencia aportada en una fila entra en la **trazabilidad** del criterio, como la del selector.

### Corregido
- **Los roles que leen autoevaluaciones no podían abrir informes sobre ellas**: Autoevaluación no daba el
  permiso «report».

## [1.7.25] - 2026-11-25

**Requiere migrar:** sí. Cambia la definición de 2 DocTypes (columnas de lista). Sin cambios de datos.

Sale de preparar la reunión del módulo de Acreditación con la DPGC (25-nov-2026).

### Corregido
- **El avance de la autoevaluación se ve mientras se valora.** Solo se calculaba al confirmar todos los
  estándares, así que marcaba 0 % durante todo el proceso (5 de 53 criterios valorados → 0 %). Ahora se
  recalcula cada vez que se guarda una valoración de criterio.

### Cambiado
- **Las listas de valoraciones de criterio y de estándar muestran la columna «Autoevaluación»**, con enlace
  de vuelta. Se abren desde la pestaña «Resumen» de la autoevaluación y no están en el menú, y Frappe 16.60
  ya no pinta la miga del registro de origen: sin la columna no se sabía de dónde salía la lista.
- Manual: «No aplica» no cuenta para el avance (el manual decía lo contrario).

## [1.7.24] - 2026-11-24

**Requiere migrar:** sí. Cambian el flujo de la no conformidad, permisos (borrar NC) y la definición de 8
DocTypes, más una personalización estándar de `User`. Sin cambios de datos.

Sale de la demo con la DPGC del 23-nov-2026.

### Cambiado
- **La no conformidad se registra con el formulario completo.** «+ Agregar» abría el alta rápida y la NC se
  guardaba sin *Requiere análisis de causa*. Salida no conforme y evento de riesgo conservan el alta rápida.
- **Una no conformidad «Abierta» la corrigen también la DPGC y su analista**, no solo el Responsable de
  Calidad de Programa. Desde «En analisis» sigue siendo solo de él.
- **Se puede borrar una no conformidad «Abierta»** (DPGC y analista) si no tiene nada enlazado. Desde «En
  analisis» no se borra: se corrige o se cierra.
- **El código ya no es obligatorio en el formulario** donde lo pone el sistema: acción y plan de mejora,
  hallazgo, evidencia, programa, hallazgo e informe de auditoría. Antes el formulario lo exigía aunque el
  servidor sabía generarlo.
- **La acción de mejora creada desde una no conformidad toma su responsable** si no se indica otro.
- **Los usuarios se ven por su nombre** en los campos que enlazan con un usuario («Responsable», «Aprobado
  por»…), no por su correo. Personalización estándar de `User` (`show_title_field_in_link`).

## [1.7.23] - 2026-11-23

**Requiere migrar:** sí (versión de código; sin cambios de datos, esquema ni permisos).

### Cambiado
- **«Revisado por» se rellena solo al aprobar un documento**: si está vacío, queda quien aprueba. Antes había
  que escribir el propio nombre y guardar antes de pulsar «Aprobar», o el sistema lo rechazaba. Si revisó otra
  persona, se elige antes en «Revisado por» (lista de usuarios) y se respeta.

## [1.7.22] - 2026-11-23

**Requiere migrar:** sí. Solo cambian los menús (ficheros estándar `Sidebar`, con su `modified` al día para
que el migrate los reimporte).

### Nuevo
- **«Inicio» en los 9 menús de área**: primera entrada de cada menú, lleva a la portada general del SGC
  («Lo que te toca en todas las áreas»). Antes, una vez dentro de un área, no había forma de volver a ella
  desde el menú.

## [1.7.21] - 2026-11-23

**Requiere migrar:** sí. Sube Frappe a **16.60.2** (trae una corrección de seguridad). Sin cambios de
datos, esquema ni permisos del SGC.

### Nuevo
- **Entrar solo con la cuenta institucional** (`sgc_sso_solo: 1` en `site_config.json`): la pantalla de
  inicio deja de pedir correo y contraseña y muestra solo el botón del proveedor de identidad. Es el
  ajuste nativo de Frappe (`disable_user_pass_login`); los tokens de las integraciones siguen valiendo.
  Con el SSO apagado nunca se quita la contraseña, y `0` la devuelve. Sin declarar, no se toca.
- **Icono en el botón del SSO** (`sgc_sso_icono`: una ruta del sitio, p. ej. `/files/idp.svg`, o una URL
  `https://`). Antes el despliegue lo dejaba siempre vacío.

### Cambiado
- Frappe 16.53.0 → **16.60.2**.

### Corregido (lo trae Frappe 16.60)
- **Guardar un diagrama BPMN ya no puede cambiar el de otro documento.** Frappe guarda una sola copia en
  disco de dos adjuntos con el mismo contenido (el mismo diagrama en el procedimiento y en la ficha), y
  el editor la reescribía para los dos. Desde 16.60 Frappe no reescribe un fichero compartido: el
  adjunto se separa una vez, con un sufijo en el nombre, y desde ahí lo conserva.

## [1.7.20] - 2026-11-03

**Requiere migrar:** sí. Un informe nuevo. Sin cambios de datos, esquema ni permisos.

### Nuevo
- **Informe «Tiempos de tratamiento»** (menú de Mejora continua; ISO 9001 §9.1.3 y §10.2): por estado
  del flujo, cuántos registros pasaron por él, los días promedio y máximo, cuántos están ahora y cuánto
  llevan, y los días promedio hasta el cierre, con gráfico. Sirve para no conformidades, acciones y
  planes de mejora, salidas no conformes, eventos y tratamientos de riesgo, documentos y fichas. No
  guarda nada nuevo: lee el historial de cambios (`Version`) que estos DocTypes ya llevan, así que
  también cubre lo anterior. El patrón viene de Frappe CRM; aquí sin `Milestone Tracker`, porque el
  historial ya está.

## [1.7.19] - 2026-11-03

**Requiere migrar:** sí. DocType nuevo (Valoración de la atención), un formulario web estándar y dos
campos en Salida No Conforme. Sin cambios de datos ni de permisos.

### Nuevo
- **Valoración de la atención por quien reclamó** (ISO 9001 §9.1.2). La salida no conforme que viene de
  un reclamo guarda el correo de quien reclamó; al **cerrarse**, se le envía un enlace al formulario web
  «valoracion-atencion» para valorar la atención (estrellas, si se resolvió y un comentario), sin cuenta.
  La clave es la nativa de `Web Form Request`: un solo uso, caduca a los 15 días, y la salida la fija el
  servidor en `doc_values`, no el formulario. El enlace no queda en el historial del documento, para que
  nadie lo use por el reclamante. El correo pasa por el modo y la lista blanca de la instancia. Las
  respuestas, en **Valoraciones de la atención** (menú de Mejora continua); su media, en la cifra
  «Satisfacción con la atención de reclamos»; y la revisión por la dirección las trae como entrada de
  §9.3.2 c). El patrón viene de Frappe Helpdesk. «Web Form» entra en la política nativa.

## [1.7.18] - 2026-11-03

**Requiere migrar:** sí. Dos DocTypes nuevos (Competencia y Calificación del personal). Sin cambios
de datos.

### Nuevo
- **Competencias y calificación de auditores** (ISO 9001 §7.2, ISO 19011 §7). **Competencias** dice qué
  se exige, cuánto dura y qué rol del equipo auditor habilita; **Calificaciones del personal** registra
  quién la tiene, con su base, sustento y evidencia. Quién la otorga y quién la revoca lo sella el
  sistema, nadie se califica a sí mismo, y pasa sola a «Vencida» al llegar su fecha. **Una auditoría no
  inicia la ejecución** si alguien del equipo tiene un rol que una competencia activa habilita y no está
  calificado; los roles que ninguna competencia habilita no se exigen, así que nada cambia hasta que la
  institución defina sus competencias. Hasta ahora la idoneidad del equipo solo constaba en un check que
  marcaba el propio interesado. El patrón viene de Frappe LMS.

## [1.7.17] - 2026-11-03

**Requiere migrar:** sí. Dos DocTypes nuevos (Acuse Lectura y Pregunta Acuse) y campos nuevos en
Documento Controlado. Sin cambios de datos.

### Nuevo
- **Acuse de lectura de documentos** (ISO 9001 §7.3 y §7.4). Un documento puede **pedir acuse de
  lectura**: al publicarse, cada persona de «Difundir también a» y el dueño del proceso reciben un acuse
  pendiente con su tarea (15 días), y lo confirman declarando que lo leyeron. Si el documento trae
  **preguntas de comprensión**, las responden y el servidor califica contra una nota mínima; la
  respuesta correcta tiene `permlevel` 1 y no llega al navegador de quien acusa. **Acuses de lectura**
  (menú de Documentos) es la matriz persona × versión, con la vista «Pendientes»; «Lecturas por
  confirmar» en Inicio y en la portada de Documentos. Una versión nueva vuelve a pedirlo y deja sin
  efecto los pendientes de la anterior. Nadie crea ni edita un acuse a mano. El patrón de calificar en
  el servidor viene de Frappe LMS.

## [1.7.16] - 2026-11-02

**Requiere migrar:** sí. Añade campos a No conformidad, Acción de mejora, Plan de mejora y
Tratamiento de riesgo, y un parche que calcula su estado del plazo. Sin cambios de permisos.

### Nuevo
- **Estado del plazo guardado.** No conformidades, acciones y planes de mejora y tratamientos de
  riesgo guardan su **estado del plazo** (*Sin plazo, En plazo, Por vencer, Vencido, Cerrado en plazo,
  Cerrado fuera de plazo*), sus **días de retraso** y su **fecha de cierre**, que pone el sistema al
  cerrar. Hasta ahora «vencido» solo se calculaba al vuelo y, al cerrar, se perdía si se había cerrado
  a tiempo. Una tarea diaria refresca lo abierto sin tocar la fecha de modificación. Los estados de
  cierre son los mismos con los que cuentan las cifras: una acción, hasta que se verifica; un
  tratamiento, hasta que se implementa. El patrón viene del SLA de Frappe Helpdesk.
- **% cerradas en plazo** de no conformidades y de acciones de mejora en la portada de Mejora
  continua (ISO 9001 §9.3.2 c, §10.2). Sin nada cerrado muestra «N/A», no 0 %.
- **El historial de la no conformidad trae lo que pasa en lo relacionado:** altas, cambios de estado y
  comentarios de sus acciones de mejora, hallazgos, salidas no conformes, eventos de riesgo y entregas.
  El del plan de mejora trae sus acciones y no conformidades, y el de la auditoría sus hallazgos,
  listas de verificación e informe. Usa el hook nativo `additional_timeline_content`, respeta permisos
  y sede, y escapa lo que escribe la gente. El patrón viene de Frappe CRM.

## [1.7.15] - 2026-11-01

**Requiere migrar:** sí. Sin cambios de datos, de esquema ni de permisos.

### Corregido
- **Las portadas ofrecían «Nuevo X» a quien no puede crear X.** Frappe enseña un atajo a cualquiera
  que pueda leer el registro, y el de alta abría el formulario sin mirar el permiso de crear: un
  analista veía «Nueva reunión» o «Nuevo riesgo», y un dueño de proceso «Nueva no conformidad»,
  «Nuevo hallazgo» o «Nuevo comunicado», y al usarlos recibía un error. Salen los diez atajos de
  alta de las portadas (autoevaluación, auditoría, documento, reunión, comunicado, medición, no
  conformidad, salida no conforme, hallazgo y riesgo). Se crea desde la lista con **+ Agregar**, que
  solo ve quien puede crear. Queda **Reportar evento de riesgo**, que puede usar cualquier usuario.
  Un test impide que vuelva a entrar un atajo de alta que no pueda usar todo el mundo.

## [1.7.14] - 2026-10-30

**Requiere migrar:** sí. Sin cambios de datos ni de esquema.

### Corregido
- **Seis portadas y tres menús no se actualizaron con la 1.7.13**: el `migrate` solo reimporta un
  fichero estándar si su `modified` es posterior, y no se subió. Entran ahora el filtro de «Por medir»
  y «Entregas vencidas» que ya no cuenta fichas sin fecha, los atajos «Nueva/Nuevo X», «Hallazgos de
  auditoría abiertos», «{} publicados» y los nombres nuevos de los menús de Mejora continua,
  Indicadores y Riesgos.

## [1.7.13] - 2026-10-29

**Requiere migrar:** sí, como toda versión. Sin cambios de datos. Cambian permisos (la DPGC crea
auditorías, reuniones, acuerdos y planes de mejora), Conexiones, filtros y menús, y entra un perfil
de módulos que cada instancia asigna a sus usuarios.

### Corregido
- **Los desplegables no filtraban.** El buscador del SGC (con o sin tildes) ignoraba los filtros, así
  que el campo «sede» de una unidad ofrecía las 64 unidades en vez de las 3 sedes, y lo mismo en todo
  desplegable de los 37 tipos de documento que lo usan. Ahora aplica los filtros y devuelve también
  diccionarios cuando se los piden (el diálogo «Obtener de…»).
- **«Por medir» contaba las fichas sin fecha.** Un filtro `<= hoy` cuenta los vacíos como vencidos:
  las 94 fichas de indicador sin próxima medición salían todas como pendientes. Igual «Entregas
  vencidas». Ahora usan un rango de fechas, y un test impide volver a escribirlo así.
- **«Consolidar salidas» de la Revisión por la Dirección no tenía botón.** Ahora lo tiene.
- **Duplicar un documento copiaba su estado y sus firmas** (aprobado por, verificado por…) en los 20
  tipos con flujo de aprobación; la copia nacía «Publicada». Ya no se copian: nace en el estado inicial.
- **Atajos y guías que el rol no podía usar:** la DPGC ahora puede crear auditorías, reuniones,
  acuerdos y planes de mejora, que sus portadas ya le ofrecían; los pasos de guía que algún rol no
  puede hacer llevan a la lista en vez de abrir un formulario que daría «Sin permiso».

### Añadido
- **«Obtener entradas de…»** en la Revisión por la Dirección: trae no conformidades, informes de
  auditoría aprobados, mediciones, resultados de encuestas, evaluaciones de riesgo o la revisión
  anterior como entradas del §9.3.2, en su inciso y enlazadas a su origen. En el Plan de Mejora,
  **«Obtener de → Hallazgos de la autoevaluación»** crea una acción por cada debilidad u oportunidad.
- **Desplegables por contexto:** el criterio de una autoevaluación o de su hallazgo, solo de su marco;
  el procedimiento de una actividad, solo del proceso de la ficha; el padre de un elemento, del mismo
  marco; el proceso padre, entre macroprocesos y procesos; sede y escuela, por tipo de unidad.
- **Vistas guardadas para toda la institución:** «Vencen en 7 días» y «Por verificar» (acciones),
  «Abiertas» y «En verificación» (no conformidades), «Revisión en 30 días» (documentos), «Abiertos»
  (hallazgos de auditoría) y «Materializados» (riesgos). El menú de vistas, que Frappe trae en
  inglés, sale en español.
- **Gráfico y resumen** en Matriz de riesgos, Resultados de auditoría, Mejoramiento continuo,
  Salidas no conformes, Accesos a documentos e Indicadores de acreditación.
- **Conexiones** en Unidad orgánica (procesos, no conformidades, riesgos, auditorías, evidencias,
  indicadores, comités…), Periodo académico, Procedimiento, Informe de auditoría y Hallazgo de auditoría.
- **Perfil de módulos «Usuario del SGC»**, que quita del menú los módulos propios de Frappe (Build,
  Users, Contacts…) sin tocar permisos.

### Cambiado
- **Nombres coherentes:** tildes («Hallazgos de auditoría abiertos»), atajos «Nueva/Nuevo X» en Mejora
  continua, informes sin prefijos dispares («Mejoramiento continuo», «Resumen de salidas no
  conformes», «Matriz de riesgos»), «Escalas de riesgo» para la configuración de matrices,
  «Medición de indicador» como nombre de la pantalla a la que lleva «Mediciones», «Indicadores
  agrupados», «Tiene subprocesos» en vez de «Es grupo (macroproceso)».
- La escuela de un programa por sede toma la del programa si se deja vacía; fuera el texto caducado
  bajo la denominación del proceso y el campo «Subsistema», vacío en todos.
- **Manual** al día: permisos, Revisión por la Dirección, Plan de Mejora, vistas guardadas y nombres.

## [1.7.12] - 2026-10-29

**Requiere migrar:** sí, como toda versión. Sin cambios de esquema ni de datos; solo cambia el
mapa de procesos.

### Cambiado
- **Las acciones del mapa de procesos se ven sin buscarlas.** Al pulsar un proceso, la cabecera
  muestra sus acciones con su nombre: «Abrir», «Ficha de caracterización», «Nuevo subproceso» y
  «Nuevo procedimiento» (en un procedimiento, «Abrir» y «Editar diagrama»). Al pasar el ratón por
  una fila salen además botones con icono para abrirlo, su ficha o su diagrama, y el «⋯» y el clic
  derecho siguen ofreciendo las de crear. Antes solo estaban en el «⋯», que pasaba desapercibido.

## [1.7.11] - 2026-10-28

**Requiere migrar:** sí, como toda versión. Sin cambios de datos; cambian los menús de las áreas,
la lista y el formulario de Proceso.

### Cambiado
- **Procesos se trabaja desde un solo sitio: el mapa de procesos.** Cada nodo del árbol muestra su
  estado, su responsable (o «Sin responsable»), el estado de su ficha (o «Sin ficha») y cuántos
  procedimientos tiene. El menú «⋯» de cada nodo abre el proceso, abre o crea su ficha de
  caracterización, crea un subproceso o un procedimiento y abre el editor del diagrama de un
  procedimiento. Las versiones del mapa institucional se abren desde el menú del árbol.
- **El formulario de Proceso lleva a su ficha:** botón «Ficha de caracterización» si existe (o
  «Crear → Ficha de caracterización» si no) e indicador con su estado. Las interacciones con otros
  procesos salen en «Conexiones».
- **La lista de procesos** muestra estado con color, código, nivel BPM y responsable, sin la columna
  del identificador interno.
- **Menús sin redundancia (80 → 65 entradas).** En el menú quedan los puntos de entrada y las colas
  de trabajo; lo que vive dentro de otro registro se abre desde él. Procesos queda con la portada
  y «Mapa de procesos»; salen de su menú las valoraciones de criterios y estándares, las
  entregas de obligaciones, los hallazgos e informes de auditoría, los acuerdos, las aplicaciones y
  resultados de encuestas, y las evaluaciones y tratamientos de riesgo (se abren desde su
  autoevaluación, auditoría, reunión, encuesta o riesgo).
- **Manual** al día: Procesos, Acreditación, Auditoría, Dirección, Riesgos y el tutorial de la ficha.

## [1.7.10] - 2026-10-28

**Requiere migrar:** sí, como toda versión. Sin cambios de esquema ni de datos.

### Añadido
- **La verificación de instancia avisa si el servidor MCP de Frappe está encendido**
  (`servidor-mcp-encendido`), con cómo apagarlo.

## [1.7.9] - 2026-10-28

**Requiere migrar:** sí: es una actualización de Frappe (16.52.0 → 16.53.0) y la migración aplica
sus cambios. El SGC no cambia.

### Cambiado
- **Frappe 16.53.0.** Lo que se nota al usar el sistema: «Buscar» y «Notificación» pasan de la barra
  lateral a la barra superior; las listas se pueden agrupar por uno o más campos con recuentos y
  totales; las pestañas «Conexiones» cuentan bien cuando un mismo tipo de documento aparece dos
  veces. Además actualiza las librerías de autenticación (PyJWT, oauthlib) por fallos de seguridad
  conocidos.

### Para administradores
- Frappe 16.53 trae un servidor MCP para herramientas de IA (System Settings → «AI Agents»), y
  **viene encendido**: actúa con los permisos de cualquier sesión o token de API. Si la institución
  no lo ha decidido, hay que apagarlo (`enable_mcp`). *(Corregido: esta nota decía que quedaba
  apagado.)*

## [1.7.8] - 2026-10-28

**Requiere migrar:** sí: la migración carga las guías de arranque, activa el alta rápida y añade
las traducciones. Sin cambios de datos.

### Añadido
- **Primeros pasos de cada área.** Las portadas de Procesos, Documentos, Acreditación, Mejora
  continua, Indicadores y Auditoría muestran una guía con lo primero que hay que hacer: asignar el
  responsable de cada proceso, publicar los documentos en borrador, registrar una no conformidad,
  crear el programa anual de auditoría… Cada paso lleva a la pantalla o abre el formulario y queda
  marcado para toda la institución.
- **Calendario y Gantt.** Las auditorías, las no conformidades, las reuniones y las revisiones de
  documentos se ven en un calendario; las acciones y los planes de mejora, también en un diagrama de
  Gantt con su avance.
- **Alta rápida.** Crear una no conformidad, una salida no conforme o un evento de riesgo abre un
  diálogo corto con lo imprescindible.

### Para administradores
- Las guías solo se ven con **«Habilitar incorporación»** (System Settings `enable_onboarding`).
  El asistente de instalación lo activa; un sitio creado sin él lo tiene apagado, y la verificación
  de instancia lo avisa (`guias-de-arranque-ocultas`).

## [1.7.7] - 2026-10-22

**Requiere migrar:** sí: la migración aplica el cambio de *Programa Sede* (la escuela deja de
contar para los permisos). Sin cambios de datos.

### Añadido
- **Ver solo una sede.** A quien se le asigna una sede (Lima, Juliaca, Tarapoto) ve solo lo de los
  programas de esa sede: autoevaluaciones y sus valoraciones, planes de mejora, hallazgos, no
  conformidades, salidas no conformes, mediciones y alertas de indicador, auditorías y comités.
  Lo que no es de ningún programa (procesos, documentos, condiciones básicas) lo sigue viendo. Los
  programas que se creen después en esa sede entran solos. Se asigna desde **Permiso de Usuario**
  (ver el manual: *Qué hace cada perfil → Ver solo una sede*) o con
  `sgc.permissions.asignar_sede`.

### Cambiado
- **La sede manda sobre el perfil.** Un analista de calidad o un auditor con sede o programa
  asignado queda acotado; antes los veía todos. Solo la DPGC y el administrador técnico ven
  siempre todo. Quien no tiene sede ni programa asignado sigue viendo todo, como hasta ahora.

### Para administradores
- Varios informes consultan sin permisos de fila (Preparación de evidencias, Implantación del SGC,
  Indicadores de acreditación): una persona con sede sigue viendo ahí todas las sedes.

## [1.7.6] - 2026-10-22

**Requiere migrar:** sí: la migración aplica los colores de los estados (fixtures), las columnas de
las listas y la maquetación. Sin cambios de esquema ni de datos.

### Cambiado
- **Cada estado con su color.** Los 50 estados de los flujos salían todos en azul. Ahora: gris,
  todavía sin empezar o ya sin vigencia; celeste, en marcha; naranja, espera que alguien actúe
  (revisar, verificar, atender); verde, terminado bien; rojo, terminado mal o un riesgo que se
  materializó. Se ve en las listas y junto al título de cada registro.
- **Listas más limpias.** Desaparece la columna «Estado» repetida (el color ya lo dice) y cada
  lista enseña como mucho tres columnas que sirven. Las mediciones se colorean por su semáforo y
  las alertas de indicador por su estado.
- **Pestaña «Resumen»** en Proceso, Plan de mejora, Autoevaluación y Auditoría: la que se llamaba
  «Conexiones» pasa a segundo lugar y lleva arriba las cifras del registro.

### Añadido
- **Botón «Crear ▾»** con el paso siguiente ya enlazado: desde un proceso, su ficha,
  procedimiento, documento, indicador o riesgo; desde una no conformidad, la acción o el plan de
  mejora; desde una auditoría, la lista de verificación, el hallazgo o el informe; y otros.
- **Cifras del registro dentro del formulario:** en Proceso (responsable, procedimientos,
  documentos publicados, indicadores, NC abiertas, riesgos), Plan de mejora (avance y acciones),
  Autoevaluación (criterios valorados, no cumple, hallazgos), Auditoría (actividades y hallazgos) y
  Ficha de indicador (mediciones, en verde y en rojo).

## [1.7.5] - 2026-10-21

**Requiere migrar:** sí: la migración aplica la maquetación nueva de los formularios. Sin cambios de
esquema ni de datos: los campos son los mismos y conservan su nombre y su contenido.

### Cambiado
- **Formularios en pestañas y secciones.** Los 21 formularios con más campos dejan de ser una sola
  columna: cada uno se reparte en pestañas por momento del trabajo (por ejemplo, en la no
  conformidad: Detección · Análisis de causa · Tratamiento y cierre), en secciones con título y en
  dos columnas. Donde el formulario tiene documentos relacionados, se ven en la última pestaña,
  **Conexiones**, en lugar de ocupar la parte de arriba. Afecta a: No conformidad, Documento
  controlado (con la vista previa del PDF en su propia pestaña), Proceso, Ficha de
  caracterización, Ficha de indicador, Medición, Alerta de indicador, Evidencia, Autoevaluación,
  Informe de cumplimiento, Elemento del marco, Obligación ante ente, Hallazgo, Salida no conforme,
  Plan de mejora, Acción de mejora, Auditoría, Informe de auditoría, Evento de riesgo, Tratamiento
  de riesgo y Revisión por la dirección.

### Añadido
- **Capturas de pantalla en el manual que aporta cada institución.** Las páginas nombran la
  captura (`captura:<id>`) y se pinta solo si la institución la pone al construir su manual; el
  manual público no lleva imágenes de ninguna institución.

## [1.7.4] - 2026-10-19

**Requiere migrar:** sí: la migración añade el enlace nuevo al menú Ayuda (Navbar Settings).
Sin cambios de esquema ni de datos.

### Añadido
- **«Manual de usuario» en el menú Ayuda.** Lleva al manual en `/manual/`, en la misma pestaña;
  quien no tenga sesión pasa por el login y vuelve al manual. Una instancia que no publique el
  manual puede ocultarlo con la casilla «Oculto» de Navbar Settings: el migrate no lo vuelve a
  mostrar.

### Corregido
- **El aviso «scheduler-parado» ya no salta en cada actualización.** La comprobación corría con el
  sitio en modo mantenimiento y lo contaba como scheduler apagado. Ahora el mantenimiento no
  cuenta; un sitio que se quede días en mantenimiento sigue avisando por el desfase de las tareas.

## [1.7.3] - 2026-10-16

**Requiere migrar:** sí, como en toda actualización: la migración limpia la caché y el formulario
del hallazgo carga su botón nuevo. Sin cambios de esquema ni de datos.

### Corregido
- **Escalar un hallazgo de auditoría a no conformidad desde la pantalla.** El botón «Escalar a NC»
  del flujo daba error y mandaba a una acción que no existía en pantalla, así que el auditor no
  podía escalar. Ahora crea la no conformidad con los datos del hallazgo y deja los dos enlazados.
- **Escalar un hallazgo de autoevaluación.** La función existía pero no tenía botón. Ahora el
  formulario muestra «Escalar a no conformidad» en debilidades y oportunidades de mejora, solo a
  quien puede crear no conformidades: hasta ahora bastaba con poder leer el hallazgo.

### Cambiado
- **El manual cubre las nueve áreas del menú.** Manuales nuevos de Indicadores, Auditoría, Riesgos
  y Dirección y partes interesadas; Documentos y Mejora continua, reescritos para el usuario (eran
  anteriores a la 1.5.0 y estaban escritos para desarrolladores).
- «Primeros pasos» y «Qué hace cada perfil», al día con la 1.7.2: perfiles decía que la dirección de
  calidad cierra la revisión por la dirección, y la cierra el rectorado.
- Primer tutorial: «Publicar una ficha de caracterización».

## [1.7.2] - 2026-10-15

**Requiere migrar:** no hace falta (la aplicación no cambia; solo el manual).

### Cambiado
- **El manual publicado es solo de usuario.** Se ordena como el menú del SGC: Inicio, Primeros
  pasos, Qué hace cada perfil y un manual por área (Procesos, Documentos, Acreditación y
  licenciamiento, Mejora continua, Configuración). De 89 páginas pasa a 13.
- El manual dice a qué versión corresponde: «Manual del SGC 1.7.2» en el encabezado.
- Las guías de prueba (preparación, recorrido E2E, una por rol, un guion por flujo, regresión) pasan a
  `docs/pruebas/` y la documentación técnica (arquitectura, instalación, alta de institución,
  módulos, RBAC) a `docs/`. Siguen en el repo y la verificación de cobertura sigue vigilándolas.

## [1.7.1] - 2026-10-15

**Requiere migrar:** sí (menú y Elemento Marco). Sin cambios en los datos.

### Añadido
- Menú de Acreditación: **«Condiciones básicas de calidad (CBC)»**, la lista de las condiciones
  del marco de licenciamiento con su unidad responsable. Desde cada condición, «Estructura» en
  Conexiones baja a sus componentes y de ahí a sus indicadores.
- La lista de elementos de un marco muestra la unidad responsable.
- Manual: **«Manual del módulo de Procesos»** (entrar, mapa, crear y editar, procedimientos y BPMN,
  ficha de caracterización, bitácora, portal) y **«Manual de Acreditación y Licenciamiento»**
  (CBC con responsables, preparación del IAC/MIAC, autoevaluación, evidencias). Autoevaluación y
  primeros pasos explican las valoraciones que se crean solas al iniciar.

## [1.7.0] - 2026-10-14

**Requiere migrar:** sí. Campos nuevos en Elemento Marco y un informe nuevo. El marco del IAC se
carga solo en las instancias que lo declaren en `sgc_marcos`.

### Añadido
- Marco **«Ejes Temáticos de Autoevaluación del IAC (MIAC)»** (Sunedu, RS 00105-2026, Tabla 2):
  8 ejes, 21 subejes, 48 pantallas y 12 formatos, para preparar el Informe Anual de Cumplimiento.
  Se declara con `sgc_marcos: ["sunedu-iac-miac-2026"]`.
- Cada elemento de un marco admite **unidad responsable, unidades de apoyo y evidencia requerida**.
- Informe **«Preparación de evidencias»**: por elemento, responsable, evidencias vinculadas y
  validadas y avance por eje.
- El cargador de marcos admite tipo por nodo, marcos de más de 3 niveles, alcance y marcos sin
  escala de valoración.

## [1.6.0] - 2026-10-14

**Requiere migrar:** sí. Pantallas nuevas (Carga de evidencias, informe Implantación del SGC),
campos nuevos en Valoración de criterio y Conexiones en 30 pantallas. Sin cambios en los datos.

### Añadido
- **Carga masiva de evidencias desde un ZIP** (Acreditación y licenciamiento → Carga masiva de
  evidencias). Crea una evidencia por archivo y la vincula al criterio según la carpeta
  (`1.1 Propósitos`, `Criterio 1.1`, `E1`, `I.1`…) o según un `indice.csv`. Omite repetidos,
  tipos no admitidos, rutas con «..» y la basura del sistema; deja en el detalle qué pasó con
  cada archivo. Requiere migrar (pantalla nueva).

## [1.5.0] - 2026-10-14

**Requiere migrar:** sí. Cambia el flujo de aprobación de documentos (acción nueva). Sin cambios en
los datos.

### Cambiado
- Documentos controlados: un documento **publicado u obsoleto ya no se puede modificar encima**
  (título, archivo, código, versión, proceso, firmas). Antes se podía cambiar hasta el archivo de
  un documento vigente sin pasar por revisión ni aprobación (ISO 9001 §7.5.3).
- Acción nueva **«Nueva version»** (Publicado → Borrador) para el dueño del proceso o la DPGC:
  sube la versión, limpia las firmas de la ronda anterior y exige describir el cambio antes de
  enviarlo a revisión. Al publicarse, el cambio queda en el historial del documento.
- El aviso al aprobar sin «Revisado por» dice dónde se rellena.
- No conformidades: con el análisis estructurado (metodología y causas) ya no se exige además el
  texto libre «Análisis de causa raíz»; si falta todo, el aviso dice dónde registrarlo.
- No conformidades: la persona de la DPGC que confirmaba un evento de riesgo (o escalaba un
  hallazgo) nunca podía cerrar la NC que se abría a su nombre. Ahora la regla es la que importa:
  **quien trató la NC (su responsable) no verifica su eficacia**; quien la creó, sí puede.
- **Fichas de caracterización y procedimientos tienen flujo de aprobación** (no lo tenían: su
  estado era libre y el dueño del proceso podía publicar su propia ficha). El dueño elabora y envía
  a revisión; la DPGC aprueba (no quien la creó) y publica; «Nueva version» y «Derogar» como en los
  documentos. Diagramas BPMN 19 y 20 y su página en el manual.
- Autoevaluación: no se puede **consolidar** con criterios sin valorar (se consolidaba con uno
  solo de todo el marco CONEAU). «No aplica» cuenta como valoración.
- Indicadores: el responsable de una ficha recibía el aviso de medir y no podía registrar la
  medición (solo el Data Steward creaba). Ahora la registra el responsable de su ficha; la DPGC,
  la analista y el Data Steward, cualquiera.

## [1.4.1] - 2026-10-14

**Requiere migrar:** sí. Sin cambios en los datos.

### Corregido
- Un documento controlado nuevo no se podía guardar sin escribir a mano un «Código», aunque el
  sistema lo genera solo (PROCESO-SIGLA-NNN). El campo deja de ser obligatorio.
- En los 18 documentos con flujo de aprobación, «Estado» se veía como un desplegable editable:
  elegir otro estado y guardar no hacía nada. Ahora es de solo lectura y explica que se cambia con
  el menú «Acciones».

## [1.4.0] - 2026-10-14

**Requiere migrar:** sí. Las fichas existentes reciben, una vez, lo que el sistema ya sabe de su
proceso (filas nuevas; no se quita nada).

### Cambiado
- La ficha de caracterización recoge sola lo que ya cuelga de su proceso: procedimientos,
  documentos, riesgos y subprocesos. No hay que volver a teclearlo, y nunca se quita lo escrito a
  mano. El proceso enseña además sus riesgos y subprocesos en «Conexiones».
- Una ficha no puede pasar a revisión, aprobarse ni publicarse incompleta: exige objetivo,
  alcance, recursos, responsable del proceso, entradas, salidas, al menos una actividad, un
  indicador y un riesgo (ISO 9001 §4.4.1), y dice qué falta.
- El sistema sella quién la mandó a revisión, quién la aprobó y la fecha de emisión al publicarla.

## [1.3.0] - 2026-10-14

**Requiere migrar:** sí. Sin cambios en los datos ni en los permisos.

### Cambiado
- La página de inicio y las portadas de cada área dejan de ser listas de enlaces (que repetían
  el menú lateral) y enseñan trabajo:
  - **Lo que te toca:** lo que está a tu nombre (no conformidades, acciones, documentos en
    borrador, mediciones pendientes, acuerdos, entregas, riesgos…) con su número, y la lista
    de tus tareas.
  - **Pendientes del área:** lo que espera a alguien (por verificar, por publicar, sin
    responsable, vencido…).
  - **Registrar:** botones para crear lo habitual del área.
  - **Estado del área** (cifras y gráficos) y **Recientes**.
- Todo con bloques nativos de Frappe; el índice de pantallas es el menú lateral.

### Para quien desarrolla
- Política escrita y vigilada en el CI: el SGC se construye con lo que Frappe trae
  (`docs/desarrollo/nativo-frappe.md`, `tests/test_politica_nativa.py`).

## [1.2.2] - 2026-10-14

**Requiere migrar:** sí. Sin cambios en los datos.

### Corregido
- Las cifras y los gráficos de la página de inicio y de las portadas de cada área no salían
  desde la 1.1.0: el sitio dibujaba un hueco en su lugar («Estado del sistema» vacío). Las
  portadas no enlazaban sus cifras y gráficos.

## [1.2.1] - 2026-10-14

**Requiere migrar:** sí (cambia la versión de Frappe). Sin cambios en los datos de calidad ni en
los permisos.

### Cambiado
- Frappe pasa de la 16.51.1 a la **16.52.0**. Trae, entre otras correcciones: el autor de un
  comentario sale de la sesión y no del navegador; ver los conteos por estado de un flujo exige
  permiso sobre el flujo; los filtros «está vacío / no está vacío» sobre números y fechas ya no
  fallan en PostgreSQL; el PDF respeta los saltos de página.
- Es la primera actualización de Frappe con el SGC sobre configuración nativa (1.2.0): solo
  cambia `deploy/frappe.version`.

## [1.2.0] - 2026-10-14

**Requiere migrar:** sí. Sin cambios en los datos de calidad ni en lo que cada persona puede
hacer: los permisos efectivos quedan iguales.

### Cambiado
- Termina el paso a lo nativo de Frappe que empezó la 1.1.0. Lo que antes creaban 29 pasos en
  cada despliegue ahora son documentos estándar de la app, que el `migrate` de Frappe sincroniza:
  - los **permisos** van en cada DocType, en lugar de reescribirse como personalizados;
  - los **roles**, sus perfiles y los **18 flujos de aprobación** (con sus estados y acciones)
    son fixtures;
  - los **20 avisos** y los **5 formatos de impresión** son ficheros estándar de cada módulo.
- Los formatos de impresión leen el nombre y el logotipo de la institución al imprimir, desde
  su `site_config`; cambiar la identidad ya no exige volver a desplegar.
- El despliegue solo ejecuta lo que depende de cada institución: marcos normativos, identidad,
  inicio de sesión institucional y la recolocación de indicadores mal etiquetados por el
  conector externo. Instalar una instancia nueva tarda segundos.

### Para quien administra
- La migración quita los permisos personalizados que coinciden con los estándar. Si una
  institución cambió permisos a mano (Role Permission Manager), se conservan y la migración lo
  avisa.
- Un cambio hecho a mano en un rol, flujo, aviso o formato del SGC se sustituye en la siguiente
  migración por lo que trae la app, como ya pasaba antes.

## [1.1.0] - 2026-10-13

**Requiere migrar:** sí (cambia la versión de Frappe y el Desk pasa a ficheros estándar). Sin
cambios en los datos de calidad.

### Cambiado
- Frappe pasa de la 16.32.0 a la **16.51.1**, que incluye correcciones de seguridad.
- El SGC deja de construirse por encima de Frappe y usa lo que Frappe trae, para que las
  próximas versiones de Frappe se instalen con un `migrate`:
  - Las portadas, los menús de cada área, las cifras y los gráficos vienen como documentos
    estándar de la app, en lugar de crearse con un script en cada despliegue. Lo que una
    institución personalice en ellos se conserva aparte al actualizar.
  - El correo (modo de ensayo, lista blanca, adjuntos de solo consulta) se controla en la cola
    de correo de Frappe, en lugar de sustituir sus clases de avisos.
  - La entrada al Desk va al SGC con el ajuste «App por defecto» de Frappe.

### Corregido
- Con Frappe 16.50 o posterior, los avisos de cambio de estado no salían (ni correo ni
  campana) por un cambio interno de Frappe. Ya no dependen de él.
- La página de inicio de sesión salía en parte en inglés («Sign In», la bienvenida, «Forgot
  password?»): Frappe 16 no trae esos textos en español y ahora los trae el SGC.
- El botón de inicio de sesión institucional mostraba una imagen rota.

## [1.0.0] - 2026-10-13

Primera versión publicada. Recoge todo lo que el producto hace hoy. Las imágenes que se
construyeron antes sin número de versión (julio a octubre de 2026) equivalen, en su conjunto, a
esta versión. No hay un histórico anterior que reconstruir.

**Requiere migrar:** sí. Desde una imagen anterior sin versión, migrar y ejecutar la
verificación de instancia (`bench --site <sitio> execute sgc.verificacion.run`).

### Procesos
- Mapa de procesos en cinco niveles: macroproceso, proceso, subproceso, procedimiento y tarea.
- Ficha de caracterización por proceso (entradas, salidas, interacciones, riesgos, indicadores),
  con historial de cambios e impresión en PDF con la identidad de la institución.
- Procedimientos con su diagrama BPMN, que se edita en el propio Desk.

### Documentos
- Control documental con elaboración, revisión, observaciones selladas, aprobación y publicación.
- Carpetas documentales en árbol, documentos relacionados y documentación externa por enlace.
- «Solo consulta en pantalla»: quien no puede editar un documento lo lee pero no lo descarga, y
  cada consulta queda registrada.
- Tarea de revisión 15 días antes del vencimiento, revisión sin cambios y lista maestra.
- Al publicar, aviso al dueño del proceso y a quien se indique.

### Indicadores
- Ficha de indicador, mediciones por periodo, semáforo y alertas.
- Análisis por periodo, obligatorio si la ficha lo exige.
- Participación de las áreas con pesos.
- Carga de mediciones desde sistemas externos por API, con lotes y reglas de validación.
- Informes por familia y cuadros de mando por área.

### Acreditación y licenciamiento
- Marcos normativos declarables por instancia (`sgc_marcos` en site_config), con su escala y sus
  reglas de vigencia.
- Autoevaluación con valoración por criterio y estándar, trazabilidad a evidencias e informe.
- Cumplimiento de condiciones básicas de calidad con su informe.
- Licenciamiento y acreditación separados: un marco no puede usarse en el flujo del otro.
- Obligaciones con entes externos y sus entregas.

### Mejora continua
- No conformidades con análisis de causas por metodología y causa raíz obligatoria.
- Planes y acciones de mejora con tarea asignada al responsable y difusión del plan aprobado.
- Salidas no conformes (ISO 9001 §8.7), con concesión que no autoriza quien la detectó.
- Cualquier colaborador puede reportar un evento de riesgo; quien reporta no decide.

### Auditoría
- Programa anual de auditoría imprimible y plan de actividades por auditoría.
- Listas de verificación reutilizables y generación de hallazgos sin duplicar.
- Informe de auditoría con aprobación (ISO 19011 §6.5): no aprueba quien lo emitió, y sin informe
  aprobado no se cierra ni el hallazgo ni la auditoría.

### Riesgos
- Matriz de riesgos con evaluación, tratamiento y enlace a procesos y marcos.

### Dirección y partes interesadas
- Política y objetivos de calidad, comités, reuniones y acuerdos.
- Revisión por la dirección con sus entradas y salidas.
- Grupos de interés, instrumentos de consulta y sus resultados.

### Correo y comunicación
- Avisos por correo y en la campana del Desk en cada transición real de estado.
- Modo de ensayo y lista blanca: una instancia nueva nace sin escribir a nadie.
- Envío a demanda de documentos y fichas publicados, también a destinatarios externos.
- Comunicados a roles para novedades y mantenimientos programados, con 24 h de antelación.

### Acceso y seguridad
- Matriz de permisos por rol aplicada y reconciliada en cada migración.
- Inicio de sesión institucional (OIDC) declarado en site_config.
- Contraseñas con longitud y clases de caracteres mínimas.
- Quien ejecuta un control lo sella el sistema, no el formulario.

### Administración de la instancia
- Alta de una institución con un solo comando y un perfil: identidad, marcos, estructura y SSO.
- Importador de la estructura institucional desde CSV o Excel, que carga todo o nada.
- Verificación de instancia: dice qué falta para estar operable y quién no puede entrar.
- Estado de la instancia para soporte (`/api/method/sgc.estado.instancia`, solo System Manager):
  versión, último migrate y si quedó uno pendiente, scheduler, correo y SSO. No devuelve datos
  de negocio ni de personas.
- Aviso a los administradores si las tareas programadas dejan de correr.
- «Ayuda → Reportar un problema» hacia el helpdesk de la institución.
- Identidad institucional (nombre, logo, membrete) en site_config, fuera del código.

### Publicación y actualización
- Imagen publicada por el CI para cada versión (`ghcr.io/sciback/sgc-frappe:<versión>`, ARM64),
  construida desde cero y con su procedencia (versión, commit, Frappe) en las etiquetas. Antes
  de publicarse, pasa la suite completa y una prueba de humo sobre un sitio nuevo.
- Actualización de una instancia con un solo comando (`deploy/actualizar.sh`): exige el aviso
  previo a los usuarios, respalda, pone el sitio en mantenimiento, migra y se comprueba sola. Si
  la comprobación no pasa, el sitio se queda en mantenimiento y el script dice cómo volver atrás.
- Página de mantenimiento mientras se recrean los servicios, en lugar de un error de conexión.

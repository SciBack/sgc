---
title: Autoevaluación de acreditación
description: Flujo end-to-end desde la carga del marco normativo hasta la vigencia de acreditación oficial.
---

Este es el flujo central del sistema: llevar un programa académico desde la carga del
marco normativo hasta la vigencia de acreditación oficial.

## El principio: el motor propone, el humano confirma

En cada paso hay dos campos: uno que **calcula el sistema** (siempre de solo lectura,
nombrado `_propuesto`) y uno **oficial** que solo un humano autorizado puede fijar. El
motor (`scoring.py`) nunca escribe el campo oficial.

## Paso 1 — Valorar los criterios

Al pulsar *Iniciar evaluacion*, el sistema crea **una Valoracion Criterio Pendiente por
cada criterio valorable del marco** (53 en CONEAU 2025). No hay que crearlas a mano. Cada una
muestra **qué exige el criterio** y admite un **responsable**: quien lo prepara, que recibe la
tarea en sus pendientes hasta que el criterio queda valorado. Un criterio no puede valorarse dos
veces en la misma autoevaluación, y la autoevaluación lista sus valoraciones en su pestaña **Resumen**, con cuántos criterios
llevan valorados y cuántos no cumplen.

![Una autoevaluación planificada](captura:acreditacion-autoevaluacion)

Para cada criterio, el comité registra en su **Valoracion Criterio** el juicio (`cumple`):

- `Cumple`
- `Cumple parcial`
- `No cumple`
- `No aplica` (queda revisado, pero no cuenta para el avance: con algún criterio en «No aplica» el avance no llega al 100 %)

Cada vez que se guarda una Valoracion Criterio, el sistema recalcula automáticamente
el `nivel_propuesto` del estándar al que pertenece ese criterio y el **% de avance** de la
autoevaluación (criterios con juicio de cumplimiento sobre el total del modelo).

La lista de valoraciones muestra la columna **Autoevaluación**: como se abre desde la pestaña
**Resumen** y no está en el menú, esa columna dice de cuál son y lleva de vuelta a ella.

### Si el modelo trae evidencias esperadas: se valora evidencia por evidencia

Cuando los criterios del modelo tienen cargadas sus **evidencias esperadas** (en el criterio, tabla
*Evidencias esperadas*), cada valoración de criterio las trae como filas y el juicio deja de ser manual. Se llenan todas en una
sola pantalla, [Evidencias por estándar](../evidencias-por-estandar/):

1. En cada evidencia se pone su **% de avance** y, si los tiene, sus **archivos o enlaces** (que quedan en la
   trazabilidad del criterio), el responsable, el plazo, la brecha observada y la acción de mejora propuesta.
2. El sistema la valora: **≥ 75 %** Logrado, **más de 25 %** En proceso, el resto No logrado (umbrales de
   cada institución). «No aplica» se marca aparte y no cuenta.
3. Una evidencia sin avance, sin «no aplica» y sin brecha escrita está **Pendiente**. Para registrar un 0 %,
   escriba la brecha: es lo que explica por qué no hay nada.
4. Con todas las evidencias valoradas, el criterio pasa solo a **Cumple** (promedio ≥ 75 %), **Cumple
   parcial** (más de 25 %) o **No cumple**; si ninguna aplica, a No aplica. Desde ahí todo sigue igual: nivel
   del estándar, vigencia e informe.
5. El **avance** de la autoevaluación es entonces el promedio del % de todas sus evidencias (una pendiente
   cuenta 0).

## Ver el avance: el tablero de acreditación

El **Tablero de acreditación** se abre desde el menú del área (en otra pestaña) o desde el atajo de su
portada. Su título dice de qué ente y modelo es (por ejemplo, SINEACE). La portada del área muestra además el
**ranking de programas por fase**, para ver qué programas están listos sin abrir el tablero. Dentro de una autoevaluación ya iniciada, el botón **Ver en el tablero** abre directamente la de esa
autoevaluación.

- Arriba, cuántos estándares y criterios tiene el modelo, cuántas autoevaluaciones están en curso y
  cuántas ya pueden pedir la evaluación externa.
- Un **velocímetro** con el avance (rojo, ámbar, verde) y cuántos puntos faltan para la evaluación
  externa.
- La **valoración diagnóstica de criterios**: cuántos están logrados, en proceso, no logrados y, aparte,
  sin valorar (aún nadie los ha revisado).
- El **avance por programa** (de mayor a menor), coloreado por la **fase** de cada programa en el ciclo de
  acreditación, con dos líneas:
  - **rojo, cerrando brechas:** por debajo del 50 %;
  - **ámbar, brecha básica superada:** desde el 50 %, el programa pasa a la siguiente fase;
  - **verde, lista para presentarse:** **todos** sus estándares llegan al 75 %. El promedio no basta: el ente
    rechaza al programa que falla un estándar.
- El **avance del estándar**, de mayor a menor con su semáforo.
- La tabla de **criterios** (E1-C1…) con cuántos programas tienen cada uno en cada estado; con un programa
  elegido, cómo está cada criterio en él.
- Un **mapa de calor** programa × estándar: de un vistazo, qué estándar frena a cada programa.
- Al elegir un programa, su **evolución por las vueltas del ciclo**: una línea con su avance en cada
  autoevaluación iniciada (un punto por periodo, del color de su fase, con las líneas del 50 % y el 75 %). Con
  una sola autoevaluación el tablero lo dice; la línea aparece cuando empieza la siguiente vuelta.
- Filtros por **periodo** (el primero; por defecto «Todos»), sede, facultad, estándar y programa de estudio.
  Con un periodo elegido, las cifras y los gráficos cuentan solo las autoevaluaciones de ese semestre.
  **Al pulsar un programa** el velocímetro y los gráficos se
  enfocan en él; **al pulsar un estándar** se filtra por él; **al pulsar una celda** del mapa se abre esa
  autoevaluación, con su velocímetro y sus criterios por estándar. **Abrir para trabajar** lleva a la
  autoevaluación en el SGC.

### El responsable de calidad de cada programa y sede

Cada programa, en cada sede, tiene un **responsable de calidad**: es quien sube las evidencias y valora los
criterios. En el SGC es el **presidente** del **Comité** de tipo «Autoevaluación de programa» de ese programa y
sede (el comité de calidad que pide SINEACE, con su resolución en «Documento controlado»). Un programa tiene un
solo comité de autoevaluación activo, y el dato vale para todas las vueltas del ciclo.

- **Dar el acceso:** en el comité, elija al presidente y guarde. Esa persona recibe el rol «Miembro de Comité de
  Calidad» y ve solo su programa. Si aún no tiene cuenta, el botón **Nuevo responsable de calidad** la crea con su
  correo institucional personal (con él entra al SGC; no se usan correos de cargo).
- **Cambiar de responsable:** ponga a la persona nueva como presidente y guarde. La anterior pierde el acceso en ese
  momento. Si ya sabe hasta cuándo responde (fin de semestre), llene **Responsable hasta**: al día siguiente pierde
  el acceso sola. Desactivar el comité también lo retira.
- Quien ya tiene un perfil de la DPGC o de lectura no queda limitado a un programa por ser presidente.
- En el tablero, la vista de una autoevaluación muestra su responsable de calidad (o «Sin responsable de calidad
  asignado»).
- **Cada lunes**, el SGC escribe al responsable si algún estándar de su autoevaluación en curso o en revisión
  sigue por debajo de la brecha básica (50 %), con el avance y un enlace al tablero. El correo sigue el modo y la
  lista blanca de la instancia, y llega a la dirección que la persona eligió en sus preferencias.

Una autoevaluación es **Formal** (la que se presenta ante el ente) o **Diagnóstica** (el trabajo previo de cada
vuelta del ciclo: diagnóstico y cierre de brechas, hasta llegar al umbral). El tipo se elige en la autoevaluación;
el informe filtra por tipo y por periodo.

Los informes del Desk **Avance de autoevaluaciones** y **Avance por estándar**, con las mismas cifras en tabla,
siguen disponibles en el buscador; desde la vista de una autoevaluación, **Informe en el Desk** abre el suyo.

## Paso 2 — El motor propone el nivel del estándar

Regla (por estándar, sobre sus criterios hijos):

| Condición | `nivel_propuesto` |
|---|---|
| Algún criterio sin valorar | *(vacío — incompleto)* |
| Algún criterio `No cumple` | **NL** — No Logrado |
| Algún criterio `Cumple parcial` (y ninguno `No cumple`) | **L** — Logrado |
| Todos los criterios `Cumple` | **LP** — Logrado Plenamente (propuesto) |

:::note[LP no es mecánico]
Aunque todos los criterios cumplan, confirmar LP exige que el comité revise la
evolución de los indicadores asociados (±3%, 4 semestres) antes de aceptar la
propuesta — no basta con el cálculo automático.
:::

## Paso 3 — El comité confirma el nivel oficial

Con la autoevaluación **Consolidada**, quien la cierra (DPGC o el Responsable de Calidad de Programa) pulsa
**Confirmar niveles** en la autoevaluación. Se abre una tabla con cada estándar:

- **Propone el sistema:** el nivel que sale de sus criterios (Paso 2).
- **Nivel:** viene con lo propuesto. Puede aceptarlo o cambiarlo a NL, L o LP.
- **Comentario:** obligatorio si cambia lo propuesto; queda como justificación del nivel, con quién lo confirmó.

Al pulsar **Confirmar** se guardan todos a la vez (si uno falla, no se guarda ninguno). Con los estándares
confirmados ya se puede **cerrar**: Acciones → Cerrar. Volver a abrir el diálogo muestra lo confirmado y
permite corregirlo mientras la autoevaluación no esté cerrada.

Por API: `sgc.confirmacion.confirmar_nivel(autoevaluacion, estandar, nivel_sigla, comentario)` confirma uno y
`confirmar_todos_propuestos(autoevaluacion)` acepta en bloque todas las propuestas.

## Paso 4 — Cerrar la autoevaluación: promover la vigencia oficial

Una vez confirmados **todos los estándares del marco**, `finalizar_vigencia(autoevaluacion)`:

1. Verifica que estén todos confirmados (si faltan, devuelve cuántos y no toca nada).
   El total sale del marco cargado, no de una constante: son 10 en el Modelo de
   Acreditación para Programas de Estudios y 9 en el Institucional.
2. Recalcula la vigencia sobre los niveles **confirmados** (no los propuestos), según la
   Tabla 9 del modelo:

   | Condición | Vigencia |
   |---|---|
   | Algún estándar en NL | En proceso de acreditación |
   | Resto (todos L, o combinación L/LP) | Acreditado 3 años |
   | Todos los estándares en LP | Acreditado 6 años |
   | Todos en LP **y** puntaje suficiente de la Tabla 10 | Acreditado 8 años |

3. Escribe el resultado oficial en `Autoevaluacion.resultado_vigencia`.

:::caution[El tramo de 8 años no lo produce el sistema]
La Tabla 9 pide, para 8 años, todos los estándares en LP **más** el puntaje de la
Tabla 10 (criterios de excelencia): **16 puntos en el modelo de programas y 20 en el
institucional**. Hoy nadie calcula `Autoevaluacion.puntaje_excelencia` y los criterios
de la Tabla 10 no están cargados como elementos del marco, así que el techo real del
motor son **6 años**. La opción existe en el campo oficial porque la norma la
contempla, no porque el motor la proponga.
:::

## Paso 5 — Generar el informe

`informe.generar_pdf(autoevaluacion)` consolida la autoevaluación completa (niveles
confirmados, criterios, evidencias vinculadas vía Trazabilidad) y genera el PDF de
acreditación con el Print Format oficial, usando el motor Chrome de Frappe.

**Al cerrar, el sistema guarda solo el informe** como adjunto de la autoevaluación
(«Informe-Autoevaluacion-<código>-cierre.pdf», en Adjuntos, a la derecha del formulario). Tarda unos segundos
porque se genera en segundo plano. Desde el cierre, los adjuntos de la autoevaluación **no se pueden borrar ni
cambiar**: el expediente queda tal como se cerró.

## Ver evidencias mientras se valora

Al abrir el documento de valoración de un criterio en el Desk, el comité consulta las evidencias
vinculadas mediante `Trazabilidad` y los enlaces del documento — ver [Evidencias y
trazabilidad](../evidencias-trazabilidad/).

## Si un criterio no cumple: generar un hallazgo

Cuando `Valoracion Criterio.cumple` es `No cumple` o `Cumple parcial`, ese juicio
puede escalar a la cadena de mejora continua — ver
[No conformidades y mejora](../../mejora-continua/).

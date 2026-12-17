---
title: Manual del módulo de Procesos
description: Entrar al sistema, recorrer el mapa de procesos, y crear, editar y publicar procesos, procedimientos, diagramas BPMN y fichas de caracterización.
sidebar:
  order: 1
---

Este manual es para quien mantiene los procesos de la institución: la dirección de calidad y los
dueños de proceso. Sigue el orden en que se trabaja: entrar, ubicarse en el mapa, completar cada
proceso y publicarlo.

:::tip[La regla de oro]
El sistema es **la fuente única** de los procesos. Lo que se publica aquí es lo que ve el portal
público de procesos: ya no hay que pedirle a nadie que lo copie a otra web.
:::

## 1. Entrar

1. Abra el navegador **con su correo institucional personal ya abierto**, no el de cargo. Si en ese
   navegador usa otra cuenta, abra una ventana de incógnito o un perfil distinto.
2. Vaya a la dirección del sistema y pulse **el botón de inicio de sesión institucional**: es la
   única forma de entrar, no hay usuario ni contraseña propios del sistema. Si su cuenta ya está
   abierta, entra directo; si no, le pedirá el usuario y la contraseña de su correo.
3. Si no recuerda la contraseña de su correo, la recupera la mesa de ayuda, no el sistema de
   calidad.

Al entrar ve **Inicio**: lo que le toca a usted (tareas, decisiones pendientes, borradores) y, a la
izquierda, el menú del área en la que está.

## 2. El área de Procesos

**Cómo entrar:** en el menú de la izquierda de **Inicio**, bajo **Módulos**, pulse **Procesos**.
Desde otra área: en la **columna de iconos** de la izquierda, pulse el icono de **Procesos** (al pasar el
ratón sale su nombre).

![Menú «Módulos» con Procesos resaltado](captura:navegacion-procesos)

Se abre la portada del área, y el menú de la izquierda muestra sus entradas:

![Portada del área de Procesos](captura:procesos-portada)

| Entrada | Qué es |
|---|---|
| **Portada del área** | Lo que le toca: los procesos a su cargo, los que no tienen responsable, los procedimientos y las fichas en revisión |
| **Mapa de procesos** | Todo el área en un solo sitio: los procesos, sus procedimientos y sus fichas |
| **Cobertura de requisitos** | Qué proceso responde por cada requisito de un marco (SUNEDU, SINEACE…) y cuáles quedan sin proceso |

### El mapa de procesos: todo desde un solo sitio

**Mapa de procesos** abre un árbol con todos los niveles: macroproceso → proceso → subproceso →
procedimiento → tareas de su diagrama. A la derecha de cada proceso se ve lo que hace falta para
trabajarlo: su **estado**, su **responsable** (*Sin responsable* en rojo si falta), su **ficha** y
en qué estado está, y cuántos **procedimientos** tiene.

Al pulsar un nodo, sus acciones aparecen arriba, en la cabecera, con su nombre:

| En un… | Acciones |
|---|---|
| Proceso | **Abrir**, **Ficha de caracterización** (la abre o, si no tiene, la crea ya enlazada), **Nuevo subproceso**, **Nuevo procedimiento** |
| Procedimiento | **Abrir**, **Editar diagrama** |

También hay atajos en la propia fila: al pasar el ratón salen botones con icono para abrirlo, su
ficha o su diagrama, y el **⋯** (o el clic derecho sobre la fila) ofrece las de crear. Solo salen
las acciones que su perfil puede hacer. El cuadro aprobado del mapa se abre desde el menú **⋯ →
Mapa institucional** del árbol, y sus versiones desde **⋯ → Versiones del mapa institucional** (ver
[Mapa institucional](./mapa-institucional/)).

Si prefiere una tabla, el selector de vistas (arriba a la derecha) cambia a **Lista**. Allí el
color de cada fila dice el estado del proceso, y la lista se puede agrupar por nivel.

![El mapa de procesos en vista de árbol](captura:procesos-arbol)

## 3. Un proceso

Al abrir un proceso ve:

![Un proceso con sus conexiones a fichas, procedimientos, documentos e indicadores](captura:procesos-proceso)

- **Código y denominación.** Salen del mapa oficial de la institución: no se inventan.
- **Nivel BPM** (macroproceso, proceso o subproceso), **Nivel** (estratégico, clave o soporte) y
  **Proceso padre**.
- **Propietario (área)** y **Responsable (dueño de proceso)**. Rellene el responsable: sin él, los
  avisos del proceso no llegan a nadie.
- **Estado**: *Borrador*, *Vigente* u *Obsoleto*. Solo los vigentes salen en el portal público.
- **Resumen**, en su propia pestaña: arriba las cifras del proceso (responsable, ficha,
  procedimientos, documentos publicados, no conformidades abiertas, riesgos) y debajo todo lo que
  cuelga de él: su ficha, procedimientos, documentos, indicadores, riesgos, no conformidades,
  auditorías, evidencias y las interacciones con otros procesos, cada grupo con su contador y un
  **+** para crear uno nuevo ya enlazado.
- El botón **Ficha de caracterización**, arriba, abre la ficha del proceso. Si todavía no tiene, está
  en **Crear ▾** y nace ya enlazada.

### Los requisitos que atiende

La pestaña **Requisitos** del proceso dice a qué requisitos de SUNEDU, SINEACE u otro marco responde.
En cada fila:

- **Requisito**: el indicador, criterio o pantalla del marco. El marco se rellena solo.
- **Papel del proceso**: *Principal* si el proceso responde por ese requisito; *Apoyo* si aporta, pero
  responde otro.
- **Observación**, si hace falta explicar el vínculo.

Un requisito se anota una sola vez por proceso. Lo editan quienes editan el proceso.

Para verlo al revés, abra **Cobertura de requisitos** en el menú del área y elija un marco: una fila por
requisito, con el proceso que responde, los de apoyo y su estado.

| Estado | Qué significa |
|---|---|
| Con proceso | Al menos un proceso responde por el requisito. |
| Solo apoyo | Hay procesos que aportan, pero ninguno responde. |
| Sin proceso | Ningún proceso lo tiene anotado: es un hueco del mapa. |

La columna **Responde, pero no está vigente** avisa cuando el proceso que responde sigue en borrador.
Filtre por **Estado** para ver solo los huecos, o por **Proceso** para ver todo lo que atiende uno.

### Crear, editar y retirar

- **Crear** un proceso nuevo: **Mapa de procesos → + Agregar**. Lo hace la dirección de calidad.
  Indique el proceso padre para que cuelgue en el lugar correcto del árbol.
- **Editar**: abra el proceso, cambie lo necesario y pulse **Guardar** (o Ctrl+S). Pueden editar la
  dirección de calidad, su analista y el dueño del proceso.
- **No se borra.** Un proceso que deja de existir pasa a **Obsoleto**. Así su historia, sus
  procedimientos y sus evidencias siguen consultables. Para moverlo de sitio o cambiarle el código,
  vea [Autogestión](../configuracion/autogestion/).

## 4. Procedimientos

Un procedimiento es la secuencia de tareas de un proceso. Lo elabora el dueño del proceso y lo
aprueba la dirección de calidad.

![Un procedimiento publicado con su diagrama de flujo](captura:procesos-procedimiento)

**Crear:** en el **Mapa de procesos**, pulse el proceso y luego **Nuevo procedimiento** en la cabecera (o, desde
el proceso abierto, **Crear ▾ → Procedimiento**). El procedimiento nace enlazado a su proceso: indique
el código según la codificación de la institución y el título. Adjunte el documento si existe.

**El diagrama (BPMN):**

1. Adjunte el archivo `.bpmn` del procedimiento (el editor necesita uno adjunto para abrirse) y
   pulse **Editar BPMN**.
2. En el editor puede mover, añadir y renombrar cajas y flechas. Use **Importar .bpmn** para traer
   un diagrama hecho en otra herramienta y **Descargar .bpmn** para llevárselo.
3. Pulse **Guardar**. Si sale sin guardar, el editor le avisa. El diagrama se ve dibujado dentro de
   la ficha del procedimiento.

**El flujo de aprobación:**

| Estado | Quién actúa | Botón |
|---|---|---|
| Borrador | Dueño de proceso | *Enviar a revision* |
| En revisión | Dirección de calidad | *Aprobar* o *Devolver a borrador* |
| Aprobado | Dirección de calidad | *Publicar* o *Devolver a borrador* |
| Publicado | Dueño o dirección de calidad | *Nueva version*, para actualizarlo |
| Publicado | Dirección de calidad | *Derogar*, si deja de aplicarse |

Quien redactó el procedimiento no lo aprueba: el sistema lo impide aunque tenga los dos roles. Un
procedimiento publicado no se edita encima. Para cambiarlo se pulsa *Nueva version*, que lo
devuelve a borrador con la versión siguiente.

**La ficha del procedimiento (registros e indicadores):** en el procedimiento se listan los
**registros** que debe producir (código, nombre, responsable, nivel de aplicación —programa, sede o
institucional—, si exige evidencia y si es sensible) y sus **indicadores** con la meta, su nivel de aplicación y
cómo se calcula: **valor directo** o **Porcentaje (V1/V2)**, con lo que cuenta cada variable. Con esa ficha se
genera la lista de verificación de una auditoría ([manual de Auditoría](../auditoria/)). Una versión ya
usada en una auditoría no cambia de contenido: *Nueva version* abre la siguiente (1, 2, 3…) y lo
auditado conserva la suya.

## 5. La ficha de caracterización

Hay una ficha por proceso. Recoge lo que la norma ISO 9001 (§4.4.1) pide de un proceso.

![Una ficha de caracterización en borrador](captura:procesos-ficha)

1. **Crear:** en el **Mapa de procesos**, pulse el proceso y luego **Ficha de caracterización** en la cabecera. Si el proceso ya
   tiene ficha, la abre; si no, la crea ya enlazada. Desde el proceso abierto, el botón **Ficha de
   caracterización** hace lo mismo.
2. **Lo que se completa solo:** al guardar, la ficha trae lo que el sistema ya sabe del proceso:
   sus **procedimientos**, **documentos**, **riesgos** y **subprocesos**. No hay que teclearlos.
3. **Lo que se completa a mano:** objetivo, alcance, requisitos aplicables, recursos, entradas,
   salidas, indicadores y registros.
4. **Enviar a revisión.** Si falta algo, el sistema no la deja pasar y dice qué falta. Por ejemplo:
   «le falta: responsable del proceso, indicadores».
5. **El mismo flujo que el procedimiento:** el dueño la envía, la dirección de calidad la aprueba y
   la publica. El sistema **sella** quién la elaboró, quién la aprobó y la fecha de emisión; no se
   escriben a mano.

Con la ficha publicada puede imprimirla en PDF con el formato institucional (menú **Imprimir**) o
enviarla por correo.

## 6. La bitácora: qué cambió y quién lo hizo

Al pie de cada proceso, procedimiento y ficha está su **actividad**: cada cambio, con el valor
anterior, el nuevo, quién lo hizo y cuándo. También quedan los comentarios y cada cambio de estado
(enviado a revisión, aprobado, publicado). No hace falta llevar un registro aparte: el sistema
guarda el historial completo.

## 7. El portal público

El portal público de procesos se alimenta solo. Muestra:

- los procesos **Vigentes**;
- los procedimientos y fichas **Publicados**.

Lo que está en borrador o en revisión no sale. Para que algo aparezca en el portal, basta con
llevarlo hasta *Publicado* (o *Vigente*, en el caso del proceso).

## Quién puede qué

| Acción | Dirección de calidad | Analista de calidad | Dueño de proceso |
|---|---|---|---|
| Crear un proceso | Sí | — | — |
| Editar un proceso | Sí | Sí | Sí |
| Crear procedimiento o ficha | — | — | Sí |
| Enviar a revisión | — | — | Sí |
| Aprobar, publicar, derogar | Sí | — | — |
| Abrir una nueva versión | Sí | — | Sí |
| Borrar | Nadie: se pasa a *Obsoleto* o se deroga | | |

Los demás roles ven el mapa en modo consulta.

---
title: Informe de auditoría
description: Prueba funcional de la revisión, aprobación y distribución del informe de auditoría (ISO 19011 §6.5).
---

## Quién puede ejecutarlo

El **Auditor Interno** redacta el informe y lo envía a revisión. La **DPGC** lo revisa, lo aprueba o lo devuelve, y lo distribuye.

## Precondiciones

Una auditoría con su equipo auditor y sus hallazgos. Usa cuentas separadas: quien emite y quien aprueba deben ser personas distintas, y quien aprueba no puede estar en el equipo auditor.

## Pasos y resultados esperados

1. Crea el informe de la auditoría y redacta el resumen ejecutivo o las conclusiones. Resultado esperado: queda en **Borrador**, con código `IAU-AAAA-NNNN` y los contadores calculados solos: NC mayores y menores, observaciones, oportunidades de mejora y **acciones de mejora** (las de las no conformidades que salieron de esta auditoría).
2. Como **Auditor Interno**, ejecuta **Enviar a revision**. Resultado esperado: queda en **En revision** y el sistema sella **Emitido por** y la fecha.
3. Como **DPGC** ajena al equipo auditor, ejecuta **Aprobar**. Resultado esperado: queda en **Aprobado** y el sistema sella **Aprobado por** y la fecha. A partir de aquí el contenido y los contadores ya no cambian.
4. Indica los **Destinatarios** y ejecuta **Distribuir**. Resultado esperado: queda en **Distribuido**, con **Distribuido por** y la fecha.

## Informe directo

Con `sgc_auditoria_aprobacion_informe: 0` en `site_config` (1 o ausente: con aprobación, lo de arriba).

1. Como **DPGC** ajena al equipo, en **Verificación y cierre**, ejecuta **Cerrar** sobre una auditoría finalizada y marca los cinco puntos. Resultado esperado: el informe se genera con texto y queda en **Por confirmar**; la auditoría, en **Informe emitido**; **Auditor que confirma** es el líder del equipo, que recibe el aviso.
2. Como ese **Auditor Interno**, ejecuta **Confirmar**. Resultado esperado: informe **Aprobado** con **Confirmado por** y su fecha, **Aprobado por** vacío, y auditoría **Cerrada**.
3. Repite el paso 1 y, como auditor, ejecuta **Observar** con su texto. Resultado esperado: vuelve a **Borrador** con la observación, y la DPGC lo reenvía con **Enviar al auditor**.
4. Repite el paso 1 y, como **DPGC**, ejecuta **Hacer oficial** con un motivo. Resultado esperado: **Aprobado**, sin confirmación, y el motivo en el PDF.
5. Como **DPGC** que además hizo la auditoría, ejecuta **Cerrar**. Resultado esperado: informe **Aprobado** y auditoría **Cerrada** en el acto; el historial dice que se cerró sin verificación.

Casos negativos: confirmar u observar alguien ajeno al equipo; observar sin texto; hacer oficial sin motivo; cambiar las conclusiones mientras espera la confirmación; hacer oficial desde **Borrador** una auditoría que hizo otra persona; y, con el ajuste en 1, cualquiera de las acciones nuevas.

## Estados por los que pasa

**Borrador** → **En revision** → **Aprobado** → **Distribuido**, con la devolución **En revision** → **Borrador**.

| Desde | Acción | Hacia | Rol |
|---|---|---|---|
| Borrador | Enviar a revision | En revision | Auditor Interno |
| En revision | Aprobar | Aprobado | DPGC |
| En revision | Devolver a borrador | Borrador | DPGC |
| Aprobado | Distribuir | Distribuido | DPGC |
| Borrador | Enviar al auditor (directo) | Por confirmar | DPGC |
| Borrador | Hacer oficial (directo) | Aprobado | DPGC, si hizo la auditoría |
| Por confirmar | Confirmar | Aprobado | Auditor Interno del equipo |
| Por confirmar | Observar | Borrador | Auditor Interno del equipo |
| Por confirmar | Hacer oficial | Aprobado | DPGC, con motivo |

## Permisos

El actor necesita DocPerm sobre el DocType y el rol exacto de la transición. **Aprobar** no admite autoaprobación.

## Restricciones

- **No aprueba** quien emitió el informe, quien lo creó ni nadie del equipo auditor de esa auditoría.
- **Lo aprobado es lo que se distribuye:** resumen, conclusiones, adjunto y contadores quedan congelados.
- **Un hallazgo de auditoría no se cierra hasta que el informe de su auditoría está aprobado**, y la auditoría tampoco se cierra sin él. Escalar un hallazgo a no conformidad sí se puede antes.

## Casos negativos

- Enviar a revisión un informe sin resumen ni conclusiones: debe rechazarse.
- Devolver a borrador sin observaciones: debe rechazarse.
- Aprobar con la cuenta que lo emitió, que lo creó o que está en el equipo auditor: debe rechazarse.
- Modificar las conclusiones de un informe aprobado: debe rechazarse.
- Distribuir sin destinatarios: debe rechazarse.
- Cerrar un hallazgo, o la auditoría, con el informe sin aprobar: debe rechazarse.

## Evidencia que debe capturarse

Captura del estado anterior, acción ejecutada, estado final e historial; URL e identificador ficticio; rol utilizado; mensaje de cada caso negativo. Oculta cookies y datos personales.

## Relación con otros módulos

Auditoría (el informe consolida sus hallazgos y su cierre lo exige aprobado), hallazgos de auditoría (se levantan tras la aprobación) y revisión por la dirección (**Presentado en**).

## Fuente en código

`sgc/sgc_auditoria/doctype/informe_auditoria/` (controlador) y el workflow «Informe Auditoria SGC» en `sgc/fixtures/workflow.json`.

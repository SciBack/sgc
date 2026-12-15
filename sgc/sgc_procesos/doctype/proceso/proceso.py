# Copyright (c) 2026, SciBack and contributors
# For license information, please see license.txt

import frappe
from frappe.utils.nestedset import NestedSet

# Jerarquía BPM de 5 niveles del SGC (docs/decisiones/modelado-procesos-bpm.md):
#   N0 Macroproceso · N1 Proceso · N2 Subproceso · N3 Procedimiento · N4 Tarea.
# El DocType Proceso (NestedSet) cubre N0/N1/N2 en el mismo árbol; N3 y N4 son
# otros artefactos (DocType Procedimiento y las cajas de los BPMN).
#
# `nivel_bpm` se DERIVA del árbol y no se edita a mano (read_only). Regla:
#   - profundidad 0 (raíz)  + is_group  -> Macroproceso  (p. ej. S04)
#   - profundidad 0 (raíz)  sin is_group -> Proceso       (raíz canónica genérica)
#   - profundidad 1                      -> Proceso       (p. ej. S04.01, S04.02)
#   - profundidad >= 2                   -> Subproceso    (p. ej. S04.04 bajo S04.01)
# La profundidad se cuenta caminando `parent_proceso` hacia arriba (no lft/rgt),
# porque en `validate` de un doc nuevo el NestedSet aún no ha calculado lft/rgt
# (frappe/utils/nestedset.py: se fijan en after_insert/on_update).


def derivar_nivel_bpm(parent_proceso, is_group):
    """Devuelve el nivel BPM (Macroproceso/Proceso/Subproceso) según el árbol.

    Idempotente y sin efectos secundarios: solo lee `parent_proceso` hacia arriba.
    """
    profundidad = 0
    padre = parent_proceso
    vistos = set()
    while padre:
        if padre in vistos:  # ciclo defensivo: no colgarse
            break
        vistos.add(padre)
        profundidad += 1
        padre = frappe.db.get_value("Proceso", padre, "parent_proceso")

    if profundidad == 0:
        return "Macroproceso" if is_group else "Proceso"
    if profundidad == 1:
        return "Proceso"
    return "Subproceso"


def asegurar_macroproceso_raiz(name, denominacion, categoria):
    """Clasifica una raíz existente como macroproceso si coincide exactamente."""
    return _guardar_clasificacion_raiz(name, denominacion, categoria, is_group=1)


def restaurar_clasificacion_raiz(name, denominacion, categoria, is_group):
    """Restaura ``is_group`` de una raíz existente validada contra el snapshot."""
    try:
        is_group = int(is_group)
    except (TypeError, ValueError):
        frappe.throw("La clasificación a restaurar debe ser 0 o 1")
    if is_group not in (0, 1):
        frappe.throw("La clasificación a restaurar debe ser 0 o 1")

    return _guardar_clasificacion_raiz(name, denominacion, categoria, is_group)


def _guardar_clasificacion_raiz(name, denominacion, categoria, is_group):
    doc = frappe.get_doc("Proceso", name)
    if doc.parent_proceso:
        frappe.throw(f"El proceso {name} no es una raíz")
    if doc.proceso != denominacion:
        frappe.throw(f"La denominación registrada de {name} no coincide")
    if doc.nivel != categoria:
        frappe.throw(f"La categoría registrada de {name} no coincide")

    nivel_esperado = "Macroproceso" if is_group else "Proceso"
    changed = int(doc.is_group or 0) != is_group or doc.nivel_bpm != nivel_esperado
    if changed:
        doc.is_group = is_group
        doc.save(ignore_permissions=True)

    return {
        "name": doc.name,
        "changed": changed,
        "is_group": int(doc.is_group or 0),
        "nivel_bpm": doc.nivel_bpm,
    }


class Proceso(NestedSet):
    def validate(self):
        # `is_group` puede llegar como 1/0/"1"/"0"; normalizar a bool (gotcha v16:
        # db castea, pero el valor del form puede venir como str).
        es_grupo = bool(int(self.is_group or 0))
        self.nivel_bpm = derivar_nivel_bpm(self.parent_proceso, es_grupo)
        self._validar_requisitos()

    def _validar_requisitos(self):
        """Un requisito se anota una sola vez por proceso: si saliera dos veces, el informe de cobertura
        no sabría si el proceso responde por él (Principal) o solo aporta (Apoyo)."""
        vistos = set()
        for fila in self.get("requisitos") or []:
            if fila.elemento_marco in vistos:
                frappe.throw(
                    frappe._("El requisito {0} está dos veces en este proceso (fila {1}).").format(
                        frappe.bold(fila.elemento_marco), fila.idx
                    ),
                    title=frappe._("Requisito repetido"),
                )
            vistos.add(fila.elemento_marco)

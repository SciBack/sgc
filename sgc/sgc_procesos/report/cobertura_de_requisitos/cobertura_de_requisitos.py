# Copyright (c) 2026, SciBack and contributors
# For license information, please see license.txt
"""Cobertura de requisitos: ¿qué proceso del mapa atiende cada requisito de un marco normativo?

Una fila por requisito (los elementos hoja del marco elegido: indicadores de las CBC, criterios de un
modelo de acreditación, pantallas del IAC), con los procesos que lo tienen anotado en su pestaña
«Requisitos»: el que responde por él (Principal) y los que aportan (Apoyo).

Estado de cada requisito:
- «Con proceso»: al menos un proceso responde por él.
- «Solo apoyo»: hay procesos que aportan, ninguno responde.
- «Sin proceso»: ningún proceso lo tiene anotado. Es el hueco que el informe existe para enseñar.
"""

from collections import defaultdict

import frappe
from frappe import _

CON, SOLO_APOYO, SIN = "Con proceso", "Solo apoyo", "Sin proceso"
PRINCIPAL = "Principal"


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if not filters.marco_normativo:
		return COLUMNAS, [], _("Elija un marco normativo."), None, []

	elementos = frappe.get_all(
		"Elemento Marco",
		filters={"marco_normativo": filters.marco_normativo},
		fields=["name", "codigo", "denominacion", "unidad_responsable", "parent_elemento_marco",
				"is_group", "lft", "rgt"],
		order_by="lft asc",
		limit=0,
	)
	hojas = [e for e in elementos if not e.is_group]
	ejes = _ejes(elementos)
	procesos = _procesos_por_requisito([h.name for h in hojas])

	data = []
	for h in hojas:
		principales, apoyos = procesos.get(h.name, ([], []))
		estado = CON if principales else SOLO_APOYO if apoyos else SIN
		if filters.estado and estado != filters.estado:
			continue
		if filters.proceso and filters.proceso not in {p.name for p in principales + apoyos}:
			continue
		data.append({
			"elemento": h.name, "eje": _eje_de(h, ejes), "denominacion": h.denominacion,
			"unidad_responsable": h.unidad_responsable,
			"principal": _nombres(principales), "apoyo": _nombres(apoyos),
			"en_borrador": _nombres([p for p in principales if p.estado != "Vigente"]),
			"estado": estado,
		})

	return COLUMNAS, data, None, _grafico(data), _resumen(data)


COLUMNAS = [
	{"fieldname": "elemento", "label": _("Requisito"), "fieldtype": "Link", "options": "Elemento Marco", "width": 130},
	{"fieldname": "eje", "label": _("Eje"), "fieldtype": "Data", "width": 200},
	{"fieldname": "denominacion", "label": _("Enunciado"), "fieldtype": "Data", "width": 300},
	{"fieldname": "estado", "label": _("Estado"), "fieldtype": "Data", "width": 120},
	{"fieldname": "principal", "label": _("Proceso que responde"), "fieldtype": "Data", "width": 280},
	{"fieldname": "apoyo", "label": _("Procesos de apoyo"), "fieldtype": "Data", "width": 280},
	{"fieldname": "en_borrador", "label": _("Responde, pero no está vigente"), "fieldtype": "Data", "width": 220},
	{"fieldname": "unidad_responsable", "label": _("Unidad responsable"), "fieldtype": "Link", "options": "Unidad Organica", "width": 200},
]


def _nombres(procesos):
	return ", ".join(f"{p.name} · {p.proceso}" for p in procesos)


def _ejes(elementos):
	"""Los elementos del primer nivel bajo la raíz: los ejes, estándares o condiciones del marco."""
	raices = {e.name for e in elementos if not e.parent_elemento_marco}
	return [e for e in elementos if e.parent_elemento_marco in raices]


def _eje_de(elemento, ejes):
	for eje in ejes:
		if eje.lft <= elemento.lft and elemento.rgt <= eje.rgt:
			return f"{eje.codigo.rsplit('-', 1)[-1]}. {eje.denominacion}" if eje.codigo else eje.denominacion
	return ""


def _procesos_por_requisito(elementos):
	"""{requisito: (procesos que responden, procesos que aportan)}, cada uno en el orden del mapa."""
	if not elementos:
		return {}
	filas = frappe.get_all(
		"Requisito Proceso",
		filters={"parenttype": "Proceso", "parentfield": "requisitos", "elemento_marco": ["in", elementos]},
		fields=["parent", "elemento_marco", "tipo_vinculo"],
		limit=0,
	)
	if not filas:
		return {}
	procesos = {
		p.name: p
		for p in frappe.get_all("Proceso", filters={"name": ["in", list({f.parent for f in filas})]},
								fields=["name", "proceso", "estado", "lft"], limit=0)
	}
	por_requisito = defaultdict(lambda: ([], []))
	for f in sorted(filas, key=lambda f: procesos[f.parent].lft or 0):
		por_requisito[f.elemento_marco][0 if f.tipo_vinculo == PRINCIPAL else 1].append(procesos[f.parent])
	return por_requisito


def _grafico(data):
	if not data:
		return None
	por_eje = defaultdict(lambda: [0, 0])
	for f in data:
		por_eje[f["eje"]][0] += 1
		por_eje[f["eje"]][1] += 1 if f["estado"] == CON else 0
	ejes = list(por_eje)
	return {
		"data": {"labels": [e[:30] for e in ejes],
				 "datasets": [{"name": _("Con proceso que responde (%)"),
							   "values": [round(100 * por_eje[e][1] / por_eje[e][0]) for e in ejes]}]},
		"type": "bar", "colors": ["#2f6f4f"], "axisOptions": {"xIsSeries": 1},
	}


def _resumen(data):
	total = len(data)
	con = sum(1 for f in data if f["estado"] == CON)
	apoyo = sum(1 for f in data if f["estado"] == SOLO_APOYO)
	sin = sum(1 for f in data if f["estado"] == SIN)
	borrador = sum(1 for f in data if f["en_borrador"])
	return [
		{"value": total, "label": _("Requisitos"), "datatype": "Int"},
		{"value": con, "label": _("Con proceso que responde"), "datatype": "Int", "indicator": "Green" if con == total else "Blue"},
		{"value": apoyo, "label": _("Solo con apoyo"), "datatype": "Int", "indicator": "Orange" if apoyo else "Green"},
		{"value": sin, "label": _("Sin proceso"), "datatype": "Int", "indicator": "Red" if sin else "Green"},
		{"value": borrador, "label": _("Responde un proceso no vigente"), "datatype": "Int", "indicator": "Orange" if borrador else "Green"},
	]

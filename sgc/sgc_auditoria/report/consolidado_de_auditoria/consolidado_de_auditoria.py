# Copyright (c) 2026, SciBack and contributors
# For license information, please see license.txt
"""Informe compilado de auditoría interna (1.18.0, acta de la DPGC del 15-dic-2026).

Una fila por auditoría o por grupo (dependencia dueña del proceso, sede, facultad, modalidad o programa de
auditoría) con su cumplimiento en puntos —suma de puntos entre suma de posibles, nunca promedio de
porcentajes—, los indicadores en meta y los hallazgos. Lee lo mismo que el tablero (`sgc.api.v1.auditoria`),
con los permisos de quien lo abre. «Solo oficiales» deja fuera lo preliminar: cuenta solo las auditorías
cerradas o con el informe aprobado, que es lo que alimenta el informe oficial.
"""

import frappe
from frappe import _

from sgc import auditoria_puntaje as ap
from sgc.api.v1 import auditoria as api
from sgc.sgc_acreditacion.report.avance_de_autoevaluaciones.avance_de_autoevaluaciones import _programas

AGRUPAR = {
	"Auditoría": None,
	"Dependencia dueña del proceso": ("dependencia", "dependencia_nombre"),
	"Sede": ("sede", "sede_nombre"),
	"Facultad": ("facultad", "facultad_nombre"),
	"Modalidad": ("modalidad", "modalidad"),
}


def execute(filters=None):
	filters = frappe._dict(filters or {})
	filas = _filas(filters)
	agrupar = AGRUPAR.get(filters.get("agrupar_por") or "Auditoría")
	data = _por_auditoria(filas) if agrupar is None else _por_grupo(filas, *agrupar)
	return _columnas(agrupar), data, None, _grafico(data), _resumen(filas)


def _filas(filters):
	condiciones = {"estado": ["!=", api.ANULADA]}
	for campo in ("programa_auditoria", "proceso", "periodo_academico"):
		if filters.get(campo):
			condiciones[campo] = filters[campo]
	auditorias = api._auditorias(condiciones)
	programas = _programas({a.programa_sede for a in auditorias if a.programa_sede})
	filas, _puntos, _hallazgos = api._filas(auditorias, programas)
	if filters.get("solo_oficiales"):
		filas = [f for f in filas if f["oficial"]]
	return filas


def _columnas(agrupar):
	primera = (
		[{"fieldname": "auditoria", "label": _("Auditoría"), "fieldtype": "Link", "options": "Auditoria", "width": 130},
		 {"fieldname": "titulo", "label": _("Ámbito"), "fieldtype": "Data", "width": 260},
		 {"fieldname": "estado", "label": _("Estado"), "fieldtype": "Data", "width": 120},
		 {"fieldname": "oficial", "label": _("Resultado"), "fieldtype": "Data", "width": 100}]
		if agrupar is None else
		[{"fieldname": "grupo", "label": _("Grupo"), "fieldtype": "Data", "width": 280},
		 {"fieldname": "auditorias", "label": _("Auditorías"), "fieldtype": "Int", "width": 95},
		 {"fieldname": "evaluadas", "label": _("Evaluadas"), "fieldtype": "Int", "width": 95},
		 {"fieldname": "oficiales", "label": _("Oficiales"), "fieldtype": "Int", "width": 90}]
	)
	return [*primera, {"fieldname": "puntos", "label": _("Puntos"), "fieldtype": "Float", "precision": 1, "width": 85}, {"fieldname": "posibles", "label": _("Posibles"), "fieldtype": "Float", "precision": 0, "width": 85}, {"fieldname": "cumplimiento", "label": _("Cumplimiento"), "fieldtype": "Percent", "width": 115}, {"fieldname": "nivel", "label": _("Nivel"), "fieldtype": "Data", "width": 80}, {"fieldname": "indicadores", "label": _("Indicadores en meta"), "fieldtype": "Data", "width": 140}, {"fieldname": "no_conformes", "label": _("No conformes"), "fieldtype": "Int", "width": 105}, {"fieldname": "hallazgos", "label": _("Hallazgos"), "fieldtype": "Int", "width": 90}]


def _indicadores(con_dato, en_meta):
	return _("{0} de {1}").format(en_meta, con_dato) if con_dato else "—"


def _por_auditoria(filas):
	cortes = ap.umbrales()
	return [{
		"auditoria": f["auditoria"], "titulo": f["programa"], "estado": f["estado"],
		"oficial": _("Oficial") if f["oficial"] else _("Preliminar"),
		"puntos": f["puntos"], "posibles": f["posibles"], "cumplimiento": f["cumplimiento"],
		"nivel": ap.nivel(f["cumplimiento"], cortes) or "—",
		"indicadores": _indicadores(f["indicadores_con_dato"], f["indicadores_en_meta"]),
		"no_conformes": f["no_conformes"], "hallazgos": f["hallazgos"],
	} for f in filas]


def _por_grupo(filas, clave, etiqueta):
	cortes = ap.umbrales()
	grupos = {}
	for f in filas:
		g = grupos.setdefault(f.get(clave) or "", {
			"grupo": f.get(etiqueta) or f.get(clave) or _("Sin dato"), "auditorias": 0, "evaluadas": 0,
			"oficiales": 0, "puntos": 0.0, "posibles": 0.0, "no_conformes": 0, "hallazgos": 0,
			"_con_dato": 0, "_en_meta": 0})
		g["auditorias"] += 1
		g["evaluadas"] += bool(f["posibles"])
		g["oficiales"] += bool(f["oficial"])
		for k in ("puntos", "posibles", "no_conformes", "hallazgos"):
			g[k] += f[k]
		g["_con_dato"] += f["indicadores_con_dato"]
		g["_en_meta"] += f["indicadores_en_meta"]
	salida = []
	for g in grupos.values():
		g["cumplimiento"] = ap.cumplimiento(g["puntos"], g["posibles"])
		g["nivel"] = ap.nivel(g["cumplimiento"], cortes) or "—"
		g["indicadores"] = _indicadores(g.pop("_con_dato"), g.pop("_en_meta"))
		salida.append(g)
	return sorted(salida, key=lambda g: (g["cumplimiento"] is None, -(g["cumplimiento"] or 0), g["grupo"]))


def _grafico(data):
	con_dato = [d for d in data if d.get("cumplimiento") is not None]
	if not con_dato:
		return None
	return {
		"data": {
			"labels": [(d.get("grupo") or d.get("auditoria")) for d in con_dato][:30],
			"datasets": [{"name": _("Cumplimiento"), "values": [round(d["cumplimiento"], 1) for d in con_dato][:30]}],
		},
		"type": "bar",
		"barOptions": {"horizontal": 1},
		"colors": ["blue"],
	}


def _resumen(filas):
	puntos = sum(f["puntos"] for f in filas)
	posibles = sum(f["posibles"] for f in filas)
	cumplimiento = ap.cumplimiento(puntos, posibles)
	con_dato = sum(f["indicadores_con_dato"] for f in filas)
	en_meta = sum(f["indicadores_en_meta"] for f in filas)
	return [
		{"label": _("Auditorías"), "value": len(filas), "datatype": "Int"},
		{"label": _("Evaluadas"), "value": sum(1 for f in filas if f["posibles"]), "datatype": "Int"},
		{"label": _("Oficiales"), "value": sum(1 for f in filas if f["oficial"]), "datatype": "Int"},
		{"label": _("Cumplimiento"), "value": round(cumplimiento, 1) if cumplimiento is not None else "—",
		 "datatype": "Percent" if cumplimiento is not None else "Data"},
		{"label": _("Indicadores en meta"), "value": _indicadores(con_dato, en_meta), "datatype": "Data"},
	]

# Copyright (c) 2026, SciBack and contributors
# For license information, please see license.txt
"""Avance de autoevaluaciones: ¿cuánto lleva cada programa y cuál puede ir ya a la evaluación externa?

El tablero que la dirección de calidad enseña a las escuelas para que vean cuánto les falta: una fila por
autoevaluación (programa y sede), su % de avance, sus criterios logrados / en proceso / no logrados y si ya
alcanzó el umbral para pedir la evaluación externa (`sgc_umbral_evaluacion_externa`, 75 % por defecto) en
todos sus estándares, y su fase: cerrando brechas, brecha básica superada (`sgc_umbral_brecha_basica`, 50 %) o lista.

El avance es el de la autoevaluación (`scoring._calcular_avance_pct`): con evidencias esperadas, el promedio
del % de sus evidencias; sin ellas, los criterios con juicio. Con el filtro «Estándar», el avance y los
criterios son los de ese estándar. La columna «Estándar más bajo» dice cuál frena a cada programa: el CONEAU
acredita solo si todos los estándares están logrados, así que un buen promedio no basta. Cada usuario ve las
autoevaluaciones que puede leer (p. ej., un responsable de sede, solo las de su sede).
"""

from collections import Counter

import frappe
from frappe import _

from sgc import scoring
from sgc.sgc_acreditacion.report.avance_por_estandar.avance_por_estandar import (
	JUICIO,
	avance_de_estandar,
)


def execute(filters=None):
	filters = frappe._dict(filters or {})
	umbral = scoring.umbrales()["evaluacion_externa"]
	data = filas(filters)
	for f in data:
		f["evaluacion_externa"] = _("Sí") if f["lista"] else _("No")
		f["mas_bajo"] = f"{f['mas_bajo']['codigo']} · {f['mas_bajo']['avance']:.0f} %" if f["mas_bajo"] else None
	return COLUMNAS, data, None, _grafico(data, umbral), _resumen(data, umbral)


def filas(filters):
	"""Una fila por autoevaluación que el usuario puede leer, de mayor a menor avance.

	La usan el informe y la API de la capa de presentación (`sgc.api.v1.acreditacion`): los dos dicen
	lo mismo porque leen de aquí. `mas_bajo` es {codigo, avance} o None; `lista`, si todos los estándares alcanzan el umbral; `fase`, la del ciclo.
	"""
	filters = frappe._dict(filters or {})
	condiciones = {}
	for campo in ("marco_normativo", "estado", "programa_sede", "tipo", "periodo_academico"):
		if filters.get(campo):
			condiciones[campo] = filters.get(campo)
	aes = frappe.get_list(
		"Autoevaluacion", filters=condiciones,
		fields=["name", "titulo", "programa_sede", "marco_normativo", "estado", "tipo", "periodo_academico",
				"fecha_inicio", "fecha_cierre"],
		order_by="programa_sede asc", limit=0,
	)
	programas = _programas({a.programa_sede for a in aes if a.programa_sede})
	if filters.facultad:
		aes = [a for a in aes if programas.get(a.programa_sede, {}).get("facultad") == filters.facultad]
	if filters.sede:
		aes = [a for a in aes if programas.get(a.programa_sede, {}).get("sede") == filters.sede]

	juicios = _juicios({a.name for a in aes})
	estandares = _estandares({a.marco_normativo for a in aes})
	data = []
	for a in aes:
		p = programas.get(a.programa_sede, {})
		de_la_ae = juicios.get(a.name, {})
		iniciada = a.estado != "Planificada"
		if filters.estandar:
			avance, c, _criterios = avance_de_estandar(a.name, filters.estandar, de_la_ae)
			avance = avance if iniciada else 0.0
		else:
			c = Counter(JUICIO.get(cumple or "", "pendientes") for cumple in de_la_ae.values())
			avance = scoring._calcular_avance_pct(a.name) if iniciada else 0.0
		por_estandar = _por_estandar(a.name, estandares.get(a.marco_normativo, []), de_la_ae) if iniciada else []
		# Con un estándar elegido, la fase es la de ese estándar; si no, la del programa con todos sus estándares.
		cuentan = [e["avance"] for e in por_estandar if not filters.estandar or e["estandar"] == filters.estandar]
		lista = iniciada and scoring.lista_para_presentarse(avance, cuentan)
		fase = scoring.fase_del_programa(avance, cuentan) if iniciada else _("Sin empezar")
		data.append({
			"autoevaluacion": a.name, "programa": p.get("nombre") or a.programa_sede or a.name, "sede": p.get("sede"),
			"programa_sede": a.programa_sede, "fecha_inicio": a.fecha_inicio,
			"facultad": p.get("facultad"), "estado": a.estado, "avance": avance,
			"logrados": c["logrados"], "en_proceso": c["en_proceso"], "no_logrados": c["no_logrados"],
			"pendientes": c["pendientes"], "lista": lista, "fase": fase,
			"mas_bajo": min(por_estandar, key=lambda e: e["avance"]) if por_estandar else None,
			"por_estandar": por_estandar, "juicios": de_la_ae if iniciada else {},
			"fecha_cierre": a.fecha_cierre, "marco_normativo": a.marco_normativo,
			"tipo": a.tipo or "Formal", "periodo": a.periodo_academico,
		})
	data.sort(key=lambda f: -f["avance"])
	return data


COLUMNAS = [
	{"fieldname": "autoevaluacion", "label": _("Autoevaluación"), "fieldtype": "Link", "options": "Autoevaluacion", "width": 210},
	{"fieldname": "programa", "label": _("Programa"), "fieldtype": "Data", "width": 230},
	{"fieldname": "sede", "label": _("Sede"), "fieldtype": "Link", "options": "Unidad Organica", "width": 130},
	{"fieldname": "estado", "label": _("Estado"), "fieldtype": "Data", "width": 100},
	{"fieldname": "tipo", "label": _("Tipo"), "fieldtype": "Data", "width": 100},
	{"fieldname": "periodo", "label": _("Periodo"), "fieldtype": "Link", "options": "Periodo Academico", "width": 90},
	{"fieldname": "avance", "label": _("Avance (%)"), "fieldtype": "Percent", "width": 110},
	{"fieldname": "fase", "label": _("Fase"), "fieldtype": "Data", "width": 170},
	{"fieldname": "evaluacion_externa", "label": _("¿Lista?"), "fieldtype": "Data", "width": 85},
	{"fieldname": "mas_bajo", "label": _("Estándar más bajo"), "fieldtype": "Data", "width": 150},
	{"fieldname": "logrados", "label": _("Logrados"), "fieldtype": "Int", "width": 95},
	{"fieldname": "en_proceso", "label": _("En proceso"), "fieldtype": "Int", "width": 100},
	{"fieldname": "no_logrados", "label": _("No logrados"), "fieldtype": "Int", "width": 105},
	{"fieldname": "pendientes", "label": _("Pendientes"), "fieldtype": "Int", "width": 100},
	{"fieldname": "fecha_cierre", "label": _("Cierre previsto"), "fieldtype": "Date", "width": 110},
	{"fieldname": "facultad", "label": _("Facultad"), "fieldtype": "Link", "options": "Unidad Organica", "width": 160},
]


def _programas(nombres):
	"""{programa_sede: {nombre, sede, facultad}}."""
	if not nombres:
		return {}
	ps = frappe.get_all("Programa Sede", filters={"name": ["in", list(nombres)]}, fields=["name", "programa", "sede"], limit=0)
	progs = {p.name: p for p in frappe.get_all(
		"Programa", filters={"name": ["in", [x.programa for x in ps if x.programa]]},
		fields=["name", "nombre", "facultad"], limit=0)}
	return {x.name: {"nombre": (progs.get(x.programa) or {}).get("nombre"), "sede": x.sede,
					 "facultad": (progs.get(x.programa) or {}).get("facultad")} for x in ps}


def _juicios(autoevaluaciones):
	"""{autoevaluación: {criterio: cumple}} de sus valoraciones."""
	if not autoevaluaciones:
		return {}
	salida = {}
	for v in frappe.get_all("Valoracion Criterio", filters={"autoevaluacion": ["in", list(autoevaluaciones)]},
							fields=["autoevaluacion", "criterio", "cumple"], limit=0):
		salida.setdefault(v.autoevaluacion, {})[v.criterio] = v.cumple
	return salida


def _estandares(marcos):
	"""{marco: [(elemento, código corto)]} de los estándares de cada modelo."""
	salida = {}
	for e in frappe.get_all("Elemento Marco", filters={"marco_normativo": ["in", list(marcos)], "tipo": "Estandar"},
							fields=["name", "codigo", "marco_normativo"], order_by="lft asc", limit=0):
		salida.setdefault(e.marco_normativo, []).append((e.name, (e.codigo or e.name).rsplit("-", 1)[-1]))
	return salida


def _por_estandar(autoevaluacion, estandares, juicios):
	"""[{estandar, codigo: «E6», avance: 20.0}] en el orden del modelo. El de menos avance es el «más bajo»,
	que decide si el programa se acredita."""
	return [{"estandar": nombre, "codigo": corto, "avance": avance_de_estandar(autoevaluacion, nombre, juicios)[0]}
			for nombre, corto in estandares]


def _grafico(data, umbral):
	"""Ranking de las iniciadas, coloreado por fase y con las líneas de la brecha básica y de la evaluación
	externa. Las planificadas están en 0 y llenarían el gráfico de barras vacías."""
	iniciadas = [f for f in data if f["estado"] != "Planificada"]
	if not iniciadas:
		return None
	etiquetas = [f"{f['programa']} · {(f['sede'] or '').replace('SEDE-', '').title()}" for f in iniciadas]
	return grafico_por_fase(etiquetas, iniciadas)


# Una serie por fase, apiladas: cada barra lleva un solo valor y toma el color de su fase (los gráficos de
# Frappe colorean por serie, no por barra). El mismo orden de colores lo usa el gráfico de la portada.
FASES = (scoring.LISTA, scoring.BRECHA_SUPERADA, scoring.CERRANDO_BRECHAS)
COLORES_FASE = ["green", "orange", "red"]


def grafico_por_fase(etiquetas, filas):
	u = scoring.umbrales()
	series = {fase: [] for fase in FASES}
	for f in filas:
		for fase, valores in series.items():
			valores.append(round(f["avance"], 1) if f["fase"] == fase else 0)
	return {
		"data": {
			"labels": etiquetas,
			"datasets": [{"name": _(fase), "values": valores} for fase, valores in series.items()],
			"yMarkers": [
				{"label": _("Brecha básica ({0} %)").format(int(u["brecha_basica"])), "value": u["brecha_basica"]},
				{"label": _("Evaluación externa ({0} %)").format(int(u["evaluacion_externa"])), "value": u["evaluacion_externa"]},
			],
		},
		"type": "bar",
		"colors": COLORES_FASE,
		"axisOptions": {"xIsSeries": 1},
		"barOptions": {"horizontal": 1, "stacked": 1, "spaceRatio": 0.3},
		"height": max(240, 34 * len(etiquetas) + 60),
	}


def _resumen(data, umbral):
	en_marcha = [f for f in data if f["estado"] != "Planificada"]
	promedio = round(sum(f["avance"] for f in en_marcha) / len(en_marcha), 1) if en_marcha else 0
	listas = sum(1 for f in data if f["lista"])
	superada = sum(1 for f in data if f["fase"] == scoring.BRECHA_SUPERADA)
	brecha = int(scoring.umbrales()["brecha_basica"])
	return [
		{"value": len(data), "label": _("Autoevaluaciones"), "datatype": "Int"},
		{"value": len(en_marcha), "label": _("Iniciadas"), "datatype": "Int", "indicator": "Blue"},
		{"value": promedio, "label": _("Avance promedio de las iniciadas"), "datatype": "Percent",
		 "indicator": "Green" if promedio >= umbral else "Orange" if promedio >= brecha else "Red"},
		{"value": superada, "label": _("Brecha básica superada (≥ {0} %)").format(brecha), "datatype": "Int",
		 "indicator": "Orange" if superada else "Gray"},
		{"value": listas, "label": _("Listas para evaluación externa (todos los estándares ≥ {0} %)").format(int(umbral)),
		 "datatype": "Int", "indicator": "Green" if listas else "Gray"},
	]

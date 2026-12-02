# Copyright (c) 2026, SciBack and contributors
# For license information, please see license.txt
"""Avance por estándar: el tablero de UNA autoevaluación, para quien la lleva y para la dirección de calidad.

Una fila por estándar del modelo con su % de avance y un semáforo (logrado / en proceso / no logrado, con los
umbrales de `scoring.umbrales`), cuántos de sus criterios están logrados, en proceso, no logrados o
pendientes, y el nivel que propone el sistema (NL/L/LP) y el confirmado. El gráfico pinta cada estándar con
el color de su estado y la línea del umbral de la evaluación externa: se ve qué estándar frena al programa.
"""

from collections import Counter

import frappe
from frappe import _

from sgc import scoring

SIN_EMPEZAR = "Sin empezar"
JUICIO = {"Cumple": "logrados", "Cumple parcial": "en_proceso", "No cumple": "no_logrados", "No aplica": "no_aplica"}


def execute(filters=None):
	filters = frappe._dict(filters or {})
	if not filters.autoevaluacion:
		return COLUMNAS, [], _("Elija una autoevaluación."), None, []
	ae = frappe.get_doc("Autoevaluacion", filters.autoevaluacion)
	ae.check_permission("read")
	data, total = estandares_de(ae)
	return COLUMNAS, data, None, _grafico(data), _resumen(data, total)


def estandares_de(ae):
	"""([fila por estándar], avance total) de una autoevaluación ya comprobada con `check_permission`.

	La usan el informe y la API de la capa de presentación (`sgc.api.v1.acreditacion.detalle`).
	"""
	estandares = frappe.get_all(
		"Elemento Marco", filters={"marco_normativo": ae.marco_normativo, "tipo": "Estandar"},
		fields=["name", "codigo", "denominacion"], order_by="lft asc", limit=0)
	juicios = {v.criterio: v.cumple for v in frappe.get_all(
		"Valoracion Criterio", filters={"autoevaluacion": ae.name}, fields=["criterio", "cumple"], limit=0)}
	niveles = {v.elemento_marco: v for v in frappe.get_all(
		"Valoracion Estandar", filters={"autoevaluacion": ae.name},
		fields=["elemento_marco", "nivel_propuesto", "nivel", "confirmado"], limit=0)}

	data = []
	for est in estandares:
		avance, c, criterios = avance_de_estandar(ae.name, est.name, juicios)
		nivel = niveles.get(est.name) or {}
		data.append({
			"estandar": est.name, "denominacion": f"{(est.codigo or '').rsplit('-', 1)[-1]}. {est.denominacion}",
			"avance": avance, "semaforo": _semaforo(avance, c, len(criterios)), "criterios": len(criterios),
			"logrados": c["logrados"], "en_proceso": c["en_proceso"], "no_logrados": c["no_logrados"],
			"pendientes": c["pendientes"], "nivel_propuesto": nivel.get("nivel_propuesto"),
			"nivel": nivel.get("nivel") if nivel.get("confirmado") else None,
		})
	total = scoring._calcular_avance_pct(ae.name) if ae.estado != "Planificada" else 0.0
	return data, total


COLUMNAS = [
	{"fieldname": "denominacion", "label": _("Estándar"), "fieldtype": "Data", "width": 320},
	{"fieldname": "avance", "label": _("Avance (%)"), "fieldtype": "Percent", "width": 110},
	{"fieldname": "semaforo", "label": _("Estado"), "fieldtype": "Data", "width": 110},
	{"fieldname": "criterios", "label": _("Criterios"), "fieldtype": "Int", "width": 95},
	{"fieldname": "logrados", "label": _("Logrados"), "fieldtype": "Int", "width": 95},
	{"fieldname": "en_proceso", "label": _("En proceso"), "fieldtype": "Int", "width": 100},
	{"fieldname": "no_logrados", "label": _("No logrados"), "fieldtype": "Int", "width": 105},
	{"fieldname": "pendientes", "label": _("Pendientes"), "fieldtype": "Int", "width": 100},
	{"fieldname": "nivel_propuesto", "label": _("Nivel propuesto"), "fieldtype": "Data", "width": 125},
	{"fieldname": "nivel", "label": _("Nivel confirmado"), "fieldtype": "Data", "width": 135},
	{"fieldname": "estandar", "label": _("Elemento"), "fieldtype": "Link", "options": "Elemento Marco", "width": 110},
]


def avance_de_estandar(autoevaluacion, estandar, juicios):
	"""(avance %, Counter de juicios, criterios) de un estándar en una autoevaluación.

	`juicios` es {criterio: cumple} de la autoevaluación. Con evidencias esperadas, el promedio de su %;
	sin ellas, los criterios logrados sobre los que tienen juicio. Lo usa también «Avance de
	Autoevaluaciones» (filtro por estándar y estándar más bajo), para que los dos digan lo mismo.
	"""
	criterios = scoring._criterios_de_estandar(estandar, autoevaluacion=autoevaluacion)
	c = Counter(JUICIO.get(juicios.get(cr) or "", "pendientes") for cr in criterios)
	avance = scoring.avance_por_evidencias(autoevaluacion, estandar=estandar)
	if avance is None:  # sin evidencias esperadas: los criterios con juicio
		con_juicio = c["logrados"] + c["en_proceso"] + c["no_logrados"]
		avance = round(100 * c["logrados"] / con_juicio, 2) if con_juicio else 0.0
	return avance, c, criterios


def grafico_por_estado(etiquetas, avances, umbral):
	"""Barras horizontales coloreadas por estado (verde logrado, naranja en proceso, rojo no logrado) con
	la línea del umbral de la evaluación externa. Una serie por estado, apiladas: cada barra lleva un solo
	valor y así toma el color de su estado (los gráficos de Frappe colorean por serie, no por barra).
	"""
	series = {"Logrado": [], "En proceso": [], "No logrado": []}
	for avance in avances:
		estado = scoring.valoracion_por_avance(avance)
		for nombre, valores in series.items():
			valores.append(avance if nombre == estado else 0)
	return {
		"data": {
			"labels": etiquetas,
			"datasets": [{"name": _(nombre), "values": valores} for nombre, valores in series.items()],
			"yMarkers": [{"label": _("Evaluación externa ({0} %)").format(int(umbral)), "value": umbral}],
		},
		"type": "bar",
		"colors": ["green", "orange", "red"],
		"axisOptions": {"xIsSeries": 1},
		"barOptions": {"horizontal": 1, "stacked": 1, "spaceRatio": 0.3},
		"height": max(240, 34 * len(etiquetas) + 60),
	}


def _semaforo(avance, juicios, n_criterios):
	"""Logrado / En proceso / No logrado por el avance; «Sin empezar» si nada del estándar está valorado.

	Un estándar sin tocar no está «no logrado»: aún no se ha mirado. En rojo asusta a quien empieza.
	"""
	if n_criterios and juicios["pendientes"] == n_criterios and not avance:
		return SIN_EMPEZAR
	return scoring.valoracion_por_avance(avance)


def _grafico(data):
	if not data:
		return None
	etiquetas = [_corto(f["denominacion"]) for f in data]
	return grafico_por_estado(etiquetas, [f["avance"] for f in data], scoring.umbrales()["evaluacion_externa"])


def _corto(texto, largo=48):
	return texto if len(texto) <= largo else texto[: largo - 1].rstrip() + "…"


# Las cifras del resumen de un informe solo tienen color verde, rojo y azul (report.scss de Frappe 16.61:
# el naranja sale sin color). «En proceso» va en azul, que en el SGC es «en marcha».
COLOR_ESTADO = {"Logrado": "Green", "En proceso": "Blue", "No logrado": "Red"}


def _resumen(data, total):
	# Sin nada valorado no hay alarma: el avance 0 va sin color, igual que las cifras en 0.
	color = COLOR_ESTADO[scoring.valoracion_por_avance(total)] if total else None
	suma = lambda clave: sum(f[clave] for f in data)  # noqa: E731
	si_hay = lambda valor, color: color if valor else None  # noqa: E731
	logrados, en_proceso, no_logrados = suma("logrados"), suma("en_proceso"), suma("no_logrados")
	# «Percent» muestra solo los decimales que trae el número (formatters.js): redondear a uno basta.
	# Lo que falta para la evaluación externa se lee en la línea del umbral del gráfico.
	return [
		{"value": round(total, 1), "label": _("Avance de la autoevaluación"), "datatype": "Percent", "indicator": color},
		{"value": logrados, "label": _("Criterios logrados"), "datatype": "Int", "indicator": si_hay(logrados, "Green")},
		{"value": en_proceso, "label": _("En proceso"), "datatype": "Int", "indicator": si_hay(en_proceso, "Blue")},
		{"value": no_logrados, "label": _("No logrados"), "datatype": "Int", "indicator": si_hay(no_logrados, "Red")},
		{"value": suma("pendientes"), "label": _("Pendientes"), "datatype": "Int"},
	]

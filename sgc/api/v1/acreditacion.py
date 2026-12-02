"""Tablero de acreditación para la capa de presentación (`/sgc/acreditacion`). Solo lectura.

Los datos salen de los mismos cálculos que los informes «Avance de Autoevaluaciones» y «Avance por
Estándar», así que la capa y el Desk dicen lo mismo. Los umbrales y el estado de cada cifra los decide el
servidor: la capa solo los pinta.

Contrato (v1). Cambiar la forma de una respuesta exige una v2; añadir claves no.
"""

import frappe
from frappe import _

from sgc import scoring
from sgc.sgc_acreditacion.report.avance_de_autoevaluaciones import avance_de_autoevaluaciones
from sgc.sgc_acreditacion.report.avance_por_estandar import avance_por_estandar

PLANIFICADA = "Planificada"


@frappe.whitelist(methods=["GET"])
def tablero(marco_normativo=None, sede=None, estandar=None):
	"""Avance de cada autoevaluación que el usuario puede leer.

	Respuesta::

		{"umbral": 75.0,
		 "resumen": {"autoevaluaciones", "iniciadas", "promedio", "listas"},
		 "programas": [{"autoevaluacion", "titulo", "programa", "sede", "sede_nombre", "estado",
		                "iniciada", "avance", "valoracion", "lista", "mas_bajo": {"codigo", "avance",
		                "valoracion"} | None, "logrados", "en_proceso", "no_logrados", "pendientes"}],
		 "filtros": {"sedes": [{"value", "label"}], "estandares": [{"value", "label"}]}}

	`valoracion` es «Logrado», «En proceso», «No logrado» o «Sin empezar» (planificada).
	"""
	filtros = frappe._dict(marco_normativo=marco_normativo, sede=sede, estandar=estandar)
	umbral = scoring.umbrales()["evaluacion_externa"]
	filas = avance_de_autoevaluaciones.filas(filtros)
	titulos = _titulos("Autoevaluacion", "titulo", {f["autoevaluacion"] for f in filas})
	sedes = _titulos("Unidad Organica", "nombre", {f["sede"] for f in filas if f["sede"]})

	programas = []
	for f in filas:
		iniciada = f["estado"] != PLANIFICADA
		mas_bajo = f["mas_bajo"]
		programas.append({
			"autoevaluacion": f["autoevaluacion"],
			"titulo": titulos.get(f["autoevaluacion"]) or f["autoevaluacion"],
			"programa": f["programa"],
			"sede": f["sede"],
			"sede_nombre": sedes.get(f["sede"]) or f["sede"],
			"estado": f["estado"],
			"iniciada": iniciada,
			"avance": round(f["avance"], 1),
			"valoracion": scoring.valoracion_por_avance(f["avance"]) if iniciada else _("Sin empezar"),
			"lista": f["lista"],
			"mas_bajo": {
				"codigo": mas_bajo["codigo"],
				"avance": round(mas_bajo["avance"], 1),
				"valoracion": scoring.valoracion_por_avance(mas_bajo["avance"]),
			} if mas_bajo else None,
			"logrados": f["logrados"],
			"en_proceso": f["en_proceso"],
			"no_logrados": f["no_logrados"],
			"pendientes": f["pendientes"],
		})

	iniciadas = [p for p in programas if p["iniciada"]]
	promedio = round(sum(p["avance"] for p in iniciadas) / len(iniciadas), 1) if iniciadas else 0.0
	return {
		"umbral": umbral,
		"resumen": {
			"autoevaluaciones": len(programas),
			"iniciadas": len(iniciadas),
			"promedio": promedio,
			"listas": sum(1 for p in programas if p["lista"]),
		},
		"programas": programas,
		"filtros": {
			"sedes": sorted(({"value": k, "label": v} for k, v in sedes.items()), key=lambda x: x["label"]),
			"estandares": _estandares({f["marco_normativo"] for f in filas if f.get("marco_normativo")}),
		},
	}


@frappe.whitelist(methods=["GET"])
def detalle(autoevaluacion):
	"""Avance por estándar de UNA autoevaluación. Sin permiso de lectura, PermissionError.

	Respuesta::

		{"autoevaluacion", "titulo", "estado", "programa_sede", "avance", "valoracion", "umbral",
		 "estandares": [{"estandar", "codigo", "denominacion", "avance", "valoracion", "criterios",
		                 "logrados", "en_proceso", "no_logrados", "pendientes", "nivel_propuesto",
		                 "nivel"}]}
	"""
	ae = frappe.get_doc("Autoevaluacion", autoevaluacion)
	ae.check_permission("read")
	filas, total = avance_por_estandar.estandares_de(ae)
	iniciada = ae.estado != PLANIFICADA
	estandares = []
	for f in filas:
		codigo, _sep, denominacion = f["denominacion"].partition(". ")
		estandares.append({
			"estandar": f["estandar"],
			"codigo": codigo,
			"denominacion": denominacion or f["denominacion"],
			"avance": round(f["avance"], 1),
			"valoracion": f["semaforo"],
			"criterios": f["criterios"],
			"logrados": f["logrados"],
			"en_proceso": f["en_proceso"],
			"no_logrados": f["no_logrados"],
			"pendientes": f["pendientes"],
			"nivel_propuesto": f["nivel_propuesto"],
			"nivel": f["nivel"],
		})
	return {
		"autoevaluacion": ae.name,
		"titulo": ae.titulo,
		"estado": ae.estado,
		"programa_sede": ae.programa_sede,
		"avance": round(total, 1),
		"valoracion": scoring.valoracion_por_avance(total) if iniciada else _("Sin empezar"),
		"umbral": scoring.umbrales()["evaluacion_externa"],
		"estandares": estandares,
	}


def _titulos(doctype, campo, nombres):
	"""{name: título} de lo que el usuario puede leer."""
	if not nombres:
		return {}
	try:
		filas = frappe.get_list(doctype, filters={"name": ["in", list(nombres)]}, fields=["name", campo], limit=0)
	except frappe.PermissionError:
		return {}  # quien no puede leer el título ve el código: no se salta el permiso
	return {r.name: r.get(campo) for r in filas}


def _estandares(marcos):
	if not marcos:
		return []
	try:
		estandares = frappe.get_list(
			"Elemento Marco", filters={"marco_normativo": ["in", list(marcos)], "tipo": "Estandar"},
			fields=["name", "codigo", "denominacion"], order_by="lft asc", limit=0)
	except frappe.PermissionError:
		return []
	return [{"value": e.name, "label": f"{(e.codigo or e.name).rsplit('-', 1)[-1]}. {e.denominacion}"}
			for e in estandares]

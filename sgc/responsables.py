"""Responsable por estándar de cada programa y aviso semanal cuando su estándar se queda atrás.

Reunión del 3-dic-2026 con la DPGC: el avance de un programa lo mueven personas concretas, una por estándar. El
modelo SINEACE reparte los estándares entre los integrantes del comité de calidad del programa, así que el dato vive
en el `Comite` de tipo «Autoevaluación de programa» (tabla «Responsables por estándar»), no en la autoevaluación:
sigue valiendo de una vuelta del ciclo a la siguiente.

- `de_programa`: {estándar: responsable} del comité activo de un Programa-Sede. Lo usa el tablero.
- `avisar_estandares_atrasados`: cada lunes, a cada responsable, los estándares suyos que siguen por debajo de la
  brecha básica (`sgc_umbral_brecha_basica`, 50 %) en las autoevaluaciones abiertas. Un correo por autoevaluación,
  para que quede en su historial. Pasa por `sgc.correo.enviar`: modo de ensayo, lista blanca y registro.
  Se apaga con `sgc_aviso_estandar_atrasado: 0` en `site_config`.
"""

import math

import frappe
from frappe import _

from sgc.sgc_gobierno.doctype.comite.comite import AUTOEVALUACION_DE_PROGRAMA

ABIERTAS = ("En curso", "En revision")


def de_programa(programa_sede):
	"""{estándar: {"usuario", "nombre"}} del comité de autoevaluación activo del Programa-Sede ({} si no hay)."""
	if not programa_sede:
		return {}
	comite = frappe.db.get_value("Comite", {"tipo": AUTOEVALUACION_DE_PROGRAMA, "programa_sede": programa_sede,
											"estado": "Activo"}, order_by="modified desc")
	if not comite:
		return {}
	filas = frappe.get_all("Responsable Estandar", filters={"parent": comite, "parenttype": "Comite"},
						   fields=["estandar", "responsable", "nombre_responsable"], limit=0)
	return {f.estandar: {"usuario": f.responsable, "nombre": f.nombre_responsable or f.responsable} for f in filas}


def cifra(valor):
	"""Un decimal sin subir nunca al corte: 49,96 se lee 49,9 y no 50,0, como en la pantalla."""
	return f"{math.floor(valor * 10) / 10:.1f}".replace(".", ",")


def atrasados(ae, responsables, umbral):
	"""{usuario: [fila del estándar]} con los estándares de `ae` por debajo de `umbral`."""
	from sgc.sgc_acreditacion.report.avance_por_estandar import avance_por_estandar

	filas, _total = avance_por_estandar.estandares_de(ae)
	por_usuario = {}
	for f in filas:
		r = responsables.get(f["estandar"])
		if r and f["avance"] < umbral:
			por_usuario.setdefault(r["usuario"], []).append(f)
	return por_usuario


def mensaje(ae, filas, umbral):
	enlace = frappe.utils.get_url(f"/sgc/acreditacion/{ae.name}")
	lineas = "".join(
		f"<tr><td>{frappe.utils.escape_html(f['denominacion'])}</td>"
		f"<td style='text-align:right'>{cifra(f['avance'])} %</td><td style='text-align:right'>{f['pendientes']}</td></tr>"
		for f in filas)
	return (
		f"<div>{_('Estos estándares de los que usted es responsable siguen por debajo de {0} %:').format(cifra(umbral))}"
		f"<br><b>{frappe.utils.escape_html(ae.titulo or ae.name)}</b></div>"
		"<table border='1' cellpadding='4' style='border-collapse:collapse;margin:8px 0'>"
		f"<tr><th>{_('Estándar')}</th><th>{_('Avance')}</th><th>{_('Criterios sin valorar')}</th></tr>{lineas}</table>"
		f"<div><a href='{enlace}'>{_('Ver en el tablero de acreditación')}</a></div>")


def avisar_estandares_atrasados():
	"""Tarea programada (lunes): un correo por responsable y autoevaluación abierta con estándares atrasados."""
	if not int((frappe.conf or {}).get("sgc_aviso_estandar_atrasado", 1)):
		return {}
	from sgc import correo, scoring

	umbral = scoring.umbrales()["brecha_basica"]
	enviados = {}
	for nombre in frappe.get_all("Autoevaluacion", filters={"estado": ["in", ABIERTAS], "programa_sede": ["is", "set"]},
								 pluck="name", limit=0):
		ae = frappe.get_doc("Autoevaluacion", nombre)
		responsables = de_programa(ae.programa_sede)
		if not responsables:
			continue
		for usuario, filas in atrasados(ae, responsables, umbral).items():
			email, activo = frappe.db.get_value("User", usuario, ["email", "enabled"]) or (None, 0)
			if not email or not activo:
				continue
			asunto = _("Su estándar sigue por debajo de la brecha básica — {0}").format(ae.titulo or ae.name)
			correo.enviar([email], asunto, mensaje(ae, filas, umbral), documento_tipo="Autoevaluacion",
						  documento=ae.name, origen=_("Estándar por debajo de la brecha básica"))
			enviados.setdefault(usuario, []).append(ae.name)
	return enviados

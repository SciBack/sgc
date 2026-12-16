"""1.18.0 — datos existentes para las entregas del acta de la DPGC del 15-dic-2026.

- Los puntos de lista anteriores son preguntas (`Item Verificacion.tipo`).
- La fecha límite de las auditorías sin ejecutar es la fecha de fin (o la planificada) que ya tenían,
  y su estado del plazo se calcula una vez, sin pasar por `save`.
- La huella de las evidencias pasa de MD5 (el content_hash de Frappe) al SHA-256 de sus bytes.
"""

import frappe

from sgc import huella, plazos


def execute():
	frappe.db.set_value("Item Verificacion", {"tipo": ("is", "not set")}, "tipo", "Pregunta",
	                    update_modified=False)

	cierres = plazos.CIERRES["Auditoria"]
	for a in frappe.get_all("Auditoria", fields=["name", "estado", "fecha_plan", "fecha_fin", "fecha_compromiso"]):
		limite = a.fecha_compromiso
		if not limite and a.estado in ("Planificada", "En ejecucion"):
			limite = a.fecha_fin or a.fecha_plan
		cierre = a.fecha_fin if a.estado in cierres else None
		estado, dias = plazos.calcular(limite, cierre)
		frappe.db.set_value("Auditoria", a.name, {"fecha_compromiso": limite, "fecha_cierre": cierre,
		                                          "estado_plazo": estado, "dias_retraso": dias},
		                    update_modified=False)

	cambiadas = 0
	for e in frappe.get_all("Evidencia", filters={"archivo": ["is", "set"]}, fields=["name", "archivo"]):
		valor = huella.de_archivo(e.archivo)
		if valor:
			frappe.db.set_value("Evidencia", e.name, "hash_sha256", valor, update_modified=False)
			cambiadas += 1
	print(f"Huella SHA-256 recalculada en {cambiadas} evidencia(s)")

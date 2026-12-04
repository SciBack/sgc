# Copyright (c) 2026, SciBack and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

AUTOEVALUACION_DE_PROGRAMA = "Autoevaluación de programa"


class Comite(Document):
	def validate(self):
		self._validar_responsables_estandar()
		self._validar_un_comite_activo_por_programa()

	def miembros_actuales(self):
		"""Usuarios del comité: presidente, secretario y miembros sin fecha de salida vencida."""
		hoy = frappe.utils.getdate()
		miembros = {m.usuario for m in self.miembros if m.usuario and (not m.hasta or frappe.utils.getdate(m.hasta) >= hoy)}
		return miembros | {u for u in (self.presidente, self.secretario) if u}

	def _validar_responsables_estandar(self):
		"""Quién responde por cada estándar del programa (reunión del 3-dic-2026 con la DPGC).

		Solo en un comité de autoevaluación de un programa, un responsable por estándar, y que sea del comité:
		el modelo SINEACE reparte los estándares entre los integrantes del comité de calidad del programa.
		"""
		if not self.responsables_estandar:
			return
		if self.tipo != AUTOEVALUACION_DE_PROGRAMA or not self.programa_sede:
			frappe.throw(_("Los responsables por estándar van en un comité de tipo «{0}» con su Programa-Sede.")
						 .format(_(AUTOEVALUACION_DE_PROGRAMA)))
		miembros = self.miembros_actuales()
		vistos = set()
		for fila in self.responsables_estandar:
			if frappe.db.get_value("Elemento Marco", fila.estandar, "tipo") != "Estandar":
				frappe.throw(_("Fila {0}: {1} no es un estándar del marco.").format(fila.idx, fila.estandar))
			if fila.estandar in vistos:
				frappe.throw(_("Fila {0}: el estándar {1} ya tiene responsable.").format(fila.idx, fila.estandar))
			vistos.add(fila.estandar)
			if fila.responsable not in miembros:
				frappe.throw(_("Fila {0}: {1} no es miembro vigente del comité. Agréguelo antes en «Miembros».")
							 .format(fila.idx, fila.responsable))

	def _validar_un_comite_activo_por_programa(self):
		"""Un solo comité de autoevaluación activo por programa: si hubiera dos, no se sabría a cuál
		preguntarle quién responde por un estándar."""
		if self.tipo != AUTOEVALUACION_DE_PROGRAMA or not self.programa_sede or self.estado != "Activo":
			return
		otro = frappe.db.get_value("Comite", {"tipo": AUTOEVALUACION_DE_PROGRAMA, "programa_sede": self.programa_sede,
											  "estado": "Activo", "name": ["!=", self.name]})
		if otro:
			frappe.throw(_("{0} ya tiene un comité de autoevaluación activo: {1}. Desactívelo antes.")
						 .format(self.programa_sede, otro))

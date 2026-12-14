# Copyright (c) 2026, SciBack and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

AUTOEVALUACION_DE_PROGRAMA = "Autoevaluación de programa"


class Comite(Document):
	def validate(self):
		self._validar_un_comite_activo_por_programa()
		self._validar_responsable()

	def on_update(self):
		"""El presidente de un comité de autoevaluación es el responsable de calidad del programa: al guardar, el
		acceso sigue al comité (lo recibe el que está, lo pierde el que salió). Ver `sgc.responsables`."""
		from sgc import responsables

		responsables.sincronizar(self.get_doc_before_save(), self)

	def on_trash(self):
		from sgc import responsables

		responsables.sincronizar(self, None)

	def _validar_responsable(self):
		"""El responsable de calidad entra con su correo institucional personal (gobernanza de identidad): si la
		instancia declara sus dominios, el presidente tiene que tener uno de ellos."""
		if self.tipo != AUTOEVALUACION_DE_PROGRAMA or not self.presidente:
			return
		from sgc import responsables

		correo = frappe.db.get_value("User", self.presidente, "email") or self.presidente
		if not responsables.correo_institucional(correo):
			frappe.throw(_("El responsable de calidad entra con su correo institucional personal ({0}), no con {1}.")
						 .format(", ".join(responsables.dominios()), correo))

	def _validar_un_comite_activo_por_programa(self):
		"""Un solo comité de autoevaluación activo por programa y sede: si hubiera dos, no se sabría quién es el
		responsable de calidad ni a quién darle el acceso."""
		if self.tipo != AUTOEVALUACION_DE_PROGRAMA or not self.programa_sede or self.estado != "Activo":
			return
		otro = frappe.db.get_value("Comite", {"tipo": AUTOEVALUACION_DE_PROGRAMA, "programa_sede": self.programa_sede,
											  "estado": "Activo", "name": ["!=", self.name]})
		if otro:
			frappe.throw(_("{0} ya tiene un comité de autoevaluación activo: {1}. Desactívelo antes.")
						 .format(self.programa_sede, otro))

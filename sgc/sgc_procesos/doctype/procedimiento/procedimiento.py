# Copyright (c) 2026, SciBack and contributors
# For license information, please see license.txt
"""Procedimiento (N3) y su ficha: los registros e indicadores que debe producir.

Desde la 1.18.0 la ficha del procedimiento genera la lista de verificación de una
auditoría (`Auditoria.generar_lista_desde_procedimiento`). La lista copia los puntos
con la versión de la ficha, así que lo auditado no cambia aunque la ficha cambie
después. Para que esa versión signifique algo, una ficha ya usada en una auditoría no
cambia de contenido sin subir la versión.
"""

import frappe
from frappe import _
from frappe.model.document import Document

# Lo que define el contenido de la ficha: si cambia, es otra versión.
CAMPOS_REGISTRO = ("codigo", "registro", "responsable", "nivel_aplicacion", "evidencia_obligatoria", "sensible")
CAMPOS_INDICADOR = ("indicador", "sentido", "valor_meta", "unidad", "nivel_aplicacion", "calculo", "variable_1",
					"variable_2")


def huella_ficha(doc):
	"""El contenido de la ficha como tupla comparable (sin nombres de fila ni orden interno)."""
	return (
		tuple(tuple(r.get(c) or "" for c in CAMPOS_REGISTRO) for r in doc.get("registros") or []),
		tuple(tuple(r.get(c) or "" for c in CAMPOS_INDICADOR) for r in doc.get("indicadores") or []),
	)


class Procedimiento(Document):
	def validate(self):
		self._subir_version_al_reabrir()
		self._validar_codigos_unicos()
		self._validar_version_usada()

	def _subir_version_al_reabrir(self):
		"""«Nueva version» (Publicado -> Borrador) abre la versión siguiente de la ficha."""
		anterior = self.get_doc_before_save()
		if not anterior or anterior.estado != "Publicado" or self.estado != "Borrador":
			return
		actual = (self.version or "1").strip()
		self.version = str(int(actual) + 1) if actual.isdigit() else f"{actual}.1"

	def _validar_codigos_unicos(self):
		vistos = set()
		for fila in self.get("registros") or []:
			codigo = (fila.codigo or "").strip()
			if codigo in vistos:
				frappe.throw(_("El código de registro {0} está repetido en la ficha.").format(codigo),
							 title=_("Registro repetido"))
			vistos.add(codigo)

	def _validar_version_usada(self):
		anterior = self.get_doc_before_save()
		if not anterior or (anterior.version or "") != (self.version or ""):
			return
		if huella_ficha(anterior) == huella_ficha(self):
			return
		usada = frappe.db.exists(
			"Lista Verificacion", {"procedimiento": self.name, "version_procedimiento": self.version or ""}
		)
		if usada:
			frappe.throw(
				_("La versión {0} de esta ficha ya se usó en una auditoría ({1}). Para cambiar sus registros "
				  "o indicadores, suba la versión: lo auditado se conserva con la versión que tenía.").format(
					self.version, usada),
				title=_("Versión ya auditada"),
			)

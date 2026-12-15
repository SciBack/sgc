# Copyright (c) 2026, SciBack and contributors
# For license information, please see license.txt

from frappe.model.document import Document


class RequisitoProceso(Document):
	"""Un requisito de un marco normativo que el proceso atiende (fila de `Proceso.requisitos`)."""

# Copyright (c) 2026, SciBack and contributors
# For license information, please see license.txt
"""Al cerrar una autoevaluación su informe queda archivado como PDF adjunto y protegido (30-nov-2026).

Conservación documental: las copias de la base caducan y los adjuntos no. El PDF se sustituye por bytes fijos
(`frappe.get_print`): el CI no tiene Chrome y aquí no se prueba el formato, sino que el expediente se archiva.
"""
from io import BytesIO
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from sgc import informe
from sgc.tests import factories


def _pdf_valido():
	"""Un PDF de verdad: Frappe lee el PDF al guardar el File («EOF marker not found» con bytes que no lo son)."""
	from pypdf import PdfWriter

	escritor = PdfWriter()
	escritor.add_blank_page(width=72, height=72)
	salida = BytesIO()
	escritor.write(salida)
	return salida.getvalue()


PDF = _pdf_valido()


class IntegrationTestInformeCierre(IntegrationTestCase):
	PREFIJO = "TEST-CIERRE"

	def setUp(self):
		factories.desactivar_workflow("Autoevaluacion")
		self._usuario_previo = frappe.session.user
		frappe.set_user("Administrator")
		arbol = factories.crear_marco_prueba(n_estandares=1, n_criterios=1, prefijo=self.PREFIJO)
		self.ae = factories.crear_autoevaluacion(arbol["marco"], prefijo=self.PREFIJO).name

	def tearDown(self):
		frappe.set_user(self._usuario_previo)

	def _adjuntos(self):
		return frappe.get_all("File", filters={"attached_to_doctype": "Autoevaluacion", "attached_to_name": self.ae},
							  fields=["name", "file_name", "is_private"])

	def test_al_cerrar_se_encola_el_archivado(self):
		# En cola y tras el commit: el test no confirma, así que solo se comprueba que se pide.
		with patch("frappe.enqueue") as encolar:
			frappe.get_doc("Autoevaluacion", self.ae).run_method("on_submit")
		encolar.assert_called_once()
		self.assertEqual(encolar.call_args.args[0], "sgc.informe.archivar_informe_cierre")
		self.assertEqual(encolar.call_args.kwargs["autoevaluacion"], self.ae)
		self.assertTrue(encolar.call_args.kwargs["enqueue_after_commit"])

	def test_el_archivado_adjunta_el_pdf_a_la_cerrada(self):
		frappe.db.set_value("Autoevaluacion", self.ae, "docstatus", 1)  # el trabajo corre ya cerrada
		with patch("frappe.get_print", return_value=PDF), patch("frappe.db.commit"):
			informe.archivar_informe_cierre(self.ae)
		adjuntos = self._adjuntos()
		self.assertEqual([a.file_name for a in adjuntos], [informe.nombre_informe_cierre(self.ae)])
		self.assertEqual(adjuntos[0].is_private, 1)

	def test_no_se_duplica(self):
		with patch("frappe.get_print", return_value=PDF), patch("frappe.db.commit"):
			informe.archivar_informe_cierre(self.ae)
			self.assertIsNone(informe.archivar_informe_cierre(self.ae))
		self.assertEqual(len(self._adjuntos()), 1)

	def test_si_el_pdf_falla_queda_en_el_error_log(self):
		# log_error se simula: el real escribe y confirma fuera de la transacción del test.
		with patch("frappe.get_print", side_effect=RuntimeError("sin Chrome")), patch("frappe.db.commit"), \
				patch("frappe.log_error") as log_error:
			self.assertIsNone(informe.archivar_informe_cierre(self.ae))
		self.assertEqual(self._adjuntos(), [])
		log_error.assert_called_once()

	def test_cerrada_no_se_puede_borrar_el_pdf(self):
		self.assertEqual(frappe.get_meta("Autoevaluacion").protect_attached_files, 1)
		with patch("frappe.get_print", return_value=PDF), patch("frappe.db.commit"):
			informe.archivar_informe_cierre(self.ae)
		frappe.db.set_value("Autoevaluacion", self.ae, "docstatus", 1)
		with self.assertRaises(frappe.ValidationError):
			frappe.delete_doc("File", self._adjuntos()[0].name)

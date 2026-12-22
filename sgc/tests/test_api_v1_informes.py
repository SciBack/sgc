"""Contrato de `sgc.api.v1.informes` (1.25.0): el informe individual de punta a punta y el consolidado.

Lo que se vigila: el ciclo pasa por el flujo del SGC, nadie aprueba lo suyo, quien no participa solo ve lo aprobado,
lo sensible no sale en el informe y el consolidado suma puntos.
"""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from sgc.api.v1 import ejecucion as ej
from sgc.api.v1 import informes as api
from sgc.api.v1 import verificacion as ver
from sgc.tests import factories

AUDITOR = "sgc-prueba-inf-auditor@example.com"
DPGC = "sgc-prueba-inf-dpgc@example.com"
AMBOS = "sgc-prueba-inf-ambos@example.com"
LECTOR = "sgc-prueba-inf-lector@example.com"
NOTA = "Falta la firma del comité en el acta revisada."
SENSIBLE = "Nota con datos de una persona concreta."


def _usuario(correo, *roles):
	if not frappe.db.exists("User", correo):
		frappe.get_doc({"doctype": "User", "email": correo, "first_name": correo.split("@")[0], "send_welcome_email": 0,
						"roles": [{"role": r} for r in roles]}).insert(ignore_permissions=True)


class IntegrationTestApiV1Informes(IntegrationTestCase):
	def setUp(self):
		self.addCleanup(frappe.set_user, "Administrator")
		_usuario(AUDITOR, "Auditor Interno")
		_usuario(DPGC, "DPGC")
		_usuario(AMBOS, "DPGC", "Auditor Interno")
		_usuario(LECTOR, "Decano/Director (lectura)")
		self.proceso = factories.crear_proceso(prefijo="TINF").name
		ps = factories.crear_programa_sede(prefijo="TINF")
		self.auditoria = frappe.get_doc({
			"doctype": "Auditoria", "titulo": "Auditoría TINF", "proceso": self.proceso, "programa_sede": ps.name,
			"fecha_plan": add_days(today(), 10),
			"equipo": [{"usuario": AUDITOR, "rol": "Auditor lider", "independiente_del_area": 1}],
			"criterios": [{"tipo_criterio": "Clausula norma", "referencia": "ISO 9001 9.2"}],
		}).insert(ignore_permissions=True).name
		frappe.get_doc({
			"doctype": "Lista Verificacion", "titulo": "Lista TINF", "auditoria": self.auditoria, "auditor": AUDITOR,
			"items": [
				{"tipo": "Registro", "codigo": "TINF-R01", "pregunta": "TINF-R01 · Calendario anual"},
				{"tipo": "Registro", "codigo": "TINF-R02", "pregunta": "TINF-R02 · Acta del comité"},
				{"tipo": "Registro", "codigo": "TINF-R03", "pregunta": "TINF-R03 · Expediente", "sensible": 1},
			],
		}).insert(ignore_permissions=True)
		frappe.set_user(AUDITOR)
		puntos = ej.iniciar(self.auditoria)["puntos"]
		for p, (resultado, nota) in zip(puntos, (("Conforme", "Visto el calendario aprobado."),
												 ("Conforme parcialmente", NOTA), ("No conforme", SENSIBLE)), strict=True):
			ej.guardar_punto(p["lista"], p["fila"], resultado=resultado, notas=nota)
		ej.finalizar(self.auditoria)
		frappe.set_user(DPGC)
		ver.verificar(self.auditoria, puntos=[p["campo"] for p in ver.verificacion()["puntos"]])

	def _fila(self):
		return next((f for f in api.informes()["informes"] if f["auditoria"] == self.auditoria), None)

	def _enviar(self, usuario=AUDITOR):
		frappe.set_user(usuario)
		return api.enviar(self.auditoria, "Resumen.", "Conclusiones.", "Recomendaciones.")["informe"]["nombre"]

	def test_ciclo_del_informe(self):
		frappe.set_user(AUDITOR)
		f = self._fila()
		self.assertEqual((f["grupo"], f["informe"], f["acciones"]), ("redactar", None, ["redactar"]))
		r = api.guardar(self.auditoria, "Cumple <casi> todo.\nSegunda línea.", "Concluye.", "Recomienda.")
		self.assertEqual(r["informe"]["estado"], "Borrador")
		self.assertEqual(r["informe"]["resumen"], "Cumple <casi> todo.\nSegunda línea.")
		self.assertEqual(frappe.db.get_value("Auditoria", self.auditoria, "estado"), "Verificada")
		informe = api.enviar(self.auditoria, r["informe"]["resumen"], "Concluye.", "Recomienda.")["informe"]
		self.assertEqual(informe["estado"], "En revision")
		self.assertEqual(self._fila()["acciones"], [])

		frappe.set_user(DPGC)
		f = self._fila()
		self.assertEqual(f["grupo"], "aprobar")
		self.assertIn("aprobar_informe", f["acciones"])
		self.assertIn("devolver_informe", f["acciones"])
		ver.aprobar_informe(informe["nombre"])
		f = self._fila()
		self.assertEqual((f["grupo"], f["oficial"]), ("aprobados", True))
		self.assertIn("distribuir", f["acciones"])
		with self.assertRaises(frappe.ValidationError):
			api.distribuir(informe["nombre"], "")
		api.distribuir(informe["nombre"], "Decanato y dirección de escuela")
		doc = frappe.get_doc("Informe Auditoria", informe["nombre"])
		self.assertEqual((doc.estado, doc.distribuido_por), ("Distribuido", DPGC))
		self.assertEqual(doc.recomendaciones, "Recomienda.")

	def test_devuelto_vuelve_a_redactarse(self):
		informe = self._enviar()
		frappe.set_user(DPGC)
		ver.devolver_informe(informe, "Detalle el resumen.")
		frappe.set_user(AUDITOR)
		f = self._fila()
		self.assertEqual((f["grupo"], f["acciones"]), ("redactar", ["redactar"]))
		self.assertEqual(f["informe"]["observaciones"], "Detalle el resumen.")
		self.assertEqual(api.enviar(self.auditoria, "Mejor.", "C.", "R.")["informe"]["estado"], "En revision")

	def test_la_dpgc_auditora_redacta_pero_no_aprueba_lo_suyo(self):
		informe = self._enviar(AMBOS)
		f = self._fila()
		self.assertNotIn("aprobar_informe", f["acciones"])
		self.assertTrue(f["sin_aprobar"])
		with self.assertRaises(frappe.ValidationError):
			ver.aprobar_informe(informe)

	def test_quien_no_participa_solo_ve_lo_aprobado(self):
		informe = self._enviar()
		frappe.set_user(LECTOR)
		self.assertIsNone(self._fila())
		with self.assertRaises(frappe.PermissionError):
			api.redaccion(self.auditoria)
		with self.assertRaises(frappe.PermissionError):
			api.guardar(self.auditoria, "x", "x", "x")
		frappe.set_user(DPGC)
		ver.aprobar_informe(informe)
		frappe.set_user(LECTOR)
		self.assertEqual(self._fila()["acciones"], [])
		self.assertFalse(api.redaccion(self.auditoria)["puede_redactar"])

	def test_la_propuesta_sale_de_las_cifras_y_calla_lo_sensible(self):
		frappe.set_user(AUDITOR)
		r = api.redaccion(self.auditoria)
		self.assertTrue(r["puede_redactar"])
		self.assertIn("50 % (1.5 de 3 puntos)", r["propuesta"]["resumen"])
		self.assertIn("- Acta del comité", r["propuesta"]["conclusiones"])
		self.assertIn(NOTA, r["propuesta"]["recomendaciones"])
		self.assertNotIn(SENSIBLE, frappe.as_json(r["propuesta"]) + frappe.as_json(r["atencion"]))
		self.assertEqual([a["codigo"] for a in r["atencion"]], ["TINF-R02", "TINF-R03"])

	def test_el_pdf_lleva_el_detalle_sin_lo_sensible(self):
		informe = self._enviar()
		html = frappe.get_print("Informe Auditoria", informe, "Informe de Auditoria")
		self.assertIn("Borrador – no oficial", html)
		self.assertIn("Registros evaluados (3)", html)
		self.assertIn(NOTA, html)
		self.assertNotIn(SENSIBLE, html)
		self.assertIn("Recomendaciones.", html)

	def test_consolidado(self):
		frappe.set_user(DPGC)
		c = api.consolidado(proceso=self.proceso)
		self.assertEqual((c["cobertura"]["programadas"], c["cobertura"]["incluidas"], c["oficial"]), (1, 1, False))
		self.assertEqual((c["total"]["puntos"], c["total"]["posibles"], c["total"]["cumplimiento"]), (1.5, 3, 50))
		self.assertEqual([(c["total"][k]) for k in ("conformes", "parciales", "no_conformes")], [1, 1, 1])
		self.assertEqual([i["nota"] for i in c["incumplimientos"]], [NOTA, None])
		self.assertEqual(api.consolidado(proceso=self.proceso, solo_oficiales=1)["cobertura"]["incluidas"], 0)
		html = frappe.render_template(api.PLANTILLA, {"d": c, "porcentaje": api.porcentaje, "hoy": today()}, is_path=True)
		self.assertIn("Preliminar – no oficial", html)
		self.assertNotIn(SENSIBLE, html)

	def test_metodos_y_descargas(self):
		metodos = frappe.allowed_http_methods_for_whitelisted_func
		for nombre in ("sgc.api.v1.informes.informes", "sgc.api.v1.informes.redaccion", "sgc.api.v1.informes.consolidado",
					   "sgc.api.v1.informes.pdf", "sgc.api.v1.informes.consolidado_pdf"):
			self.assertEqual(metodos[frappe.get_attr(nombre)], ["GET"], nombre)
		for nombre in ("sgc.api.v1.informes.guardar", "sgc.api.v1.informes.enviar", "sgc.api.v1.informes.distribuir"):
			self.assertEqual(metodos[frappe.get_attr(nombre)], ["POST"], nombre)
		informe = self._enviar()
		with patch("frappe.get_print", return_value=b"%PDF-1") as imprimir:
			api.pdf(informe)
		self.assertEqual(imprimir.call_args.kwargs["print_format"], "Informe de Auditoria")
		self.assertEqual((frappe.local.response.type, frappe.local.response.filename), ("pdf", f"{informe}.pdf"))
		with patch("frappe.utils.pdf.get_chrome_pdf", return_value=b"%PDF-1") as generar:
			api.consolidado_pdf(proceso=self.proceso)
		self.assertIn("Informe consolidado de auditoría interna", generar.call_args.args[1])

	def test_el_porcentaje_no_sube_al_entero(self):
		self.assertEqual(api.porcentaje(89.96), "89.96 %")
		self.assertEqual(api.porcentaje(90), "90 %")
		self.assertEqual(api.porcentaje(93.3333), "93.3 %")

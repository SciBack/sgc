"""Contrato de `sgc.api.v1.seguimiento` (1.26.0): del hallazgo a la acción atendida.

Lo que se vigila: un hallazgo entra cuando se aprueba su informe, no se presenta sin evidencia, la observación vuelve al
responsable con lo que falta, nadie revisa lo que registró y cada quien ve solo lo de su programa.
"""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from sgc.api.v1 import ejecucion as ej
from sgc.api.v1 import informes as inf
from sgc.api.v1 import seguimiento as api
from sgc.api.v1 import verificacion as ver
from sgc.permissions import otorgar_programa
from sgc.tests import factories

AUDITOR = "sgc-prueba-seg-auditor@example.com"
CALIDAD = "sgc-prueba-seg-calidad@example.com"
AJENO = "sgc-prueba-seg-ajeno@example.com"
DPGC = "sgc-prueba-seg-dpgc@example.com"
AMBOS = "sgc-prueba-seg-ambos@example.com"
ACCION = "Actualizar el acta y firmarla en comité."


def _usuario(correo, *roles):
	if not frappe.db.exists("User", correo):
		frappe.get_doc({"doctype": "User", "email": correo, "first_name": correo.split("@")[0], "send_welcome_email": 0,
						"roles": [{"role": r} for r in roles]}).insert(ignore_permissions=True)


class IntegrationTestApiV1Seguimiento(IntegrationTestCase):
	def setUp(self):
		self.addCleanup(frappe.set_user, "Administrator")
		_usuario(AUDITOR, "Auditor Interno")
		_usuario(CALIDAD, "Miembro de Comité de Calidad")
		_usuario(AJENO, "Miembro de Comité de Calidad")
		_usuario(DPGC, "DPGC")
		_usuario(AMBOS, "DPGC", "Miembro de Comité de Calidad")
		self.ps = factories.crear_programa_sede(codigo="TSEG-PS-1", prefijo="TSEG1")
		otro = factories.crear_programa_sede(codigo="TSEG-PS-2", prefijo="TSEG2")
		otorgar_programa(CALIDAD, self.ps.name)
		otorgar_programa(AJENO, otro.name)
		self.auditoria = frappe.get_doc({
			"doctype": "Auditoria", "titulo": "Auditoría TSEG", "proceso": factories.crear_proceso(prefijo="TSEG").name,
			"programa_sede": self.ps.name, "fecha_plan": today(), "fecha_compromiso": add_days(today(), 10),
			"equipo": [{"usuario": AUDITOR, "rol": "Auditor lider", "independiente_del_area": 1}],
			"criterios": [{"tipo_criterio": "Clausula norma", "referencia": "ISO 9001 9.2"}],
		}).insert(ignore_permissions=True).name
		frappe.get_doc({"doctype": "Lista Verificacion", "titulo": "Lista TSEG", "auditoria": self.auditoria,
						"auditor": AUDITOR, "items": [
							{"tipo": "Registro", "codigo": "TSEG-R01", "pregunta": "TSEG-R01 · Acta del comité"},
							{"tipo": "Registro", "codigo": "TSEG-R02", "pregunta": "TSEG-R02 · Calendario"}],
						}).insert(ignore_permissions=True)
		frappe.set_user(AUDITOR)
		puntos = ej.iniciar(self.auditoria)["puntos"]
		for p, resultado in zip(puntos, ("Observacion", "No conforme"), strict=True):
			ej.guardar_punto(p["lista"], p["fila"], resultado=resultado, notas="Falta la firma del comité en el acta.")
		ej.generar_hallazgos(self.auditoria)
		ej.finalizar(self.auditoria)
		frappe.set_user(DPGC)
		ver.verificar(self.auditoria, puntos=[p["campo"] for p in ver.verificacion()["puntos"]])
		frappe.set_user(AUDITOR)
		self.informe = inf.enviar(self.auditoria, "Resumen.", "Conclusiones.", "Recomendaciones.")["informe"]["nombre"]
		self.obs, self.nc = (frappe.db.get_value("Hallazgo Auditoria", {"auditoria": self.auditoria, "tipo": ["like", t]})
							 for t in ("Observacion", "No conformidad%"))

	def _aprobar(self):
		frappe.set_user(DPGC)
		ver.aprobar_informe(self.informe)

	def _items(self, usuario):
		frappe.set_user(usuario)
		return {i["hallazgo"]: i for i in api.seguimiento()["items"] if i["auditoria"] == self.auditoria}

	def _presentada(self, hallazgo=None, usuario=CALIDAD):
		hallazgo = hallazgo or self.obs
		frappe.set_user(usuario)
		api.guardar(hallazgo, ACCION)
		api.adjuntar(hallazgo, "Acta firmada", enlace="https://example.com/acta")
		return api.presentar(hallazgo)

	def test_entra_cuando_se_aprueba_el_informe(self):
		self.assertEqual(self._items(CALIDAD), {})
		self.assertGreaterEqual(api.seguimiento()["esperan_informe"], 2)
		with self.assertRaises(frappe.PermissionError):
			api.guardar(self.obs, ACCION)
		self._aprobar()
		i = self._items(CALIDAD)[self.obs]
		self.assertEqual((i["estado"], i["grupo"], i["accion"], i["registro"]), ("por_atender", "atencion", None, "TSEG-R01"))
		self.assertEqual((i["vence"], i["puede"]), (str(add_days(today(), api.dias_de_plazo())), ["atender"]))

	def test_cada_responsable_ve_solo_su_programa(self):
		self._aprobar()
		self.assertEqual(self._items(AJENO), {})
		with self.assertRaises(frappe.PermissionError):
			api.detalle(self.obs)
		self.assertEqual(len(self._items(DPGC)), 2)
		self.assertEqual(self._items(DPGC)[self.obs]["puede"], [])

	def test_de_la_accion_a_atendida(self):
		self._aprobar()
		frappe.set_user(CALIDAD)
		d = api.guardar(self.obs, ACCION)
		self.assertEqual((d["estado"], d["accion"]["estado"], d["accion"]["responsable"]), ("en_proceso", "En ejecucion", CALIDAD))
		with self.assertRaises(frappe.ValidationError):
			api.presentar(self.obs)
		with self.assertRaises(frappe.ValidationError):
			api.guardar(self.obs, ACCION, fecha=add_days(today(), 300))
		api.adjuntar(self.obs, "Acta sin firma", enlace="https://example.com/a")
		primera = api.detalle(self.obs)["evidencias_lista"][0]["nombre"]
		d = api.adjuntar(self.obs, "Acta firmada", enlace="https://example.com/b", reemplaza=primera)
		self.assertEqual([e["vigente"] for e in d["evidencias_lista"]], [False, True])
		self.assertEqual(d["evidencias"], 1)
		d = api.presentar(self.obs)
		self.assertEqual((d["estado"], d["grupo"], d["puede"], d["fuera_de_plazo"]), ("presentada", "revision", [], False))
		with self.assertRaises(frappe.ValidationError):
			api.guardar(self.obs, ACCION + " Otra vez.")

		self.assertEqual(self._items(DPGC)[self.obs]["puede"], ["revisar"])
		with self.assertRaises(frappe.ValidationError):
			api.revisar(self.obs, "observada", "no")
		d = api.revisar(self.obs, "observada", "Falta la firma del director.")
		self.assertEqual((d["estado"], d["accion"]["observacion"]), ("observada", "Falta la firma del director."))
		self.assertTrue(any("Falta la firma del director." in h["texto"] for h in d["historial"]))

		frappe.set_user(CALIDAD)
		self.assertIsNone(api.presentar(self.obs)["accion"]["observacion"])
		frappe.set_user(DPGC)
		d = api.revisar(self.obs, "atendida")
		self.assertEqual((d["estado"], d["puede"]), ("atendida", []))
		self.assertEqual(frappe.db.get_value("Accion Mejora", d["accion"]["nombre"], "verificada_por"), DPGC)
		self.assertEqual(frappe.db.get_value("Hallazgo Auditoria", self.obs, "estado"), "Cerrado")

	def test_la_no_conformidad_no_se_cierra_desde_aqui(self):
		self._aprobar()
		self._presentada(self.nc)
		frappe.set_user(DPGC)
		self.assertEqual(api.revisar(self.nc, "atendida")["estado"], "atendida")
		self.assertNotEqual(frappe.db.get_value("Hallazgo Auditoria", self.nc, "estado"), "Cerrado")

	def test_nadie_revisa_lo_que_registro(self):
		self._aprobar()
		d = self._presentada(usuario=AMBOS)
		self.assertEqual(d["puede"], [])
		self.assertTrue(d["sin_revisar"])
		with self.assertRaises(frappe.ValidationError):
			api.revisar(self.obs, "atendida")

	def test_vencida_y_presentada_fuera_de_plazo(self):
		self._aprobar()
		frappe.set_user(CALIDAD)
		nombre = api.guardar(self.obs, ACCION)["accion"]["nombre"]
		frappe.db.set_value("Accion Mejora", nombre, "fecha_compromiso", add_days(today(), -2))
		i = self._items(CALIDAD)[self.obs]
		self.assertEqual((i["estado"], i["grupo"], i["dias"], i["puede"]), ("vencida", "vencidos", -2, ["atender"]))
		api.adjuntar(self.obs, "Acta", enlace="https://example.com/a")
		self.assertTrue(api.presentar(self.obs)["fuera_de_plazo"])

	def test_metodos_http(self):
		metodos = frappe.allowed_http_methods_for_whitelisted_func
		for nombre in ("sgc.api.v1.seguimiento.seguimiento", "sgc.api.v1.seguimiento.detalle"):
			self.assertEqual(metodos[frappe.get_attr(nombre)], ["GET"], nombre)
		for nombre in ("sgc.api.v1.seguimiento.guardar", "sgc.api.v1.seguimiento.adjuntar",
					   "sgc.api.v1.seguimiento.presentar", "sgc.api.v1.seguimiento.revisar"):
			self.assertEqual(metodos[frappe.get_attr(nombre)], ["POST"], nombre)

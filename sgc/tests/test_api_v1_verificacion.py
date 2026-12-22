# Copyright (c) 2026, SciBack and Contributors
# See license.txt

"""Pruebas de `sgc.api.v1.verificacion` y del envío del informe (`sgc.api.v1.ejecucion.enviar_informe`), 1.22.0.

El ciclo entero pasa por el flujo: el auditor finaliza; la DPGC verifica (con los cinco puntos) o devuelve con los
puntos a corregir; el auditor envía el informe; la DPGC lo aprueba (o lo devuelve) y cierra. Cada fila dice en qué
grupo y paso está y qué acciones ofrece el flujo a quien llama; «Cerrar» solo con el informe aprobado.
"""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from sgc.api.v1 import ejecucion as ej
from sgc.api.v1 import verificacion as api
from sgc.sgc_auditoria.doctype.auditoria.auditoria import PUNTOS_VERIFICACION
from sgc.tests import factories

AUDITOR = "sgc-prueba-verif-auditor@example.com"
DPGC = "sgc-prueba-verif-dpgc@example.com"
NOTA = "Sustentado con el acta firmada de la comisión."


def _usuario(correo, *roles):
	if frappe.db.exists("User", correo):
		return
	u = frappe.get_doc({"doctype": "User", "email": correo, "first_name": correo.split("@")[0],
						"send_welcome_email": 0})
	for rol in roles:
		u.append("roles", {"role": rol})
	u.insert(ignore_permissions=True)


class IntegrationTestApiV1Verificacion(IntegrationTestCase):
	def setUp(self):
		self.addCleanup(frappe.set_user, "Administrator")
		_usuario(AUDITOR, "Auditor Interno")
		_usuario(DPGC, "DPGC")
		proceso = factories.crear_proceso(prefijo="TVER").name
		ps = factories.crear_programa_sede(prefijo="TVER")
		self.auditoria = frappe.get_doc({
			"doctype": "Auditoria", "titulo": "Auditoría TVER", "proceso": proceso, "programa_sede": ps.name,
			"fecha_plan": add_days(today(), 10),
			"equipo": [{"usuario": AUDITOR, "rol": "Auditor lider", "independiente_del_area": 1}],
			"criterios": [{"tipo_criterio": "Clausula norma", "referencia": "ISO 9001 9.2"}],
		}).insert(ignore_permissions=True).name
		self.lista = frappe.get_doc({
			"doctype": "Lista Verificacion", "titulo": "Lista TVER", "auditoria": self.auditoria, "auditor": AUDITOR,
			"items": [
				{"tipo": "Registro", "codigo": "TVER-PR-01-R01", "pregunta": "TVER-PR-01-R01 · Calendario anual"},
				{"tipo": "Registro", "codigo": "TVER-PR-01-R02", "pregunta": "TVER-PR-01-R02 · Acta del comité"},
			],
		}).insert(ignore_permissions=True).name
		# El auditor la ejecuta entera.
		frappe.set_user(AUDITOR)
		e = ej.iniciar(self.auditoria)
		for p in e["puntos"]:
			ej.guardar_punto(p["lista"], p["fila"], resultado="Conforme", notas=NOTA)
		ej.finalizar(self.auditoria)
		self.puntos = [p["fila"] for p in e["puntos"]]

	def _fila(self):
		return next(f for f in api.verificacion()["auditorias"] if f["auditoria"] == self.auditoria)

	def _estado(self):
		return frappe.db.get_value("Auditoria", self.auditoria, "estado")

	def test_el_ciclo_completo_pasa_por_el_flujo(self):
		frappe.set_user(DPGC)
		r = api.verificacion()
		self.assertTrue(r["dpgc"])
		self.assertEqual(len(r["puntos"]), 5)
		f = self._fila()
		self.assertEqual((f["grupo"], f["paso"]), ("pendientes", None))
		self.assertIn("verificar", f["acciones"])

		campos = [p["campo"] for p in r["puntos"]]
		with self.assertRaises(frappe.ValidationError):  # faltan puntos de la verificación
			api.verificar(self.auditoria, puntos=campos[:3])
		api.verificar(self.auditoria, puntos=campos, comentario="Conforme.")
		self.assertEqual(self._estado(), "Verificada")
		self.assertEqual(frappe.db.get_value("Auditoria", self.auditoria, "verificado_por"), DPGC)
		self.assertEqual(self._fila()["paso"], "esperando_informe")

		frappe.set_user(AUDITOR)
		self.assertTrue(ej.ejecucion(self.auditoria)["puede"]["enviar_informe"])
		e = ej.enviar_informe(self.auditoria, "La escuela cumple los registros.")
		self.assertEqual((e["informe"]["estado"], e["auditoria"]["estado"]), ("En revision", "Informe emitido"))

		frappe.set_user(DPGC)
		f = self._fila()
		self.assertEqual(f["paso"], "aprobar_informe")
		self.assertNotIn("cerrar", f["acciones"])  # sin el informe aprobado no se ofrece
		self.assertIn("aprobar_informe", f["acciones"])
		api.aprobar_informe(f["informe"]["nombre"])
		f = self._fila()
		self.assertEqual(f["paso"], "cerrar")
		self.assertIn("cerrar", f["acciones"])
		api.cerrar(self.auditoria)
		self.assertEqual(self._estado(), "Cerrada")
		self.assertEqual(self._fila()["grupo"], "cerradas")

	def test_devolver_marca_los_puntos_y_vuelve_al_auditor(self):
		frappe.set_user(DPGC)
		with self.assertRaises(frappe.ValidationError):  # sin motivo
			api.devolver(self.auditoria, motivo="", puntos=[self.puntos[0]])
		api.devolver(self.auditoria, motivo="Falta sustentar el calendario.", puntos=[self.puntos[0]],
					 plazo=add_days(today(), 5))
		self.assertEqual(self._estado(), "En ejecucion")
		f = self._fila()
		self.assertEqual(f["grupo"], "devueltas")
		self.assertEqual(f["motivo_devolucion"], "Falta sustentar el calendario.")
		frappe.set_user(AUDITOR)
		e = ej.ejecucion(self.auditoria)
		editables = [p["fila"] for p in e["puntos"] if p["editable"]]
		self.assertEqual(editables, [self.puntos[0]])  # solo el devuelto se corrige

	def test_el_informe_devuelto_vuelve_al_auditor_y_se_reenvia(self):
		frappe.set_user(DPGC)
		api.verificar(self.auditoria, puntos=[p["campo"] for p in api.verificacion()["puntos"]])
		frappe.set_user(AUDITOR)
		informe = ej.enviar_informe(self.auditoria, "Primera versión.")["informe"]["nombre"]
		frappe.set_user(DPGC)
		with self.assertRaises(frappe.ValidationError):  # sin observaciones
			api.devolver_informe(informe, "")
		api.devolver_informe(informe, "Detalle las observaciones.")
		self.assertEqual(self._fila()["paso"], "informe_devuelto")
		frappe.set_user(AUDITOR)
		e = ej.ejecucion(self.auditoria)
		self.assertTrue(e["puede"]["enviar_informe"])
		self.assertEqual(e["informe"]["observaciones"], "Detalle las observaciones.")
		e = ej.enviar_informe(self.auditoria, "Segunda versión con las observaciones.")
		self.assertEqual(e["informe"]["nombre"], informe)  # el mismo informe, corregido
		self.assertEqual(e["informe"]["estado"], "En revision")

	def test_el_auditor_no_ve_acciones_de_la_dpgc(self):
		frappe.set_user(AUDITOR)
		r = api.verificacion()
		self.assertFalse(r["dpgc"])
		self.assertNotIn("verificar", self._fila()["acciones"])

	def test_grupo_y_paso(self):
		self.assertEqual(api.grupo_de("En ejecucion", 0), None)
		self.assertEqual(api.grupo_de("En ejecucion", 1), "devueltas")
		self.assertEqual(api.paso_de("Verificada", None), "esperando_informe")
		self.assertEqual(api.paso_de("Informe emitido", {"estado": "Aprobado"}), "cerrar")

	def test_metodos_http(self):
		from frappe import allowed_http_methods_for_whitelisted_func as metodos

		self.assertEqual(metodos[frappe.get_attr("sgc.api.v1.verificacion.verificacion")], ["GET"])
		for nombre in ("sgc.api.v1.verificacion.verificar", "sgc.api.v1.verificacion.devolver",
					   "sgc.api.v1.verificacion.aprobar_informe", "sgc.api.v1.verificacion.devolver_informe",
					   "sgc.api.v1.verificacion.cerrar", "sgc.api.v1.verificacion.reabrir",
					   "sgc.api.v1.ejecucion.enviar_informe"):
			self.assertEqual(metodos[frappe.get_attr(nombre)], ["POST"], nombre)

	def test_quien_la_programo_puede_verificarla_y_cerrarla(self):
		"""Crear el registro es programar, no auditar: Frappe bloqueaba por ser su dueño (1.26.0)."""
		frappe.db.set_value("Auditoria", self.auditoria, "owner", DPGC)
		frappe.set_user(DPGC)
		api.verificar(self.auditoria, puntos=list(PUNTOS_VERIFICACION))
		frappe.set_user(AUDITOR)
		informe = ej.enviar_informe(self.auditoria, "Resumen.")["informe"]["nombre"]
		frappe.set_user(DPGC)
		api.aprobar_informe(informe)
		api.cerrar(self.auditoria)
		self.assertEqual(frappe.db.get_value("Auditoria", self.auditoria, "estado"), "Cerrada")

	def test_quien_la_audito_no_la_verifica_aunque_salga_del_equipo(self):
		frappe.set_user("Administrator")
		frappe.get_doc("User", AUDITOR).add_roles("DPGC")
		self.addCleanup(lambda: frappe.get_doc("User", AUDITOR).remove_roles("DPGC"))
		frappe.set_user(AUDITOR)
		with self.assertRaises(frappe.ValidationError):
			api.verificar(self.auditoria, puntos=list(PUNTOS_VERIFICACION))
		frappe.set_user("Administrator")
		frappe.db.set_value("Equipo Auditoria", {"parent": self.auditoria}, "usuario", DPGC)
		frappe.clear_document_cache("Auditoria", self.auditoria)
		frappe.set_user(AUDITOR)
		with self.assertRaises(frappe.ValidationError):
			api.verificar(self.auditoria, puntos=list(PUNTOS_VERIFICACION))
		self.assertEqual(frappe.db.get_value("Auditoria", self.auditoria, "estado"), "Ejecutada")

# Copyright (c) 2026, SciBack and Contributors
# See license.txt

"""Pruebas de `sgc.api.v1.resultados` (1.23.0): resultados por proceso y carga de los auditores.

Los resultados de un proceso cuentan las auditorías terminadas, suman puntos (no promedian porcentajes), agrupan
por programa o, sin programa, por campus (lo que dice el título tras «·»), y traen cada indicador del proceso con su
valor y su resultado en cada auditoría. La carga cuenta a cada miembro del equipo por estado de sus auditorías.
"""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from sgc.api.v1 import ejecucion as ej
from sgc.api.v1 import resultados as api
from sgc.tests import factories

AUDITOR = "sgc-prueba-res-auditor@example.com"
DPGC = "sgc-prueba-res-dpgc@example.com"
LIBRE = "sgc-prueba-res-libre@example.com"
NOTA = "Sustentado con el acta firmada de la comisión."
CLAVES = {"umbrales", "filtros", "proceso", "agrupado_por", "resumen", "auditorias", "indicadores"}
CLAVES_FILA = {
	"auditoria", "etiqueta", "programa", "sede_nombre", "estado", "oficial", "periodo", "fecha_fin", "puntos",
	"posibles", "cumplimiento", "conformes", "parciales", "no_conformes", "no_aplica", "indicadores_con_dato",
	"indicadores_en_meta",
}
CLAVES_CARGA = {"usuario", "nombre", "unidad", "total", "pendientes", "en_curso", "devueltas", "finalizadas", "vencidas"}


def _usuario(correo, *roles):
	if frappe.db.exists("User", correo):
		return
	u = frappe.get_doc({"doctype": "User", "email": correo, "first_name": correo.split("@")[0],
						"send_welcome_email": 0})
	for rol in roles:
		u.append("roles", {"role": rol})
	u.insert(ignore_permissions=True)


class IntegrationTestApiV1Resultados(IntegrationTestCase):
	def setUp(self):
		self.addCleanup(frappe.set_user, "Administrator")
		_usuario(AUDITOR, "Auditor Interno")
		_usuario(DPGC, "DPGC")
		_usuario(LIBRE, "Auditor Interno")
		self.proceso = factories.crear_proceso(prefijo="TRES").name
		ps = factories.crear_programa_sede(prefijo="TRES")
		self.terminada = self._auditoria("Auditoría TRES", ps.name)
		self.pendiente = self._auditoria("Auditoría TRES 2", None)
		frappe.set_user(AUDITOR)
		e = ej.iniciar(self.terminada)
		for p in e["puntos"]:
			if p["tipo"] == "Indicador":
				ej.guardar_punto(p["lista"], p["fila"], valor_v1=9, valor_v2=10, notas=NOTA)
			elif p["codigo"].endswith("R01"):
				ej.guardar_punto(p["lista"], p["fila"], resultado="Conforme", notas=NOTA)
			else:
				ej.guardar_punto(p["lista"], p["fila"], resultado="Conforme parcialmente", notas=NOTA)
		ej.finalizar(self.terminada)
		frappe.set_user("Administrator")

	def _auditoria(self, titulo, programa_sede):
		nombre = frappe.get_doc({
			"doctype": "Auditoria", "titulo": titulo, "proceso": self.proceso, "programa_sede": programa_sede,
			"fecha_plan": add_days(today(), 10),
			"equipo": [{"usuario": AUDITOR, "rol": "Auditor lider", "independiente_del_area": 1}],
			"criterios": [{"tipo_criterio": "Clausula norma", "referencia": "ISO 9001 9.2"}],
		}).insert(ignore_permissions=True).name
		frappe.get_doc({
			"doctype": "Lista Verificacion", "titulo": f"Lista {titulo}", "auditoria": nombre, "auditor": AUDITOR,
			"items": [
				{"tipo": "Registro", "codigo": "TRES-PR-01-R01", "pregunta": "TRES-PR-01-R01 · Calendario anual"},
				{"tipo": "Registro", "codigo": "TRES-PR-01-R02", "pregunta": "TRES-PR-01-R02 · Acta del comité"},
				{"tipo": "Indicador", "codigo": "TRES-PR-01-I01", "pregunta": "TRES-PR-01-I01 · Competencias con logro",
				 "calculo": "Porcentaje (V1/V2)", "variable_1": "Con logro", "variable_2": "Total",
				 "valor_meta": 100, "sentido": "Igual"},
			],
		}).insert(ignore_permissions=True)
		return nombre

	def test_sin_proceso_solo_trae_los_filtros(self):
		frappe.set_user(DPGC)
		r = api.por_proceso()
		self.assertEqual(set(r), CLAVES)
		self.assertIsNone(r["proceso"])
		self.assertEqual(r["auditorias"], [])
		self.assertIn(self.proceso, [p["value"] for p in r["filtros"]["procesos"]])

	def test_resultados_de_un_proceso(self):
		frappe.set_user(DPGC)
		r = api.por_proceso(proceso=self.proceso)
		self.assertEqual(r["proceso"]["codigo"], self.proceso)
		# Solo la terminada: la planificada no tiene resultados que mostrar.
		self.assertEqual([a["auditoria"] for a in r["auditorias"]], [self.terminada])
		fila = r["auditorias"][0]
		self.assertEqual(set(fila), CLAVES_FILA)
		self.assertEqual(r["agrupado_por"], "programa")
		self.assertFalse(fila["oficial"])
		# Conforme (1) + Conforme parcialmente (0,5) de 2: 75 %; el indicador no suma puntos.
		self.assertEqual((fila["puntos"], fila["posibles"]), (1.5, 2.0))
		self.assertEqual(r["resumen"]["cumplimiento"], 75.0)
		self.assertEqual((r["resumen"]["indicadores_con_dato"], r["resumen"]["indicadores_en_meta"]), (1, 0))
		self.assertEqual(len(r["indicadores"]), 1)
		valor = r["indicadores"][0]["por_auditoria"][self.terminada]
		self.assertEqual((valor["valor"], valor["resultado"]), (90.0, "No conforme"))

	def test_filtra_por_periodo(self):
		frappe.set_user(DPGC)
		self.assertEqual(api.por_proceso(proceso=self.proceso, periodo="NO-EXISTE")["auditorias"], [])

	def test_etiqueta_por_campus(self):
		self.assertEqual(api.etiqueta({"auditoria": "A", "programa_sede": None, "programa": "x",
									   "titulo": "Evaluación del docente · Gabinete Pedagógico - Sede Norte"}),
						 "Gabinete Pedagógico - Sede Norte")
		self.assertEqual(api.etiqueta({"auditoria": "A", "programa_sede": "PS", "programa": "Enfermería",
									   "sede_nombre": "Sede Norte", "titulo": ""}), "Enfermería · Norte")

	def test_carga_por_auditor(self):
		frappe.set_user(DPGC)
		r = api.carga()
		self.assertTrue(r["dpgc"])
		filas = {a["usuario"]: a for a in r["auditores"]}
		self.assertEqual(set(filas[AUDITOR]), CLAVES_CARGA)
		yo = filas[AUDITOR]
		self.assertEqual((yo["total"], yo["pendientes"], yo["finalizadas"]), (2, 1, 1))
		# La DPGC ve también a los auditores sin auditorías, para repartir la carga.
		self.assertEqual(filas[LIBRE]["total"], 0)

	def test_el_auditor_no_ve_a_los_auditores_sin_carga(self):
		frappe.set_user(AUDITOR)
		r = api.carga()
		self.assertFalse(r["dpgc"])
		self.assertNotIn(LIBRE, [a["usuario"] for a in r["auditores"]])

	def test_metodos_http(self):
		from frappe import allowed_http_methods_for_whitelisted_func as metodos

		for nombre in ("sgc.api.v1.resultados.por_proceso", "sgc.api.v1.resultados.carga"):
			self.assertEqual(metodos[frappe.get_attr(nombre)], ["GET"], nombre)

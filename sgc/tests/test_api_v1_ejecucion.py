# Copyright (c) 2026, SciBack and Contributors
# See license.txt

"""Pruebas de `sgc.api.v1.ejecucion` (la pantalla de ejecución de una auditoría, 1.21.0).

- ejecucion: contrato de la respuesta; un punto por fila con su código; qué puede hacer quien llama.
- Las escrituras pasan por el núcleo: iniciar y finalizar aplican el flujo; guardar un punto guarda la lista con sus
  reglas (V1/V2 frente a la meta, nota mínima, lista sin iniciar); finalizar no pasa con puntos pendientes.
- pendientes(): lo que falta para finalizar, con el mismo criterio que `_validar_cierre`.
- Lectura por GET; escrituras por POST.
"""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from sgc.api.v1 import ejecucion as api
from sgc.tests import factories

CLAVES = {
	"auditoria", "puede", "nota_minima", "umbrales", "puntos", "hallazgos", "resumen", "pendientes", "informe",
}
CLAVES_PUNTO = {
	"lista", "fila", "procedimiento", "orden", "tipo", "codigo", "nombre", "pregunta", "resultado", "notas",
	"evidencia_vista", "evidencia", "evidencia_obligatoria", "sensible", "devuelto", "editable", "hallazgo", "calculo",
	"variable_1", "valor_v1", "variable_2", "valor_v2", "valor_obtenido", "meta", "sentido",
}
NOTA = "No se encontró el documento firmado por la comisión."


class IntegrationTestApiV1Ejecucion(IntegrationTestCase):
	def setUp(self):
		self.addCleanup(frappe.set_user, "Administrator")
		proceso = factories.crear_proceso(prefijo="TEJE").name
		ps = factories.crear_programa_sede(prefijo="TEJE")
		self.auditoria = frappe.get_doc({
			"doctype": "Auditoria", "titulo": "Auditoría TEJE", "proceso": proceso, "programa_sede": ps.name,
			"fecha_plan": add_days(today(), 10),
			"equipo": [{"usuario": "Administrator", "rol": "Auditor lider", "independiente_del_area": 1}],
			"criterios": [{"tipo_criterio": "Clausula norma", "referencia": "ISO 9001 9.2"}],
		}).insert(ignore_permissions=True).name
		self.lista = frappe.get_doc({
			"doctype": "Lista Verificacion", "titulo": "Lista TEJE", "auditoria": self.auditoria,
			"items": [
				{"tipo": "Registro", "codigo": "TEJE-PR-01-R01", "pregunta": "TEJE-PR-01-R01 · Calendario anual"},
				{"tipo": "Registro", "codigo": "TEJE-PR-01-R02", "pregunta": "TEJE-PR-01-R02 · Acta del comité"},
				{"tipo": "Indicador", "codigo": "TEJE-PR-01-I01", "pregunta": "TEJE-PR-01-I01 · Competencias con logro",
				 "calculo": "Porcentaje (V1/V2)", "variable_1": "Con logro", "variable_2": "Total",
				 "valor_meta": 100, "sentido": "Igual"},
			],
		}).insert(ignore_permissions=True).name

	def _punto(self, e, codigo):
		return next(p for p in e["puntos"] if p["codigo"] == codigo)

	def test_respeta_el_contrato(self):
		e = api.ejecucion(self.auditoria)
		self.assertEqual(set(e), CLAVES)
		self.assertEqual(len(e["puntos"]), 3)
		for p in e["puntos"]:
			self.assertEqual(set(p), CLAVES_PUNTO)
		self.assertEqual(e["auditoria"]["estado"], "Planificada")
		self.assertIsNone(e["informe"])
		self.assertFalse(e["puede"]["enviar_informe"])
		self.assertTrue(e["puede"]["iniciar"])
		self.assertFalse(e["puede"]["editar"])  # sin iniciar no se evalúa
		self.assertEqual(self._punto(e, "TEJE-PR-01-R01")["nombre"], "Calendario anual")
		self.assertEqual(self._punto(e, "TEJE-PR-01-I01")["meta"], 100)
		self.assertEqual(len(e["pendientes"]), 3)

	def test_no_se_evalua_sin_iniciar(self):
		fila = self._punto(api.ejecucion(self.auditoria), "TEJE-PR-01-R01")["fila"]
		with self.assertRaises(frappe.ValidationError):
			api.guardar_punto(self.lista, fila, resultado="Conforme")

	def test_iniciar_y_evaluar_pasan_por_las_reglas_del_nucleo(self):
		e = api.iniciar(self.auditoria)
		self.assertEqual(e["auditoria"]["estado"], "En ejecucion")
		self.assertTrue(e["puede"]["editar"])
		r1, r2, i1 = (self._punto(e, c) for c in ("TEJE-PR-01-R01", "TEJE-PR-01-R02", "TEJE-PR-01-I01"))

		e = api.guardar_punto(self.lista, r1["fila"], resultado="Conforme", evidencia_vista="Calendario publicado.")
		e = api.guardar_punto(self.lista, r2["fila"], resultado="No conforme")
		e = api.guardar_punto(self.lista, i1["fila"], valor_v1=9, valor_v2=10)
		ind = self._punto(e, "TEJE-PR-01-I01")
		self.assertEqual((ind["valor_obtenido"], ind["resultado"]), (90, "No conforme"))  # 90 % frente a «= 100»
		self.assertEqual((e["resumen"]["puntos"], e["resumen"]["posibles"]), (1, 2))
		self.assertEqual(e["resumen"]["indicadores_con_dato"], 1)
		faltan = {p["codigo"] for p in e["pendientes"]}
		self.assertEqual(faltan, {"TEJE-PR-01-R02", "TEJE-PR-01-I01"})  # no conformes sin observación

		with self.assertRaises(frappe.ValidationError):  # el núcleo no deja completar la lista
			api.finalizar(self.auditoria)
		self.assertEqual(frappe.db.get_value("Auditoria", self.auditoria, "estado"), "En ejecucion")

		api.guardar_punto(self.lista, r2["fila"], notas=NOTA)
		e = api.guardar_punto(self.lista, i1["fila"], notas=NOTA)
		self.assertEqual(e["pendientes"], [])
		e = api.finalizar(self.auditoria)
		self.assertEqual(e["auditoria"]["estado"], "Ejecutada")
		self.assertEqual(frappe.db.get_value("Lista Verificacion", self.lista, "estado"), "Completada")
		self.assertFalse(e["puede"]["editar"])

	def test_hallazgos_desde_los_puntos_y_adicionales(self):
		e = api.iniciar(self.auditoria)
		r2 = self._punto(e, "TEJE-PR-01-R02")
		api.guardar_punto(self.lista, r2["fila"], resultado="No conforme", notas=NOTA)
		r = api.generar_hallazgos(self.auditoria)
		self.assertEqual(r["creados"], 1)
		self.assertEqual(api.generar_hallazgos(self.auditoria)["creados"], 0)  # una sola vez por punto
		e = api.crear_hallazgo(self.auditoria, "Oportunidad de mejora", "Digitalizar las actas.")
		self.assertEqual(sorted(h["tipo"] for h in e["hallazgos"]), ["No conformidad menor", "Oportunidad de mejora"])
		self.assertEqual(next(h for h in e["hallazgos"] if h["tipo"] == "No conformidad menor")["codigo"],
						 "TEJE-PR-01-R02")
		with self.assertRaises(frappe.ValidationError):
			api.crear_hallazgo(self.auditoria, "Inventado", "x")

	def test_la_evidencia_del_punto_se_registra_y_se_enlaza(self):
		e = api.iniciar(self.auditoria)
		r1 = self._punto(e, "TEJE-PR-01-R01")
		e = api.registrar_evidencia(self.lista, r1["fila"], "Calendario TEJE", enlace="https://ejemplo.edu/calendario")
		evidencia = self._punto(e, "TEJE-PR-01-R01")["evidencia"]
		self.assertEqual((evidencia["titulo"], evidencia["url"]), ("Calendario TEJE", "https://ejemplo.edu/calendario"))
		self.assertEqual(frappe.db.get_value("Evidencia", evidencia["nombre"], "origen_id"), self.lista)
		with self.assertRaises(frappe.ValidationError):
			api.registrar_evidencia(self.lista, r1["fila"], "Sin nada")

	def test_el_auditor_interno_puede_crear_evidencias(self):
		permisos = frappe.get_meta("Evidencia").permissions
		self.assertTrue(any(p.role == "Auditor Interno" and p.create for p in permisos))

	def test_pendientes_usa_el_criterio_del_cierre(self):
		base = {"lista": "L", "fila": "F", "codigo": "C", "notas": "", "evidencia": None, "evidencia_obligatoria": False}
		self.assertEqual(api.pendientes([{**base, "resultado": ""}], 20)[0]["motivo"], "Sin evaluar")
		self.assertIn("observación", api.pendientes([{**base, "resultado": "No aplica"}], 20)[0]["motivo"])
		self.assertEqual(api.pendientes([{**base, "resultado": "No aplica", "notas": "x" * 20}], 20), [])
		obligatoria = {**base, "resultado": "Conforme", "evidencia_obligatoria": True}
		self.assertIn("evidencia", api.pendientes([obligatoria], 20)[0]["motivo"])
		self.assertEqual(api.pendientes([{**obligatoria, "evidencia": {"nombre": "E"}}], 20), [])

	def test_metodos_http(self):
		from frappe import allowed_http_methods_for_whitelisted_func as metodos

		self.assertEqual(metodos[frappe.get_attr("sgc.api.v1.ejecucion.ejecucion")], ["GET"])
		for nombre in ("sgc.api.v1.ejecucion.guardar_punto", "sgc.api.v1.ejecucion.registrar_evidencia",
					   "sgc.api.v1.ejecucion.iniciar", "sgc.api.v1.ejecucion.finalizar",
					   "sgc.api.v1.ejecucion.generar_hallazgos", "sgc.api.v1.ejecucion.crear_hallazgo"):
			self.assertEqual(metodos[frappe.get_attr(nombre)], ["POST"], nombre)

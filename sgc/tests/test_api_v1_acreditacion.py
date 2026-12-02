# Copyright (c) 2026, SciBack and Contributors
# See license.txt

"""Pruebas de contrato de `sgc.api.v1.acreditacion` (la API del tablero de la capa de presentación).

La política (docs/desarrollo/nativo-frappe.md, «La capa de presentación») exige una prueba de contrato
por método: si cambia la forma de la respuesta, la capa se rompe sin que el Desk lo note. Aquí se fija:

- sgc.api.v1.acreditacion.tablero: claves y tipos de cada programa, del resumen y de los filtros; la
  planificada sale «Sin empezar» y sin estándar más bajo; el filtro por estándar acota el avance.
- sgc.api.v1.acreditacion.detalle: claves y tipos por estándar, y que respeta el permiso de lectura.
- Los dos solo aceptan GET: son de lectura.
"""

import frappe
from frappe.tests import IntegrationTestCase

from sgc.api.v1 import acreditacion
from sgc.tests import factories

ADMIN = "Administrator"
SIN_PERMISO = "sin-permiso@sgc-prueba-api.example.com"

CLAVES_PROGRAMA = {
	"autoevaluacion", "titulo", "programa", "sede", "sede_nombre", "estado", "iniciada", "avance",
	"valoracion", "lista", "mas_bajo", "logrados", "en_proceso", "no_logrados", "pendientes",
}
CLAVES_ESTANDAR = {
	"estandar", "codigo", "denominacion", "avance", "valoracion", "criterios", "logrados", "en_proceso",
	"no_logrados", "pendientes", "nivel_propuesto", "nivel",
}
VALORACIONES = {"Logrado", "En proceso", "No logrado", "Sin empezar"}


class IntegrationTestApiV1Acreditacion(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.marco = factories.crear_marco_prueba(n_estandares=2, n_criterios=1, prefijo="TESTAPI")
		cls.e1, cls.e2 = cls.marco["estandares"]
		cls.ae = factories.crear_autoevaluacion(cls.marco, prefijo="TESTAPI")
		frappe.db.set_value("Autoevaluacion", cls.ae.name, "estado", "En curso")
		factories.valorar_criterio(cls.ae, cls.marco["criterios"][cls.e1][0], cumple="Cumple")
		factories.valorar_criterio(cls.ae, cls.marco["criterios"][cls.e2][0], cumple="No cumple")
		cls.planificada = factories.crear_autoevaluacion(cls.marco, prefijo="TESTAPI")

	def setUp(self):
		self.addCleanup(frappe.set_user, ADMIN)

	def test_tablero_respeta_el_contrato(self):
		r = acreditacion.tablero(marco_normativo=self.marco["marco"])
		self.assertEqual(set(r), {"umbral", "resumen", "programas", "filtros"})
		self.assertIsInstance(r["umbral"], float)
		self.assertEqual(set(r["resumen"]), {"autoevaluaciones", "iniciadas", "promedio", "listas"})
		self.assertEqual(set(r["filtros"]), {"sedes", "estandares"})
		self.assertEqual([e["value"] for e in r["filtros"]["estandares"]], [self.e1, self.e2])
		self.assertTrue(all(set(e) == {"value", "label"} for e in r["filtros"]["estandares"]))

		por_ae = {p["autoevaluacion"]: p for p in r["programas"]}
		for p in por_ae.values():
			self.assertEqual(set(p), CLAVES_PROGRAMA)
			self.assertIn(p["valoracion"], VALORACIONES)
			self.assertIsInstance(p["avance"], float)
			self.assertIsInstance(p["lista"], bool)

		en_curso = por_ae[self.ae.name]
		self.assertTrue(en_curso["iniciada"])
		self.assertEqual(en_curso["mas_bajo"], {"codigo": "E2", "avance": 0.0, "valoracion": "No logrado"})
		self.assertEqual((en_curso["logrados"], en_curso["no_logrados"]), (1, 1))

		planificada = por_ae[self.planificada.name]
		self.assertFalse(planificada["iniciada"])
		self.assertEqual(planificada["valoracion"], "Sin empezar")
		self.assertIsNone(planificada["mas_bajo"])
		self.assertEqual(r["resumen"]["autoevaluaciones"], 2)
		self.assertEqual(r["resumen"]["iniciadas"], 1)

	def test_tablero_filtra_por_estandar(self):
		r = acreditacion.tablero(marco_normativo=self.marco["marco"], estandar=self.e1)
		en_curso = next(p for p in r["programas"] if p["autoevaluacion"] == self.ae.name)
		self.assertEqual((en_curso["avance"], en_curso["valoracion"]), (100.0, "Logrado"))
		self.assertEqual((en_curso["logrados"], en_curso["no_logrados"]), (1, 0))

	def test_detalle_respeta_el_contrato(self):
		r = acreditacion.detalle(self.ae.name)
		self.assertEqual(
			set(r), {"autoevaluacion", "titulo", "estado", "programa_sede", "avance", "valoracion", "umbral",
					 "estandares"})
		self.assertEqual(len(r["estandares"]), 2)
		for e in r["estandares"]:
			self.assertEqual(set(e), CLAVES_ESTANDAR)
			self.assertIn(e["valoracion"], VALORACIONES)
		e1, e2 = r["estandares"]
		self.assertEqual((e1["codigo"], e1["avance"], e1["valoracion"]), ("E1", 100.0, "Logrado"))
		self.assertEqual((e2["codigo"], e2["valoracion"]), ("E2", "No logrado"))

	def test_respeta_los_permisos_de_quien_llama(self):
		if not frappe.db.exists("User", SIN_PERMISO):
			frappe.get_doc({"doctype": "User", "email": SIN_PERMISO, "first_name": "Sin permiso",
							"send_welcome_email": 0}).insert(ignore_permissions=True)
		frappe.set_user(SIN_PERMISO)
		with self.assertRaises(frappe.PermissionError):
			acreditacion.detalle(self.ae.name)

	def test_solo_lectura_por_get(self):
		from frappe import allowed_http_methods_for_whitelisted_func as metodos

		for nombre in ("sgc.api.v1.acreditacion.tablero", "sgc.api.v1.acreditacion.detalle"):
			fn = frappe.get_attr(nombre)
			self.assertEqual(metodos[fn], ["GET"], nombre)

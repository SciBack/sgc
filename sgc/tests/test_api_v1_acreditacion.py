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
	"autoevaluacion", "titulo", "programa", "programa_sede", "sede", "sede_nombre", "estado", "iniciada", "avance",
	"valoracion", "lista", "fase", "tipo", "periodo", "mas_bajo", "logrados", "en_proceso", "no_logrados", "pendientes",
	"facultad", "facultad_nombre", "por_estandar", "por_criterio",
}
CLAVES_CRITERIO = {
	"criterio", "codigo", "estandar", "estandar_codigo", "denominacion", "logrados", "en_proceso", "no_logrados",
	"pendientes",
}
CLAVES_RESUMEN = {
	"autoevaluaciones", "iniciadas", "promedio", "valoracion", "listas", "brecha_superada", "estandares", "criterios", "logrados", "en_proceso",
	"no_logrados", "pendientes",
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
		self.assertEqual(set(r), {"umbral", "umbrales", "modelos", "resumen", "programas", "estandares", "criterios", "filtros",
								  "evolucion"})
		self.assertEqual(set(r["umbrales"]), {"logrado", "en_proceso", "brecha_basica", "evaluacion_externa"})
		self.assertTrue(all(set(m) == {"marco", "ente", "nombre", "version"} for m in r["modelos"]))
		self.assertIsInstance(r["umbral"], float)
		self.assertEqual(set(r["resumen"]), CLAVES_RESUMEN)
		self.assertEqual(set(r["filtros"]), {"sedes", "facultades", "estandares", "periodos"})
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
		self.assertEqual(planificada["por_estandar"], [])
		self.assertEqual(planificada["por_criterio"], {})

	def test_tablero_trae_cada_criterio_con_su_juicio(self):
		"""La tabla estándar-criterio y la valoración diagnóstica: cada criterio y cómo está en cada programa."""
		c1, c2 = self.marco["criterios"][self.e1][0], self.marco["criterios"][self.e2][0]
		r = acreditacion.tablero(marco_normativo=self.marco["marco"])
		self.assertTrue(all(set(c) == CLAVES_CRITERIO for c in r["criterios"]))
		self.assertEqual(
			[(c["criterio"], c["codigo"], c["estandar"], c["estandar_codigo"]) for c in r["criterios"]],
			[(c1, "E1-C1", self.e1, "E1"), (c2, "E2-C1", self.e2, "E2")])
		self.assertEqual([(c["logrados"], c["no_logrados"], c["pendientes"]) for c in r["criterios"]],
						 [(1, 0, 0), (0, 1, 0)])
		en_curso = next(p for p in r["programas"] if p["autoevaluacion"] == self.ae.name)
		self.assertEqual(en_curso["por_criterio"], {c1: "Logrado", c2: "No logrado"})

		solo_e1 = acreditacion.tablero(marco_normativo=self.marco["marco"], estandar=self.e1)
		self.assertEqual([c["criterio"] for c in solo_e1["criterios"]], [c1])

	def test_tablero_trae_los_datos_de_los_graficos(self):
		"""Tamaño del modelo, juicios de las iniciadas, avance por estándar de cada programa y su promedio."""
		r = acreditacion.tablero(marco_normativo=self.marco["marco"])
		resumen = r["resumen"]
		self.assertEqual((resumen["estandares"], resumen["criterios"]), (2, 2))
		self.assertEqual((resumen["logrados"], resumen["no_logrados"]), (1, 1))

		en_curso = next(p for p in r["programas"] if p["autoevaluacion"] == self.ae.name)
		self.assertEqual(
			[(e["estandar"], e["codigo"], e["avance"], e["valoracion"]) for e in en_curso["por_estandar"]],
			[(self.e1, "E1", 100.0, "Logrado"), (self.e2, "E2", 0.0, "No logrado")])
		self.assertEqual(
			[(e["estandar"], e["avance"], e["valoracion"]) for e in r["estandares"]],
			[(self.e1, 100.0, "Logrado"), (self.e2, 0.0, "No logrado")])
		self.assertTrue(all(set(e) == {"estandar", "codigo", "denominacion", "avance", "valoracion"}
							for e in r["estandares"]))

		con_filtro = acreditacion.tablero(marco_normativo=self.marco["marco"], estandar=self.e1)["resumen"]
		self.assertEqual((con_filtro["estandares"], con_filtro["criterios"]), (1, 1))

	def test_tablero_filtra_por_periodo(self):
		"""El periodo acota las autoevaluaciones; la lista de periodos no depende del elegido."""
		periodo = factories.crear_periodo_academico(prefijo="TESTAPI")
		frappe.db.set_value("Autoevaluacion", self.ae.name, "periodo_academico", periodo.name)
		self.addCleanup(frappe.db.set_value, "Autoevaluacion", self.ae.name, "periodo_academico", None)
		todos = acreditacion.tablero(marco_normativo=self.marco["marco"])
		self.assertEqual([p["value"] for p in todos["filtros"]["periodos"]], [periodo.name])
		uno = acreditacion.tablero(marco_normativo=self.marco["marco"], periodo=periodo.name)
		self.assertEqual([p["autoevaluacion"] for p in uno["programas"]], [self.ae.name])
		self.assertEqual(uno["programas"][0]["periodo"], periodo.name)
		self.assertEqual(uno["filtros"]["periodos"], todos["filtros"]["periodos"])
		self.assertEqual(acreditacion.tablero(marco_normativo=self.marco["marco"], periodo="NO-EXISTE")["programas"], [])

	def test_tablero_trae_la_evolucion_por_ciclo(self):
		"""Las iniciadas de cada programa y sede, de la más antigua a la más reciente, aunque se filtre un periodo."""
		ps = factories.crear_programa_sede(prefijo="TESTAPI")
		antes = factories.crear_periodo_academico("TESTAPI-2026-I", semestre="I")
		despues = factories.crear_periodo_academico("TESTAPI-2026-II", semestre="II")
		segunda = factories.crear_autoevaluacion(self.marco, prefijo="TESTAPI")
		frappe.db.set_value("Autoevaluacion", segunda.name, {"estado": "En curso", "programa_sede": ps.name,
															  "periodo_academico": despues.name})
		frappe.db.set_value("Autoevaluacion", self.ae.name, {"programa_sede": ps.name, "periodo_academico": antes.name})
		self.addCleanup(frappe.db.set_value, "Autoevaluacion", self.ae.name,
						{"programa_sede": None, "periodo_academico": None})
		self.addCleanup(frappe.delete_doc, "Autoevaluacion", segunda.name, force=True)
		factories.valorar_criterio(segunda, self.marco["criterios"][self.e1][0], cumple="Cumple")
		factories.valorar_criterio(segunda, self.marco["criterios"][self.e2][0], cumple="Cumple")

		for periodo in (None, despues.name):
			r = acreditacion.tablero(marco_normativo=self.marco["marco"], periodo=periodo)
			puntos = r["evolucion"][ps.name]
			self.assertEqual([p["autoevaluacion"] for p in puntos], [self.ae.name, segunda.name])
			self.assertEqual([p["periodo"] for p in puntos], [antes.name, despues.name])
			self.assertTrue(all(set(p) == {"autoevaluacion", "titulo", "periodo", "tipo", "avance", "fase"} for p in puntos))
			avance_de = {x["autoevaluacion"]: x["avance"] for x in acreditacion.tablero(marco_normativo=self.marco["marco"])["programas"]}
			self.assertEqual([p["avance"] for p in puntos], [avance_de[self.ae.name], avance_de[segunda.name]])
		self.assertNotIn(self.planificada.name, [p["autoevaluacion"] for ps_ in r["evolucion"].values() for p in ps_])

	def test_tablero_filtra_por_estandar(self):
		r = acreditacion.tablero(marco_normativo=self.marco["marco"], estandar=self.e1)
		en_curso = next(p for p in r["programas"] if p["autoevaluacion"] == self.ae.name)
		self.assertEqual((en_curso["avance"], en_curso["valoracion"]), (100.0, "Logrado"))
		self.assertEqual((en_curso["logrados"], en_curso["no_logrados"]), (1, 0))

	def test_detalle_respeta_el_contrato(self):
		r = acreditacion.detalle(self.ae.name)
		self.assertEqual(
			set(r), {"autoevaluacion", "titulo", "estado", "programa_sede", "avance", "valoracion", "umbral",
					 "umbrales", "estandares", "responsable_calidad"})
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

	def test_el_avance_no_se_redondea_hasta_el_corte(self):
		"""49,96 no puede llegar a la pantalla como 50,0: sería la cifra exacta del corte de la brecha básica."""
		self.assertEqual(acreditacion._avance(49.96), 49.96)
		self.assertEqual(acreditacion._avance(74.9583333), 74.9583)
		self.assertEqual(acreditacion._avance(100.0), 100.0)

	def test_solo_lectura_por_get(self):
		from frappe import allowed_http_methods_for_whitelisted_func as metodos

		for nombre in ("sgc.api.v1.acreditacion.tablero", "sgc.api.v1.acreditacion.detalle"):
			fn = frappe.get_attr(nombre)
			self.assertEqual(metodos[fn], ["GET"], nombre)

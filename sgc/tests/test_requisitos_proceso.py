# Copyright (c) 2026, SciBack and Contributors
# See license.txt

"""Requisitos que atiende cada proceso y su informe de cobertura.

El proceso anota en su pestaña «Requisitos» los elementos de un marco normativo que atiende, como
Principal (responde por él) o Apoyo. El informe «Cobertura de requisitos» lo lee al revés: por cada
requisito del marco, qué proceso responde, cuáles aportan y cuáles se quedaron sin proceso.
"""

import frappe
from frappe.tests import IntegrationTestCase

from sgc.sgc_procesos.report.cobertura_de_requisitos import cobertura_de_requisitos as informe
from sgc.tests import factories

PREFIJO = "TREQ"


class IntegrationTestRequisitosProceso(IntegrationTestCase):
	def setUp(self):
		# Los requisitos de prueba tienen códigos fijos: sin deshacer cada prueba, lo que anota una se ve en la siguiente.
		frappe.db.savepoint(PREFIJO)
		self.addCleanup(frappe.db.rollback, save_point=PREFIJO)
		self.marco = factories.crear_marco_prueba(n_estandares=2, n_criterios=2, prefijo=PREFIJO, con_escala=False)
		self.c11, self.c12 = self.marco["criterios"][f"{PREFIJO}-E1"]
		self.c21, self.c22 = self.marco["criterios"][f"{PREFIJO}-E2"]
		self.responde = factories.crear_proceso(prefijo=PREFIJO, proceso="Proceso que responde", estado="Vigente")
		self.aporta = factories.crear_proceso(prefijo=PREFIJO, proceso="Proceso que aporta", estado="Borrador")

	def _anotar(self, proceso, requisito, papel="Principal"):
		proceso.append("requisitos", {"elemento_marco": requisito, "tipo_vinculo": papel})
		proceso.save(ignore_permissions=True)

	def _filas(self, **filtros):
		_c, data, _m, _g, resumen = informe.execute({"marco_normativo": self.marco["marco"], **filtros})
		return {f["elemento"]: f for f in data}, resumen

	def test_el_requisito_trae_su_marco_y_no_se_repite(self):
		self._anotar(self.responde, self.c11)
		self.assertEqual(self.responde.requisitos[0].marco_normativo, self.marco["marco"])
		self.responde.append("requisitos", {"elemento_marco": self.c11, "tipo_vinculo": "Apoyo"})
		with self.assertRaisesRegex(frappe.ValidationError, "dos veces"):
			self.responde.save(ignore_permissions=True)

	def test_el_informe_separa_quien_responde_de_quien_aporta(self):
		self._anotar(self.responde, self.c11)
		self._anotar(self.aporta, self.c11, "Apoyo")
		self._anotar(self.aporta, self.c12, "Apoyo")
		self._anotar(self.aporta, self.c21)

		filas, resumen = self._filas()
		self.assertEqual(len(filas), 4)
		self.assertEqual(filas[self.c11]["estado"], informe.CON)
		self.assertIn(self.responde.name, filas[self.c11]["principal"])
		self.assertIn(self.aporta.name, filas[self.c11]["apoyo"])
		self.assertFalse(filas[self.c11]["en_borrador"])
		self.assertEqual(filas[self.c12]["estado"], informe.SOLO_APOYO)
		self.assertEqual(filas[self.c22]["estado"], informe.SIN)
		# Responde, pero el proceso sigue en borrador: el informe lo dice aparte.
		self.assertEqual(filas[self.c21]["estado"], informe.CON)
		self.assertIn(self.aporta.name, filas[self.c21]["en_borrador"])
		self.assertEqual([r["value"] for r in resumen], [4, 2, 1, 1, 1])

	def test_los_filtros_de_estado_y_proceso(self):
		self._anotar(self.responde, self.c11)
		self._anotar(self.aporta, self.c12, "Apoyo")

		sin, _r = self._filas(estado=informe.SIN)
		self.assertEqual(set(sin), {self.c21, self.c22})
		del_proceso, _r = self._filas(proceso=self.aporta.name)
		self.assertEqual(set(del_proceso), {self.c12})

	def test_sin_marco_pide_elegirlo(self):
		_c, data, mensaje, grafico, _r = informe.execute({})
		self.assertEqual((data, grafico), ([], None))
		self.assertIn("marco", mensaje)

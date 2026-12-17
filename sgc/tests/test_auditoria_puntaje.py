# Copyright (c) 2026, SciBack and Contributors
# See license.txt

"""Puntaje de las listas de verificación (`sgc.auditoria_puntaje`, 1.17.0). Pruebas puras, sin base de datos.

Fija la regla que la DPGC piloto usa en su programa de auditoría: Conforme 1, parcial ½, No conforme 0, «No aplica»
fuera; el cumplimiento de un conjunto suma puntos (no promedia porcentajes), y los cortes deciden el nivel.
"""

import unittest

from sgc import auditoria_puntaje as ap

CORTES = {"alto": 90.0, "medio": 70.0}


class TestAuditoriaPuntaje(unittest.TestCase):
	def test_veinte_puntos_catorce_cumplen_cuatro_parciales_dos_no(self):
		puntos, posibles = ap.puntaje(["Conforme"] * 14 + ["Conforme parcialmente"] * 4 + ["No conforme"] * 2)
		self.assertEqual((puntos, posibles), (16, 20))
		self.assertEqual(ap.cumplimiento(puntos, posibles), 80.0)

	def test_no_aplica_y_pendientes_no_cuentan(self):
		puntos, posibles = ap.puntaje(["Conforme"] * 8 + ["Conforme parcialmente"] * 2 + ["No aplica"] * 2 + [None, ""])
		self.assertEqual((puntos, posibles), (9, 10))
		self.assertEqual(ap.cumplimiento(puntos, posibles), 90.0)

	def test_observacion_cuenta_como_conforme(self):
		self.assertEqual(ap.puntaje(["Observacion", "No conforme"]), (1, 2))

	def test_sin_nada_evaluado_no_hay_cumplimiento(self):
		self.assertIsNone(ap.cumplimiento(*ap.puntaje(["No aplica", None])))
		self.assertIsNone(ap.nivel(None, CORTES))

	def test_suma_de_puntos_y_no_promedio_de_porcentajes(self):
		# una lista de 2 puntos al 100 % y otra de 8 al 50 %: el conjunto está al 60 %, no al 75 %
		a = ap.puntaje(["Conforme"] * 2)
		b = ap.puntaje(["Conforme"] * 4 + ["No conforme"] * 4)
		self.assertEqual(ap.cumplimiento(a[0] + b[0], a[1] + b[1]), 60.0)

	def test_el_nivel_sigue_los_cortes_y_no_sube_al_corte(self):
		self.assertEqual(ap.nivel(90.0, CORTES), "Alto")
		self.assertEqual(ap.nivel(89.9999, CORTES), "Medio")
		self.assertEqual(ap.nivel(70.0, CORTES), "Medio")
		self.assertEqual(ap.nivel(69.99, CORTES), "Bajo")

	def test_sin_evidencia_solo_en_lo_que_se_da_por_cumplido(self):
		self.assertTrue(ap.sin_evidencia("Conforme"))
		self.assertTrue(ap.sin_evidencia("Conforme parcialmente", None, "   "))
		self.assertFalse(ap.sin_evidencia("Conforme", "EV-1"))
		self.assertFalse(ap.sin_evidencia("Conforme", None, "Acta vista en archivo"))
		self.assertFalse(ap.sin_evidencia("No conforme"))
		self.assertFalse(ap.sin_evidencia("No aplica"))

	def test_cociente_por_cien_como_las_fichas_de_la_dpgc(self):
		"""1.19.0: 100 · V1 / V2 con dos decimales; sin V2 no hay dato; el valor directo no se calcula."""
		self.assertEqual(ap.valor_de_cociente(ap.COCIENTE, 3, 4), 75.0)
		self.assertEqual(ap.valor_de_cociente(ap.COCIENTE, 2, 3), 66.67)
		self.assertEqual(ap.valor_de_cociente(ap.COCIENTE, 0, 5), 0.0)
		self.assertIsNone(ap.valor_de_cociente(ap.COCIENTE, 3, 0))
		self.assertIsNone(ap.valor_de_cociente(ap.VALOR_DIRECTO, 3, 4))

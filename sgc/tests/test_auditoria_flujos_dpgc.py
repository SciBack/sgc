# Copyright (c) 2026, SciBack and contributors
# For license information, please see license.txt
"""Flujos de la DPGC que entran en la 1.19.0.

- Indicadores «Porcentaje (V1/V2)»: el auditor anota V1 y V2 y el sistema calcula el valor y el resultado.
- Nota mínima del auditor (`sgc_auditoria_nota_minima`).
- Programación masiva desde el programa: procedimiento por programa-sede, con su lista, sin repetir.
"""

import frappe
from frappe.tests import IntegrationTestCase

from sgc.tests import factories

PREFIJO = "TFD"


class IntegrationTestAuditoriaFlujosDpgc(IntegrationTestCase):
	def setUp(self):
		self.addCleanup(frappe.set_user, "Administrator")
		for dt in ("Auditoria", "Procedimiento", "Programa Auditoria"):
			factories.sin_workflow(self, dt)
		self.proceso = factories.crear_proceso(prefijo=PREFIJO).name
		self.indicador = factories.crear_indicador(prefijo=PREFIJO).name
		codigo = f"{PREFIJO}-PR-{frappe.generate_hash(length=5)}"
		proc = frappe.get_doc({
			"doctype": "Procedimiento", "codigo": codigo, "titulo": "Procedimiento con indicador", "proceso": self.proceso,
			"registros": [{"codigo": f"{codigo}-R01", "registro": "Plan aprobado", "nivel_aplicacion": "Programa"}],
			"indicadores": [{"indicador": self.indicador, "sentido": "Mayor o igual", "valor_meta": 80, "unidad": "%",
							 "calculo": "Porcentaje (V1/V2)", "variable_1": "Programas con plan", "variable_2": "Programas"}],
		}).insert(ignore_permissions=True)
		frappe.db.set_value("Procedimiento", proc.name, "estado", "Publicado", update_modified=False)
		self.procedimiento = proc.name
		self.programa = frappe.get_doc({"doctype": "Programa Auditoria", "titulo": "Programa TFD",
										"estado": "Borrador"}).insert(ignore_permissions=True)
		self.ps = [factories.crear_programa_sede(prefijo=PREFIJO).name for _ in range(2)]

	def _programar(self, simular=0):
		return self.programa.programar_auditorias([self.procedimiento], programas_sede=self.ps,
												  auditor="Administrator", fecha_limite="2026-12-31", simular=simular)

	def test_programar_crea_una_por_programa_con_su_lista_y_no_repite(self):
		vista = self._programar(simular=1)
		self.assertEqual(vista["nuevas"], 2)
		self.assertFalse(frappe.db.exists("Auditoria", {"programa_auditoria": self.programa.name}))
		r = self._programar()
		self.assertEqual(len(r["creadas"]), 2)
		for c in r["creadas"]:
			aud = frappe.get_doc("Auditoria", c["auditoria"])
			self.assertEqual((aud.procedimiento, str(aud.fecha_compromiso)), (self.procedimiento, "2026-12-31"))
			self.assertEqual([m.usuario for m in aud.equipo], ["Administrator"])
			self.assertTrue(c["lista"])
		otra = self._programar()
		self.assertEqual((len(otra["creadas"]), len(otra["omitidas"])), (0, 2))

	def test_programar_usa_la_plantilla_del_procedimiento_y_no_su_ficha(self):
		"""1.24.0: el instrumento con el que audita la institución manda sobre los registros de la ficha."""
		plantilla = frappe.get_doc({
			"doctype": "Lista Verificacion", "titulo": "Formato TFD", "procedimiento": self.procedimiento,
			"version_procedimiento": "TFD-F01", "items": [{"codigo": "F01-1.1", "tipo": "Registro", "pregunta": "¿Hay comisión?"}],
		}).insert(ignore_permissions=True)
		vista = self._programar(simular=1)
		self.assertEqual([(p["procedimiento"], p["plantilla"]) for p in vista["plantillas"]],
						 [(self.procedimiento, plantilla.name)])
		creadas = self._programar()["creadas"]
		self.assertEqual(len(creadas), 2)
		for c in creadas:
			lista = frappe.get_doc("Lista Verificacion", c["lista"])
			self.assertEqual((lista.auditoria, lista.plantilla_origen), (c["auditoria"], plantilla.name))
			self.assertEqual([i.codigo for i in lista.items], ["F01-1.1"])

	def test_la_lista_de_la_plantilla_es_del_auditor_lider(self):
		lider = frappe.get_doc({"doctype": "User", "email": f"{PREFIJO.lower()}-lider@example.com", "first_name": "Líder",
								"send_welcome_email": 0}).insert(ignore_permissions=True).name
		plantilla = frappe.get_doc({"doctype": "Lista Verificacion", "titulo": "Formato", "items": [{"pregunta": "¿Se cumple?"}],
									}).insert(ignore_permissions=True)
		aud = frappe.get_doc({"doctype": "Auditoria", "titulo": "Con equipo",
							  "equipo": [{"usuario": lider, "rol": "Auditor lider"}]}).insert(ignore_permissions=True)
		lista = frappe.get_doc("Lista Verificacion", plantilla.usar_en_auditoria(aud.name))
		self.assertEqual(lista.auditor, lider)

	def test_el_indicador_se_calcula_de_v1_y_v2(self):
		lista = frappe.get_doc("Lista Verificacion", self._programar()["creadas"][0]["lista"])
		ind = next(i for i in lista.items if i.tipo == "Indicador")
		self.assertEqual((ind.calculo, ind.variable_1, ind.variable_2), ("Porcentaje (V1/V2)", "Programas con plan", "Programas"))
		ind.valor_v1, ind.valor_v2 = 7, 10
		lista.save(ignore_permissions=True)
		ind = next(i for i in lista.items if i.tipo == "Indicador")
		self.assertEqual((ind.valor_obtenido, ind.resultado), (70.0, "No conforme"))
		ind.valor_v1 = 9
		lista.save(ignore_permissions=True)
		ind = next(i for i in lista.items if i.tipo == "Indicador")
		self.assertEqual((ind.valor_obtenido, ind.resultado), (90.0, "Conforme"))

	def test_la_nota_minima_se_exige_al_completar(self):
		lista = frappe.get_doc("Lista Verificacion", self._programar()["creadas"][0]["lista"])
		for item in lista.items:
			item.resultado = "No aplica"
			item.notas = "No corresponde"
		lista.estado = "Completada"
		frappe.conf["sgc_auditoria_nota_minima"] = 20
		self.addCleanup(frappe.conf.pop, "sgc_auditoria_nota_minima", None)
		with self.assertRaises(frappe.ValidationError) as ctx:
			lista.save(ignore_permissions=True)
		self.assertIn("20", str(ctx.exception))
		lista.reload()
		for item in lista.items:
			item.resultado = "No aplica"
			item.notas = "El programa no tuvo egresados en el periodo."
		lista.estado = "Completada"
		lista.save(ignore_permissions=True)

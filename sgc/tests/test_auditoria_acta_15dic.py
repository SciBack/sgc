# Copyright (c) 2026, SciBack and contributors
# For license information, please see license.txt
"""Entregas del acta de la DPGC del 15-dic-2026 (1.18.0).

- Lista generada desde la ficha del procedimiento, con su versión, y congelada al iniciar la auditoría.
- Indicadores contra su meta (no suman puntos) y «No aplica» justificado; evidencia obligatoria.
- Verificación por la DPGC, devolución con motivo y puntos señalados, anulación con motivo.
- Plazo con fecha límite («Vencido»), auditor obligatorio en un programa aprobado, independencia por escuela.
- Reasignar auditor, informe consolidado y PDF del informe con el bloque de dos firmas.
"""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, nowdate, today

from sgc.tests import factories

PREFIJO = "T15D"
AUDITOR = "auditor@sgc-prueba-acta15dic.example.com"
OTRO = "otro-auditor@sgc-prueba-acta15dic.example.com"
DPGC = "dpgc@sgc-prueba-acta15dic.example.com"


def _usuario(correo, *roles, **campos):
	if not frappe.db.exists("User", correo):
		u = frappe.get_doc({"doctype": "User", "email": correo, "first_name": correo.split("@")[0],
							"send_welcome_email": 0, "roles": [{"role": r} for r in roles]})
		u.insert(ignore_permissions=True)
	for campo, valor in campos.items():
		frappe.db.set_value("User", correo, campo, valor)
	return correo


class IntegrationTestAuditoriaActa15Dic(IntegrationTestCase):
	def setUp(self):
		self.addCleanup(frappe.set_user, "Administrator")
		_usuario(AUDITOR, "Auditor Interno")
		_usuario(OTRO, "Auditor Interno")
		_usuario(DPGC, "DPGC")
		for dt in ("Auditoria", "Procedimiento", "Programa Auditoria", "Informe Auditoria"):
			factories.sin_workflow(self, dt)
		self.proceso = factories.crear_proceso(prefijo=PREFIJO).name
		self.indicador = factories.crear_indicador(prefijo=PREFIJO).name
		self.procedimiento = self._procedimiento()

	# ------------------------------------------------------------------ ayudas
	def _procedimiento(self, estado="Publicado"):
		codigo = f"{PREFIJO}-PR-{frappe.generate_hash(length=5)}"
		doc = frappe.get_doc({
			"doctype": "Procedimiento", "codigo": codigo, "titulo": "Procedimiento de prueba",
			"proceso": self.proceso, "version": "1",
			"registros": [
				{"codigo": f"{codigo}-R01", "registro": "Calendario", "responsable": "Coordinación",
				 "nivel_aplicacion": "Programa", "evidencia_obligatoria": 1},
				{"codigo": f"{codigo}-R02", "registro": "Acta de la comisión", "nivel_aplicacion": "Programa"},
				{"codigo": f"{codigo}-R03", "registro": "Política institucional", "nivel_aplicacion": "Institucional"},
			],
			"indicadores": [{"indicador": self.indicador, "sentido": "Mayor o igual", "valor_meta": 75, "unidad": "%"}],
		}).insert(ignore_permissions=True)
		frappe.db.set_value("Procedimiento", doc.name, "estado", estado, update_modified=False)
		return doc.name

	def _auditoria(self, **extra):
		ps = factories.crear_programa_sede(prefijo=PREFIJO)
		vals = {
			"doctype": "Auditoria", "titulo": "Auditoría acta 15-dic", "proceso": self.proceso,
			"programa_sede": ps.name, "procedimiento": self.procedimiento,
			"equipo": [{"usuario": AUDITOR, "rol": "Auditor lider", "independiente_del_area": 1}],
			"criterios": [{"tipo_criterio": "Requisito legal", "referencia": "Procedimiento"}],
		}
		vals.update(extra)
		return frappe.get_doc(vals).insert(ignore_permissions=True)

	def _mover(self, doc, estado, **campos):
		doc.reload()
		doc.update(campos)
		doc.estado = estado
		doc.save(ignore_permissions=True)
		return doc

	def _lista(self, auditoria):
		return frappe.get_doc("Lista Verificacion", auditoria.generar_lista_desde_procedimiento())

	def _completar(self, lista, resultados, **por_fila):
		lista.reload()
		for item, r in zip(lista.items, resultados, strict=False):
			if item.tipo == "Indicador":
				item.valor_obtenido = r
			else:
				item.resultado = r
			item.notas = "Sustento del auditor."
			if item.evidencia_obligatoria:
				item.evidencia = por_fila.get("evidencia") or factories.crear_evidencia(prefijo=PREFIJO).name
		lista.estado = "Completada"
		lista.save(ignore_permissions=True)
		return lista

	def _verificar(self, aud):
		return self._mover(aud, "Verificada", verif_evaluaciones=1, verif_observaciones=1, verif_evidencias=1,
						   verif_indicadores=1, verif_hallazgos=1)

	# ------------------------------------------------ lista desde la ficha
	def test_la_lista_sale_de_la_ficha_con_su_version_y_el_nivel_de_la_auditoria(self):
		lista = self._lista(self._auditoria())
		self.assertEqual(lista.procedimiento, self.procedimiento)
		self.assertEqual(lista.version_procedimiento, "1")
		self.assertEqual([i.tipo for i in lista.items], ["Registro", "Registro", "Indicador"])
		self.assertTrue(lista.items[0].evidencia_obligatoria)
		self.assertIn("(responsable: Coordinación)", lista.items[0].pregunta)
		self.assertEqual((lista.items[2].valor_meta, lista.items[2].sentido), (75, "Mayor o igual"))

	def test_una_ficha_sin_publicar_no_genera_lista(self):
		self.procedimiento = self._procedimiento(estado="Borrador")
		with self.assertRaises(frappe.ValidationError):
			self._auditoria().generar_lista_desde_procedimiento()

	def test_una_version_auditada_no_cambia_sin_subir_la_version(self):
		self._lista(self._auditoria())
		proc = frappe.get_doc("Procedimiento", self.procedimiento)
		proc.registros[1].registro = "Otro nombre"
		with self.assertRaises(frappe.ValidationError):
			proc.save(ignore_permissions=True)
		proc.reload()
		proc.registros[1].registro = "Otro nombre"
		proc.version = "2"
		proc.save(ignore_permissions=True)

	def test_nueva_version_de_la_ficha_sube_el_numero(self):
		proc = frappe.get_doc("Procedimiento", self.procedimiento)
		proc.estado = "Borrador"
		proc.save(ignore_permissions=True)
		self.assertEqual(proc.version, "2")

	def test_iniciada_la_auditoria_la_lista_queda_congelada(self):
		aud = self._auditoria()
		lista = self._lista(aud)
		self._mover(aud, "En ejecucion")
		lista.reload()
		lista.items[0].pregunta = "Cambiada"
		with self.assertRaises(frappe.ValidationError):
			lista.save(ignore_permissions=True)
		lista.reload()
		lista.append("items", {"pregunta": "Nueva"})
		with self.assertRaises(frappe.ValidationError):
			lista.save(ignore_permissions=True)
		lista.reload()
		lista.items[1].resultado = "Conforme"
		lista.save(ignore_permissions=True)

	# --------------------------------------------- puntaje e indicadores
	def test_el_indicador_se_mide_contra_su_meta_y_no_suma_puntos(self):
		aud = self._auditoria()
		lista = self._completar(self._lista(aud), ["Conforme", "Conforme parcialmente", 80])
		self.assertEqual(lista.items[2].resultado, "Conforme")
		self.assertEqual((lista.puntos, lista.puntos_posibles), (1.5, 2))
		self.assertEqual((lista.indicadores_con_dato, lista.indicadores_en_meta), (1, 1))
		lista2 = self._completar(self._lista(self._auditoria()), ["Conforme", "Conforme", 60])
		self.assertEqual(lista2.items[2].resultado, "No conforme")
		self.assertEqual(lista2.cumplimiento_indicadores, 0)

	def test_no_aplica_y_evidencia_obligatoria_se_justifican(self):
		lista = self._lista(self._auditoria())
		lista.items[0].resultado = "Conforme"
		lista.items[0].notas = "ok"
		lista.items[1].resultado = "No aplica"
		lista.items[2].resultado = "No aplica"
		lista.items[2].notas = "Sin dato en el periodo."
		lista.estado = "Completada"
		with self.assertRaises(frappe.ValidationError) as ctx:
			lista.save(ignore_permissions=True)
		self.assertIn("2", str(ctx.exception))
		lista.reload()
		lista.items[0].resultado = "Conforme"
		for item in lista.items[1:]:
			item.resultado = "No aplica"
			item.notas = "No corresponde."
		lista.estado = "Completada"
		with self.assertRaises(frappe.ValidationError) as ctx:
			lista.save(ignore_permissions=True)
		self.assertIn("evidencia", str(ctx.exception).lower())

	# ------------------------------------------ verificación y devolución
	def test_ejecutada_exige_las_listas_completadas(self):
		aud = self._auditoria()
		self._lista(aud)
		self._mover(aud, "En ejecucion")
		with self.assertRaises(frappe.ValidationError):
			self._mover(aud, "Ejecutada")

	def test_verificar_exige_los_cinco_puntos_y_lo_sella_quien_no_audito(self):
		aud = self._auditoria()
		self._completar(self._lista(aud), ["Conforme", "Conforme", 80])
		self._mover(aud, "En ejecucion")
		self._mover(aud, "Ejecutada")
		with self.assertRaises(frappe.ValidationError):
			self._mover(aud, "Verificada", verif_evaluaciones=1)
		frappe.set_user(AUDITOR)
		with self.assertRaises(frappe.ValidationError):
			self._verificar(aud)
		frappe.set_user(DPGC)
		self._verificar(aud)
		self.assertEqual((aud.verificado_por, str(aud.fecha_verificacion)), (DPGC, nowdate()))

	def test_devolver_exige_motivo_y_reabre_solo_lo_devuelto(self):
		aud = self._auditoria()
		lista = self._completar(self._lista(aud), ["Conforme", "Conforme", 80])
		self._mover(aud, "En ejecucion")
		self._mover(aud, "Ejecutada")
		with self.assertRaises(frappe.ValidationError):
			self._mover(aud, "En ejecucion")
		lista.reload()
		lista.items[1].devuelto = 1
		lista.save(ignore_permissions=True)
		self._mover(aud, "En ejecucion", motivo_devolucion="El acta no tiene firma.")
		self.assertEqual(aud.devoluciones, 1)
		lista.reload()
		self.assertEqual(lista.estado, "En ejecucion")
		lista.items[0].resultado = "No conforme"
		with self.assertRaises(frappe.ValidationError):
			lista.save(ignore_permissions=True)
		lista.reload()
		lista.items[1].resultado = "Conforme parcialmente"
		lista.items[1].notas = "Firma incompleta."
		lista.estado = "Completada"
		lista.save(ignore_permissions=True)
		self.assertFalse(any(i.devuelto for i in lista.items))

	def test_anular_exige_motivo_y_el_programa_se_cierra_con_anuladas(self):
		programa = frappe.get_doc({"doctype": "Programa Auditoria", "titulo": "Programa T15D",
								   "estado": "Borrador"}).insert(ignore_permissions=True)
		aud = self._auditoria(programa_auditoria=programa.name)
		with self.assertRaises(frappe.ValidationError):
			self._mover(aud, "Anulada")
		self._mover(aud, "Anulada", motivo_anulacion="El programa cambió.")
		self.assertTrue(aud.anulada_por)
		frappe.db.set_value("Programa Auditoria", programa.name, {"estado": "En ejecucion",
																 "responsable": "Administrator"})
		programa.reload()
		programa.estado = "Cerrado"
		programa.save(ignore_permissions=True)

	# ------------------------------------------------ plazo, auditor, independencia
	def test_pasada_la_fecha_limite_sin_ejecutar_esta_vencida(self):
		aud = self._auditoria(fecha_compromiso=add_days(today(), -2))
		self.assertEqual((aud.estado_plazo, aud.dias_retraso), ("Vencido", 2))

	def test_un_programa_aprobado_no_admite_auditorias_sin_auditor(self):
		programa = frappe.get_doc({"doctype": "Programa Auditoria", "titulo": "Programa T15D-2",
								   "estado": "Borrador", "responsable": "Administrator"}).insert(ignore_permissions=True)
		sin = self._auditoria(programa_auditoria=programa.name, equipo=[])
		programa.estado = "Aprobado"
		with self.assertRaises(frappe.ValidationError) as ctx:
			programa.save(ignore_permissions=True)
		self.assertIn(sin.name, str(ctx.exception))
		frappe.db.set_value("Programa Auditoria", programa.name, "estado", "Aprobado")
		with self.assertRaises(frappe.ValidationError):
			self._auditoria(programa_auditoria=programa.name, equipo=[])

	def test_nadie_audita_su_propia_escuela(self):
		codigo = f"{PREFIJO}-ESC-{frappe.generate_hash(length=5)}"
		escuela = frappe.get_doc({"doctype": "Unidad Organica", "codigo": codigo, "nombre": "Escuela T15D",
								  "tipo": "Escuela"}).insert(ignore_permissions=True)
		ps = factories.crear_programa_sede(prefijo=PREFIJO, escuela=escuela.name)
		_usuario(OTRO, "Auditor Interno", sgc_unidad_organica=escuela.name)
		with self.assertRaises(frappe.ValidationError):
			self._auditoria(programa_sede=ps.name,
							equipo=[{"usuario": OTRO, "rol": "Auditor lider", "independiente_del_area": 1}])

	def test_la_dpgc_reasigna_el_auditor_con_motivo(self):
		aud = self._auditoria()
		lista = self._lista(aud)
		frappe.set_user(AUDITOR)
		with self.assertRaises(frappe.PermissionError):
			aud.reasignar_auditor(AUDITOR, OTRO, "Carga")
		frappe.set_user("Administrator")
		aud.reload()
		aud.reasignar_auditor(AUDITOR, OTRO, "Licencia del auditor.")
		aud.reload()
		self.assertEqual([m.usuario for m in aud.equipo], [OTRO])
		self.assertEqual(frappe.db.get_value("Lista Verificacion", lista.name, "auditor"), OTRO)
		self.assertTrue(frappe.db.exists("Comment", {"reference_name": aud.name, "content": ["like", "%Licencia%"]}))

	# ------------------------------------------------ consolidado y PDF
	def test_el_consolidado_agrupa_por_dependencia_sumando_puntos(self):
		from frappe.desk.query_report import run

		aud = self._auditoria()
		self._completar(self._lista(aud), ["Conforme", "No conforme", 80])
		r = run("Consolidado de Auditoria", filters={"proceso": self.proceso, "agrupar_por": "Auditoría"})
		fila = next(f for f in r["result"] if isinstance(f, dict) and f.get("auditoria") == aud.name)
		self.assertEqual((fila["puntos"], fila["posibles"]), (1, 2))
		self.assertEqual(fila["indicadores"], "1 de 1")

	def test_el_pdf_solo_lleva_las_firmas_registradas_en_el_sistema(self):
		aud = self._auditoria()
		informe = frappe.get_doc({"doctype": "Informe Auditoria", "auditoria": aud.name,
								  "conclusiones": "Se cumple."}).insert(ignore_permissions=True)
		html = frappe.get_print("Informe Auditoria", informe.name, "Informe de Auditoria")
		self.assertEqual(html.count("Pendiente en el sistema"), 2)
		datos = informe.datos_impresion()
		self.assertIsNone(datos["aprobo"])

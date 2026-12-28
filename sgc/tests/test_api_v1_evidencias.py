"""Contrato de `sgc.api.v1.evidencias` (1.27.0): la matriz de evidencias por estándar.

- sgc.api.v1.evidencias.autoevaluaciones: las iniciadas, con el nombre del programa y su sede.
- sgc.api.v1.evidencias.matriz: claves por criterio y evidencia; respeta el permiso de lectura.
- sgc.api.v1.evidencias.guardar: anota la fila y devuelve el criterio y los avances recalculados.
- sgc.api.v1.evidencias.aportar: varios archivos o enlaces por evidencia, vinculados al criterio.
- sgc.api.v1.evidencias.quitar: saca el archivo de la evidencia y del criterio, sin borrarlo del repositorio.
"""

import frappe
from frappe.tests import IntegrationTestCase

from sgc import informe
from sgc.api.v1 import evidencias as api
from sgc.permissions import otorgar_programa
from sgc.tests import factories

ADMIN = "Administrator"
CALIDAD = "sgc-prueba-evid-calidad@example.com"
AJENO = "sgc-prueba-evid-ajeno@example.com"
LECTOR = "sgc-prueba-evid-lector@example.com"
CLAVES_FILA = {"fila", "codigo", "descripcion", "avance", "no_aplica", "valoracion", "responsable", "responsable_nombre",
			   "plazo", "observacion", "accion_mejora", "archivos"}
CLAVES_CRITERIO = {"valoracion", "criterio", "codigo", "estandar", "denominacion", "juicio", "avance", "evidencias"}
CLAVES_RESUMEN = {"avance", "valoracion", "evidencias", "con_archivo", "pendientes"}


def _usuario(correo, *roles):
	if not frappe.db.exists("User", correo):
		frappe.get_doc({"doctype": "User", "email": correo, "first_name": correo.split("@")[0], "send_welcome_email": 0,
						"roles": [{"role": r} for r in roles]}).insert(ignore_permissions=True)


class IntegrationTestApiV1Evidencias(IntegrationTestCase):
	def setUp(self):
		self.addCleanup(frappe.set_user, ADMIN)
		_usuario(CALIDAD, "Miembro de Comité de Calidad")
		_usuario(AJENO, "Miembro de Comité de Calidad")
		_usuario(LECTOR, "Decano/Director (lectura)")
		self.marco = factories.crear_marco_prueba(n_estandares=2, n_criterios=1, prefijo="TEVI")
		self.criterios = [self.marco["criterios"][e][0] for e in self.marco["estandares"]]
		for criterio, codigos in zip(self.criterios, (("EV1", "EV2"), ("EV3",)), strict=True):
			em = frappe.get_doc("Elemento Marco", criterio)
			em.set("evidencias_esperadas", [{"codigo": c, "descripcion": f"Documento {c}"} for c in codigos])
			em.save(ignore_permissions=True)
		self.ps = factories.crear_programa_sede(codigo="TEVI-PS-1", prefijo="TEVI1")
		self.otro = factories.crear_programa_sede(codigo="TEVI-PS-2", prefijo="TEVI2")
		otorgar_programa(CALIDAD, self.ps.name)
		otorgar_programa(AJENO, self.otro.name)
		self.ae = factories.crear_autoevaluacion(self.marco, prefijo="TEVI", programa_sede=self.ps.name)
		frappe.db.set_value("Autoevaluacion", self.ae.name, "estado", "En curso")
		for criterio in self.criterios:
			frappe.get_doc({"doctype": "Valoracion Criterio", "autoevaluacion": self.ae.name, "criterio": criterio,
							"cumple": ""}).insert(ignore_permissions=True)
		frappe.set_user(CALIDAD)

	def _primera(self):
		c = api.matriz(self.ae.name)["criterios"][0]
		return c["valoracion"], c["evidencias"][0]["fila"]

	def _subir(self, valoracion, nombre="silabos.docx", contenido=b"prueba"):
		return frappe.get_doc({"doctype": "File", "file_name": nombre, "content": contenido, "is_private": 1,
							   "attached_to_doctype": "Valoracion Criterio", "attached_to_name": valoracion}).insert().file_url

	def test_lista_y_matriz_respetan_el_contrato(self):
		planificada = factories.crear_autoevaluacion(self.marco, prefijo="TEVI", programa_sede=self.ps.name)
		mias = {a["autoevaluacion"]: a for a in api.autoevaluaciones()}
		self.assertIn(self.ae.name, mias)
		self.assertNotIn(planificada.name, mias)
		self.assertEqual(set(mias[self.ae.name]), {
			"autoevaluacion", "titulo", "programa", "programa_nombre", "sede", "sede_nombre", "periodo", "marco",
			"marco_nombre", "estado", "avance"})

		m = api.matriz(self.ae.name)
		self.assertEqual(set(m), {"autoevaluacion", "titulo", "estado", "puede_editar", "puede_aportar", "umbrales",
								  "personas", "limite_mb", "resumen", "estandares", "criterios"})
		self.assertTrue(m["puede_editar"] and m["puede_aportar"])
		self.assertEqual(set(m["resumen"]), CLAVES_RESUMEN)
		self.assertEqual((m["resumen"]["evidencias"], m["resumen"]["con_archivo"], m["resumen"]["pendientes"]), (3, 0, 3))
		self.assertEqual([c["criterio"] for c in m["criterios"]], self.criterios)
		for c in m["criterios"]:
			self.assertEqual(set(c), CLAVES_CRITERIO)
			for f in c["evidencias"]:
				self.assertEqual(set(f), CLAVES_FILA)
				self.assertIsNone(f["avance"])  # sin valorar no es 0 %
		self.assertEqual([f["codigo"] for f in m["criterios"][0]["evidencias"]], ["EV1", "EV2"])

	def test_guardar_anota_la_fila_y_devuelve_los_avances(self):
		valoracion, fila = self._primera()
		r = api.guardar(valoracion, fila, avance="80", observacion="Falta la firma", accion_mejora="Firmar",
						plazo="2027-03-15", responsable=CALIDAD)
		self.assertEqual(set(r), {"criterio", "resumen", "estandares"})
		f = r["criterio"]["evidencias"][0]
		self.assertEqual((f["avance"], f["valoracion"], f["observacion"], f["accion_mejora"], f["plazo"], f["responsable"]),
						 (80.0, "Logrado", "Falta la firma", "Firmar", "2027-03-15", CALIDAD))
		self.assertEqual(r["resumen"]["pendientes"], 2)
		self.assertEqual(r["estandares"][0]["avance"], 40.0)  # 80 y una pendiente
		self.assertEqual(r["criterio"]["juicio"], "Sin valorar")

		r = api.guardar(valoracion, r["criterio"]["evidencias"][1]["fila"], no_aplica=1)
		self.assertEqual(r["criterio"]["juicio"], "Logrado")
		self.assertEqual(r["resumen"]["evidencias"], 2)  # la que no aplica no cuenta
		with self.assertRaises(frappe.ValidationError):
			api.guardar(valoracion, fila, avance=120)
		with self.assertRaises(frappe.ValidationError):
			api.guardar(valoracion, "otra-fila", avance=10)

	def test_una_evidencia_admite_varios_archivos_y_enlaces(self):
		valoracion, fila = self._primera()
		api.aportar(valoracion, fila, archivo=self._subir(valoracion))
		r = api.aportar(valoracion, fila, enlace="https://example.org/plan", titulo="Plan de estudios")
		archivos = r["criterio"]["evidencias"][0]["archivos"]
		self.assertEqual([(a["titulo"], a["es_enlace"]) for a in archivos], [("silabos", False), ("Plan de estudios", True)])
		self.assertEqual(r["resumen"]["con_archivo"], 1)
		for a in archivos:
			self.assertTrue(frappe.db.exists("Trazabilidad", {"evidencia": a["evidencia"], "elemento_marco": self.criterios[0]}))
			ev = frappe.get_doc("Evidencia", a["evidencia"])
			self.assertEqual((ev.programa_sede, ev.origen_id, ev.estado), (self.ps.name, valoracion, "Pendiente"))

		# Quitar el primero: deja de sustentar el criterio, la fila pasa al siguiente y la evidencia no se borra.
		r = api.quitar(valoracion, fila, archivos[0]["evidencia"])
		self.assertEqual([a["evidencia"] for a in r["criterio"]["evidencias"][0]["archivos"]], [archivos[1]["evidencia"]])
		doc = frappe.get_doc("Valoracion Criterio", valoracion)
		self.assertEqual(doc.evidencias_valoradas[0].evidencia, archivos[1]["evidencia"])
		self.assertFalse(frappe.db.exists("Trazabilidad", {"evidencia": archivos[0]["evidencia"]}))
		self.assertTrue(frappe.db.exists("Evidencia", archivos[0]["evidencia"]))
		r = api.quitar(valoracion, fila, archivos[1]["evidencia"])
		self.assertEqual(r["criterio"]["evidencias"][0]["archivos"], [])

	def test_aportar_rechaza_lo_que_no_vale(self):
		valoracion, fila = self._primera()
		ajeno = api.matriz(self.ae.name)["criterios"][1]["valoracion"]
		for datos in ({}, {"enlace": "javascript:alert(1)"}, {"archivo": "/private/files/no-existe.pdf"},
					  {"archivo": self._subir(ajeno, "otro.docx", b"otro")}):
			with self.assertRaises(frappe.ValidationError, msg=str(datos)):
				api.aportar(valoracion, fila, **datos)

	def test_lo_elegido_y_borrado_en_el_formulario_cuadra_con_la_lista(self):
		frappe.set_user(ADMIN)
		valoracion, _fila = self._primera()
		ev = factories.crear_evidencia(prefijo="TEVI")
		doc = frappe.get_doc("Valoracion Criterio", valoracion)
		doc.evidencias_valoradas[0].evidencia = ev.name
		doc.save()
		self.assertEqual([(a.codigo, a.evidencia) for a in doc.archivos_evidencia], [("EV1", ev.name)])
		doc.reload()
		doc.evidencias_valoradas[0].evidencia = None
		doc.save()
		self.assertEqual(doc.archivos_evidencia, [])
		self.assertFalse(doc.evidencias_valoradas[0].evidencia)

	def test_cada_quien_ve_y_escribe_lo_de_su_programa(self):
		valoracion, fila = self._primera()
		frappe.set_user(AJENO)
		self.assertNotIn(self.ae.name, [a["autoevaluacion"] for a in api.autoevaluaciones()])
		with self.assertRaises(frappe.PermissionError):
			api.matriz(self.ae.name)
		with self.assertRaises(frappe.PermissionError):
			api.guardar(valoracion, fila, avance=10)
		frappe.set_user(LECTOR)
		m = api.matriz(self.ae.name)
		self.assertFalse(m["puede_editar"] or m["puede_aportar"])
		self.assertEqual(m["personas"], [])
		with self.assertRaises(frappe.PermissionError):
			api.aportar(valoracion, fila, enlace="https://example.org/x")

	def test_el_informe_no_mezcla_evidencias_de_otro_programa(self):
		valoracion, fila = self._primera()
		api.aportar(valoracion, fila, enlace="https://example.org/mia", titulo="Mía")
		frappe.set_user(ADMIN)
		for titulo, ps in (("De otro programa", self.otro.name), ("Institucional", None)):
			ev = factories.crear_evidencia(titulo=titulo, prefijo="TEVI", programa_sede=ps)
			factories.crear_trazabilidad(ev, elemento_marco=self.criterios[0])
		titulos = {e["titulo"] for e in informe.consolidar(self.ae.name)["todas_evidencias"]}
		self.assertEqual(titulos, {"Mía", "Institucional"})

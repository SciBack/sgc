# Copyright (c) 2026, SciBack and Contributors
# See license.txt

"""Pruebas de contrato de `sgc.api.v1.auditoria` (el tablero de auditoría de la capa de presentación, 1.17.0).

- tablero: claves de cada auditoría, del resumen, de los registros, del embudo y de los filtros; el puntaje suma
  puntos (parcial ½, «No aplica» fuera); señala los «no conforme» sin hallazgo y los conformes sin evidencia; una
  auditoría sin empezar con la fecha pasada sale vencida; los filtros acotan.
- detalle: un punto por fila de la lista con su código y nombre leídos de la pregunta; respeta el permiso.
- registro(): cómo se lee el código de una pregunta.
- inicio (1.20.0): un panel por perfil; las alertas de plazo; la verificación por auditor; los resultados solo
  cuentan lo oficial. bandeja: grupo, plazo y el verbo del botón según el equipo.
- Los métodos solo aceptan GET.
"""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from sgc.api.v1 import auditoria as api
from sgc.tests import factories

SIN_PERMISO = "sin-permiso@sgc-prueba-api-auditoria.example.com"
CLAVES_FILA = {
	"auditoria", "titulo", "programa", "programa_sede", "sede", "sede_nombre", "facultad", "facultad_nombre",
	"proceso", "estado", "fecha_plan", "vencida", "lider", "lider_usuario", "puntos", "posibles", "cumplimiento",
	"conformes", "parciales", "no_conformes", "no_aplica", "pendientes", "hallazgos", "sin_hallazgo", "sin_evidencia",
	"oficial", "por_registro", "fecha_limite", "estado_plazo", "modalidad", "dependencia", "dependencia_nombre",
	"indicadores_con_dato", "indicadores_en_meta",
	"periodo", "dias", "devuelta", "motivo_devolucion", "procedimientos",
}
CLAVES_RESUMEN = {
	"auditorias", "Planificada", "En ejecucion", "Ejecutada", "Verificada", "Informe emitido", "Cerrada", "Anulada",
	"vencidas", "evaluadas", "indicadores_con_dato", "indicadores_en_meta",
	"puntos", "posibles", "cumplimiento", "hallazgos", "hallazgos_abiertos", "nc_sin_escalar", "sin_hallazgo",
	"sin_evidencia", "conformes", "parciales", "no_conformes", "no_aplica", "pendientes",
}
PREGUNTAS = [
	"TAPI-PR-01-R01 · Calendario anual (responsable: Coordinación). ¿Existe y está vigente?",
	"TAPI-PR-01-R02 · Resolución de la comisión. ¿Existe y está vigente?",
	"TAPI-PR-02-R01 · Informe de resultados",
	"¿Se archiva la constancia?",
]


class IntegrationTestApiV1Auditoria(IntegrationTestCase):
	def setUp(self):
		self.addCleanup(frappe.set_user, "Administrator")
		self.proceso = factories.crear_proceso(prefijo="TAPI").name
		self.ps = factories.crear_programa_sede(prefijo="TAPI")
		self.auditoria = self._auditoria("En ejecucion", add_days(today(), 10))
		lista = frappe.get_doc({
			"doctype": "Lista Verificacion", "titulo": "Lista TAPI", "auditoria": self.auditoria,
			"items": [{"pregunta": p} for p in PREGUNTAS],
		}).insert(ignore_permissions=True)
		for item, resultado in zip(lista.items, ("Conforme", "Conforme parcialmente", "No conforme", "No aplica"),
								   strict=True):
			item.resultado = resultado
		lista.items[0].evidencia_vista = "Calendario publicado."
		lista.items[1].notas = "Sin firma."
		lista.save(ignore_permissions=True)
		self.lista = lista
		self.vencida = self._auditoria("Planificada", add_days(today(), -3))

	def _auditoria(self, estado, fecha):
		doc = frappe.get_doc({
			"doctype": "Auditoria", "titulo": f"Auditoría TAPI {estado}", "proceso": self.proceso,
			"programa_sede": self.ps.name, "fecha_plan": fecha,
			"equipo": [{"usuario": "Administrator", "rol": "Auditor lider", "independiente_del_area": 1}],
		}).insert(ignore_permissions=True)
		frappe.db.set_value("Auditoria", doc.name, "estado", estado, update_modified=False)
		return doc.name

	def _tablero(self, **filtros):
		return api.tablero(proceso=self.proceso, **filtros)

	def test_tablero_respeta_el_contrato(self):
		r = self._tablero()
		self.assertEqual(set(r), {"umbrales", "programa_auditoria", "resumen", "auditorias", "registros", "hallazgos",
								  "auditores", "por_dependencia", "filtros"})
		self.assertEqual(set(r["resumen"]), CLAVES_RESUMEN)
		self.assertEqual(set(r["umbrales"]), {"alto", "medio"})
		self.assertEqual(set(r["filtros"]), {"programas_auditoria", "procesos", "sedes", "facultades", "modalidades",
											 "estados"})
		self.assertEqual(set(r["hallazgos"]), {"por_tipo", "total", "no_conformidades", "escalados", "acciones",
											   "eficaces", "cerrados"})
		self.assertEqual(len(r["auditorias"]), 2)
		for f in r["auditorias"]:
			self.assertEqual(set(f), CLAVES_FILA)

	def test_el_puntaje_suma_puntos_y_senala_lo_que_falta(self):
		f = next(x for x in self._tablero()["auditorias"] if x["auditoria"] == self.auditoria)
		self.assertEqual((f["puntos"], f["posibles"], f["cumplimiento"]), (1.5, 3, 50.0))
		self.assertEqual((f["conformes"], f["parciales"], f["no_conformes"], f["no_aplica"]), (1, 1, 1, 1))
		self.assertEqual(f["sin_hallazgo"], 1)  # el «no conforme» aún sin hallazgo
		self.assertEqual(f["sin_evidencia"], 1)  # el parcial, sin evidencia enlazada ni descrita
		self.assertFalse(f["oficial"])
		self.assertEqual((f["programa"], f["sede"]), (frappe.db.get_value("Programa", self.ps.programa, "nombre"),
													  self.ps.sede))
		self.assertEqual(f["por_registro"]["TAPI-PR-01-R02"], "Conforme parcialmente")
		self.assertEqual(f["lider_usuario"], "Administrator")

	def test_una_auditoria_sin_empezar_con_la_fecha_pasada_esta_vencida(self):
		r = self._tablero()
		vencida = next(x for x in r["auditorias"] if x["auditoria"] == self.vencida)
		self.assertTrue(vencida["vencida"])
		self.assertIsNone(vencida["cumplimiento"])
		self.assertEqual(r["resumen"]["vencidas"], 1)
		self.assertEqual(r["auditores"][0]["vencidas"], 1)

	def test_generar_hallazgos_cierra_lo_que_faltaba_y_alimenta_el_embudo(self):
		self.lista.generar_hallazgos()
		r = self._tablero()
		f = next(x for x in r["auditorias"] if x["auditoria"] == self.auditoria)
		self.assertEqual((f["sin_hallazgo"], f["hallazgos"]), (0, 2))
		self.assertEqual(r["hallazgos"]["total"], 2)
		self.assertEqual(r["hallazgos"]["no_conformidades"], 1)
		self.assertEqual(r["resumen"]["nc_sin_escalar"], 1)

	def test_los_registros_cuentan_cada_resultado_en_su_orden(self):
		registros = self._tablero()["registros"]
		self.assertEqual([x["codigo"] for x in registros], ["TAPI-PR-01-R01", "TAPI-PR-01-R02", "TAPI-PR-02-R01", "P04"])
		self.assertEqual(registros[0]["procedimiento"], "TAPI-PR-01")
		self.assertEqual(registros[1]["parciales"], 1)

	def test_las_observaciones_se_cuentan_aparte_sin_dejar_de_ser_conformes(self):
		"""1.24.0: la portada distingue lo conforme de lo observado; el puntaje no cambia (las dos valen 1)."""
		self.lista.reload()
		antes = next(x for x in self._tablero()["auditorias"] if x["auditoria"] == self.auditoria)["puntos"]
		self.lista.items[0].resultado = "Observacion"
		self.lista.items[0].notas = "Falta publicar el anexo del calendario."
		self.lista.save(ignore_permissions=True)
		r = self._tablero()
		self.assertEqual((r["registros"][0]["conformes"], r["registros"][0]["observaciones"]), (1, 1))
		self.assertEqual(r["registros"][1]["observaciones"], 0)
		self.assertTrue(all(x["tipo"] for x in r["registros"]))
		self.assertEqual(next(x for x in r["auditorias"] if x["auditoria"] == self.auditoria)["puntos"], antes)

	def test_una_auditoria_por_campus_toma_la_sede_de_su_unidad(self):
		"""1.24.0: sin programa, la unidad orgánica dice el campus si es una sede; y el filtro por sede la encuentra."""
		campus = self._auditoria("Planificada", add_days(today(), 20))
		frappe.db.set_value("Auditoria", campus, {"programa_sede": None, "unidad_organica": self.ps.sede},
							update_modified=False)
		r = self._tablero(sede=self.ps.sede)
		self.assertEqual(next(x for x in r["auditorias"] if x["auditoria"] == campus)["sede"], self.ps.sede)
		self.assertIn(self.ps.sede, [x["value"] for x in r["filtros"]["sedes"]])

	def test_los_filtros_acotan(self):
		self.assertEqual([x["auditoria"] for x in self._tablero(estado="Planificada")["auditorias"]], [self.vencida])
		self.assertEqual(len(self._tablero(sede=self.ps.sede)["auditorias"]), 2)
		self.assertEqual(self._tablero(sede="NO-EXISTE")["auditorias"], [])

	def test_detalle_trae_cada_punto(self):
		r = api.detalle(self.auditoria)
		self.assertNotIn("por_registro", r)
		self.assertEqual(r["nivel"], "Bajo")
		self.assertEqual([p["codigo"] for p in r["registros"]], ["TAPI-PR-01-R01", "TAPI-PR-01-R02", "TAPI-PR-02-R01", "P04"])
		self.assertEqual(r["registros"][0]["nombre"], "Calendario anual")
		self.assertEqual(r["registros"][1]["observacion"], "Sin firma.")
		self.assertEqual(r["equipo"][0]["rol"], "Auditor lider")

	def test_respeta_los_permisos_de_quien_llama(self):
		if not frappe.db.exists("User", SIN_PERMISO):
			frappe.get_doc({"doctype": "User", "email": SIN_PERMISO, "first_name": "Sin permiso",
							"send_welcome_email": 0}).insert(ignore_permissions=True)
		frappe.set_user(SIN_PERMISO)
		with self.assertRaises(frappe.PermissionError):
			api.detalle(self.auditoria)

	def test_lee_el_codigo_de_la_pregunta(self):
		self.assertEqual(
			api.registro("PM07-02-01-01-PR-R03 · Plan de evaluación (incluye la matriz) (responsable: Comisión). "
						 "¿Existe, está completo y vigente para el periodo?", 3),
			{"codigo": "PM07-02-01-01-PR-R03", "nombre": "Plan de evaluación (incluye la matriz)",
			 "procedimiento": "PM07-02-01-01-PR"})
		self.assertEqual(api.registro("¿Hay actas?", 7), {"codigo": "P07", "nombre": "¿Hay actas?", "procedimiento": ""})

	def test_solo_lectura_por_get(self):
		from frappe import allowed_http_methods_for_whitelisted_func as metodos

		for nombre in ("sgc.api.v1.auditoria.tablero", "sgc.api.v1.auditoria.detalle", "sgc.api.v1.auditoria.inicio",
					   "sgc.api.v1.auditoria.bandeja"):
			self.assertEqual(metodos[frappe.get_attr(nombre)], ["GET"], nombre)


	# ------------------------------------------------------------------ inicio por perfil y bandeja (1.20.0)
	def _alertas(self):
		"""Las alertas de estas dos auditorías (el inicio corta en 8 y la base trae las de otras pruebas)."""
		mias = {self.auditoria, self.vencida}
		filas = [f for f in api.bandeja()["auditorias"] if f["auditoria"] in mias]
		return api._alertas(filas, mias, ["dpgc", "auditor"], api.dias_aviso())

	def test_inicio_muestra_un_panel_por_perfil(self):
		r = api.inicio()
		self.assertEqual(set(r), {"usuario", "hoy", "dias_aviso", "umbrales", "alertas", "dpgc", "auditor", "calidad"})
		self.assertIn("dpgc", r["usuario"]["perfiles"])  # Administrator es System Manager
		self.assertEqual(api.perfiles(["Auditor Interno", "DPGC", "Miembro de Comité de Calidad"]),
						 ["dpgc", "auditor", "calidad"])
		self.assertEqual(api.perfiles(["Auditor Interno"]), ["auditor"])
		self.assertEqual(api.perfiles([]), [])

	def test_inicio_de_la_dpgc_cuenta_estados_plazos_y_verificacion(self):
		frappe.db.set_value("Auditoria", self.auditoria, "estado", "Ejecutada", update_modified=False)
		d = api.inicio()["dpgc"]
		self.assertEqual(set(d), {"por_estado", "vencidas", "devueltas", "por_vencer", "verificacion", "resultados",
								  "seguimiento", "filtros"})
		self.assertGreaterEqual(d["por_estado"]["Ejecutada"], 1)
		self.assertGreaterEqual(d["vencidas"], 1)
		yo = next(u for u in d["verificacion"] if u["usuario"] == "Administrator")
		self.assertGreaterEqual(yo["finalizadas"], 1)
		# Los resultados solo cuentan lo oficial: una auditoría ejecutada aún no suma.
		self.assertNotIn(self.auditoria, [g["nombre"] for g in d["resultados"]["por_programa"]])

	def test_los_resultados_solo_suman_lo_oficial(self):
		frappe.db.set_value("Auditoria", self.auditoria, "estado", "Cerrada", update_modified=False)
		res = api.inicio(programa=frappe.db.get_value("Programa", self.ps.programa, "nombre"))["dpgc"]["resultados"]
		self.assertEqual((res["auditorias"], res["puntos"], res["posibles"], res["cumplimiento"]), (1, 1.5, 3, 50.0))
		self.assertEqual(res["no_conformes"], 1)
		self.assertEqual(res["por_programa"][0]["cumplimiento"], 50.0)

	def test_alertas_de_plazo_y_de_verificacion(self):
		frappe.db.set_value("Auditoria", self.auditoria, "fecha_plan", today(), update_modified=False)
		alertas = {a["auditoria"]: a for a in self._alertas()}
		self.assertEqual(alertas[self.vencida]["tipo"], "Vencida")
		self.assertEqual(alertas[self.auditoria]["tipo"], "Por vencer")
		self.assertIn("vence hoy", alertas[self.auditoria]["texto"])

	def test_una_devuelta_avisa_al_auditor_con_su_motivo(self):
		frappe.db.set_value("Auditoria", self.auditoria, {"devoluciones": 1, "motivo_devolucion": "Falta evidencia"},
							update_modified=False)
		alerta = next(a for a in self._alertas() if a["auditoria"] == self.auditoria)
		self.assertEqual(alerta["tipo"], "Devuelta")
		self.assertIn("Falta evidencia", alerta["texto"])
		self.assertGreaterEqual(api.inicio()["dpgc"]["devueltas"], 1)

	def test_bandeja_da_grupo_plazo_y_verbo(self):
		filas = {f["auditoria"]: f for f in api.bandeja()["auditorias"]}
		vencida, en_curso = filas[self.vencida], filas[self.auditoria]
		self.assertEqual((vencida["grupo"], vencida["accion"]), ("atender", "Iniciar"))
		self.assertEqual((en_curso["grupo"], en_curso["accion"]), ("atender", "Continuar"))
		self.assertEqual(vencida["dias"], -3)
		self.assertTrue(en_curso["mia"])
		self.assertEqual(en_curso["procedimientos"], ["TAPI-PR-01", "TAPI-PR-02"])  # leídos de las preguntas
		self.assertNotIn("por_registro", en_curso)
		frappe.db.set_value("Auditoria", self.auditoria, "estado", "Ejecutada", update_modified=False)
		f = next(x for x in api.bandeja()["auditorias"] if x["auditoria"] == self.auditoria)
		self.assertEqual((f["grupo"], f["accion"]), ("verificacion", "Ver"))

	def test_bandeja_solo_mias_y_ver_para_quien_no_audita(self):
		frappe.db.delete("Equipo Auditoria", {"parent": self.vencida})
		filas = {f["auditoria"]: f for f in api.bandeja()["auditorias"]}
		self.assertEqual(filas[self.vencida]["accion"], "Ver")
		self.assertNotIn(self.vencida, [f["auditoria"] for f in api.bandeja(solo_mias=1)["auditorias"]])

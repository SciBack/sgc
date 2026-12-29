# Copyright (c) 2026, SciBack and Contributors
# See license.txt

"""El informe directo (`sgc_auditoria_aprobacion_informe: 0`, 1.28.0): sin aprobación de otra persona, con la
confirmación de quien auditó.

Dos caminos: si la auditó otra persona, la dirección de calidad verifica y cierra en un paso y el auditor confirma u
observa; si la auditó quien la cierra, el informe queda oficial en el acto. Y lo que no cambia: con el ajuste
encendido (o sin declarar) nada de esto se ofrece ni se puede hacer.
"""

import frappe
from frappe.model.workflow import apply_workflow, get_transitions
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from sgc.api.v1 import auditoria as base
from sgc.api.v1 import ejecucion as ej
from sgc.api.v1 import informes
from sgc.api.v1 import verificacion as api
from sgc.sgc_auditoria.doctype.auditoria.auditoria import PUNTOS_VERIFICACION
from sgc.tests import factories

AUDITOR = "sgc-prueba-dir-auditor@example.com"
DPGC = "sgc-prueba-dir-dpgc@example.com"
AMBOS = "sgc-prueba-dir-ambos@example.com"
AJENO = "sgc-prueba-dir-ajeno@example.com"
AJUSTE = "sgc_auditoria_aprobacion_informe"
NOTA = "Falta la firma del comité en el acta revisada."


def _usuario(correo, *roles):
	if not frappe.db.exists("User", correo):
		frappe.get_doc({"doctype": "User", "email": correo, "first_name": correo.split("@")[0], "send_welcome_email": 0,
						"roles": [{"role": r} for r in roles]}).insert(ignore_permissions=True)


class _Base(IntegrationTestCase):
	def setUp(self):
		self.addCleanup(frappe.set_user, "Administrator")
		_usuario(AUDITOR, "Auditor Interno")
		_usuario(DPGC, "DPGC")
		_usuario(AMBOS, "DPGC", "Auditor Interno")
		_usuario(AJENO, "Auditor Interno")
		self.proceso = factories.crear_proceso(prefijo="TDIR").name
		self.ps = factories.crear_programa_sede(prefijo="TDIR").name

	def _directo(self, valor=0):
		frappe.conf[AJUSTE] = valor
		self.addCleanup(frappe.conf.pop, AJUSTE, None)

	def _auditada(self, auditor=AUDITOR):
		frappe.set_user("Administrator")
		auditoria = frappe.get_doc({
			"doctype": "Auditoria", "titulo": "Auditoría TDIR", "proceso": self.proceso, "programa_sede": self.ps,
			"fecha_plan": add_days(today(), 10),
			"equipo": [{"usuario": auditor, "rol": "Auditor lider", "independiente_del_area": 1}],
			"criterios": [{"tipo_criterio": "Clausula norma", "referencia": "ISO 9001 9.2"}],
		}).insert(ignore_permissions=True).name
		frappe.get_doc({"doctype": "Lista Verificacion", "titulo": "Lista TDIR", "auditoria": auditoria, "auditor": auditor,
						"items": [{"tipo": "Registro", "codigo": "TDIR-R01", "pregunta": "TDIR-R01 · Calendario"},
								  {"tipo": "Registro", "codigo": "TDIR-R02", "pregunta": "TDIR-R02 · Acta"}],
						}).insert(ignore_permissions=True)
		frappe.set_user(auditor)
		for p, r in zip(ej.iniciar(auditoria)["puntos"], ("Conforme", "No conforme"), strict=True):
			ej.guardar_punto(p["lista"], p["fila"], resultado=r, notas=NOTA)
		ej.finalizar(auditoria)
		return auditoria

	def _fila(self, auditoria):
		return next(f for f in api.verificacion()["auditorias"] if f["auditoria"] == auditoria)

	def _estados(self, auditoria):
		aud = frappe.db.get_value("Auditoria", auditoria, ["estado", "informe"], as_dict=True)
		return aud.estado, frappe.db.get_value("Informe Auditoria", aud.informe, "estado") if aud.informe else None

	def _cerrada_por_la_dpgc(self, **extra):
		auditoria = self._auditada()
		frappe.set_user(DPGC)
		return auditoria, api.cerrar_directo(auditoria, puntos=list(PUNTOS_VERIFICACION), **extra)


class IntegrationTestInformeDirecto(_Base):
	def test_la_audita_otra_persona_la_dpgc_cierra_y_el_auditor_confirma(self):
		self._directo()
		auditoria = self._auditada()
		frappe.set_user(DPGC)
		self.assertTrue(api.verificacion()["directo"])
		f = self._fila(auditoria)
		self.assertFalse(f["propia"])
		self.assertIn("cerrar_directo", f["acciones"])
		self.assertNotIn("verificar", f["acciones"])
		with self.assertRaises(frappe.ValidationError):  # los cinco puntos siguen siendo obligatorios
			api.cerrar_directo(auditoria, puntos=list(PUNTOS_VERIFICACION)[:2])
		r = api.cerrar_directo(auditoria, puntos=list(PUNTOS_VERIFICACION))
		self.assertEqual(r["estado"], "Por confirmar")
		self.assertTrue(r["confirma"])
		self.assertEqual(self._estados(auditoria), ("Informe emitido", "Por confirmar"))
		inf = frappe.get_doc("Informe Auditoria", r["informe"])
		self.assertEqual((inf.emitido_por, inf.confirma, inf.directo), (DPGC, AUDITOR, 1))
		self.assertIn("50 %", inf.resumen_ejecutivo)
		f = self._fila(auditoria)
		self.assertEqual((f["paso"], bool(f["por_confirmar"])), ("por_confirmar", True))
		self.assertNotIn("confirmar", f["acciones"])
		self.assertFalse(f["oficial"])

		frappe.set_user(AJENO)
		with self.assertRaises(frappe.ValidationError):
			api.confirmar_informe(inf.name)
		frappe.set_user(AUDITOR)
		self.assertIn("Por confirmar", [a["tipo"] for a in base.inicio()["alertas"]])
		fila = next(x for x in informes.informes()["informes"] if x["auditoria"] == auditoria)
		self.assertEqual((fila["grupo"], fila["acciones"]), ("aprobar", ["confirmar", "observar"]))
		api.confirmar_informe(inf.name)
		self.assertEqual(self._estados(auditoria), ("Cerrada", "Aprobado"))
		inf.reload()
		self.assertEqual((inf.confirmado_por, inf.aprobado_por, str(inf.fecha_aprobacion)), (AUDITOR, None, today()))
		frappe.set_user(DPGC)
		self.assertTrue(self._fila(auditoria)["oficial"])
		html = frappe.get_print("Informe Auditoria", inf.name, "Informe de Auditoria")
		self.assertIn("Confirmado por el auditor", html)
		self.assertNotIn("Aprobado por", html)

	def test_la_audita_quien_la_cierra_y_sale_oficial_sin_verificacion(self):
		self._directo()
		auditoria = self._auditada(AMBOS)
		self.assertTrue(self._fila(auditoria)["propia"])
		r = api.cerrar_directo(auditoria)
		self.assertEqual((r["estado"], r["confirma"]), ("Aprobado", None))
		self.assertEqual(self._estados(auditoria), ("Cerrada", "Aprobado"))
		self.assertIsNone(frappe.db.get_value("Auditoria", auditoria, "verificado_por"))
		historial = " ".join(frappe.get_all("Comment", {"reference_name": auditoria, "comment_type": "Comment"},
											pluck="content"))
		self.assertIn("Cerrada sin verificación", historial)
		html = frappe.get_print("Informe Auditoria", r["informe"], "Informe de Auditoria")
		self.assertIn("Lo emite quien hizo la auditoría.", html)

	def test_el_auditor_observa_y_la_dpgc_corrige_y_reenvia(self):
		self._directo()
		auditoria, r = self._cerrada_por_la_dpgc()
		frappe.set_user(AUDITOR)
		with self.assertRaises(frappe.ValidationError):
			api.observar_informe(r["informe"], "")
		api.observar_informe(r["informe"], "El acta sí estaba firmada.")
		self.assertEqual(self._estados(auditoria), ("Informe emitido", "Borrador"))
		frappe.set_user(DPGC)
		self.assertEqual(self._fila(auditoria)["informe"]["observaciones"], "El acta sí estaba firmada.")
		red = informes.enviar(auditoria, "Resumen corregido.", "Conclusiones.", "Recomendaciones.")
		self.assertEqual((red["informe"]["estado"], red["informe"]["resumen"]), ("Por confirmar", "Resumen corregido."))
		self.assertFalse(red["informe"]["observaciones"])
		frappe.set_user(AUDITOR)
		api.confirmar_informe(r["informe"])
		self.assertEqual(self._estados(auditoria), ("Cerrada", "Aprobado"))

	def test_lo_que_se_confirma_es_lo_que_se_envio(self):
		self._directo()
		_auditoria, r = self._cerrada_por_la_dpgc()
		frappe.set_user(AUDITOR)
		inf = frappe.get_doc("Informe Auditoria", r["informe"])
		inf.conclusiones = "Otra cosa."
		with self.assertRaises(frappe.ValidationError):
			inf.save()

	def test_si_no_confirma_la_dpgc_lo_hace_oficial_con_su_motivo(self):
		self._directo()
		auditoria, r = self._cerrada_por_la_dpgc()
		self.assertIn("hacer_oficial", self._fila(auditoria)["acciones"])
		with self.assertRaises(frappe.ValidationError):
			api.hacer_oficial(r["informe"], " ")
		api.hacer_oficial(r["informe"], "El auditor ya no trabaja aquí.")
		self.assertEqual(self._estados(auditoria), ("Cerrada", "Aprobado"))
		inf = frappe.get_doc("Informe Auditoria", r["informe"])
		self.assertEqual((inf.confirmado_por, inf.aprobado_por), (None, None))
		self.assertIn("El auditor ya no trabaja aquí.",
					  frappe.get_print("Informe Auditoria", inf.name, "Informe de Auditoria"))

	def test_reabrir_retira_el_informe_y_al_cerrar_lleva_las_cifras_nuevas(self):
		self._directo()
		auditoria, r = self._cerrada_por_la_dpgc()
		api.reabrir(auditoria, "Hay que corregir el acta.")
		self.assertEqual(self._estados(auditoria), ("Ejecutada", "Borrador"))
		api.devolver(auditoria, "Corrija el acta.")
		frappe.set_user(AUDITOR)
		p = next(p for p in ej.ejecucion(auditoria)["puntos"] if p["codigo"] == "TDIR-R02")
		ej.guardar_punto(p["lista"], p["fila"], resultado="Conforme", notas="Ya está firmada por el comité.")
		ej.finalizar(auditoria)
		frappe.set_user(DPGC)
		r2 = api.cerrar_directo(auditoria, puntos=list(PUNTOS_VERIFICACION))
		self.assertEqual(r2["informe"], r["informe"])
		self.assertIn("100 %", frappe.db.get_value("Informe Auditoria", r2["informe"], "resumen_ejecutivo"))

	def test_al_cerrar_se_generan_los_hallazgos_si_se_pide(self):
		self._directo()
		auditoria = self._auditada(AMBOS)
		self.assertEqual(self._fila(auditoria)["por_hallar"], 1)
		api.cerrar_directo(auditoria, hallazgos=1)
		self.assertEqual(frappe.db.count("Hallazgo Auditoria", {"auditoria": auditoria}), 1)
		self.assertEqual(self._fila(auditoria)["por_hallar"], 0)

	def test_lo_que_ya_estaba_en_revision_tambien_sale(self):
		"""Lo enviado con la aprobación encendida no se queda trabado al apagarla."""
		auditoria = self._auditada()
		frappe.set_user(DPGC)
		api.verificar(auditoria, puntos=list(PUNTOS_VERIFICACION))
		frappe.set_user(AUDITOR)
		ej.enviar_informe(auditoria, "Texto del auditor.")
		self._directo()
		frappe.set_user(DPGC)
		self.assertIn("aprobar_informe", self._fila(auditoria)["acciones"])
		r = api.cerrar_directo(auditoria)
		self.assertEqual(r["estado"], "Por confirmar")
		self.assertEqual(frappe.db.get_value("Informe Auditoria", r["informe"], "conclusiones"), "Texto del auditor.")

	def test_el_auditor_ya_no_envia_el_informe(self):
		self._directo()
		auditoria = self._auditada()
		frappe.set_user(DPGC)
		api.verificar(auditoria, puntos=list(PUNTOS_VERIFICACION))
		frappe.set_user(AUDITOR)
		self.assertFalse(ej.ejecucion(auditoria)["puede"]["enviar_informe"])
		self.assertFalse(informes.redaccion(auditoria)["puede_redactar"])
		frappe.set_user(DPGC)
		self.assertTrue(informes.redaccion(auditoria)["puede_redactar"])

	def test_metodos_http(self):
		metodos = frappe.allowed_http_methods_for_whitelisted_func
		for nombre in ("sgc.api.v1.verificacion.cerrar_directo", "sgc.api.v1.verificacion.confirmar_informe",
					   "sgc.api.v1.verificacion.observar_informe", "sgc.api.v1.verificacion.hacer_oficial"):
			self.assertEqual(metodos[frappe.get_attr(nombre)], ["POST"], nombre)


class IntegrationTestConAprobacion(_Base):
	"""El ajuste encendido, o sin declarar: la segregación de siempre."""

	def test_no_se_ofrece_ni_se_puede(self):
		for valor in (None, 1):
			with self.subTest(valor=valor):
				if valor is not None:
					self._directo(valor)
				auditoria = self._auditada(AMBOS)
				self.assertFalse(api.verificacion()["directo"])
				self.assertNotIn("cerrar_directo", self._fila(auditoria)["acciones"])
				with self.assertRaises(frappe.ValidationError):
					api.cerrar_directo(auditoria)
				inf = frappe.get_doc({"doctype": "Informe Auditoria", "auditoria": auditoria, "conclusiones": "x"}).insert()
				acciones = {t.action for t in get_transitions(inf)}
				self.assertFalse(acciones & {"Enviar al auditor", "Hacer oficial"}, acciones)
				inf.estado = "Aprobado"
				with self.assertRaises(frappe.ValidationError):
					inf.save()
				self.assertNotIn("Cerrar auditoria",
								 {t.action for t in get_transitions(frappe.get_doc("Auditoria", auditoria))})

	def test_volver_a_encenderla_deja_terminar_lo_enviado(self):
		self._directo()
		auditoria, r = self._cerrada_por_la_dpgc()
		frappe.conf[AJUSTE] = 1
		frappe.set_user(AUDITOR)
		apply_workflow(frappe.get_doc("Informe Auditoria", r["informe"]), "Confirmar")
		self.assertEqual(self._estados(auditoria), ("Cerrada", "Aprobado"))

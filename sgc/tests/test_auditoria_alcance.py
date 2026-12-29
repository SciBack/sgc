# Copyright (c) 2026, SciBack and Contributors
# See license.txt

"""Qué se evalúa en cada auditoría (`sgc.auditoria_alcance` y su API en `sgc.api.v1.programacion`, 1.28.0).

Lo que se vigila: lo que se deja fuera no llega al auditor, la meta y la exigencia cambian solo en esa auditoría, la
ficha y la plantilla quedan intactas, y después de empezar ya no se cambia.
"""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from sgc import auditoria_alcance as al
from sgc.api.v1 import ejecucion as ej
from sgc.api.v1 import programacion as api
from sgc.tests import factories

AUDITOR = "sgc-prueba-alc-auditor@example.com"
DPGC = "sgc-prueba-alc-dpgc@example.com"

PUNTOS = [
	{"tipo": "Registro", "codigo": "R01", "pregunta": "R01 · Calendario", "evidencia_obligatoria": 0},
	{"tipo": "Registro", "codigo": "R02", "pregunta": "R02 · Acta", "evidencia_obligatoria": 1},
	{"tipo": "Indicador", "codigo": "I01", "pregunta": "Aprobados: ¿alcanza la meta (mayor o igual 90 %)?",
	 "valor_meta": 90, "sentido": "Mayor o igual"},
	{"tipo": "Pregunta", "codigo": None, "pregunta": "¿Está firmado?"},
	{"tipo": "Pregunta", "codigo": None, "pregunta": "¿Está firmado?"},
]


class TestAlcance(IntegrationTestCase):
	def test_las_claves_distinguen_los_puntos_repetidos(self):
		claves = al.claves(PUNTOS)
		self.assertEqual(claves[:3], ["Registro|R01", "Registro|R02", "Indicador|I01"])
		self.assertEqual(len(set(claves)), 5)

	def test_sin_alcance_entra_todo_igual(self):
		self.assertEqual(al.aplicar(PUNTOS, None), (PUNTOS, [], []))
		self.assertIsNone(al.resumen(5, [], []))

	def test_deja_fuera_exige_y_cambia_la_meta_sin_tocar_el_origen(self):
		elegidos, fuera, metas = al.aplicar(PUNTOS, [
			{"clave": "Registro|R01", "evalua": False},
			{"clave": "Registro|R02", "evalua": True, "evidencia_obligatoria": False},
			{"clave": "Indicador|I01", "evalua": 1, "valor_meta": "75.5"}])
		self.assertEqual((len(elegidos), fuera), (4, ["Registro|R01"]))
		self.assertEqual(elegidos[0]["evidencia_obligatoria"], 0)
		self.assertEqual(elegidos[1]["valor_meta"], 75.5)
		self.assertEqual(elegidos[1]["pregunta"], "Aprobados: ¿alcanza la meta (mayor o igual 75.5 %)?")
		self.assertEqual(metas, [("I01", "mayor o igual 90", "mayor o igual 75.5")])
		self.assertEqual((PUNTOS[1]["evidencia_obligatoria"], PUNTOS[2]["valor_meta"]), (1, 90))
		texto = al.resumen(5, fuera, metas)
		self.assertIn("4 de 5 puntos. Fuera: R01.", texto)
		self.assertIn("I01, mayor o igual 75.5 (en la ficha, mayor o igual 90)", texto)

	def test_rechaza_lo_que_no_se_puede_aplicar(self):
		for alcance in ([{"clave": "Registro|OTRO", "evalua": 0}], [{"clave": c, "evalua": 0} for c in al.claves(PUNTOS)],
						[{"clave": "Indicador|I01", "valor_meta": "mucho"}],
						[{"clave": "Indicador|I01", "valor_meta": 5, "sentido": "Más o menos"}]):
			with self.assertRaises(al.AlcanceInvalido):
				al.aplicar(PUNTOS, alcance)


def _usuario(correo, *roles):
	if not frappe.db.exists("User", correo):
		frappe.get_doc({"doctype": "User", "email": correo, "first_name": correo.split("@")[0], "send_welcome_email": 0,
						"roles": [{"role": r} for r in roles]}).insert(ignore_permissions=True)


class IntegrationTestAlcanceDeAuditoria(IntegrationTestCase):
	def setUp(self):
		self.addCleanup(frappe.set_user, "Administrator")
		_usuario(AUDITOR, "Auditor Interno")
		_usuario(DPGC, "DPGC")
		proceso = factories.crear_proceso(prefijo="TALC").name
		self.ps = [factories.crear_programa_sede(codigo=f"TALC-PS-{n}", prefijo=f"TALC{n}").name for n in (1, 2)]
		self.indicador = factories.crear_indicador(prefijo="TALC").name
		self.proc = frappe.get_doc({
			"doctype": "Procedimiento", "codigo": f"TALC-{frappe.generate_hash(length=6)}", "titulo": "Perfil",
			"proceso": proceso,
			"registros": [{"codigo": f"TALC-R0{n}", "registro": f"Registro {n}", "nivel_aplicacion": "Programa",
						   "evidencia_obligatoria": int(n == 1)} for n in (1, 2, 3)],
			"indicadores": [{"indicador": self.indicador, "sentido": "Mayor o igual", "valor_meta": 90, "unidad": "%",
							 "nivel_aplicacion": "Programa"}],
		}).insert(ignore_permissions=True).name
		frappe.db.set_value("Procedimiento", self.proc, "estado", "Publicado")
		self.programa = frappe.get_doc({"doctype": "Programa Auditoria", "titulo": "Programa TALC"}).insert(
			ignore_permissions=True).name
		frappe.set_user(DPGC)

	def _programar(self, alcance=None, **extra):
		return api.programar(self.programa, [self.proc], **{
			"programas_sede": self.ps, "auditores": [AUDITOR], "fecha_inicio": today(),
			"fecha_limite": add_days(today(), 20), "simular": 0, "alcance": frappe.as_json(alcance or {}), **extra})

	def _puntos(self, auditoria):
		lista = frappe.db.get_value("Lista Verificacion", {"auditoria": auditoria}, "name")
		return {i.codigo: i for i in frappe.get_doc("Lista Verificacion", lista).items}

	def _alcance(self):
		return {self.proc: [{"clave": "Registro|TALC-R02", "evalua": False},
							{"clave": "Registro|TALC-R03", "evidencia_obligatoria": True},
							{"clave": f"Indicador|{self.indicador}", "valor_meta": 80}]}

	def test_se_elige_al_programar_y_vale_para_todas_las_que_se_crean(self):
		g = api.alcance(frappe.as_json([self.proc]))[0]
		self.assertEqual((g["id"], g["origen"], len(g["puntos"])), (self.proc, "ficha", 4))
		self.assertTrue(all(p["evalua"] for p in g["puntos"]))
		self.assertEqual(g["puntos"][3]["valor_meta"], 90)
		creadas = self._programar(self._alcance())["creadas"]
		self.assertEqual(len(creadas), 2)
		for c in creadas:
			puntos = self._puntos(c["auditoria"])
			self.assertEqual(set(puntos), {"TALC-R01", "TALC-R03", self.indicador})
			self.assertTrue(puntos["TALC-R03"].evidencia_obligatoria)
			self.assertEqual(puntos[self.indicador].valor_meta, 80)
			self.assertIn("80", puntos[self.indicador].pregunta)
			historial = " ".join(frappe.get_all("Comment", {"reference_name": c["auditoria"], "comment_type": "Comment"},
												pluck="content"))
			self.assertIn("TALC-R02", historial)
		ficha = frappe.get_doc("Procedimiento", self.proc)
		self.assertEqual((len(ficha.registros), ficha.indicadores[0].valor_meta), (3, 90))
		self.assertFalse(ficha.registros[2].evidencia_obligatoria)

	def test_lo_que_queda_fuera_no_le_aparece_al_auditor(self):
		auditoria = self._programar(self._alcance(), programas_sede=self.ps[:1])["creadas"][0]["auditoria"]
		frappe.set_user(AUDITOR)
		self.assertNotIn("TALC-R02", [p["codigo"] for p in ej.ejecucion(auditoria)["puntos"]])

	def test_un_alcance_que_ya_no_vale_se_dice_antes_de_crear(self):
		with self.assertRaises(frappe.ValidationError):
			self._programar({self.proc: [{"clave": "Registro|OTRO", "evalua": False}]}, simular=1)
		with self.assertRaises(frappe.ValidationError):
			self._programar({self.proc: [{"clave": p["clave"], "evalua": False}
										 for p in api.alcance([self.proc])[0]["puntos"]]})
		self.assertEqual(frappe.db.count("Auditoria", {"programa_auditoria": self.programa}), 0)

	def test_la_plantilla_tambien_se_acota_y_queda_intacta(self):
		frappe.set_user("Administrator")
		plantilla = frappe.get_doc({"doctype": "Lista Verificacion", "titulo": "Plantilla TALC", "procedimiento": self.proc,
									"items": [{"codigo": "1.1", "pregunta": "¿Uno?"}, {"codigo": "1.2", "pregunta": "¿Dos?"}],
									}).insert(ignore_permissions=True).name
		frappe.set_user(DPGC)
		g = api.alcance([self.proc])[0]
		self.assertEqual((g["origen"], [p["codigo"] for p in g["puntos"]]), ("plantilla", ["1.1", "1.2"]))
		r = self._programar({self.proc: [{"clave": "Pregunta|1.1", "evalua": False}]}, programas_sede=self.ps[:1])
		auditoria = r["creadas"][0]["auditoria"]
		self.assertEqual(set(self._puntos(auditoria)), {"1.2"})
		self.assertEqual(len(frappe.get_doc("Lista Verificacion", plantilla).items), 2)
		self.assertEqual([p["evalua"] for p in api.alcance_de(auditoria)[0]["puntos"]], [False, True])

	def test_se_cambia_mientras_no_empieza(self):
		auditoria = self._programar(self._alcance(), programas_sede=self.ps[:1])["creadas"][0]["auditoria"]
		fila = next(f for f in api.programacion()["auditorias"] if f["auditoria"] == auditoria)
		self.assertIn("alcance", fila["acciones"])
		g = api.alcance_de(auditoria)[0]
		por_codigo = {p["codigo"]: p for p in g["puntos"]}
		self.assertFalse(por_codigo["TALC-R02"]["evalua"])
		self.assertEqual((por_codigo[self.indicador]["valor_meta"], por_codigo[self.indicador]["origen"]["valor_meta"]),
						 (80, 90))
		api.cambiar_alcance(auditoria, frappe.as_json({g["id"]: [{"clave": "Registro|TALC-R01", "evalua": False}]}))
		puntos = self._puntos(auditoria)
		self.assertEqual(set(puntos), {"TALC-R02", "TALC-R03", self.indicador})
		self.assertEqual(puntos[self.indicador].valor_meta, 90)
		frappe.set_user(AUDITOR)
		with self.assertRaises(frappe.PermissionError):
			api.cambiar_alcance(auditoria, {g["id"]: []})
		ej.iniciar(auditoria)
		frappe.set_user(DPGC)
		self.assertNotIn("alcance", next(f for f in api.programacion()["auditorias"]
										 if f["auditoria"] == auditoria)["acciones"])
		with self.assertRaises(frappe.ValidationError):
			api.cambiar_alcance(auditoria, {g["id"]: []})

	def test_metodos_http(self):
		metodos = frappe.allowed_http_methods_for_whitelisted_func
		for nombre in ("sgc.api.v1.programacion.alcance", "sgc.api.v1.programacion.alcance_de"):
			self.assertEqual(metodos[frappe.get_attr(nombre)], ["GET"], nombre)
		self.assertEqual(metodos[frappe.get_attr("sgc.api.v1.programacion.cambiar_alcance")], ["POST"])

"""Contrato de `sgc.api.v1.programacion` y `sgc.api.v1.historial` (1.26.0).

Lo que se vigila: solo programa la dirección de calidad, lo programado no se repite salvo que sea extraordinario, el
reparto respeta la carga y la independencia, cada cambio exige su motivo y lo deja en el historial, y el Excel lleva
exactamente lo filtrado.
"""

from io import BytesIO
from unittest.mock import patch

import frappe
import openpyxl
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, getdate, today

from sgc.api.v1 import historial as his
from sgc.api.v1 import programacion as api
from sgc.sgc_auditoria.doctype.programa_auditoria.programa_auditoria import carga_de
from sgc.tests import factories

UNO = "sgc-prueba-prog-uno@example.com"
DOS = "sgc-prueba-prog-dos@example.com"
DPGC = "sgc-prueba-prog-dpgc@example.com"
MOTIVO = "Lo pidió la escuela por escrito."


def _usuario(correo, *roles):
	if not frappe.db.exists("User", correo):
		frappe.get_doc({"doctype": "User", "email": correo, "first_name": correo.split("@")[0], "send_welcome_email": 0,
						"roles": [{"role": r} for r in roles]}).insert(ignore_permissions=True)


class IntegrationTestApiV1Programacion(IntegrationTestCase):
	def setUp(self):
		self.addCleanup(frappe.set_user, "Administrator")
		avisar = patch.object(api, "enqueue_create_notification")
		self.avisos = avisar.start()
		self.addCleanup(avisar.stop)
		_usuario(UNO, "Auditor Interno")
		_usuario(DOS, "Auditor Interno")
		_usuario(DPGC, "DPGC")
		self.proceso = factories.crear_proceso(prefijo="TPRG").name
		self.ps = [factories.crear_programa_sede(codigo=f"TPRG-PS-{n}", prefijo=f"TPRG{n}") for n in (1, 2, 3)]
		self.proc = frappe.get_doc({"doctype": "Procedimiento", "codigo": f"TPRG-{frappe.generate_hash(length=6)}",
									"titulo": "Evaluación del perfil", "proceso": self.proceso}).insert(ignore_permissions=True).name
		self.programa = frappe.get_doc({"doctype": "Programa Auditoria", "titulo": "Programa TPRG"}).insert(
			ignore_permissions=True).name
		frappe.set_user(DPGC)

	def _programar(self, simular=0, **extra):
		return api.programar(self.programa, [self.proc], **{
			"programas_sede": [p.name for p in self.ps], "fecha_inicio": today(), "fecha_limite": add_days(today(), 20),
			"simular": simular, **extra})

	def _fila(self, auditoria):
		return next(f for f in api.programacion()["auditorias"] if f["auditoria"] == auditoria)

	def test_se_ve_antes_de_crear_y_no_se_repite(self):
		vista = self._programar(simular=1, auditores=[UNO, DOS])
		self.assertEqual(vista["nuevas"], 3)
		self.assertEqual(frappe.db.count("Auditoria", {"programa_auditoria": self.programa}), 0)
		carga = carga_de([UNO, DOS], None)
		for f in vista["filas"]:  # siempre al que menos lleva; en empate, el primero elegido
			self.assertEqual(f["auditor"], UNO if carga[UNO] <= carga[DOS] else DOS)
			carga[f["auditor"]] += 1
		r = self._programar(auditores=[UNO, DOS])
		self.assertEqual(len(r["creadas"]), 3)
		f = self._fila(r["creadas"][0]["auditoria"])
		self.assertEqual((f["fecha_inicio"], f["fecha_limite"]), (today(), add_days(today(), 20)))
		self.assertEqual(f["acciones"], ["reasignar", "fechas", "anular"])
		self.assertEqual({u for c in self.avisos.call_args_list for u in c.args[0]},
						 {c["auditor"] for c in r["creadas"]})
		otra = self._programar()
		self.assertEqual((len(otra["creadas"]), len(otra["omitidas"])), (0, 3))

	def test_la_extraordinaria_repite_y_exige_motivo(self):
		self._programar(programas_sede=[self.ps[0].name])
		with self.assertRaises(frappe.ValidationError):
			self._programar(programas_sede=[self.ps[0].name], extraordinaria=1)
		r = self._programar(programas_sede=[self.ps[0].name], extraordinaria=1, motivo_extraordinaria=MOTIVO)
		f = self._fila(r["creadas"][0]["auditoria"])
		self.assertEqual((f["extraordinaria"], f["motivo_extraordinaria"]), (True, MOTIVO))

	def test_el_reparto_respeta_la_independencia_y_la_carga(self):
		frappe.db.set_value("Programa Sede", self.ps[0].name, "escuela", self.ps[0].sede)
		frappe.db.set_value("User", UNO, "sgc_unidad_organica", self.ps[0].sede)
		self.addCleanup(frappe.db.set_value, "User", UNO, "sgc_unidad_organica", None)
		filas = {f["ambito"]: f for f in self._programar(simular=1, auditores=[UNO, DOS])["filas"]}
		self.assertEqual(filas[self.ps[0].name]["auditor"], DOS)
		solo = self._programar(simular=1, auditores=[UNO], programas_sede=[self.ps[0].name])
		self.assertEqual((solo["nuevas"], solo["filas"][0]["auditor"]), (0, None))
		self.assertTrue(solo["filas"][0]["error"])
		op = api.opciones(self.programa)
		uno = next(a for a in op["auditores"] if a["usuario"] == UNO)
		self.assertIn(self.ps[0].name, uno["no_puede"])

	def test_opciones_dice_de_donde_sale_la_lista(self):
		p = next(x for x in api.opciones(self.programa)["procedimientos"] if x["value"] == self.proc)
		self.assertEqual((p["proceso"], p["lista"]), (self.proceso, None))
		self.assertTrue(p["macroproceso"])

	def test_asignar_reasignar_fechas_y_anular(self):
		nombre = self._programar(programas_sede=[self.ps[0].name])["creadas"][0]["auditoria"]
		self.assertEqual(self._fila(nombre)["acciones"][0], "asignar")
		self.assertIn(UNO, [a["usuario"] for a in api.auditores(nombre)])
		api.asignar(nombre, UNO)
		self.assertEqual(self._fila(nombre)["lider_usuario"], UNO)
		self.assertNotIn(UNO, [a["usuario"] for a in api.auditores(nombre)])
		with self.assertRaises(frappe.ValidationError):
			api.asignar(nombre, DOS)
		api.asignar(nombre, DOS, MOTIVO)
		self.assertEqual(self._fila(nombre)["lider_usuario"], DOS)
		with self.assertRaises(frappe.ValidationError):
			api.cambiar_fechas(nombre, "corto", fecha_limite=add_days(today(), 30))
		with self.assertRaises(frappe.ValidationError):
			api.cambiar_fechas(nombre, MOTIVO, fecha_limite=add_days(today(), -3))
		api.cambiar_fechas(nombre, MOTIVO, fecha_limite=add_days(today(), 30))
		self.assertEqual(self._fila(nombre)["fecha_limite"], add_days(today(), 30))
		comentarios = frappe.get_all("Comment", {"reference_name": nombre, "comment_type": "Comment"}, pluck="content")
		self.assertTrue(any("Fechas cambiadas" in c and MOTIVO in c for c in comentarios))
		api.anular(nombre, MOTIVO)
		doc = frappe.get_doc("Auditoria", nombre)
		self.assertEqual((doc.estado, doc.motivo_anulacion, doc.anulada_por), ("Anulada", MOTIVO, DPGC))
		self.assertEqual(self._fila(nombre)["acciones"], [])

	def test_solo_programa_la_direccion_de_calidad(self):
		nombre = self._programar(programas_sede=[self.ps[0].name], auditores=[UNO])["creadas"][0]["auditoria"]
		frappe.set_user(UNO)
		r = api.programacion()
		self.assertEqual((r["puede"], r["programas"]), (False, []))
		self.assertEqual(self._fila(nombre)["acciones"], [])
		for llamada in (lambda: api.opciones(self.programa), lambda: api.auditores(nombre), self._programar,
						lambda: api.asignar(nombre, DOS, MOTIVO), lambda: api.cambiar_fechas(nombre, MOTIVO),
						lambda: api.anular(nombre, MOTIVO), his.excel):
			with self.assertRaises(frappe.PermissionError):
				llamada()

	def test_historial_filtra_busca_y_exporta_lo_mismo(self):
		creadas = [c["auditoria"] for c in self._programar(auditores=[UNO])["creadas"]]
		r = his.historial(proceso=self.proceso)
		self.assertEqual(sorted(f["auditoria"] for f in r["auditorias"]), sorted(creadas))
		self.assertEqual((r["total"], r["pagina"], r["paginas"]), (3, 1, 1))
		self.assertGreaterEqual(r["sin_filtrar"], 3)
		self.assertIn(self.proceso, [p["value"] for p in r["filtros"]["procesos"]])
		una = his.historial(texto=f"{creadas[1].lower()} prog-uno", proceso=self.proceso)
		self.assertEqual([f["auditoria"] for f in una["auditorias"]], [creadas[1]])
		self.assertEqual(his.historial(proceso=self.proceso, estado="Cerrada")["total"], 0)
		his.excel(proceso=self.proceso)
		hoja = openpyxl.load_workbook(BytesIO(frappe.local.response.filecontent)).active
		filas = list(hoja.iter_rows(values_only=True))
		self.assertEqual(filas[0][0], "Auditoría")
		self.assertEqual(sorted(f[0] for f in filas[1:]), sorted(creadas))
		self.assertEqual(getdate(filas[1][12]), getdate(add_days(today(), 20)))

	def test_buscar_ignora_tildes_y_orden(self):
		base = {"auditoria": "AUD-1", "titulo": "x", "programa": "Ingeniería Ambiental", "sede_nombre": "Juliaca",
				"lider": None, "proceso_nombre": None, "procedimientos": []}
		self.assertEqual(len(his.filtrar([base], {}, "juliaca ingenieria")), 1)
		self.assertEqual(his.filtrar([base], {}, "ingenieria lima"), [])

	def test_metodos_http(self):
		metodos = frappe.allowed_http_methods_for_whitelisted_func
		for nombre in ("sgc.api.v1.programacion.programacion", "sgc.api.v1.programacion.opciones",
					   "sgc.api.v1.programacion.auditores", "sgc.api.v1.historial.historial", "sgc.api.v1.historial.excel"):
			self.assertEqual(metodos[frappe.get_attr(nombre)], ["GET"], nombre)
		for nombre in ("sgc.api.v1.programacion.programar", "sgc.api.v1.programacion.asignar",
					   "sgc.api.v1.programacion.cambiar_fechas", "sgc.api.v1.programacion.anular"):
			self.assertEqual(metodos[frappe.get_attr(nombre)], ["POST"], nombre)

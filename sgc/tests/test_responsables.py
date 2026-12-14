# Copyright (c) 2026, SciBack and Contributors
# See license.txt

"""Responsable de calidad del programa y sede (`sgc.responsables`) y preferencias de correo (`sgc.correo`).

- El presidente del comité de autoevaluación activo es el responsable de calidad: al guardar el comité recibe el rol
  y la vista de su programa; al reemplazarlo, desactivar el comité o vencer su fecha, los pierde.
- A quien tiene un rol amplio no se le acota; quien es responsable en dos programas conserva el rol al dejar uno.
- Un programa no tiene dos comités de autoevaluación activos; el responsable usa un correo institucional.
- El detalle del tablero y el aviso de los lunes nombran al responsable.
- Los avisos van a la dirección que la persona eligió; lo de su cuenta, siempre al institucional.
"""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from sgc import correo, responsables
from sgc.api.v1 import acreditacion
from sgc.tests import factories

PREFIJO = "TESTRESP"
DOMINIO = "sgc-prueba-resp.example.com"
UNO = f"uno@{DOMINIO}"
DOS = f"dos@{DOMINIO}"
AMPLIA = f"amplia@{DOMINIO}"
ROL = responsables.ROL_RESPONSABLE


def _usuario(correo_, roles=()):
	if not frappe.db.exists("User", correo_):
		frappe.get_doc({"doctype": "User", "email": correo_, "first_name": correo_.split("@")[0].title(),
						"send_welcome_email": 0, "roles": [{"role": r} for r in roles]}).insert(ignore_permissions=True)


def _comite(programa_sede, presidente, estado="Activo", **extra):
	return frappe.get_doc({
		"doctype": "Comite", "codigo": f"{PREFIJO}-COM-{frappe.generate_hash(length=6)}", "nombre": "Comité de prueba",
		"tipo": "Autoevaluación de programa", "programa_sede": programa_sede, "estado": estado,
		"presidente": presidente, **extra,
	}).insert(ignore_permissions=True)


def _ve(usuario, programa_sede):
	return bool(frappe.db.exists("User Permission", {"user": usuario, "allow": "Programa Sede",
													 "for_value": programa_sede}))


def _tiene_rol(usuario):
	return ROL in frappe.get_roles(usuario)


class IntegrationTestResponsables(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		_usuario(UNO)
		_usuario(DOS)
		_usuario(AMPLIA, roles=("Analista de Calidad (DPGC)",))

	def setUp(self):
		frappe.set_user("Administrator")
		self.ps = factories.crear_programa_sede(prefijo=PREFIJO).name

	def test_el_presidente_recibe_rol_y_vista_de_su_programa(self):
		_comite(self.ps, UNO)
		self.assertTrue(_tiene_rol(UNO))
		self.assertTrue(_ve(UNO, self.ps))
		self.assertEqual(responsables.de_programa(self.ps)["usuario"], UNO)

	def test_al_reemplazarlo_el_que_sale_pierde_el_acceso(self):
		c = _comite(self.ps, UNO)
		c.presidente = DOS
		c.save(ignore_permissions=True)
		self.assertFalse(_ve(UNO, self.ps))
		self.assertFalse(_tiene_rol(UNO))
		self.assertTrue(_ve(DOS, self.ps))
		self.assertTrue(_tiene_rol(DOS))

	def test_al_desactivar_el_comite_se_pierde_el_acceso(self):
		c = _comite(self.ps, UNO)
		c.estado = "Inactivo"
		c.save(ignore_permissions=True)
		self.assertFalse(_ve(UNO, self.ps))
		self.assertIsNone(responsables.de_programa(self.ps))

	def test_al_vencer_su_fecha_lo_retira_la_tarea_diaria(self):
		c = _comite(self.ps, UNO)
		frappe.db.set_value("Comite", c.name, "responsable_hasta", frappe.utils.add_days(frappe.utils.getdate(), -1))
		self.assertIn(c.name, responsables.retirar_vencidos())
		self.assertFalse(_ve(UNO, self.ps))
		self.assertIsNone(responsables.de_programa(self.ps))

	def test_responsable_en_dos_programas_conserva_el_rol_al_dejar_uno(self):
		otro = factories.crear_programa_sede(prefijo=PREFIJO).name
		c = _comite(self.ps, UNO)
		_comite(otro, UNO)
		c.presidente = DOS
		c.save(ignore_permissions=True)
		self.assertFalse(_ve(UNO, self.ps))
		self.assertTrue(_ve(UNO, otro))
		self.assertTrue(_tiene_rol(UNO))

	def test_a_quien_tiene_un_rol_amplio_no_se_le_acota(self):
		_comite(self.ps, AMPLIA)
		self.assertFalse(_ve(AMPLIA, self.ps))

	def test_un_comite_activo_por_programa(self):
		_comite(self.ps, UNO)
		with self.assertRaisesRegex(frappe.ValidationError, "ya tiene un comité"):
			_comite(self.ps, DOS)

	def test_el_responsable_usa_un_correo_institucional(self):
		with patch.dict(frappe.conf, {"sgc_dominios_institucionales": ["otra.example.org"]}):
			with self.assertRaisesRegex(frappe.ValidationError, "correo institucional"):
				_comite(self.ps, UNO)

	def test_nuevo_responsable_crea_la_cuenta_sin_roles(self):
		c = _comite(self.ps, None)
		correo_nuevo = f"nuevo-{frappe.generate_hash(length=5)}@{DOMINIO}"
		with patch.dict(frappe.conf, {"sgc_dominios_institucionales": [DOMINIO]}):
			nombre = responsables.nuevo_responsable(c.name, correo_nuevo, "Persona Nueva")
			self.assertEqual(nombre, correo_nuevo)
			self.assertNotIn(ROL, frappe.get_roles(nombre))
			with self.assertRaisesRegex(frappe.ValidationError, "institucional"):
				responsables.nuevo_responsable(c.name, "alguien@correo-externo.example.org", "Otra")

	def test_el_detalle_y_el_aviso_nombran_al_responsable(self):
		marco = factories.crear_marco_prueba(n_estandares=2, n_criterios=1,
											 prefijo=f"{PREFIJO}{frappe.generate_hash(length=4)}")
		e1, e2 = marco["estandares"]
		ae = factories.crear_autoevaluacion(marco, prefijo=PREFIJO, programa_sede=self.ps)
		frappe.db.set_value("Autoevaluacion", ae.name, "estado", "En curso")
		factories.valorar_criterio(ae, marco["criterios"][e1][0], cumple="Cumple")
		factories.valorar_criterio(ae, marco["criterios"][e2][0], cumple="No cumple")
		self.assertIsNone(acreditacion.detalle(ae.name)["responsable_calidad"])
		_comite(self.ps, UNO)
		self.assertEqual(acreditacion.detalle(ae.name)["responsable_calidad"],
						 frappe.db.get_value("User", UNO, "full_name"))
		with patch("sgc.correo.enviar") as enviar:
			enviados = responsables.avisar_estandares_atrasados()
		self.assertIn(ae.name, enviados.get(UNO, []))
		destinos = [c.args[0] for c in enviar.call_args_list if c.kwargs.get("documento") == ae.name]
		self.assertEqual(destinos, [[UNO]])
		with patch.dict(frappe.conf, {"sgc_aviso_estandar_atrasado": 0}), patch("sgc.correo.enviar") as enviar:
			self.assertEqual(responsables.avisar_estandares_atrasados(), {})
			enviar.assert_not_called()

	def test_la_cifra_no_sube_al_corte(self):
		self.assertEqual(responsables.cifra(49.96), "49,9")


class IntegrationTestPreferenciasDeCorreo(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		_usuario(UNO)

	def test_direcciones_segun_la_preferencia(self):
		cargo = f"cargo@{DOMINIO}"
		self.assertEqual(correo.direcciones(UNO, correo.INSTITUCIONAL, cargo), [UNO])
		self.assertEqual(correo.direcciones(UNO, correo.SECUNDARIO, cargo), [cargo])
		self.assertEqual(correo.direcciones(UNO, correo.AMBOS, cargo), [UNO, cargo])
		self.assertEqual(correo.direcciones(UNO, correo.SECUNDARIO, None), [UNO])

	def test_el_secundario_es_institucional_y_distinto(self):
		u = frappe.get_doc("User", UNO)
		with patch.dict(frappe.conf, {"sgc_dominios_institucionales": [DOMINIO]}):
			u.sgc_avisos_a = correo.AMBOS
			u.sgc_correo_secundario = "cargo@correo-externo.example.org"
			with self.assertRaisesRegex(frappe.ValidationError, "institucional"):
				u.save(ignore_permissions=True)
			u.sgc_correo_secundario = UNO
			with self.assertRaisesRegex(frappe.ValidationError, "distinto"):
				u.save(ignore_permissions=True)
			u.sgc_correo_secundario = None
			with self.assertRaisesRegex(frappe.ValidationError, "secundario"):
				u.save(ignore_permissions=True)

	def _cola(self, **extra):
		return frappe.get_doc({"doctype": "Email Queue", "recipients": [{"recipient": UNO}], "show_as_cc": "", **extra})

	def test_la_cola_entrega_a_la_direccion_elegida(self):
		cargo = f"cargo@{DOMINIO}"
		frappe.db.set_value("User", UNO, {"sgc_avisos_a": correo.SECUNDARIO, "sgc_correo_secundario": cargo})
		self.addCleanup(frappe.db.set_value, "User", UNO,
						{"sgc_avisos_a": correo.INSTITUCIONAL, "sgc_correo_secundario": None})
		doc = self._cola()
		correo._redirigir(doc)
		self.assertEqual([r.recipient for r in doc.recipients], [cargo])
		# lo de la propia cuenta (acceso, contraseña) no se desvía
		sensible = self._cola(redact_message_after_send=1)
		correo._redirigir(sensible)
		self.assertEqual([r.recipient for r in sensible.recipients], [UNO])

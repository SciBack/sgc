# Copyright (c) 2026, SciBack and Contributors
# See license.txt

"""Responsable por estándar (`Comite.responsables_estandar`, `sgc.responsables`).

- El comité solo acepta estándares, uno por fila, de un miembro vigente, y solo si es de autoevaluación de un
  programa; un programa no puede tener dos comités de autoevaluación activos.
- El detalle del tablero dice quién responde por cada estándar.
- El aviso del lunes llega solo a quien tiene un estándar por debajo de la brecha básica, y se apaga por
  `site_config`.
"""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from sgc import responsables
from sgc.api.v1 import acreditacion
from sgc.tests import factories

PREFIJO = "TESTRESP"
AL_DIA = "al-dia@sgc-prueba-resp.example.com"
ATRASADA = "atrasada@sgc-prueba-resp.example.com"
AJENA = "ajena@sgc-prueba-resp.example.com"


def _usuario(correo):
	if not frappe.db.exists("User", correo):
		frappe.get_doc({"doctype": "User", "email": correo, "first_name": correo.split("@")[0].title(),
						"send_welcome_email": 0}).insert(ignore_permissions=True)


def _comite(programa_sede, filas, tipo="Autoevaluación de programa", miembros=(AL_DIA, ATRASADA), estado="Activo"):
	return frappe.get_doc({
		"doctype": "Comite", "codigo": f"{PREFIJO}-COM-{frappe.generate_hash(length=6)}", "nombre": "Comité de prueba",
		"tipo": tipo, "programa_sede": programa_sede, "estado": estado,
		"miembros": [{"usuario": u, "rol": "Miembro"} for u in miembros],
		"responsables_estandar": [{"estandar": e, "responsable": u} for e, u in filas],
	})


class IntegrationTestResponsables(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		for correo in (AL_DIA, ATRASADA, AJENA):
			_usuario(correo)
		cls.marco = factories.crear_marco_prueba(n_estandares=2, n_criterios=1, prefijo=PREFIJO)
		cls.e1, cls.e2 = cls.marco["estandares"]
		cls.ps = factories.crear_programa_sede(prefijo=PREFIJO).name
		cls.ae = factories.crear_autoevaluacion(cls.marco, prefijo=PREFIJO, programa_sede=cls.ps)
		frappe.db.set_value("Autoevaluacion", cls.ae.name, "estado", "En curso")
		factories.valorar_criterio(cls.ae, cls.marco["criterios"][cls.e1][0], cumple="Cumple")
		factories.valorar_criterio(cls.ae, cls.marco["criterios"][cls.e2][0], cumple="No cumple")
		cls.comite = _comite(cls.ps, [(cls.e1, AL_DIA), (cls.e2, ATRASADA)]).insert(ignore_permissions=True)

	def test_solo_acepta_estandares(self):
		criterio = self.marco["criterios"][self.e1][0]
		with self.assertRaisesRegex(frappe.ValidationError, "no es un estándar"):
			_comite(self.ps, [(criterio, AL_DIA)], estado="Inactivo").insert()

	def test_un_responsable_por_estandar(self):
		with self.assertRaisesRegex(frappe.ValidationError, "ya tiene responsable"):
			_comite(self.ps, [(self.e1, AL_DIA), (self.e1, ATRASADA)], estado="Inactivo").insert()

	def test_el_responsable_es_del_comite(self):
		with self.assertRaisesRegex(frappe.ValidationError, "no es miembro vigente"):
			_comite(self.ps, [(self.e1, AJENA)], estado="Inactivo").insert()

	def test_un_miembro_que_ya_salio_no_cuenta(self):
		doc = _comite(self.ps, [(self.e1, AL_DIA)], estado="Inactivo")
		doc.miembros[0].hasta = frappe.utils.add_days(frappe.utils.today(), -1)
		with self.assertRaisesRegex(frappe.ValidationError, "no es miembro vigente"):
			doc.insert()

	def test_solo_en_un_comite_de_programa(self):
		with self.assertRaisesRegex(frappe.ValidationError, "Autoevaluación de programa"):
			_comite(self.ps, [(self.e1, AL_DIA)], tipo="Ad-hoc").insert()

	def test_un_comite_activo_por_programa(self):
		with self.assertRaisesRegex(frappe.ValidationError, "ya tiene un comité de autoevaluación activo"):
			_comite(self.ps, []).insert()

	def test_de_programa(self):
		r = responsables.de_programa(self.ps)
		self.assertEqual({e: v["usuario"] for e, v in r.items()}, {self.e1: AL_DIA, self.e2: ATRASADA})
		self.assertEqual(responsables.de_programa(None), {})

	def test_el_detalle_dice_quien_responde(self):
		r = acreditacion.detalle(self.ae.name)
		por_estandar = {e["estandar"]: e["responsable"] for e in r["estandares"]}
		self.assertEqual(por_estandar[self.e1], frappe.db.get_value("User", AL_DIA, "full_name"))
		self.assertEqual(por_estandar[self.e2], frappe.db.get_value("User", ATRASADA, "full_name"))

	def test_el_aviso_va_solo_a_quien_esta_por_debajo(self):
		with patch("sgc.correo.enviar") as enviar:
			responsables.avisar_estandares_atrasados()
		mios = [c for c in enviar.call_args_list if c.kwargs.get("documento") == self.ae.name]
		self.assertEqual(len(mios), 1)
		self.assertEqual(mios[0].args[0], [ATRASADA])
		self.assertIn(frappe.db.get_value("Elemento Marco", self.e2, "denominacion"), mios[0].args[2])
		self.assertNotIn(frappe.db.get_value("Elemento Marco", self.e1, "denominacion"), mios[0].args[2])

	def test_el_aviso_se_apaga(self):
		frappe.conf.sgc_aviso_estandar_atrasado = 0
		self.addCleanup(frappe.conf.pop, "sgc_aviso_estandar_atrasado", None)
		with patch("sgc.correo.enviar") as enviar:
			responsables.avisar_estandares_atrasados()
		enviar.assert_not_called()

	def test_la_cifra_no_sube_al_corte(self):
		self.assertEqual(responsables.cifra(49.96), "49,9")
		self.assertEqual(responsables.cifra(50), "50,0")

# Copyright (c) 2026, SciBack and Contributors
# See license.txt

"""La página /sgc que sirve la capa de presentación (sgc/www/sgc/).

- Lee del manifest de Vite el módulo y las hojas de estilo compiladas.
- Sin capa compilada no carga nada y deja a la persona en el Desk (regla 4 de la política: el SGC nunca
  depende de la capa).
- Todas las rutas internas (/sgc/...) llevan a la misma página.
"""

import json
import tempfile
from pathlib import Path
from unittest import mock

import frappe
from frappe.tests import IntegrationTestCase

from sgc.www.sgc import index as pagina


class IntegrationTestPaginaPresentacion(IntegrationTestCase):
	def _con_manifest(self, contenido):
		tmp = tempfile.TemporaryDirectory()
		self.addCleanup(tmp.cleanup)
		raiz = Path(tmp.name)
		if contenido is not None:
			(raiz / "public" / "presentacion" / ".vite").mkdir(parents=True)
			(raiz / "public" / "presentacion" / ".vite" / "manifest.json").write_text(json.dumps(contenido))
		return mock.patch("frappe.get_app_path", lambda _app, *partes: str(raiz.joinpath(*partes)))

	def test_lee_el_modulo_y_los_estilos_del_manifest(self):
		manifest = {"index.html": {"file": "assets/index-abc.js", "css": ["assets/index-def.css"]}}
		with self._con_manifest(manifest):
			self.assertEqual(pagina.recursos(), {
				"js": "/assets/sgc/presentacion/assets/index-abc.js",
				"css": ["/assets/sgc/presentacion/assets/index-def.css"],
			})

	def test_sin_capa_compilada_no_carga_nada(self):
		with self._con_manifest(None):
			self.assertIsNone(pagina.recursos())
		with self._con_manifest({"otro.html": {"file": "x.js"}}):
			self.assertIsNone(pagina.recursos())

	def test_sin_capa_la_pagina_lleva_al_desk(self):
		plantilla = Path(frappe.get_app_path("sgc", "www", "sgc", "index.html")).read_text(encoding="utf-8")
		self.assertIn("{% if not recursos %}", plantilla)
		self.assertIn('href="/desk/sgc"', plantilla)

	def test_las_rutas_internas_sirven_la_misma_pagina(self):
		reglas = frappe.get_hooks("website_route_rules", app_name="sgc")
		self.assertIn({"from_route": "/sgc/<path:app_path>", "to_route": "sgc"}, reglas)

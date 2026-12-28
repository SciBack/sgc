"""La política «el SGC se construye con lo que Frappe trae» (docs/desarrollo/nativo-frappe.md).

Sin Frappe: se lee el código. Cada lista de abajo es la deuda que se acepta HOY; ampliarla
exige cambiar este fichero y la política en el mismo PR, con el motivo. Reducirla es libre.
"""

import ast
import json
import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
APP = RAIZ / "sgc"

OVERRIDE_CLASES = {"File"}
OVERRIDE_METODOS = {
	"frappe.core.api.file.zip_files",
	"frappe.core.doctype.user.user.update_password",
	"frappe.core.doctype.user.user.test_password_strength",
}
JS_GLOBAL = {"/assets/sgc/js/latido_scheduler.js", "/assets/sgc/js/soporte.js"}
CSS_GLOBAL: set = set()
TRAS_MIGRAR = {"sgc.setup.f_deploy_run_all.run"}

# La configuración que Frappe sincroniza sola y que, por tanto, ningún código debe crear.
CONFIGURACION = (
	"Workspace", "Workflow", "Workflow State", "Workflow Action Master", "Notification",
	"Print Format", "Role", "Role Profile", "Custom DocPerm", "Number Card", "Dashboard Chart",
	"Sidebar", "Workspace Sidebar", "Custom Field", "Property Setter", "Module Onboarding", "Onboarding Step",
	"List Filter",
)
BLOQUES_NATIVOS = {"header", "paragraph", "shortcut", "quick_list", "number_card", "chart", "card", "spacer", "onboarding"}
# Excepción documentada (docs/desarrollo/nativo-frappe.md, 3-dic-2026): el ranking de programas de la capa de
# presentación, incrustado en la portada de Acreditación. Solo ahí y solo ese bloque.
# Desde la 1.25.0 cada pantalla de Auditoría es una entrada de su menú: una portada con solo el bloque que la incrusta.
PANTALLAS_AUDITORIA = {
	"SGC Auditoria Bandeja": ("Auditorías", "bandeja"),
	"SGC Auditoria Verificacion": ("Verificación y cierre", "verificacion"),
	"SGC Auditoria Informes": ("Informes de auditoría", "informes"),
	"SGC Auditoria Resultados": ("Resultados por proceso", "resultados"),
	"SGC Auditoria Carga": ("Carga de auditores", "carga"),
	"SGC Auditoria Programacion": ("Programación", "programacion"),
	"SGC Auditoria Seguimiento": ("Seguimiento de acciones", "seguimiento"),
	"SGC Auditoria Historial": ("Historial de auditorías", "historial"),
}
EXCEPCIONES_CUSTOM_BLOCK = {"SGC Acreditacion": {"Ranking de programas"},
							"SGC Acreditacion Evidencias": {"Evidencias por estándar"}, "SGC Auditoria": {"Tablero de auditoría"},
							**{portada: {titulo} for portada, (titulo, _ruta) in PANTALLAS_AUDITORIA.items()}}

# La capa de presentación (política, sección «La capa de presentación», 1-dic-2026).
RUTA_CAPA = "/sgc"
API = APP / "api"
PRESENTACION = RAIZ / "presentacion"
# Los únicos métodos de Frappe que la capa puede llamar: los del flujo (decide el servidor), quién soy,
# salir y subir un fichero. Todo lo demás, por la API REST o por `sgc.api.v<n>`.
METODOS_FRAPPE_CAPA = {
	"frappe.model.workflow.apply_workflow",
	"frappe.model.workflow.get_transitions",
	"frappe.auth.get_logged_user",
	"frappe.handler.upload_file",
	"logout",
}
EXTENSIONES_CAPA = {".vue", ".ts", ".tsx", ".js", ".mjs"}
CARPETAS_NO_FUENTE = {"node_modules", "dist", ".vite", ".nuxt", ".output"}


def _hooks():
	"""Asignaciones de nivel de módulo de hooks.py que sean literales."""
	valores = {}
	for nodo in ast.parse((APP / "hooks.py").read_text(encoding="utf-8")).body:
		if isinstance(nodo, ast.Assign):
			try:
				valor = ast.literal_eval(nodo.value)
			except (ValueError, SyntaxError, TypeError):
				continue
			for destino in nodo.targets:
				if isinstance(destino, ast.Name):
					valores[destino.id] = valor
	return valores


def _es_whitelist(decorador):
	nodo = decorador.func if isinstance(decorador, ast.Call) else decorador
	return isinstance(nodo, ast.Attribute) and nodo.attr == "whitelist"


def _admite_invitados(decorador):
	return isinstance(decorador, ast.Call) and any(
		k.arg == "allow_guest" and isinstance(k.value, ast.Constant) and k.value.value for k in decorador.keywords
	)


def problemas_api(raiz_api, textos_pruebas):
	"""Lo que incumple las reglas 1 y 2 en los métodos propios de la capa (`sgc/api/`)."""
	problemas = []
	if not raiz_api.is_dir():
		return problemas
	escribe_estado = re.compile(
		r"""\.workflow_state\s*=(?!=)|set_value\([^)]*["']workflow_state["']|["']workflow_state["']\s*:"""
	)
	for ruta in sorted(raiz_api.rglob("*.py")):
		rel = ruta.relative_to(raiz_api)
		texto = ruta.read_text(encoding="utf-8")
		if "ignore_permissions" in texto:
			problemas.append(f"{rel}: salta permisos (ignore_permissions)")
		if escribe_estado.search(texto):
			problemas.append(f"{rel}: escribe workflow_state a mano (va por apply_workflow)")
		modulo = ".".join(("sgc", "api", *rel.with_suffix("").parts))
		for nodo in ast.walk(ast.parse(texto)):
			if not isinstance(nodo, ast.FunctionDef):
				continue
			listas = [d for d in nodo.decorator_list if _es_whitelist(d)]
			if not listas:
				continue
			metodo = f"{modulo}.{nodo.name}"
			if not re.fullmatch(r"v\d+", rel.parts[0]) or len(rel.parts) < 2:
				problemas.append(f"{metodo}: sin versión en la ruta (sgc.api.v<n>.…)")
			if any(_admite_invitados(d) for d in listas):
				problemas.append(f"{metodo}: admite invitados (lo público va en su propio contenedor)")
			if metodo not in textos_pruebas:
				problemas.append(f"{metodo}: sin prueba de contrato")
	return problemas


def problemas_presentacion(raiz):
	"""Lo que incumple las reglas 1 y 2 en el código de la capa (`presentacion/`)."""
	problemas = []
	if not raiz.is_dir():
		return problemas
	metodo = re.compile(r"""/api/method/([A-Za-z0-9_.]+)|["'](frappe\.[A-Za-z0-9_.]+)["']""")
	escribe_estado = re.compile(r"""\bworkflow_state\s*:|["']workflow_state["']\s*:""")
	for ruta in sorted(raiz.rglob("*")):
		rel = ruta.relative_to(raiz)
		if not ruta.is_file() or CARPETAS_NO_FUENTE & set(rel.parts):
			continue
		if ruta.name == "package.json":
			paquete = json.loads(ruta.read_text(encoding="utf-8"))
			deps = {**paquete.get("dependencies", {}), **paquete.get("devDependencies", {})}
			if "frappe-ui" in deps:
				problemas.append(f"{rel}: depende de frappe-ui (trae su propia estética)")
			continue
		if ruta.suffix not in EXTENSIONES_CAPA:
			continue
		texto = ruta.read_text(encoding="utf-8")
		for m in metodo.finditer(texto):
			nombre = m.group(1) or m.group(2)
			if not nombre.startswith("sgc.api.v") and nombre not in METODOS_FRAPPE_CAPA:
				problemas.append(f"{rel}: llama a {nombre} (fuera de la API permitida)")
		if escribe_estado.search(texto):
			problemas.append(f"{rel}: escribe workflow_state (va por apply_workflow)")
	return problemas


def _rutas_de(gancho):
	"""Los `route` literales de un gancho de hooks.py, aunque el resto del valor no sea literal
	(`add_to_apps_screen` lleva el logo en una variable)."""
	for nodo in ast.parse((APP / "hooks.py").read_text(encoding="utf-8")).body:
		if isinstance(nodo, ast.Assign) and any(isinstance(t, ast.Name) and t.id == gancho for t in nodo.targets):
			return [
				v.value
				for d in ast.walk(nodo.value)
				if isinstance(d, ast.Dict)
				for k, v in zip(d.keys, d.values, strict=True)
				if isinstance(k, ast.Constant) and k.value == "route" and isinstance(v, ast.Constant)
			]
	return []


def _textos_pruebas():
	rutas = [*RAIZ.joinpath("tests").glob("*.py"), *APP.rglob("test_*.py")]
	return "\n".join(r.read_text(encoding="utf-8") for r in rutas)


def _como_conjunto(valor):
	if not valor:
		return set()
	return {valor} if isinstance(valor, str) else set(valor)


class TestPoliticaNativa(unittest.TestCase):
	def setUp(self):
		self.hooks = _hooks()

	def test_sin_sobrescrituras_nuevas_de_frappe(self):
		self.assertEqual(set(self.hooks.get("override_doctype_class", {})) - OVERRIDE_CLASES, set())
		self.assertEqual(set(self.hooks.get("override_whitelisted_methods", {})) - OVERRIDE_METODOS, set())

	def test_sin_js_ni_css_global_nuevo(self):
		self.assertEqual(_como_conjunto(self.hooks.get("app_include_js")) - JS_GLOBAL, set())
		self.assertEqual(_como_conjunto(self.hooks.get("app_include_css")) - CSS_GLOBAL, set())

	def test_tras_migrar_solo_corre_lo_de_cada_institucion(self):
		self.assertEqual(_como_conjunto(self.hooks.get("after_migrate")) - TRAS_MIGRAR, set())

	def test_el_codigo_no_crea_configuracion(self):
		patron = re.compile(r"""["']doctype["']\s*:\s*["'](%s)["']""" % "|".join(map(re.escape, CONFIGURACION)))
		hallados = []
		for ruta in APP.rglob("*.py"):
			rel = ruta.relative_to(APP).as_posix()
			if "/tests/" in f"/{rel}" or rel.split("/")[-1].startswith("test_") or rel.startswith("patches/"):
				continue
			for n, linea in enumerate(ruta.read_text(encoding="utf-8").splitlines(), 1):
				if patron.search(linea):
					hallados.append(f"{rel}:{n}: {linea.strip()}")
		self.assertEqual(hallados, [], "configuración creada por código: va como fichero estándar o fixture")

	def test_las_portadas_solo_usan_bloques_nativos(self):
		for ruta in sorted(APP.glob("*/workspace/*/*.json")):
			portada = json.loads(ruta.read_text(encoding="utf-8"))
			bloques = json.loads(portada["content"])
			permitidos = EXCEPCIONES_CUSTOM_BLOCK.get(portada["name"], set())
			propios = {b["data"].get("custom_block_name") for b in bloques if b["type"] == "custom_block"}
			tipos = {b["type"] for b in bloques} - ({"custom_block"} if propios <= permitidos else set())
			with self.subTest(portada=portada["name"]):
				self.assertEqual(tipos - BLOQUES_NATIVOS, set())
				self.assertTrue(propios <= permitidos, f"bloque HTML no autorizado: {propios - permitidos}")

	def test_el_bloque_html_de_la_excepcion_solo_incrusta_la_capa(self):
		"""Los Custom HTML Block (el ranking y las evidencias de Acreditación, y las pantallas de Auditoría) solo muestran la capa de
		presentación del propio sitio: nada de HTML de terceros ni scripts que toquen el Desk."""
		bloques = json.loads((APP / "fixtures" / "custom_html_block.json").read_text(encoding="utf-8"))
		esperados = {"SGC - Ranking de programas": "/sgc/acreditacion/ranking",
					 "SGC - Tablero de auditoría": "/sgc/auditoria/resumen",
					 **{f"SGC - {t}": f"/sgc/auditoria/resumen/{r}" for t, r in PANTALLAS_AUDITORIA.values()},
					 "SGC - Evidencias por estándar": "/sgc/acreditacion/evidencias/portada"}
		self.assertEqual([b["name"] for b in bloques], list(esperados))
		for b in bloques:
			with self.subTest(bloque=b["name"]):
				self.assertIn(f'src="{esperados[b["name"]]}"', b["html"])
				self.assertNotIn("://", b["html"])  # solo rutas del propio sitio
				self.assertNotRegex(b["script"], r"frappe\.|document\.(body|head)|\$\(")
				# Lo único del Desk que se toca: el ancho de la columna de Auditoría, y se devuelve (22-dic-2026).
				ancho = b["name"] != "SGC - Ranking de programas"
				self.assertEqual(re.findall(r"closest\(([^)]*)\)", b["script"]), ['".layout-main"'] if ancho else [])
				self.assertEqual("maxWidth" in b["script"], ancho)


	def test_esperan_mi_decision_filtra_estados_que_existen(self):
		"""La bandeja de decisiones filtra Workflow Action por estado: un estado renombrado la vaciaría sin avisar."""
		estados = {s["state"] for w in json.loads((APP / "fixtures" / "workflow.json").read_text(encoding="utf-8"))
				   for s in w["states"]}
		portada = json.loads((APP / "sgc" / "workspace" / "sgc" / "sgc.json").read_text(encoding="utf-8"))
		lista = next(q for q in portada["quick_lists"] if q["document_type"] == "Workflow Action")
		filtrados = json.loads(re.search(r'"in",(\[.*?\])\]', lista["quick_list_filter"]).group(1))
		self.assertTrue(filtrados)
		self.assertEqual(sorted(set(filtrados) - estados), [])
		atajo = next(s for s in portada["shortcuts"] if s["link_to"] == "Workflow Action")
		self.assertEqual(atajo["stats_filter"], lista["quick_list_filter"])

	def test_las_conexiones_apuntan_a_campos_que_enlazan(self):
		"""Una Conexión (`links` del DocType) con un campo que no existe rompe el formulario al abrirlo."""
		doctypes = {}
		for ruta in APP.glob("*/doctype/*/*.json"):
			d = json.loads(ruta.read_text(encoding="utf-8"))
			if d.get("doctype") == "DocType":
				doctypes[d["name"]] = d
		for nombre, d in sorted(doctypes.items()):
			for enlace in d.get("links") or []:
				destino = doctypes.get(enlace["link_doctype"])
				if destino is None:
					continue  # DocType de Frappe
				with self.subTest(doctype=nombre, enlace=enlace["link_doctype"]):
					campo = next((f for f in destino["fields"] if f["fieldname"] == enlace["link_fieldname"]), None)
					if campo is None:
						# El campo puede vivir en una tabla hija del destino: Frappe lo busca ahí si el
						# padre no lo tiene (`frappe/desk/notifications.py`, get_child_doctypes_with_field).
						# Tiene que haber UNA sola tabla hija con él, o el recuento se reparte.
						hijas = [
							doctypes[f["options"]]
							for f in destino["fields"]
							if f["fieldtype"] == "Table" and f.get("options") in doctypes
						]
						con_campo = [
							c for h in hijas for c in h["fields"] if c["fieldname"] == enlace["link_fieldname"]
						]
						self.assertEqual(len(con_campo), 1)
						campo = con_campo[0]
					self.assertIsNotNone(campo)
					self.assertIn(campo["fieldtype"], ("Link", "Dynamic Link"))
					if campo["fieldtype"] == "Link":
						self.assertEqual(campo["options"], nombre)


class TestCapaDePresentacion(unittest.TestCase):
	"""Las cuatro reglas de la capa. Muerden aunque la capa aún no exista."""

	def setUp(self):
		self.hooks = _hooks()

	def test_la_entrada_al_sgc_sigue_siendo_el_desk(self):
		"""Regla 4: si la capa falla, el SGC se sigue usando entero desde el Desk."""
		rutas = _rutas_de("add_to_apps_screen")
		self.assertTrue(rutas)
		self.assertTrue(all(r.startswith("/desk/") for r in rutas), rutas)
		for gancho in ("home_page", "role_home_page", "get_website_user_home_page"):
			self.assertNotIn(gancho, self.hooks, gancho)
		for redireccion in self.hooks.get("website_redirects", []):
			self.assertFalse(redireccion.get("source", "").startswith(("/desk", "/app")), redireccion)

	def test_la_capa_vive_en_su_propia_ruta(self):
		"""Regla 3: la única ruta web propia es la de la capa."""
		for regla in self.hooks.get("website_route_rules", []):
			origen = regla.get("from_route", "")
			self.assertTrue(origen == RUTA_CAPA or origen.startswith(RUTA_CAPA + "/"), regla)

	def test_la_api_de_la_capa_cumple(self):
		self.assertEqual(problemas_api(API, _textos_pruebas()), [])

	def test_el_codigo_de_la_capa_cumple(self):
		self.assertEqual(problemas_presentacion(PRESENTACION), [])

	def test_las_reglas_atrapan_lo_que_prohiben(self):
		"""Que la prueba de arriba no pase solo porque la capa está vacía."""
		import tempfile

		with tempfile.TemporaryDirectory() as tmp:
			api = Path(tmp) / "api"
			(api / "v1").mkdir(parents=True)
			(api / "sueltos.py").write_text("import frappe\n@frappe.whitelist()\ndef sin_version(): pass\n")
			(api / "v1" / "tablero.py").write_text(
				"import frappe\n"
				"@frappe.whitelist(allow_guest=True)\ndef abierto(): pass\n"
				"@frappe.whitelist()\ndef probado():\n"
				"\tfrappe.get_doc('X', 'y').save(ignore_permissions=True)\n"
				"\tfrappe.db.set_value('X', 'y', 'workflow_state', 'Cerrado')\n"
			)
			problemas = " | ".join(problemas_api(api, "sgc.api.v1.tablero.probado"))
			for esperado in ("sgc.api.sueltos.sin_version: sin versión", "abierto: admite invitados",
							 "abierto: sin prueba de contrato", "salta permisos", "escribe workflow_state"):
				self.assertIn(esperado, problemas)
			self.assertNotIn("probado: sin prueba", problemas)

			web = Path(tmp) / "presentacion"
			(web / "src").mkdir(parents=True)
			(web / "node_modules" / "x").mkdir(parents=True)
			(web / "node_modules" / "x" / "i.js").write_text("fetch('/api/method/frappe.client.set_value')")
			(web / "package.json").write_text('{"dependencies": {"vue": "3", "frappe-ui": "1"}}')
			(web / "src" / "Tablero.vue").write_text(
				"fetch('/api/method/sgc.api.v1.tablero.probado')\n"
				"fetch('/api/method/frappe.model.workflow.apply_workflow')\n"
				"call('frappe.client.set_value', {workflow_state: 'Cerrado'})\n"
				"const estado = doc.workflow_state\n"
			)
			problemas = problemas_presentacion(web)
			self.assertEqual(sorted(problemas), sorted([
				"package.json: depende de frappe-ui (trae su propia estética)",
				"src/Tablero.vue: llama a frappe.client.set_value (fuera de la API permitida)",
				"src/Tablero.vue: escribe workflow_state (va por apply_workflow)",
			]))


if __name__ == "__main__":
	unittest.main()

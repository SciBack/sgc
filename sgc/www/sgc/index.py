"""La capa de presentación del SGC: /sgc (política: docs/desarrollo/nativo-frappe.md).

Mismo patrón que la página /flow de Frappe: pide sesión, entrega los datos de arranque y carga el
módulo compilado de `presentacion/` (Vite deja su manifest en `sgc/public/presentacion/`). Si la capa no
está compilada, la página lo dice y lleva al Desk: el SGC nunca depende de ella.
"""

import json
from pathlib import Path
from urllib.parse import urlencode

import frappe

no_cache = 1

PUBLICA = "/assets/sgc/presentacion/"


def get_context(context):
	if frappe.session.user == "Guest":
		frappe.local.flags.redirect_location = f"/login?{urlencode({'redirect-to': frappe.request.path})}"
		raise frappe.Redirect
	context.recursos = recursos()
	context.boot = {
		"csrf_token": frappe.sessions.get_csrf_token(),
		"usuario": frappe.session.user,
		"nombre": frappe.utils.get_fullname(frappe.session.user),
		"sistema": frappe.conf.get("sgc_app_name") or "SGC",
		"institucion": frappe.conf.get("sgc_institucion") or "",
		"lang": frappe.local.lang or "es",
	}
	# el token se guarda en la sesión en su primer uso, como hace /flow
	frappe.db.commit()  # nosemgrep: frappe-manual-commit
	return context


def recursos():
	"""{js, css[]} del módulo compilado, o None si la capa no está compilada."""
	manifest = Path(frappe.get_app_path("sgc", "public", "presentacion", ".vite", "manifest.json"))
	if not manifest.is_file():
		return None
	entrada = json.loads(manifest.read_text(encoding="utf-8")).get("index.html")
	if not entrada:
		return None
	return {"js": PUBLICA + entrada["file"], "css": [PUBLICA + c for c in entrada.get("css", [])]}

"""Huella SHA-256 de los archivos de evidencia (1.18.0).

Hasta la 1.17.0 el campo `Evidencia.hash_sha256` guardaba el `content_hash` del File de Frappe, que es
**MD5** (`frappe/core/doctype/file/utils.py`, `get_content_hash`): servía para no cargar dos veces el
mismo archivo, pero no como huella de integridad. Aquí se calcula el SHA-256 de los bytes del archivo,
leído por partes para no cargar en memoria un archivo grande.
"""

import hashlib

BLOQUE = 1024 * 1024


def de_bytes(datos):
	return hashlib.sha256(datos).hexdigest()


def de_archivo(file_url):
	"""SHA-256 del archivo de Frappe con esa URL; None si no existe el File o el fichero en disco."""
	import frappe

	nombre = frappe.db.get_value("File", {"file_url": file_url}, "name")
	if not nombre:
		return None
	try:
		ruta = frappe.get_doc("File", nombre).get_full_path()
		h = hashlib.sha256()
		with open(ruta, "rb") as f:
			for bloque in iter(lambda: f.read(BLOQUE), b""):
				h.update(bloque)
		return h.hexdigest()
	except (OSError, frappe.DoesNotExistError):
		return None

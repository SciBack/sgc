"""Deja Chromium descargado y ejecutable en la imagen, para los PDF con `pdf_generator="chrome"`.

Frappe lo descarga la primera vez que hace falta (`print_utils.find_or_download_chromium_executable`), pero al
descargarlo NO le da permiso de ejecución: solo lo hace en la llamada siguiente, si el fichero ya existe. En un
contenedor recién creado el primer PDF fallaba con «Chromium not executable» (visto en producción el 30-nov-2026
con el informe de autoevaluación). Aquí se llama dos veces en la construcción y se comprueba que renderiza: una
imagen sin Chromium usable no llega a construirse.

Se ejecuta desde `sites/` con el Python del bench (ver Dockerfile.overlay).
"""
import os
import subprocess
import sys

import frappe

frappe.get_common_site_config = lambda *a, **k: {}  # sin sitio en la construcción: valores por defecto

from frappe.utils.print_utils import find_or_download_chromium_executable as buscar

ruta = buscar()  # descarga
ruta = buscar()  # con el fichero ya presente, lo hace ejecutable
if not os.access(ruta, os.X_OK):
	sys.exit("Chromium no ejecutable: " + ruta)
salida = subprocess.run(
	[ruta, "--headless", "--no-sandbox", "--disable-gpu", "--dump-dom", "data:text/html,<p>sgc-ok</p>"],
	capture_output=True, text=True, timeout=120,
).stdout
if "sgc-ok" not in salida:
	sys.exit("Chromium no renderiza")
print("Chromium listo:", ruta)

"""El responsable de calidad de cada programa y sede: su acceso y el aviso de los lunes.

Modelo SINEACE: la autoevaluación la conduce el **comité de calidad** del programa (reglamento de la Ley 28740,
art. 11; directiva de acreditación de 2017, 5.3.5 y 6.1.2), designado por resolución y cuyos cambios se comunican;
el modelo CONEAU 2026 pide los datos del **presidente de la comisión de calidad**. En el SGC es el `Comite` de tipo
«Autoevaluación de programa» de cada Programa-Sede, y su **presidente es el responsable de calidad** (reunión del
11-dic-2026 con la DPGC: uno por escuela y sede, que sube las evidencias).

- `sincronizar`: al guardar o borrar el comité, el acceso sigue al presidente vigente. Recibe el rol «Miembro de
  Comité de Calidad» (sube evidencias y valora criterios; la autoevaluación solo la lee) y la vista acotada a su
  Programa-Sede. El que sale, o cuya fecha «Responsable hasta» venció (`retirar_vencidos`, diaria), lo pierde.
  Así la DPGC cambia al responsable desde el comité, sin pasar por DTI.
- A quien ya tiene un rol amplio (DPGC, analistas, lectores…) no se le acota: una User Permission le quitaría la
  vista del resto de programas.
- `nuevo_responsable`: crea la cuenta de quien aún no la tiene, con su correo institucional (entra por SSO).
- `avisar_estandares_atrasados`: cada lunes, al responsable, los estándares de su autoevaluación abierta por debajo
  de la brecha básica (`sgc_umbral_brecha_basica`, 50 %). Va a su usuario; `sgc.correo` lo entrega a la dirección
  que la persona eligió en sus preferencias. Se apaga con `sgc_aviso_estandar_atrasado: 0` en `site_config`.

`sgc_dominios_institucionales` (lista en `site_config`, p. ej. `["universidad.edu"]`) fija los dominios de correo
admitidos; sin ella no se comprueba.
"""

import math

import frappe
from frappe import _

from sgc.sgc_gobierno.doctype.comite.comite import AUTOEVALUACION_DE_PROGRAMA

ABIERTAS = ("En curso", "En revision")
ROL_RESPONSABLE = "Miembro de Comité de Calidad"
PERFIL_MODULOS = "Usuario del SGC"
# Quien ya ve más de un programa por su rol: acotarlo a uno le quitaría vista.
ROLES_AMPLIOS = frozenset({
	"System Manager",
	"DPGC",
	"Analista de Calidad (DPGC)",
	"Coordinador de Calidad de Facultad",
	"Responsable de Sede",
	"Data Steward",
	"Auditor Interno",
	"Rectorado/VR (lectura)",
	"Decano/Director (lectura)",
})


# --- dominios -----------------------------------------------------------------------------------------------------

def dominios():
	valor = (frappe.conf or {}).get("sgc_dominios_institucionales") or []
	if isinstance(valor, str):
		valor = [valor]
	return [d.strip().lower().lstrip("@") for d in valor if d and d.strip()]


def correo_institucional(correo):
	"""True si `correo` es de un dominio institucional declarado (o si la instancia no declara ninguno)."""
	permitidos = dominios()
	if not permitidos:
		return True
	return (correo or "").strip().lower().rpartition("@")[2] in permitidos


# --- quién es el responsable ----------------------------------------------------------------------------------------

def vigente(comite, hoy=None):
	"""El presidente de `comite` si es responsable de calidad hoy; None si no hay, el comité no está activo, no es de
	autoevaluación de un programa o venció su fecha."""
	if not comite or comite.tipo != AUTOEVALUACION_DE_PROGRAMA or not comite.programa_sede:
		return None
	if comite.estado != "Activo" or not comite.presidente:
		return None
	hasta = comite.get("responsable_hasta")
	if hasta and frappe.utils.getdate(hasta) < (hoy or frappe.utils.getdate()):
		return None
	return comite.presidente


def comite_de(programa_sede):
	nombre = frappe.db.get_value("Comite", {"tipo": AUTOEVALUACION_DE_PROGRAMA, "programa_sede": programa_sede,
											"estado": "Activo"}, order_by="modified desc")
	return frappe.get_doc("Comite", nombre) if nombre else None


def de_programa(programa_sede):
	"""{"usuario", "nombre"} del responsable de calidad vigente del Programa-Sede, o None."""
	if not programa_sede:
		return None
	usuario = vigente(comite_de(programa_sede))
	if not usuario:
		return None
	return {"usuario": usuario, "nombre": frappe.db.get_value("User", usuario, "full_name") or usuario}


# --- acceso ---------------------------------------------------------------------------------------------------------

def _amplio(usuario):
	return bool(ROLES_AMPLIOS.intersection(frappe.get_roles(usuario)))


def _responsable_en_otro(usuario, excepto):
	"""True si `usuario` sigue siendo responsable vigente en otro comité (entonces conserva el rol)."""
	for nombre in frappe.get_all("Comite", filters={"tipo": AUTOEVALUACION_DE_PROGRAMA, "presidente": usuario,
													"estado": "Activo", "name": ["!=", excepto or ""]}, pluck="name"):
		if vigente(frappe.get_doc("Comite", nombre)):
			return True
	return False


def dar(usuario, programa_sede):
	if not frappe.db.exists("User", usuario):
		return
	user = frappe.get_doc("User", usuario)
	if ROL_RESPONSABLE not in {r.role for r in user.roles}:
		user.append("roles", {"role": ROL_RESPONSABLE})
		if not user.module_profile and frappe.db.exists("Module Profile", PERFIL_MODULOS):
			user.module_profile = PERFIL_MODULOS
		user.flags.ignore_permissions = True
		user.save(ignore_permissions=True)
	if _amplio(usuario):
		return
	from sgc import permissions

	permissions.crear_permisos_programa(usuario, programa_sede)


def quitar(usuario, programa_sede, comite):
	"""Quita a `usuario` la vista de `programa_sede` y, si ya no es responsable en otro comité, el rol."""
	if not frappe.db.exists("User", usuario):
		return
	for nombre in frappe.get_all("User Permission", filters={"user": usuario, "allow": "Programa Sede",
															 "for_value": programa_sede}, pluck="name"):
		frappe.delete_doc("User Permission", nombre, ignore_permissions=True, force=True)
	if _responsable_en_otro(usuario, comite):
		return
	user = frappe.get_doc("User", usuario)
	filas = [r for r in user.roles if r.role == ROL_RESPONSABLE]
	if filas:
		for r in filas:
			user.remove(r)
		user.flags.ignore_permissions = True
		user.save(ignore_permissions=True)


def sincronizar(antes, despues):
	"""Ajusta el acceso tras guardar (`antes` → `despues`) o borrar (`despues` = None) un comité."""
	previo = vigente(antes) if antes else None
	actual = vigente(despues) if despues else None
	ps_previo = antes.programa_sede if previo else None
	ps_actual = despues.programa_sede if actual else None
	if previo and (previo, ps_previo) != (actual, ps_actual):
		quitar(previo, ps_previo, (despues or antes).name)
	if actual:
		dar(actual, ps_actual)


def retirar_vencidos():
	"""Tarea diaria: quita el acceso a los responsables cuya fecha «Responsable hasta» ya pasó."""
	retirados = []
	for c in frappe.get_all("Comite", filters={"tipo": AUTOEVALUACION_DE_PROGRAMA, "estado": "Activo",
											   "presidente": ["is", "set"], "programa_sede": ["is", "set"],
											   "responsable_hasta": ["<", frappe.utils.getdate()]},
							fields=["name", "presidente", "programa_sede"]):
		tiene_vista = frappe.db.exists("User Permission", {"user": c.presidente, "allow": "Programa Sede",
														   "for_value": c.programa_sede})
		if tiene_vista or ROL_RESPONSABLE in frappe.get_roles(c.presidente):
			quitar(c.presidente, c.programa_sede, c.name)
			retirados.append(c.name)
	return retirados


@frappe.whitelist(methods=["POST"])
def nuevo_responsable(comite, correo, nombre):
	"""Crea (si no existe) la cuenta del responsable con su correo institucional, para elegirlo en el comité.

	La usa quien puede editar el comité. La cuenta nace sin correo de bienvenida y sin roles: el acceso lo da el
	comité al guardarse. La persona entra por el inicio de sesión institucional (SSO), que la reconoce por el correo.
	"""
	frappe.get_doc("Comite", comite).check_permission("write")
	correo = (correo or "").strip().lower()
	nombre = (nombre or "").strip()
	frappe.utils.validate_email_address(correo, throw=True)
	if not correo_institucional(correo):
		frappe.throw(_("Use el correo institucional personal ({0}).").format(", ".join(dominios())))
	if frappe.db.exists("User", correo):
		return correo
	if not nombre:
		frappe.throw(_("Falta el nombre de la persona."))
	user = frappe.get_doc({
		"doctype": "User",
		"email": correo,
		"first_name": nombre,
		"send_welcome_email": 0,
		"enabled": 1,
	})
	if frappe.db.exists("Module Profile", PERFIL_MODULOS):
		user.module_profile = PERFIL_MODULOS
	user.flags.ignore_permissions = True
	user.flags.no_welcome_mail = True
	user.insert(ignore_permissions=True)
	return user.name


# --- aviso de los lunes ---------------------------------------------------------------------------------------------

def cifra(valor):
	"""Un decimal sin subir nunca al corte: 49,96 se lee 49,9 y no 50,0, como en la pantalla."""
	return f"{math.floor(valor * 10) / 10:.1f}".replace(".", ",")


def atrasados(ae, umbral):
	"""Las filas de los estándares de `ae` por debajo de `umbral`."""
	from sgc.sgc_acreditacion.report.avance_por_estandar import avance_por_estandar

	filas, _total = avance_por_estandar.estandares_de(ae)
	return [f for f in filas if f["avance"] < umbral]


def mensaje(ae, filas, umbral):
	enlace = frappe.utils.get_url(f"/sgc/acreditacion/{ae.name}")
	lineas = "".join(
		f"<tr><td>{frappe.utils.escape_html(f['denominacion'])}</td>"
		f"<td style='text-align:right'>{cifra(f['avance'])} %</td><td style='text-align:right'>{f['pendientes']}</td></tr>"
		for f in filas)
	return (
		f"<div>{_('Como responsable de calidad del programa, estos estándares siguen por debajo de {0} %:').format(cifra(umbral))}"
		f"<br><b>{frappe.utils.escape_html(ae.titulo or ae.name)}</b></div>"
		"<table border='1' cellpadding='4' style='border-collapse:collapse;margin:8px 0'>"
		f"<tr><th>{_('Estándar')}</th><th>{_('Avance')}</th><th>{_('Criterios sin valorar')}</th></tr>{lineas}</table>"
		f"<div><a href='{enlace}'>{_('Ver en el tablero de acreditación')}</a></div>")


def avisar_estandares_atrasados():
	"""Tarea programada (lunes): un correo al responsable por cada autoevaluación abierta con estándares atrasados."""
	if not int((frappe.conf or {}).get("sgc_aviso_estandar_atrasado", 1)):
		return {}
	from sgc import correo, scoring

	umbral = scoring.umbrales()["brecha_basica"]
	enviados = {}
	for nombre in frappe.get_all("Autoevaluacion", filters={"estado": ["in", ABIERTAS], "programa_sede": ["is", "set"]},
								 pluck="name", limit=0):
		ae = frappe.get_doc("Autoevaluacion", nombre)
		responsable = de_programa(ae.programa_sede)
		if not responsable:
			continue
		filas = atrasados(ae, umbral)
		if not filas:
			continue
		email, activo = frappe.db.get_value("User", responsable["usuario"], ["email", "enabled"]) or (None, 0)
		if not email or not activo:
			continue
		asunto = _("Estándares por debajo de la brecha básica — {0}").format(ae.titulo or ae.name)
		correo.enviar([email], asunto, mensaje(ae, filas, umbral), documento_tipo="Autoevaluacion",
					  documento=ae.name, origen=_("Estándar por debajo de la brecha básica"))
		enviados.setdefault(responsable["usuario"], []).append(ae.name)
	return enviados

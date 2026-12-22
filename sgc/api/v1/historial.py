"""Historial de auditorías desde la capa de presentación (`/sgc/auditoria/historial`, 1.26.0).

La consulta histórica del sistema de auditoría de la DPGC: las auditorías de cualquier periodo, con búsqueda, filtros y
su exportación a Excel. El servidor filtra y pagina, y el Excel lleva exactamente lo filtrado (no solo la página).

Solo lee, con los permisos de quien llama (`frappe.get_list`). El Excel es de la dirección de calidad.

Contrato (v1). Cambiar la forma de una respuesta exige una v2; añadir claves no.
"""

import unicodedata

import frappe
from frappe import _
from frappe.utils import cint, getdate, today
from frappe.utils.xlsxutils import make_xlsx

from sgc.api.v1.auditoria import ESTADOS, ETIQUETA_ESTADO, _arbol, _auditorias, _filas, _programas, perfiles

POR_PAGINA = 20
FILTROS = ("periodo", "programa", "sede", "modalidad", "estado", "tipo", "macroproceso", "proceso")
COLUMNAS = (
	("Auditoría", "auditoria", 16), ("Periodo", "periodo", 10), ("Tipo de proceso", "tipo", 14),
	("Macroproceso", "macroproceso_nombre", 30), ("Proceso", "proceso_nombre", 34), ("Procedimientos", "procedimientos", 26),
	("Programa", "programa", 38), ("Facultad", "facultad_nombre", 30), ("Campus", "sede_nombre", 16),
	("Modalidad", "modalidad", 14), ("Auditor líder", "lider", 28), ("Fecha prevista", "fecha_plan", 13),
	("Fecha límite", "fecha_limite", 13), ("Fecha de cierre", "fecha_fin", 13), ("Estado", "estado_nombre", 24),
	("Puntos", "puntos", 9), ("Puntos posibles", "posibles", 9), ("Cumplimiento (%)", "cumplimiento", 12),
	("Indicadores en meta", "indicadores_en_meta", 11), ("Indicadores con dato", "indicadores_con_dato", 11),
	("Hallazgos", "hallazgos", 10), ("Resultado", "resultado", 12),
)
FECHAS = ("fecha_plan", "fecha_limite", "fecha_fin")


def _llano(texto):
	"""En minúsculas y sin tildes: «Ingeniería» y «ingenieria» son lo mismo al buscar."""
	return "".join(c for c in unicodedata.normalize("NFD", str(texto or "").lower()) if unicodedata.category(c) != "Mn")


def filtrar(filas, filtros, texto=None):
	"""Las filas que cumplen todos los filtros con valor y contienen todas las palabras buscadas."""
	palabras = _llano(texto).split()
	salida = []
	for f in filas:
		if any(v and f.get(k) != v for k, v in filtros.items()):
			continue
		donde = _llano(" ".join(str(x) for x in (
			f["auditoria"], f["titulo"], f["programa"], f["sede_nombre"], f["lider"], f["proceso_nombre"],
			*f["procedimientos"]) if x))
		if all(p in donde for p in palabras):
			salida.append(f)
	return salida


@frappe.whitelist(methods=["GET"])
def historial(texto=None, pagina=1, periodo=None, programa=None, sede=None, modalidad=None, estado=None, tipo=None,
			  macroproceso=None, proceso=None):
	"""Una página del historial.

	Respuesta::

		{"puede_exportar": bool, "total": int, "pagina": int, "paginas": int, "por_pagina": 20, "sin_filtrar": int,
		 "filtros": {"periodos", "programas", "modalidades", "tipos": [str], "sedes": [{"value", "label"}],
		             "estados": [{"value", "label"}], "macroprocesos": [{"value", "label", "tipo"}],
		             "procesos": [{"value", "label", "macroproceso"}]},
		 "auditorias": [fila del tablero + {"proceso_nombre", "tipo", "macroproceso", "macroproceso_nombre",
		                "fecha_fin", "resultado"}]}

	Las opciones de los filtros son las que existen en las auditorías que el usuario puede leer. Primero lo más
	reciente. `resultado` es «Oficial», «Preliminar» o None (sin puntos evaluados).
	"""
	todas = _todas()
	elegidas = filtrar(todas, _filtros_de(locals()), texto)
	paginas = max(1, -(-len(elegidas) // POR_PAGINA))
	pagina = min(max(1, cint(pagina)), paginas)
	return {
		"puede_exportar": _exporta(),
		"total": len(elegidas),
		"pagina": pagina,
		"paginas": paginas,
		"por_pagina": POR_PAGINA,
		"sin_filtrar": len(todas),
		"filtros": _opciones(todas),
		"auditorias": elegidas[(pagina - 1) * POR_PAGINA:pagina * POR_PAGINA],
	}


@frappe.whitelist(methods=["GET"])
def excel(texto=None, periodo=None, programa=None, sede=None, modalidad=None, estado=None, tipo=None, macroproceso=None,
		  proceso=None):
	"""Todo lo filtrado, en un Excel con una fila por auditoría."""
	if not _exporta():
		frappe.throw(_("Exportar el historial es de la dirección de calidad."), frappe.PermissionError)
	elegidas = filtrar(_todas(), _filtros_de(locals()), texto)
	datos = [[nombre for nombre, _c, _a in COLUMNAS], *(
		[_celda(f, campo) for _n, campo, _a in COLUMNAS] for f in elegidas)]
	contenido = make_xlsx(datos, "Historial", column_widths=[ancho for _n, _c, ancho in COLUMNAS]).getvalue()
	frappe.local.response.filename = f"Historial-de-auditorias-{getdate(today())}.xlsx"
	frappe.local.response.filecontent = contenido
	frappe.local.response.type = "binary"


# ------------------------------------------------------------------------------------------------- lecturas
def _exporta():
	return "dpgc" in perfiles(frappe.get_roles())


def _filtros_de(valores):
	return {k: valores.get(k) for k in FILTROS}


def _todas():
	auditorias = _auditorias({})
	filas, _p, _h = _filas(auditorias, _programas({a.programa_sede for a in auditorias if a.programa_sede}))
	arbol = _arbol({a.proceso for a in auditorias})
	fin = {a.name: a.fecha_fin for a in auditorias}
	for f in filas:
		f.pop("por_registro", None)
		rama = arbol.get(f["proceso"]) or {}
		f.update({
			"proceso_nombre": rama.get("nombre"), "tipo": rama.get("tipo"), "macroproceso": rama.get("macroproceso"),
			"macroproceso_nombre": rama.get("macroproceso_nombre"),
			"fecha_fin": str(fin[f["auditoria"]]) if fin.get(f["auditoria"]) else None,
			"resultado": None if not f["posibles"] else ("Oficial" if f["oficial"] else "Preliminar"),
		})
	return sorted(filas, key=lambda f: (f["periodo"] or "", f["fecha_limite"] or "", f["auditoria"]), reverse=True)


def _opciones(filas):
	def sueltas(campo, al_reves=False):
		return sorted({f[campo] for f in filas if f[campo]}, reverse=al_reves)

	def pares(valor, etiqueta, **extra):
		vistos = {f[valor]: {"value": f[valor], "label": f[etiqueta] or f[valor], **{k: f[c] for k, c in extra.items()}}
				  for f in filas if f[valor]}
		return sorted(vistos.values(), key=lambda x: x["label"])

	return {
		"periodos": sueltas("periodo", al_reves=True),
		"programas": sorted({f["programa"] for f in filas if f["programa_sede"] and f["programa"]}),
		"modalidades": sueltas("modalidad"),
		"tipos": sueltas("tipo"),
		"sedes": pares("sede", "sede_nombre"),
		"estados": [{"value": e, "label": ETIQUETA_ESTADO.get(e, e)} for e in ESTADOS],
		"macroprocesos": pares("macroproceso", "macroproceso_nombre", tipo="tipo"),
		"procesos": pares("proceso", "proceso_nombre", macroproceso="macroproceso"),
	}


def _celda(fila, campo):
	if campo == "estado_nombre":
		return ETIQUETA_ESTADO.get(fila["estado"], fila["estado"])
	valor = fila.get(campo)
	if campo in FECHAS:
		return getdate(valor) if valor else ""
	if campo == "procedimientos":
		return ", ".join(valor)
	if campo == "cumplimiento":
		return round(valor, 2) if valor is not None else ""
	# Un texto que empiece por «=» no puede llegar a Excel como fórmula.
	return "" if valor is None else (f" {valor}" if isinstance(valor, str) and valor.startswith("=") else valor)

"""Motor de scoring de la autoevaluación — F2-CONTRATO.md §2 (Sección IX del modelo del Coneau).

El Coneau (Consejo de Evaluación, Acreditación y Certificación de la Calidad de la
Educación Universitaria, del Sineace) acredita programas e instituciones.
Es un sello VOLUNTARIO y se razona en niveles NL/L/LP con vigencia en años — nada
que ver con el licenciamiento obligatorio de la Sunedu, que solo responde cumple /
no cumple y vive en `Informe Cumplimiento`. `sgc/marcos.py` impide cruzarlos.

Reglas literales:

  Por estándar (proponer_nivel_estandar):
    criterios = hijos assessable (depth=3) del estándar en el marco
    vals      = Valoracion Criterio (de esta autoevaluación) de cada criterio
    algún criterio sin valorar        -> None (incompleto)
    algún "No cumple"                 -> "NL"
    algún "Cumple con debilidad"      -> "L"
    todos "Cumple"                    -> "LP"   (PROPUESTO; el humano confirma revisando
                                                 evolución de indicadores ±3%, 4 semestres)

  Vigencia (proponer_vigencia), sobre los `nivel` CONFIRMADOS de TODOS los estándares
  del marco — 10 en el modelo de programas, 9 en el institucional (Tabla 9):
    falta confirmar algún estándar    -> None (incompleto)
    algún "NL"                        -> "En proceso"
    todos "LP"                        -> "Acreditado 6 anios"
    resto (todos L, o combo L/LP)     -> "Acreditado 3 anios"
    El cuarto tramo de la Tabla 9 (8 años) NO está implementado; el porqué, en
    el docstring de `proponer_vigencia`.

El sistema PROPONE (`nivel_propuesto`); el humano CONFIRMA (`nivel`, permlevel 1).
El motor NUNCA escribe `nivel`. LP no es mecánico.

"Estándar padre del criterio": el criterio es depth 3; su padre directo
(`parent_elemento_marco`) es el estándar depth 2. Ver `_estandar_padre_de_criterio`.
"""
import frappe
from frappe.utils import cint

# --- Literales del campo `Valoracion Criterio.cumple` -----------------------
# El contrato §1 usa "Cumple con debilidad"; el DocType F1 real trae
# "Cumple parcial". El motor tolera ambos como el mismo juicio ("con debilidad").
CUMPLE_OK = "Cumple"
NO_CUMPLE = {"No cumple"}
CON_DEBILIDAD = {"Cumple con debilidad", "Cumple parcial"}
# "No aplica" / vacío se tratan como SIN valorar (no fijan nivel).

# --- Siglas de nivel --------------------------------------------------------
NIVELES_VALIDOS = {"NL", "L", "LP"}


def umbrales():
    """Umbrales de la valoración por evidencia, en % (`site_config`).

    Por defecto, los de la matriz de autoevaluación de la institución piloto: ≥ 75 % logrado, > 25 % en
    proceso. `sgc_umbral_evaluacion_externa` marca cuándo un programa puede pedir la evaluación externa, y
    `sgc_umbral_brecha_basica` (50 %), cuándo ha cerrado la brecha básica y pasa a la siguiente fase.
    """
    conf = frappe.conf or {}
    return {
        "logrado": float(conf.get("sgc_umbral_logrado", 75)),
        "en_proceso": float(conf.get("sgc_umbral_en_proceso", 25)),
        "evaluacion_externa": float(conf.get("sgc_umbral_evaluacion_externa", 75)),
        "brecha_basica": float(conf.get("sgc_umbral_brecha_basica", 50)),
    }


# En qué punto del ciclo de acreditación está un programa, por su avance (3-dic-2026, con la DPGC).
LISTA = "Lista para presentarse"
BRECHA_SUPERADA = "Brecha básica superada"
CERRANDO_BRECHAS = "Cerrando brechas"


def lista_para_presentarse(avance, avances_por_estandar=()):
    """Si el programa puede presentarse a la evaluación externa.

    El ente acredita solo si se cumplen todos los estándares: un programa con buen promedio y un estándar
    por debajo del umbral no está listo. Sin avance por estándar (un marco sin estándares), decide el total.
    """
    umbral = umbrales()["evaluacion_externa"]
    avances = [float(a or 0) for a in avances_por_estandar]
    if avances:
        return all(a >= umbral for a in avances)
    return float(avance or 0) >= umbral


def fase_del_programa(avance, avances_por_estandar=()):
    """Lista para presentarse / Brecha básica superada (≥ `brecha_basica`) / Cerrando brechas."""
    if lista_para_presentarse(avance, avances_por_estandar):
        return LISTA
    if float(avance or 0) >= umbrales()["brecha_basica"]:
        return BRECHA_SUPERADA
    return CERRANDO_BRECHAS


def valoracion_por_avance(avance):
    """% de avance → Logrado / En proceso / No logrado, con los umbrales de la instancia."""
    u = umbrales()
    avance = float(avance or 0)
    if avance >= u["logrado"]:
        return "Logrado"
    if avance > u["en_proceso"]:
        return "En proceso"
    return "No logrado"


def avance_por_evidencias(autoevaluacion, estandar=None):
    """Promedio del % de sus evidencias, o None si la autoevaluación no se valora por evidencias.

    Es la definición del tablero de la DPGC: cada evidencia aplicable pesa lo mismo, una pendiente
    cuenta 0 y la que no aplica no cuenta. Con `estandar`, solo las de sus criterios.
    """
    condicion, valores = "", {"ae": autoevaluacion}
    if estandar:
        condicion = " and em.parent_elemento_marco = %(est)s"
        valores["est"] = estandar
    filas = frappe.db.sql(
        f"""select ve.avance, ve.no_aplica
        from `tabValoracion Evidencia` ve
        join `tabValoracion Criterio` vc on vc.name = ve.parent and ve.parenttype = 'Valoracion Criterio'
        join `tabElemento Marco` em on em.name = vc.criterio
        where vc.autoevaluacion = %(ae)s{condicion}""",
        valores, as_dict=True,
    )
    if not filas:
        return None
    aplicables = [f for f in filas if not cint(f.no_aplica)]
    if not aplicables:
        return 0.0
    return round(sum(float(f.avance or 0) for f in aplicables) / len(aplicables), 2)


def _sin_valorar(cumple):
    """True si el criterio NO tiene un juicio de cumplimiento real.

    Un criterio está valorado solo cuando su `cumple` es un juicio de
    cumplimiento: "Cumple", "Cumple parcial" o "No cumple". "No aplica" y el
    vacío/None NO valoran: el criterio aún no aporta ni a la propuesta de nivel
    del estándar ni al avance.

    Es la ÚNICA definición de "sin valorar" del motor: la comparten
    `proponer_nivel_estandar` (para dejar el estándar incompleto) y
    `_calcular_avance_pct` (para no contarlo en el numerador). Antes cada una
    tenía su propia regla y se contradecían: el avance contaba "No aplica" como
    valorado y llegaba a 100 % mientras el nivel dejaba ese mismo estándar como
    "incompleto" — justo el bug de "el porcentaje miente".
    """
    return cumple in (None, "", "No aplica")


# ===========================================================================
# Helpers de árbol
# ===========================================================================

def _sigla_nivel(nivel_name):
    """Convierte el `nivel` oficial (Link a Nivel Escala, o ya una sigla) a NL/L/LP.

    `Valoracion Estandar.nivel` es un Link a `Nivel Escala`; su valor es el `name`
    del registro. Se resuelve a su `sigla`. Si ya viene como sigla, se devuelve tal cual.
    """
    if not nivel_name:
        return None
    if nivel_name in NIVELES_VALIDOS:
        return nivel_name
    sigla = frappe.db.get_value("Nivel Escala", nivel_name, "sigla")
    if sigla:
        sigla = sigla.strip()
        if sigla in NIVELES_VALIDOS:
            return sigla
    # Fallback: tomar el prefijo del código/nombre (p.ej. "LP — ..." -> "LP").
    token = str(nivel_name).split()[0].strip().upper()
    return token if token in NIVELES_VALIDOS else None


def _estandar_padre_de_criterio(criterio_name, autoevaluacion=None):
    """Estándar (depth 2) padre de un criterio (depth 3): su `parent_elemento_marco`.

    Si `autoevaluacion` tiene snapshot congelado (está Cerrada), resuelve desde
    el árbol congelado en vez de Elemento Marco en vivo. Ver `_snapshot_de_autoevaluacion`.
    """
    snap = _snapshot_de_autoevaluacion(autoevaluacion) if autoevaluacion else None
    if snap:
        el = snap["elementos"].get(criterio_name)
        return el.get("parent_elemento_marco") if el else None
    return frappe.db.get_value("Elemento Marco", criterio_name, "parent_elemento_marco")


def _marco_de_autoevaluacion(autoevaluacion):
    return frappe.db.get_value("Autoevaluacion", autoevaluacion, "marco_normativo")


def _criterios_de_estandar(estandar_name, autoevaluacion=None):
    """Criterios assessable (depth 3) del estándar: hijos directos valorables.

    Si `autoevaluacion` tiene snapshot congelado (está Cerrada), resuelve desde
    el árbol congelado (`snapshot["elementos"]`, filtrando en memoria) en vez de
    consultar Elemento Marco en vivo -- así el árbol usado no cambia si alguien
    edita/reparenta el marco después del cierre. Sin snapshot (Draft o
    `autoevaluacion` no provisto), el comportamiento es IDÉNTICO al de siempre.
    """
    snap = _snapshot_de_autoevaluacion(autoevaluacion) if autoevaluacion else None
    if snap:
        hijos = [
            (name, el) for name, el in snap["elementos"].items()
            if el.get("parent_elemento_marco") == estandar_name
        ]
        valorables = [name for name, el in hijos if el.get("es_valorable")]
        if valorables:
            return valorables
        return [name for name, el in hijos if (el.get("tipo") or "") == "Criterio"]

    hijos = frappe.get_all(
        "Elemento Marco",
        filters={"parent_elemento_marco": estandar_name},
        fields=["name", "es_valorable", "tipo"],
    )
    # Preferir los marcados es_valorable; si el marco no lo denormalizó, caer a tipo=Criterio.
    valorables = [h.name for h in hijos if h.es_valorable]
    if valorables:
        return valorables
    return [h.name for h in hijos if (h.tipo or "") == "Criterio"]


def _criterios_valorables_del_marco(marco, autoevaluacion=None):
    """Criterios VALORABLES del marco: Elemento Marco tipo="Criterio" con es_valorable=1.

    Fuente ÚNICA de verdad del denominador del avance. EXCLUYE los estándares:
    el marco CONEAU marca `es_valorable=1` tanto en los 10 estándares (depth 2)
    como en los 53 criterios (depth 3), pero un estándar NO se valora con una
    Valoracion Criterio sino con un NIVEL. Contar los estándares como si fueran
    criterios (lo que hace `count(es_valorable=1)` = 63 en vez de 53) es lo que
    descuadraba el avance con el conteo real de criterios.

    Si el marco no denormalizó `es_valorable` en ningún criterio, cae a todos los
    `tipo="Criterio"` del marco.

    `autoevaluacion` es OPCIONAL (callers como `home_dashboard` agregan por
    marco sin una autoevaluación puntual y deben seguir en vivo siempre). Si se
    provee y esa autoevaluación tiene snapshot congelado, resuelve desde ahí.
    """
    snap = _snapshot_de_autoevaluacion(autoevaluacion) if autoevaluacion else None
    if snap:
        crits = [
            name for name, el in snap["elementos"].items()
            if (el.get("tipo") or "") == "Criterio" and el.get("es_valorable")
        ]
        if crits:
            return crits
        return [
            name for name, el in snap["elementos"].items()
            if (el.get("tipo") or "") == "Criterio"
        ]

    if not marco:
        return []
    crits = frappe.get_all(
        "Elemento Marco",
        filters={"marco_normativo": marco, "tipo": "Criterio", "es_valorable": 1},
        pluck="name",
    )
    if crits:
        return crits
    return frappe.get_all(
        "Elemento Marco",
        filters={"marco_normativo": marco, "tipo": "Criterio"},
        pluck="name",
    )


def _estandares_de_autoevaluacion(autoevaluacion):
    """Los 10 estándares (depth 2) del marco de la autoevaluación.

    Si `autoevaluacion` tiene snapshot congelado (está Cerrada), resuelve desde
    el árbol congelado; si no, consulta Elemento Marco en vivo (comportamiento
    idéntico al de siempre para Draft).
    """
    snap = _snapshot_de_autoevaluacion(autoevaluacion)
    if snap:
        ests = [
            (name, el) for name, el in snap["elementos"].items()
            if el.get("tipo") == "Estandar"
        ]
        ests.sort(key=lambda t: (
            t[1].get("orden") if t[1].get("orden") is not None else float("inf"),
            t[1].get("codigo") or "",
        ))
        return [name for name, _ in ests]

    marco = _marco_de_autoevaluacion(autoevaluacion)
    if not marco:
        return []
    ests = frappe.get_all(
        "Elemento Marco",
        filters={"marco_normativo": marco, "tipo": "Estandar"},
        fields=["name"],
        order_by="orden asc, codigo asc",
    )
    return [e.name for e in ests]


# ===========================================================================
# Snapshot inmutable del marco (congelado al Cerrar / submit)
# ===========================================================================

def construir_snapshot(autoevaluacion):
    """Congela el árbol vivo del Marco Normativo de `autoevaluacion` en un dict.

    Se llama desde `Autoevaluacion.before_submit`, justo ANTES de que el
    docstatus quede persistido en 1 -- en ese instante el árbol vivo de
    Elemento Marco (y la Escala Valoracion vinculada) todavía es la fuente
    correcta a copiar. Estructura EXACTA (contrato compartido con quien lee el
    snapshot, p.ej. `sgc.informe`):

        {
          "tomado_en": "<frappe.utils.now()>",
          "marco_normativo": "<Marco Normativo.name>",
          "escala_valoracion": "<Escala Valoracion.name o None>",
          "niveles": [{"sigla", "score", "orden", "es_aprobatorio"}, ...],
          "elementos": {"<Elemento Marco.name>": {codigo, denominacion,
                        texto_oficial, tipo, es_valorable, peso,
                        parent_elemento_marco, orden}, ...},
        }

    No escribe nada en `autoevaluacion` -- devuelve el dict; el caller
    (`before_submit`) lo asigna a `self.marco_snapshot`.
    """
    ae = autoevaluacion.name if hasattr(autoevaluacion, "name") else autoevaluacion
    marco = _marco_de_autoevaluacion(ae)

    escala = frappe.db.get_value("Marco Normativo", marco, "escala_valoracion") if marco else None

    niveles = []
    if escala:
        filas_nivel = frappe.get_all(
            "Nivel Escala",
            filters={"parent": escala, "parenttype": "Escala Valoracion", "parentfield": "niveles"},
            fields=["sigla", "score", "orden", "es_aprobatorio"],
            order_by="idx asc",
        )
        niveles = [
            {
                "sigla": f.sigla,
                "score": f.score,
                "orden": f.orden,
                "es_aprobatorio": 1 if f.es_aprobatorio else 0,
            }
            for f in filas_nivel
        ]

    elementos = {}
    if marco:
        filas_em = frappe.get_all(
            "Elemento Marco",
            filters={"marco_normativo": marco},
            fields=["name", "codigo", "denominacion", "texto_oficial", "tipo",
                    "es_valorable", "peso", "parent_elemento_marco", "orden"],
        )
        for f in filas_em:
            elementos[f.name] = {
                "codigo": f.codigo,
                "denominacion": f.denominacion,
                "texto_oficial": f.texto_oficial,
                "tipo": f.tipo,
                "es_valorable": 1 if f.es_valorable else 0,
                "peso": f.peso,
                "parent_elemento_marco": f.parent_elemento_marco or None,
                "orden": f.orden,
            }

    return {
        "tomado_en": frappe.utils.now(),
        "marco_normativo": marco,
        "escala_valoracion": escala or None,
        "niveles": niveles,
        "elementos": elementos,
    }


def _snapshot_de_autoevaluacion(autoevaluacion):
    """El dict del snapshot congelado de `autoevaluacion`, o None.

    Devuelve el dict SOLO si la autoevaluación está Cerrada (docstatus==1) Y
    `marco_snapshot` tiene contenido válido. En cualquier otro caso -- Draft
    (docstatus==0), `autoevaluacion` vacío/None, JSON vacío o malformado --
    devuelve None para que el caller caiga al camino en vivo. NUNCA revienta.
    """
    if not autoevaluacion:
        return None
    ae = autoevaluacion.name if hasattr(autoevaluacion, "name") else autoevaluacion
    row = frappe.db.get_value(
        "Autoevaluacion", ae, ["docstatus", "marco_snapshot"], as_dict=True
    )
    if not row or cint(row.docstatus) != 1 or not row.marco_snapshot:
        return None

    snap = row.marco_snapshot
    if isinstance(snap, str):
        try:
            snap = frappe.parse_json(snap)
        except Exception:
            return None

    if not isinstance(snap, dict) or not snap.get("elementos"):
        return None
    return snap


def _valoracion_criterio(autoevaluacion, criterio_name):
    """El juicio `cumple` de un criterio en una autoevaluación (o None si no valorado)."""
    return frappe.db.get_value(
        "Valoracion Criterio",
        {"autoevaluacion": autoevaluacion, "criterio": criterio_name},
        "cumple",
    )


# ===========================================================================
# Regla por estándar
# ===========================================================================

def proponer_nivel_estandar(autoevaluacion, estandar_name):
    """Calcula y hace upsert de `Valoracion Estandar.nivel_propuesto` (NL/L/LP o vacío).

    NUNCA toca `nivel` (oficial, permlevel 1). Devuelve la sigla propuesta (o None).
    """
    if not autoevaluacion or not estandar_name:
        return None

    criterios = _criterios_de_estandar(estandar_name, autoevaluacion=autoevaluacion)
    if not criterios:
        propuesto = None
    else:
        juicios = [_valoracion_criterio(autoevaluacion, c) for c in criterios]

        if any(_sin_valorar(v) for v in juicios):
            propuesto = None                                  # incompleto
        elif any(v in NO_CUMPLE for v in juicios):
            propuesto = "NL"
        elif any(v in CON_DEBILIDAD for v in juicios):
            propuesto = "L"
        elif all(v == CUMPLE_OK for v in juicios):
            propuesto = "LP"                                  # PROPUESTO; lo confirma el humano
        else:
            propuesto = None

    _upsert_valoracion_estandar(autoevaluacion, estandar_name, propuesto)
    return propuesto


def _upsert_valoracion_estandar(autoevaluacion, estandar_name, nivel_propuesto):
    """Crea o actualiza la Valoracion Estandar (autoevaluacion + elemento_marco).

    Solo setea `nivel_propuesto` (+ marca `calculado_auto`). No toca `nivel`.

    El DocType no tiene índice único sobre (autoevaluacion, elemento_marco), así
    que dos recomputos concurrentes podrían haber creado filas duplicadas del
    mismo par. Se auto-sana: se conserva la más antigua (donde vive el `nivel`
    confirmado por el humano) y se borran las extras, para que el informe no
    tome una arbitraria ni la vigencia cuente de más.
    """
    nombres = frappe.get_all(
        "Valoracion Estandar",
        filters={"autoevaluacion": autoevaluacion, "elemento_marco": estandar_name},
        pluck="name",
        order_by="creation asc",
    )
    if nombres:
        ve = frappe.get_doc("Valoracion Estandar", nombres[0])
        for extra in nombres[1:]:
            frappe.delete_doc(
                "Valoracion Estandar", extra, force=1, ignore_permissions=True
            )
    else:
        ve = frappe.new_doc("Valoracion Estandar")
        ve.autoevaluacion = autoevaluacion
        ve.elemento_marco = estandar_name

    ve.nivel_propuesto = nivel_propuesto or ""
    if ve.meta.has_field("calculado_auto"):
        ve.calculado_auto = 1
    ve.flags.ignore_permissions = True
    # ignore_version evita ruido de versión en recomputos masivos.
    ve.flags.ignore_version = True
    ve.save(ignore_permissions=True)
    return ve.name


# ===========================================================================
# Vigencia + avance (a nivel de autoevaluación)
# ===========================================================================

def proponer_vigencia(autoevaluacion):
    """Propone `vigencia_propuesta` (Tabla 9 del modelo del Coneau) y calcula `avance_pct`.

    Tabla 9 — periodo de vigencia de la acreditación. Es idéntica en el modelo de
    programas y en el institucional salvo el umbral del último tramo:

        uno o más estándares en NL (no logrado)   -> "En proceso" de acreditación
        todos en L (logrado), o combinación L/LP  -> 3 años
        todos en LP (logrado plenamente)          -> 6 años
        todos en LP Y >= N puntos de la Tabla 10  -> 8 años
                                                     N = 16 en programas, 20 en institucional

    El tramo de 8 años no está implementado, y no es un olvido: depende del
    puntaje de la Tabla 10 (criterios de excelencia — porcentaje de docentes
    doctores, docentes a tiempo completo, egresados titulados al primer año,
    sistema de gestión de la calidad implementado (4 puntos) o certificado (8),
    acreditación por una agencia extranjera (3), entre otros). Hoy nadie calcula
    `Autoevaluacion.puntaje_excelencia` y los criterios de la Tabla 10 no están
    cargados como elementos del marco, así que el techo real del motor es 6 años.

    Relacionado: `Marco Normativo.reglas_vigencia` (JSON) existe y nadie lo lee.
    La regla vive aquí, fija e igual para ambos modelos — precisamente lo que el
    umbral N de la Tabla 10 desmiente. Al implementar los 8 años hay que leerla.

    Vigencia se basa en los `nivel` CONFIRMADOS de TODOS los estándares del marco
    (el conteo es dinámico: no hay número fijo en el código); avance, en el promedio
    del % de las evidencias esperadas o, si el marco no las trae, en los criterios
    valorados sobre el total del marco (ver `_calcular_avance_pct`).
    """
    estandares = _estandares_de_autoevaluacion(autoevaluacion)

    # --- Vigencia (sobre niveles oficiales confirmados) ---
    niveles = []
    confirmados = 0
    for est in estandares:
        row = frappe.db.get_value(
            "Valoracion Estandar",
            {"autoevaluacion": autoevaluacion, "elemento_marco": est},
            ["nivel", "confirmado"],
            as_dict=True,
        )
        if row and row.get("confirmado") and row.get("nivel"):
            sigla = _sigla_nivel(row["nivel"])
            if sigla:
                niveles.append(sigla)
                confirmados += 1

    total_estandares = len(estandares)
    if total_estandares == 0 or confirmados < total_estandares:
        vigencia = None                                       # incompleto
    elif any(n == "NL" for n in niveles):
        vigencia = "En proceso"
    elif all(n == "LP" for n in niveles):
        vigencia = "Acreditado 6 anios"                       # techo del motor: los 8 años piden Tabla 10
    else:
        vigencia = "Acreditado 3 anios"                       # todos L, o combo L/LP

    # --- Avance (por evidencias esperadas; si no hay, criterios valorados / valorables) ---
    avance = _calcular_avance_pct(autoevaluacion)

    frappe.db.set_value(
        "Autoevaluacion", autoevaluacion,
        {"vigencia_propuesta": vigencia or "", "avance_pct": avance},
        update_modified=False,
    )
    return {"vigencia_propuesta": vigencia, "avance_pct": avance}


def _calcular_avance_pct(autoevaluacion, estandares=None):
    """% de criterios del marco con un juicio de cumplimiento real.

    Definición explícita del avance (para que NO mienta):

      avance = criterios con juicio real / criterios VALORABLES del marco × 100

    - Denominador: `_criterios_valorables_del_marco` = solo los criterios
      (tipo="Criterio", es_valorable=1). Se EXCLUYEN los estándares, que también
      llevan es_valorable=1 en el marco CONEAU pero se valoran con un NIVEL, no
      con Valoracion Criterio. (Antes el denominador se armaba recorriendo los
      estándares y sumando sus criterios hijos; ahora se lee directo del marco,
      robusto ante criterios que no cuelguen de un estándar.)
    - Numerador: criterios NO `_sin_valorar`, i.e. con juicio de cumplimiento
      real (Cumple / Cumple parcial / No cumple). "No aplica" y vacío NO cuentan
      —igual que para el nivel—, así una autoevaluación con criterios en
      "No aplica" o sin tocar nunca llega a 100 %.

    `estandares` se mantiene por compatibilidad de firma pero ya no se usa: el
    denominador es del marco completo, no de los estándares recorridos.
    """
    # Si se valora por evidencias (el marco trae evidencias esperadas), el avance es el promedio del
    # % de sus evidencias: lo que se ve mientras se trabaja, no solo los criterios ya cerrados.
    por_evidencias = avance_por_evidencias(autoevaluacion)
    if por_evidencias is not None:
        return por_evidencias

    marco = _marco_de_autoevaluacion(autoevaluacion)
    criterios = _criterios_valorables_del_marco(marco, autoevaluacion=autoevaluacion)
    total = len(criterios)
    if total == 0:
        return 0.0

    valorados = 0
    for c in criterios:
        cumple = _valoracion_criterio(autoevaluacion, c)
        if not _sin_valorar(cumple):
            valorados += 1

    return round(valorados * 100.0 / total, 2)


# ===========================================================================
# Recalculo completo
# ===========================================================================

def recalcular_autoevaluacion(autoevaluacion):
    """Recorre todos los estándares del marco (proponer_nivel_estandar) + vigencia + avance."""
    estandares = _estandares_de_autoevaluacion(autoevaluacion)
    propuestos = {}
    for est in estandares:
        propuestos[est] = proponer_nivel_estandar(autoevaluacion, est)

    resultado = proponer_vigencia(autoevaluacion)
    # Sin commit explícito: rompía el aislamiento transaccional de los tests
    # (filtraba registros entre casos) y en producción Frappe ya hace commit al
    # cerrar la request. Un contexto batch que lo necesite debe commitear él mismo.

    return {
        "estandares": propuestos,
        "vigencia_propuesta": resultado["vigencia_propuesta"],
        "avance_pct": resultado["avance_pct"],
    }

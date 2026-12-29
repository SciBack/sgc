# Copyright (c) 2026, SciBack and contributors
# For license information, please see license.txt
"""M06 — Programa anual de auditorías internas del SGC.

El programa es el plan de auditorías del periodo (ISO 21001 / ISO 19011 cl. 5,
exigido por SINEACE): define objetivo, alcance y responsable, y se aprueba antes
de ejecutarse. El ciclo de vida lo gobierna el Select `estado`
(Borrador -> Aprobado -> En ejecucion -> Cerrado); las auditorías concretas
cuelgan del programa vía el Link `Auditoria.programa_auditoria`.

Las validaciones son INCREMENTALES por etapa (mismo patrón que M05
No Conformidad): cada estado exige, de forma acumulativa, lo que esa etapa
requiere para no aprobar/ejecutar un programa incompleto.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate, nowdate

from sgc.naming import siguiente_correlativo

# Orden del ciclo de vida (coincide con el Workflow "Programa Auditoria SGC").
ORDEN = {
    "Borrador": 0,
    "Aprobado": 1,
    "En ejecucion": 2,
    "Cerrado": 3,
}




class ProgramaAuditoria(Document):
    def before_insert(self):
        # autoname es `field:codigo`: si el usuario no indicó código, se compone
        # aquí (PGA-{anio}-NNNN) antes de que autoname lo lea.
        if not self.codigo:
            self.codigo = self._generar_codigo()

    def validate(self):
        self._sellar_aprobacion()
        self._validar_requisitos_por_estado()
        self._validar_cierre()
        self._validar_auditores_al_aprobar()

    # ---------------------------------------------------------------- helpers
    def _generar_codigo(self) -> str:
        """Código PGA-{anio}-NNNN con correlativo por año (máximo sufijo + 1)."""
        anio = nowdate()[:4]
        prefijo = f"PGA-{anio}-"
        existentes = frappe.get_all(
            "Programa Auditoria",
            filters={"name": ["like", f"{prefijo}%"]},
            pluck="name",
        )
        return f"{prefijo}{siguiente_correlativo(existentes):04d}"

    def _sellar_aprobacion(self):
        """Aprobar ES firmar: lo registra quien ejecuta la transición.

        Sin esto, `aprobado_por` era un Link que rellenaba a mano cualquiera con
        permiso de edición — incluido el propio auditor que redactó el programa.
        Comprobado en el recorrido del 2026-08-23: el auditor escribió ahí a un
        tercero, la DPGC aprobó, y el programa quedó registrando como aprobador
        a alguien que no tocó el documento. Un programa de auditoría cuya firma
        de aprobación es tecleable por el auditado no separa nada.

        Es el mismo arreglo que `Documento Controlado._sellar_aprobacion`. Se
        sella al ENTRAR en «Aprobado» —comparando con el estado anterior— para
        que una reaprobación tras devolver a borrador registre a quien aprueba
        esta vez, no al de la ronda anterior.

        `responsable` se queda fuera a propósito: es el Jefe de Auditoría
        Interna a cargo del programa, que no tiene por qué ser quien pulsa
        aprobar. Ese sigue declarándose, y hay validación que lo exige.
        """
        anterior = self.get_doc_before_save()
        if self.estado == "Aprobado" and (not anterior or anterior.estado != "Aprobado"):
            self.aprobado_por = frappe.session.user
            self.fecha_aprobacion = nowdate()

    def _validar_cierre(self):
        """Un programa se cierra cuando sus auditorías han concluido (ISO 19011 cl. 5.6).

        Sin esta regla el programa se cerraba con auditorías todavía en
        «Planificada» —comprobado en el recorrido del 2026-08-23— y el
        diagnóstico anual lo leía como programa cumplido. La auditoría que nunca
        se ejecutó quedaba colgando de un programa cerrado, sin que nada lo
        dijera.

        Concluida significa «Cerrada» o, desde la 1.18.0, «Anulada» (con su motivo): la
        auditoría que se decide no hacer ya no hay que borrarla.
        """
        if self.estado != "Cerrado":
            return

        abiertas = frappe.get_all(
            "Auditoria",
            filters={
                "programa_auditoria": self.name,
                "estado": ["not in", ["Cerrada", "Anulada"]],
            },
            fields=["name", "estado"],
        )
        if abiertas:
            frappe.throw(
                _("No se puede cerrar el programa: {0} auditoría(s) sin concluir ({1}).").format(
                    len(abiertas),
                    ", ".join(f"{a.name} — {a.estado}" for a in abiertas[:5]),
                ),
                title=_("Auditorías abiertas"),
            )

    def _validar_auditores_al_aprobar(self):
        """Al aprobar el programa, cada auditoría tiene su auditor (acta de la DPGC, 15-dic-2026)."""
        anterior = self.get_doc_before_save()
        if self.estado != "Aprobado" or (anterior and anterior.estado == "Aprobado"):
            return
        auditorias = frappe.get_all("Auditoria", filters={"programa_auditoria": self.name,
                                                          "estado": ["!=", "Anulada"]}, pluck="name")
        con_equipo = set(frappe.get_all("Equipo Auditoria", filters={
            "parenttype": "Auditoria", "parent": ["in", auditorias or [""]]}, pluck="parent"))
        sin_auditor = [a for a in auditorias if a not in con_equipo]
        if sin_auditor:
            frappe.throw(
                _("Asigne el auditor de {0} auditoría(s) antes de aprobar el programa: {1}.").format(
                    len(sin_auditor), ", ".join(sin_auditor[:10]) + (" …" if len(sin_auditor) > 10 else "")),
                title=_("Auditorías sin auditor"),
            )

    # ------------------------------------------------------------ validaciones
    def _validar_requisitos_por_estado(self):
        nivel = ORDEN.get(self.estado, 0)

        # A partir de "Aprobado": debe constar quién aprueba y desde cuándo, y un
        # responsable del programa (Jefe de Auditoría Interna).
        if nivel >= 1:
            if not self.responsable:
                frappe.throw(
                    _("Asigne un responsable del programa antes de aprobarlo.")
                )
            # `aprobado_por` y `fecha_aprobacion` ya no se validan aquí: los
            # sella `_sellar_aprobacion` con quien ejecuta la transición. Pedirle
            # al usuario que los escriba era justo lo que los hacía inventables.

    # ------------------------------------------------------------ impresión
    @frappe.whitelist()
    def programar_auditorias(self, procedimientos, programas_sede=None, sedes=None, auditor=None,
                             fecha_limite=None, simular=1, fecha_inicio=None, auditores=None,
                             extraordinaria=0, motivo_extraordinaria=None, alcance=None):
        """Alta masiva: una auditoría por procedimiento por programa-sede (o por sede), con su lista.

        Como la programación masiva de la DPGC: cada auditoría nace en «Planificada» con el procedimiento,
        el ámbito, el auditor líder (si se indica), la fecha límite y su lista: la de la plantilla del
        procedimiento si tiene una (1.24.0), o la generada desde la ficha publicada. Lo que ya está programado
        en este programa (mismo procedimiento y ámbito, sin anular) no se repite. `simular=1` solo devuelve lo que se crearía.

        1.26.0: `fecha_inicio`; `auditores` reparte las auditorías entre varios, siempre a quien menos lleva en el
        periodo y puede auditar ese ámbito; y `extraordinaria`, con su motivo, que sí puede repetir lo programado.
        Cada fila trae su `auditor` y, si ninguno de los elegidos puede auditarla, su `error`.

        1.28.0: `alcance`, `{procedimiento: [punto]}` (`sgc.auditoria_alcance`), es qué se evalúa de cada procedimiento
        en las auditorías que se crean ahora. La ficha y la plantilla no cambian.
        """
        self.check_permission("write")
        frappe.has_permission("Auditoria", "create", throw=True)
        if self.estado == "Cerrado":
            frappe.throw(_("El programa {0} está cerrado.").format(self.name))
        procedimientos = frappe.parse_json(procedimientos) if isinstance(procedimientos, str) else procedimientos
        programas_sede = _lista(programas_sede)
        sedes = _lista(sedes)
        auditores = _lista(auditores) or ([auditor] if auditor else [])
        alcance = (frappe.parse_json(alcance) if isinstance(alcance, str) else alcance) or {}
        extraordinaria = frappe.utils.cint(extraordinaria)
        if not procedimientos or not (programas_sede or sedes):
            frappe.throw(_("Elija al menos un procedimiento y un programa-sede o una sede."))
        if fecha_inicio and fecha_limite and getdate(fecha_limite) < getdate(fecha_inicio):
            frappe.throw(_("La fecha límite no puede ser anterior a la fecha de inicio."))
        if extraordinaria and not (motivo_extraordinaria or "").strip():
            frappe.throw(_("Escriba el motivo de la auditoría extraordinaria."), title=_("Falta el motivo"))
        from sgc.sgc_auditoria.doctype.auditoria.auditoria import acotar, crear_lista_desde_ficha
        from sgc.sgc_auditoria.doctype.lista_verificacion.lista_verificacion import plantilla_de

        ambitos = [("programa_sede", ps) for ps in programas_sede] + [("unidad_organica", s) for s in sedes]
        filas = []
        plantillas = {codigo: plantilla_de(codigo) for codigo in procedimientos}
        carga = carga_de(auditores, self.periodo_academico) if auditores else {}
        for codigo in procedimientos:
            proc = frappe.db.get_value("Procedimiento", codigo, ["name", "codigo", "titulo", "proceso", "estado"],
                                       as_dict=True)
            if not proc:
                frappe.throw(_("No existe el procedimiento {0}.").format(codigo))
            for campo, valor in ambitos:
                ya = None if extraordinaria else frappe.db.get_value(
                    "Auditoria", {"programa_auditoria": self.name, "procedimiento": proc.name,
                                  campo: valor, "estado": ["!=", "Anulada"]}, "name")
                fila = {"procedimiento": proc.name, "campo": campo, "ambito": valor, "ya": ya,
                        "titulo": f"{proc.codigo} · {_nombre_ambito(campo, valor)}"[:140],
                        "proceso": proc.proceso, "publicado": proc.estado == "Publicado",
                        "plantilla": plantillas[codigo], "auditor": None, "error": None}
                if auditores and not ya:
                    pueden = [u for u in auditores if not impedimento(u, campo, valor, proc.proceso)]
                    if pueden:
                        fila["auditor"] = min(pueden, key=lambda u: (carga[u], auditores.index(u)))
                        carga[fila["auditor"]] += 1
                    else:
                        fila["error"] = impedimento(auditores[0], campo, valor, proc.proceso) if len(
                            auditores) == 1 else _("Ninguno de los auditores elegidos puede auditarla.")
                filas.append(fila)
        for codigo, pedido in alcance.items():  # un alcance que ya no vale se dice antes de crear nada
            acotar(puntos_por_evaluar(codigo, "Programa" if programas_sede else "Sede")["puntos"], pedido)
        if frappe.utils.cint(simular):
            return {"filas": filas, "nuevas": sum(1 for f in filas if not f["ya"] and not f["error"]),
                    "sin_ficha": sorted({f["procedimiento"] for f in filas if not (f["publicado"] or f["plantilla"])}),
                    "plantillas": [{"procedimiento": c, "plantilla": p,
                                    "titulo": frappe.db.get_value("Lista Verificacion", p, "titulo")}
                                   for c, p in plantillas.items() if p]}

        creadas, omitidas = [], []
        for f in filas:
            if f["ya"] or f["error"]:
                omitidas.append({**f, "motivo": f["error"] or _("ya programada ({0})").format(f["ya"])})
                continue
            frappe.db.savepoint("sgc_programar")
            try:
                aud = frappe.get_doc({
                    "doctype": "Auditoria", "titulo": f["titulo"], "programa_auditoria": self.name,
                    "periodo_academico": self.periodo_academico, "proceso": f["proceso"],
                    "procedimiento": f["procedimiento"], f["campo"]: f["ambito"],
                    "fecha_plan": fecha_inicio, "fecha_compromiso": fecha_limite,
                    "extraordinaria": extraordinaria,
                    "motivo_extraordinaria": motivo_extraordinaria if extraordinaria else None,
                    "equipo": [{"usuario": f["auditor"], "rol": "Auditor lider", "independiente_del_area": 1}]
                    if f["auditor"] else [],
                }).insert()
                if f["plantilla"]:
                    lista = frappe.get_doc("Lista Verificacion", f["plantilla"]).usar_en_auditoria(
                        aud.name, alcance.get(f["procedimiento"]))
                else:
                    lista = crear_lista_desde_ficha(aud, alcance.get(f["procedimiento"])) if f["publicado"] else None
                creadas.append({"auditoria": aud.name, "lista": lista, **f})
            except frappe.ValidationError as e:
                frappe.db.rollback(save_point="sgc_programar")
                frappe.clear_messages()
                omitidas.append({**f, "motivo": frappe.utils.strip_html(str(e))})
        return {"creadas": creadas, "omitidas": omitidas}

    @frappe.whitelist()
    def datos_programa(self):
        """Todo lo que el plan anual necesita para imprimirse, resuelto en Python.

        Mismo contrato que `datos_ficha` (#66): la plantilla solo itera, y aquí se
        resuelven los enlaces —el periodo, las auditorías del programa y su equipo—
        que el Jinja no debe resolver.

        Se devuelve una selección explícita de campos, nunca `as_dict()`: eso
        publicaría `owner`, `modified_by` y cualquier campo interno en un documento
        que se entrega a un auditor externo.

        Los nombres de las personas SÍ van, a diferencia de la variante pública de
        la ficha: un plan de auditoría es un documento que se aprueba y se firma, y
        su valor como evidencia está precisamente en que consta quién lo aprobó.
        """
        def _persona(usuario):
            if not usuario:
                return None
            return frappe.db.get_value("User", usuario, ["full_name"], as_dict=True)

        auditorias = []
        for a in frappe.get_all(
            "Auditoria",
            filters={"programa_auditoria": self.name},
            fields=[
                "name", "titulo", "tipo", "unidad_organica", "proceso",
                "programa_sede", "fecha_plan", "fecha_inicio", "fecha_fin", "estado",
            ],
            order_by="fecha_plan asc, name asc",
        ):
            # El auditor líder es el dato del equipo que importa en el PLAN; el
            # resto del equipo se nombra al ejecutar cada auditoría, no al
            # programarla, y puede cambiar sin que el plan deje de ser válido.
            lider = frappe.get_all(
                "Equipo Auditoria",
                filters={"parent": a.name, "parenttype": "Auditoria", "rol": "Auditor lider"},
                fields=["usuario"],
                limit=1,
            )
            a["auditor_lider"] = _persona(lider[0].usuario) if lider else None
            auditorias.append(a)

        return {
            "programa": {
                "name": self.name,
                "codigo": self.codigo,
                "titulo": self.titulo,
                "objetivo": self.objetivo,
                "alcance": self.alcance,
                "estado": self.estado,
                "fecha_aprobacion": self.fecha_aprobacion,
            },
            "periodo": self.periodo_academico,
            "responsable": _persona(self.responsable),
            "aprobado_por": _persona(self.aprobado_por),
            "auditorias": auditorias,
            # Se cuenta aquí y no en la plantilla: un plan sin auditorías es un
            # documento válido (se aprueba el marco y luego se programan), pero
            # tiene que decirlo en vez de mostrar una tabla vacía sin explicación.
            "total": len(auditorias),
        }


def _lista(valor):
    if not valor:
        return []
    return frappe.parse_json(valor) if isinstance(valor, str) else list(valor)


def puntos_por_evaluar(procedimiento, ambito):
    """{"origen": «plantilla», «ficha» o None, "puntos"}: con qué se auditará ese procedimiento en ese ámbito."""
    from sgc.sgc_auditoria.doctype.auditoria.auditoria import puntos_de_ficha
    from sgc.sgc_auditoria.doctype.lista_verificacion.lista_verificacion import plantilla_de

    plantilla = plantilla_de(procedimiento)
    if plantilla:
        return {"origen": "plantilla", "puntos": frappe.get_doc("Lista Verificacion", plantilla).estructura()}
    proc = frappe.get_doc("Procedimiento", procedimiento)
    if proc.estado != "Publicado":
        return {"origen": None, "puntos": []}
    return {"origen": "ficha", "puntos": puntos_de_ficha(proc, ambito)}


def _nombre_ambito(campo, valor):
    if campo == "programa_sede":
        ps = frappe.db.get_value("Programa Sede", valor, ["programa", "sede"], as_dict=True) or {}
        programa = frappe.db.get_value("Programa", ps.get("programa"), "nombre") if ps.get("programa") else None
        sede = frappe.db.get_value("Unidad Organica", ps.get("sede"), "nombre") if ps.get("sede") else None
        return " - ".join(x for x in (programa, sede) if x) or valor
    return frappe.db.get_value("Unidad Organica", valor, "nombre") or valor


def carga_de(auditores, periodo):
    """{usuario: auditorías sin anular que tiene en el periodo}, en cualquier rol del equipo."""
    filtros = {"estado": ["!=", "Anulada"]}
    if periodo:
        filtros["periodo_academico"] = periodo
    auditorias = frappe.get_all("Auditoria", filters=filtros, pluck="name", limit=0)
    equipo = frappe.get_all("Equipo Auditoria", limit=0, fields=["parent", "usuario"], filters={
        "parenttype": "Auditoria", "parent": ["in", auditorias or [""]], "usuario": ["in", list(auditores) or [""]]})
    pares = {(m.parent, m.usuario) for m in equipo}
    return {u: sum(1 for _a, x in pares if x == u) for u in auditores}


def impedimento(usuario, campo, ambito, proceso):
    """Por qué `usuario` no puede auditar ese ámbito, o None. Las mismas reglas que valida la auditoría al guardar."""
    if proceso and frappe.db.get_value("Proceso", proceso, "responsable") == usuario:
        return _("Es responsable del proceso auditado.")
    unidad = (frappe.db.get_value("Programa Sede", ambito, "escuela") if campo == "programa_sede" else None) or (
        ambito if campo == "unidad_organica" else None)
    propia = frappe.db.get_value("User", usuario, "sgc_unidad_organica")
    if not unidad or not propia:
        return None
    rango = frappe.db.get_value("Unidad Organica", unidad, ["lft", "rgt"], as_dict=True)
    suya = frappe.db.get_value("Unidad Organica", propia, ["lft", "rgt"], as_dict=True)
    if rango and suya and rango.lft <= suya.lft and suya.rgt <= rango.rgt:
        return _("Pertenece a la unidad auditada.")
    return None

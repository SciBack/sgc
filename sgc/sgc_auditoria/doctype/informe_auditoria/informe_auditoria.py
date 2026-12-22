# Copyright (c) 2026, SciBack and contributors
# For license information, please see license.txt
"""M06 — Informe de auditoría interna.

El informe consolida los hallazgos de UNA auditoría (Link `auditoria`, reqd):
al validarse, recuenta automáticamente los hallazgos por tipo
(n_nc_mayores / n_nc_menores / n_observaciones / n_om), autocompleta la fecha de
emisión y el emisor, y enlaza de vuelta la auditoría (`Auditoria.informe`) para
que ésta pueda pasar a "Informe emitido".

El código lo compone el controlador (autoname `field:codigo`) como IAU-{anio}-NNNN.
`presentado_en` (Link a Revisión por la Dirección) cierra el ciclo con la rama 4
(§9.3): es un insumo de la revisión por la dirección.

Revisión y aprobación (#37, ISO 19011 §6.5). Workflow «Informe Auditoria SGC»:
Borrador -> En revision -> Aprobado -> Distribuido, con la vuelta «Devolver a
borrador». Reglas del controlador, porque `allow_self_approval` solo mira al owner:

1. Enviar a revisión ES emitir: exige contenido y sella quién y cuándo.
2. No aprueba quien lo emitió, ni quien lo creó, ni nadie del equipo auditor.
3. Distribuir exige destinatarios; aprobar y distribuir los sella el sistema.
4. Un informe aprobado no cambia: ni su contenido ni sus contadores. Lo que se
   distribuye es lo que se aprobó.

Y lo que pide el pliego («enviar a aprobación antes de levantar los hallazgos»):
un hallazgo no se cierra, ni la auditoría, sin el informe aprobado
(`Hallazgo Auditoria` y `Auditoria`, ver `informe_aprobado`).
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import nowdate

from sgc.naming import siguiente_correlativo

# Mapa tipo de hallazgo -> campo contador del informe.
CONTADORES = {
    "No conformidad mayor": "n_nc_mayores",
    "No conformidad menor": "n_nc_menores",
    "Observacion": "n_observaciones",
    "Oportunidad de mejora": "n_om",
}

APROBADOS = ("Aprobado", "Distribuido")

# Lo que un informe aprobado ya no puede cambiar.
CONTENIDO = ("auditoria", "resumen_ejecutivo", "conclusiones", "recomendaciones", "pdf")


def informe_aprobado(auditoria):
    """True si la auditoría tiene un informe aprobado o ya distribuido."""
    if not auditoria:
        return False
    return bool(frappe.db.exists(
        "Informe Auditoria", {"auditoria": auditoria, "estado": ["in", list(APROBADOS)]}
    ))




class InformeAuditoria(Document):
    def before_insert(self):
        # autoname es `field:codigo`: si no se indicó, se compone IAU-{anio}-NNNN.
        if not self.codigo:
            self.codigo = self._generar_codigo()

    def validate(self):
        anterior = self.get_doc_before_save()
        self._congelar_si_aprobado(anterior)
        if not (anterior and anterior.estado in APROBADOS):
            self._consolidar_hallazgos()
        if not self.fecha_emision:
            self.fecha_emision = nowdate()
        if not self.emitido_por:
            self.emitido_por = frappe.session.user
        self._controlar_transicion(anterior)

    # ------------------------------------------------------------ aprobación
    def _entra_en(self, estado, anterior):
        return self.estado == estado and (not anterior or anterior.estado != estado)

    def _congelar_si_aprobado(self, anterior):
        """Lo aprobado es lo que se distribuye: no se reescribe después."""
        if not anterior or anterior.estado not in APROBADOS:
            return
        cambiados = [c for c in CONTENIDO if self.get(c) != anterior.get(c)]
        if cambiados:
            frappe.throw(
                _("El informe está {0}: su contenido ya no se puede modificar ({1}).").format(
                    anterior.estado.lower(), ", ".join(cambiados)),
                title=_("Informe aprobado"),
            )

    def _controlar_transicion(self, anterior):
        """Exigencias y sellos de cada paso. Solo al PASAR: una carga que aterriza
        en un estado avanzado no es un acto de nadie (misma doctrina que el resto)."""
        if not anterior:
            return
        usuario = frappe.session.user

        if self._entra_en("En revision", anterior):
            if not ((self.conclusiones or "").strip() or (self.resumen_ejecutivo or "").strip()):
                frappe.throw(_("Redacte el resumen ejecutivo o las conclusiones antes de enviar el "
                               "informe a revisión."), title=_("Informe vacío"))
            # Emitir ES el acto: lo firma quien lo envía, también tras una devolución.
            self.emitido_por = usuario
            self.fecha_emision = nowdate()

        if self.estado == "Borrador" and anterior.estado == "En revision":
            if not (self.observaciones_revision or "").strip():
                frappe.throw(_("Explique en las observaciones qué hay que corregir antes de "
                               "devolver el informe."), title=_("Devolución sin motivo"))

        if self._entra_en("Aprobado", anterior):
            self._validar_aprobador_independiente(usuario)
            self.aprobado_por = usuario
            self.fecha_aprobacion = nowdate()

        if self._entra_en("Distribuido", anterior):
            if not (self.destinatarios or "").strip():
                frappe.throw(_("Indique a quién se distribuye el informe."),
                             title=_("Sin destinatarios"))
            self.distribuido_por = usuario
            self.fecha_distribucion = nowdate()

    def _validar_aprobador_independiente(self, usuario):
        """Aprobar es revisar el trabajo de otro (ISO 19011 §6.5.1).

        Se compara con quien lo emitió (sellado), quien lo creó y el equipo
        auditor de la auditoría: cualquiera de ellos tiene interés en darlo por
        bueno. Sin excepción para Administrator: la regla es del proceso.
        """
        equipo = set(frappe.get_all("Equipo Auditoria", filters={
            "parent": self.auditoria, "parenttype": "Auditoria"}, pluck="usuario"))
        if usuario in {self.owner, self.emitido_por} | equipo:
            frappe.throw(
                _("No puede aprobar un informe que usted emitió o de una auditoría en la que "
                  "participó. Lo aprueba alguien independiente del equipo auditor."),
                title=_("Aprobación no independiente"),
            )

    def on_update(self):
        # Enlace de vuelta: la auditoría apunta a su informe (insumo de la
        # transición a "Informe emitido"). Se usa db_set para no re-disparar la
        # validación de la auditoría en cadena.
        if self.auditoria:
            actual = frappe.db.get_value("Auditoria", self.auditoria, "informe")
            if actual != self.name:
                frappe.db.set_value(
                    "Auditoria", self.auditoria, "informe", self.name,
                    update_modified=False,
                )

    # ---------------------------------------------------------------- helpers
    def _generar_codigo(self) -> str:
        """Código IAU-{anio}-NNNN con correlativo por año (máximo sufijo + 1)."""
        anio = nowdate()[:4]
        prefijo = f"IAU-{anio}-"
        existentes = frappe.get_all(
            "Informe Auditoria",
            filters={"name": ["like", f"{prefijo}%"]},
            pluck="name",
        )
        return f"{prefijo}{siguiente_correlativo(existentes):04d}"

    def _consolidar_hallazgos(self):
        """Recuenta los hallazgos de la auditoría por tipo y fija los contadores."""
        if not self.auditoria:
            return

        conteo = {campo: 0 for campo in CONTADORES.values()}
        tipos = frappe.get_all(
            "Hallazgo Auditoria",
            filters={"auditoria": self.auditoria},
            pluck="tipo",
        )
        for tipo in tipos:
            campo = CONTADORES.get(tipo)
            if campo:
                conteo[campo] += 1

        self.n_nc_mayores = conteo["n_nc_mayores"]
        self.n_nc_menores = conteo["n_nc_menores"]
        self.n_observaciones = conteo["n_observaciones"]
        self.n_om = conteo["n_om"]

        # Las acciones de mejora de las NC que salieron de esta auditoría (A13).
        ncs = [n for n in frappe.get_all("Hallazgo Auditoria", filters={"auditoria": self.auditoria},
                                         pluck="no_conformidad") if n]
        self.n_acciones_mejora = frappe.db.count("Accion Mejora", {"no_conformidad": ["in", ncs]}) if ncs else 0

    # ------------------------------------------------------------------ impresión (1.18.0)
    @frappe.whitelist()
    def datos_impresion(self):
        """Lo que imprime el formato «Informe de Auditoria»: auditoría, resultados por lista, hallazgos y firmas.

        Bloque de conformidad de dos firmas (acta de la DPGC, 15-dic-2026): elaboró quien lo envió a revisión y
        aprobó quien lo aprobó, ambos sellados por el sistema. Una firma solo se imprime si el acto ocurrió en el
        sistema: el informe sin aprobar sale con el espacio «Pendiente de aprobación», nunca con una firma.
        La imagen es la «Firma digitalizada» del usuario (`User.sgc_firma`).
        """
        self.check_permission("read")
        auditoria = frappe.get_doc("Auditoria", self.auditoria) if self.auditoria else None
        listas = frappe.get_all(
            "Lista Verificacion", filters={"auditoria": self.auditoria},
            fields=["name", "titulo", "procedimiento", "version_procedimiento", "puntos", "puntos_posibles",
                    "cumplimiento", "indicadores_con_dato", "indicadores_en_meta"],
            order_by="creation asc",
        ) if self.auditoria else []
        puntos = sum(l.puntos or 0 for l in listas)
        posibles = sum(l.puntos_posibles or 0 for l in listas)
        hallazgos = frappe.get_all(
            "Hallazgo Auditoria", filters={"auditoria": self.auditoria},
            fields=["name", "tipo", "descripcion", "estado", "no_conformidad"], order_by="creation asc",
        ) if self.auditoria else []

        def firma(usuario, fecha, ocurrio):
            if not (usuario and ocurrio):
                return None
            datos = frappe.db.get_value("User", usuario, ["full_name", "sgc_firma"], as_dict=True) or {}
            return {"nombre": datos.get("full_name") or usuario, "fecha": fecha, "imagen": datos.get("sgc_firma")}

        from sgc import auditoria_puntaje as ap

        registros, indicadores = self._puntos_impresion([l.name for l in listas], ap)
        return {
            "oficial": self.estado in APROBADOS,
            "registros": registros,
            "indicadores": indicadores,
            "auditoria": auditoria.as_dict() if auditoria else {},
            "listas": listas,
            "puntos": puntos,
            "posibles": posibles,
            "cumplimiento": ap.cumplimiento(puntos, posibles),
            "indicadores_con_dato": sum(l.indicadores_con_dato or 0 for l in listas),
            "indicadores_en_meta": sum(l.indicadores_en_meta or 0 for l in listas),
            "hallazgos": hallazgos,
            "elaboro": firma(self.emitido_por, self.fecha_emision, self.estado != "Borrador"),
            "aprobo": firma(self.aprobado_por, self.fecha_aprobacion, self.estado in ("Aprobado", "Distribuido")),
        }

    def _puntos_impresion(self, listas, ap):
        """(registros, indicadores) evaluados, en el orden de sus listas (1.25.0): el detalle del informe individual.

        De un punto marcado «Contiene datos personales o sensibles» se informa el resultado, no la nota del auditor:
        el informe se distribuye fuera del equipo.
        """
        if not listas:
            return [], []
        from sgc.api.v1.auditoria import registro

        orden = {nombre: n for n, nombre in enumerate(listas)}
        filas = frappe.get_all(
            "Item Verificacion", filters={"parenttype": "Lista Verificacion", "parent": ["in", listas]},
            fields=["parent", "idx", "orden", "tipo", "codigo", "pregunta", "resultado", "notas", "sensible",
                    "valor_obtenido", "valor_meta", "sentido"], limit=0)
        registros, indicadores = [], []
        for f in sorted(filas, key=lambda f: (orden[f.parent], f.idx)):
            fila = {**registro(f.pregunta, f.orden or f.idx, f.codigo), "resultado": f.resultado or "Pendiente",
                    "nota": _("Contiene datos sensibles: la nota no se reproduce.") if f.sensible else f.notas}
            if f.tipo == ap.INDICADOR:
                indicadores.append({**fila, "valor": f.valor_obtenido, "meta": f.valor_meta, "sentido": f.sentido})
            else:
                registros.append(fila)
        return registros, indicadores

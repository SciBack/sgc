// Copyright (c) 2026, SciBack and contributors
// For license information, please see license.txt

// «Programar auditorías»: alta masiva procedimiento por programa-sede (o por sede), como la programación
// de la DPGC. Primero muestra lo que se crearía; al confirmar, cada auditoría nace con su lista.
frappe.ui.form.on("Programa Auditoria", {
	refresh(frm) {
		if (frm.is_new() || frm.doc.estado === "Cerrado" || !frm.has_perm("write")) return;
		frm.add_custom_button(__("Programar auditorías"), () => dialogo(frm));
	},
});

function dialogo(frm) {
	const d = new frappe.ui.Dialog({
		title: __("Programar auditorías"),
		fields: [
			{
				fieldname: "procedimientos", fieldtype: "MultiSelectList", label: __("Procedimientos"), reqd: 1,
				get_data: (txt) => frappe.db.get_link_options("Procedimiento", txt),
				description: __("Cada auditoría nace con su lista: la de la plantilla del procedimiento, si tiene una, o la de su ficha publicada."),
			},
			{
				fieldname: "programas_sede", fieldtype: "MultiSelectList", label: __("Programas-sede"),
				get_data: (txt) => frappe.db.get_link_options("Programa Sede", txt, { estado: "activo" }),
			},
			{
				fieldname: "sedes", fieldtype: "MultiSelectList", label: __("Sedes (auditoría por sede)"),
				get_data: (txt) => frappe.db.get_link_options("Unidad Organica", txt, { tipo: "Sede" }),
			},
			{ fieldname: "c1", fieldtype: "Column Break" },
			{ fieldname: "auditor", fieldtype: "Link", options: "User", label: __("Auditor líder") },
			{ fieldname: "fecha_limite", fieldtype: "Date", label: __("Fecha límite") },
			{ fieldname: "vista", fieldtype: "HTML" },
		],
		primary_action_label: __("Ver qué se crea"),
		primary_action: (v) => llamar(frm, d, v, 1),
	});
	d.show();
}

function llamar(frm, d, v, simular) {
	frm.call("programar_auditorias", { ...v, simular }).then(({ message: r }) => {
		if (simular) {
			const ya = r.filas.length - r.nuevas;
			let html = `<p>${__("Se crearán {0} auditoría(s)", [r.nuevas])}${ya ? __("; {0} ya estaban programadas y no se repiten", [ya]) : ""}.</p>`;
			if (r.sin_ficha.length) {
				html += `<p class="text-warning">${__("Sin ficha publicada ni plantilla (nacen sin lista): {0}", [r.sin_ficha.map(frappe.utils.escape_html).join(", ")])}</p>`;
			}
			if (r.plantillas.length) {
				html += `<p>${__("Con plantilla propia, no con la ficha:")}</p><ul>${r.plantillas.map((p) => `<li>${frappe.utils.escape_html(p.titulo)} (${frappe.utils.escape_html(p.plantilla)})</li>`).join("")}</ul>`;
			}
			html += `<ul>${r.filas.slice(0, 30).map((f) => `<li>${frappe.utils.escape_html(f.titulo)}${f.ya ? ` · <i>${__("ya programada")}</i>` : ""}</li>`).join("")}</ul>`;
			if (r.filas.length > 30) html += `<p>${__("… y {0} más", [r.filas.length - 30])}</p>`;
			d.fields_dict.vista.$wrapper.html(html);
			d.set_primary_action(__("Crear {0}", [r.nuevas]), (val) => llamar(frm, d, val, 0));
			return;
		}
		d.hide();
		const omitidas = r.omitidas.length
			? `<br>${__("No se crearon {0}:", [r.omitidas.length])}<ul>${r.omitidas.map((o) => `<li>${frappe.utils.escape_html(o.titulo)}: ${frappe.utils.escape_html(o.motivo)}</li>`).join("")}</ul>`
			: "";
		frappe.msgprint({ title: __("Auditorías programadas"), indicator: "green",
			message: __("Se crearon {0} auditoría(s).", [r.creadas.length]) + omitidas });
		frm.reload_doc();
	});
}

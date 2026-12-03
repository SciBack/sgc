// Copyright (c) 2026, SciBack and contributors
// For license information, please see license.txt

// «Crear ▾»: el paso siguiente ya enlazado a este registro, como en ERPNext. Solo lo que el usuario
// puede crear (frappe.model.can_create) y solo con el registro guardado. frappe.new_doc pasa los
// valores por frappe.route_options (frappe/public/js/frappe/model/create_new.js:364).
frappe.ui.form.on("Autoevaluacion", {
	refresh(frm) {
		if (frm.is_new()) return;
		[
			["Hallazgo", __("Hallazgo"), { autoevaluacion: frm.doc.name, origen: "Autoevaluacion" }],
			["Plan Mejora", __("Plan de mejora"), { autoevaluacion: frm.doc.name }],
		].forEach(([doctype, etiqueta, valores]) => {
			if (!frappe.model.can_create(doctype)) return;
			frm.add_custom_button(etiqueta, () => frappe.new_doc(doctype, valores), __("Crear"));
		});
	},
});

// Tablero de esta autoevaluación en la capa de presentación (/sgc/acreditacion/<nombre>): velocímetro, % por
// estándar con semáforo y criterios. Lo pidió la dirección de calidad (25-nov-2026): el Resumen «se ve plano».
// Desde la 1.11.2 sustituye al informe «Avance por estándar», que sigue enlazado desde el propio tablero.
frappe.ui.form.on("Autoevaluacion", {
	refresh(frm) {
		if (frm.is_new() || frm.doc.estado === "Planificada") return;
		frm.add_custom_button(__("Ver en el tablero"), () => {
			window.location.href = `/sgc/acreditacion/${encodeURIComponent(frm.doc.name)}`;
		});
	},
});

// Cifras del registro en la pestaña «Resumen» (frm.dashboard.add_indicator, como el panel del
// cliente en ERPNext). Cuentan con frappe.db.count: cada usuario ve solo lo que puede leer.
frappe.ui.form.on("Autoevaluacion", {
	refresh(frm) {
		if (frm.is_new()) return;
		const pintar = (etiqueta, color) => frm.dashboard.add_indicator(etiqueta, color);
		const de_esta = { autoevaluacion: frm.doc.name };
		Promise.all([
			frappe.db.count("Valoracion Criterio", { filters: de_esta }),
			frappe.db.count("Valoracion Criterio", { filters: { ...de_esta, estado: ["in", ["Valorado", "Revisado"]] } }),
			frappe.db.count("Valoracion Criterio", { filters: { ...de_esta, cumple: "No cumple" } }),
			frappe.db.count("Hallazgo", { filters: de_esta }),
		]).then(([criterios, valorados, no_cumple, hallazgos]) => {
			pintar(__("Criterios valorados: {0}/{1}", [valorados, criterios]),
				criterios && valorados === criterios ? "green" : criterios ? "orange" : "gray");
			pintar(__("No cumple: {0}", [no_cumple]), no_cumple ? "red" : "green");
			pintar(__("Hallazgos: {0}", [hallazgos]), hallazgos ? "blue" : "gray");
		});
	},
});

// «Confirmar niveles»: con la autoevaluación consolidada, quien la cierra confirma el nivel oficial de cada
// estándar (NL / L / LP) partiendo del que propone el sistema. Sin esto «Cerrar» fallaba con «faltan N
// estándares por confirmar» y solo se podía confirmar por API (recorrido del 30-nov-2026).
frappe.ui.form.on("Autoevaluacion", {
	refresh(frm) {
		const puede = ["DPGC", "Responsable de Calidad de Programa", "System Manager"].some((r) => frappe.user.has_role(r));
		if (frm.is_new() || frm.doc.docstatus !== 0 || frm.doc.estado !== "Consolidada" || !puede) return;
		frm.add_custom_button(__("Confirmar niveles"), () => sgc_confirmar_niveles(frm));
	},
});

function sgc_confirmar_niveles(frm) {
	const metodo = "sgc.confirmacion.";
	frappe.call(metodo + "niveles_por_confirmar", { autoevaluacion: frm.doc.name }).then(({ message: filas }) => {
		const d = new frappe.ui.Dialog({
			title: __("Confirmar el nivel de cada estándar"),
			size: "extra-large",
			fields: [
				{
					fieldtype: "HTML",
					options: `<p class="text-muted">${__(
						"El sistema propone un nivel por estándar a partir de sus criterios. Puede aceptarlo o cambiarlo; si lo cambia, escriba por qué. Después podrá cerrar la autoevaluación desde Acciones → Cerrar."
					)}</p>`,
				},
				{
					fieldname: "niveles",
					fieldtype: "Table",
					cannot_add_rows: true,
					cannot_delete_rows: true,
					in_place_edit: true,
					data: filas.map((f) => ({ ...f, nivel: f.confirmado || f.propuesto || "", comentario: f.justificacion || "" })),
					fields: [
						{ fieldname: "estandar", fieldtype: "Data", hidden: 1 },
						{ fieldname: "denominacion", label: __("Estándar"), fieldtype: "Data", read_only: 1, in_list_view: 1, columns: 4 },
						{ fieldname: "propuesto", label: __("Propone el sistema"), fieldtype: "Data", read_only: 1, in_list_view: 1, columns: 1 },
						{ fieldname: "nivel", label: __("Nivel"), fieldtype: "Select", options: "\nNL\nL\nLP", reqd: 1, in_list_view: 1, columns: 1 },
						{ fieldname: "comentario", label: __("Comentario"), fieldtype: "Data", in_list_view: 1, columns: 4 },
					],
				},
			],
			primary_action_label: __("Confirmar"),
			primary_action(valores) {
				const niveles = (valores.niveles || []).map((f) => ({ estandar: f.estandar, nivel: f.nivel, comentario: f.comentario }));
				frappe.call({ method: metodo + "confirmar_niveles", args: { autoevaluacion: frm.doc.name, niveles }, freeze: true })
					.then(({ message: r }) => {
						d.hide();
						frappe.show_alert({
							message: r.faltan
								? __("Confirmados {0}; faltan {1} estándares.", [r.confirmados, r.faltan])
								: __("Niveles confirmados. Ya puede cerrar: Acciones → Cerrar."),
							indicator: r.faltan ? "orange" : "green",
						});
						frm.reload_doc();
					});
			},
		});
		d.show();
	});
}

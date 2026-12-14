// Copyright (c) 2026, SciBack and contributors
// For license information, please see license.txt

frappe.ui.form.on("Comite", {
	refresh(frm) {
		// El presidente de un comité de autoevaluación es el responsable de calidad. Si la persona aún no tiene
		// cuenta, se crea aquí con su correo institucional; el acceso lo da el comité al guardarse.
		if (frm.doc.tipo !== "Autoevaluación de programa" || frm.is_new() || !frm.perm[0]?.write) return;
		frm.add_custom_button(__("Nuevo responsable de calidad"), () => {
			const d = new frappe.ui.Dialog({
				title: __("Nuevo responsable de calidad"),
				fields: [
					{ fieldname: "nombre", fieldtype: "Data", label: __("Nombre completo"), reqd: 1 },
					{
						fieldname: "correo",
						fieldtype: "Data",
						options: "Email",
						label: __("Correo institucional personal"),
						reqd: 1,
						description: __("Con este correo entra al SGC. No use correos de cargo."),
					},
				],
				primary_action_label: __("Usar como responsable"),
				primary_action(v) {
					frappe
						.call({
							method: "sgc.responsables.nuevo_responsable",
							args: { comite: frm.doc.name, correo: v.correo, nombre: v.nombre },
							freeze: true,
						})
						.then((r) => {
							d.hide();
							frm.set_value("presidente", r.message);
							frappe.show_alert({
								message: __("Guarde el comité para darle acceso a su programa."),
								indicator: "blue",
							});
						});
				},
			});
			d.show();
		});
	},
});

// Copyright (c) 2026, SciBack and contributors
// For license information, please see license.txt

// «Crear ▾»: el paso siguiente ya enlazado a este registro, como en ERPNext. Solo lo que el usuario
// puede crear (frappe.model.can_create) y solo con el registro guardado. frappe.new_doc pasa los
// valores por frappe.route_options (frappe/public/js/frappe/model/create_new.js:364).
frappe.ui.form.on("Auditoria", {
	refresh(frm) {
		if (frm.is_new()) return;
		[
			["Lista Verificacion", __("Lista de verificación"), { auditoria: frm.doc.name }],
			["Hallazgo Auditoria", __("Hallazgo de auditoría"), { auditoria: frm.doc.name }],
			["Informe Auditoria", __("Informe de auditoría"), { auditoria: frm.doc.name }],
		].forEach(([doctype, etiqueta, valores]) => {
			if (!frappe.model.can_create(doctype)) return;
			frm.add_custom_button(etiqueta, () => frappe.new_doc(doctype, valores), __("Crear"));
		});
	},
});

// Cifras del registro en la pestaña «Resumen» (frm.dashboard.add_indicator, como el panel del
// cliente en ERPNext). Cuentan con frappe.db.count: cada usuario ve solo lo que puede leer.
frappe.ui.form.on("Auditoria", {
	refresh(frm) {
		if (frm.is_new()) return;
		const pintar = (etiqueta, color) => frm.dashboard.add_indicator(etiqueta, color);
		const actividades = frm.doc.actividades || [];
		const hechas = actividades.filter((a) => a.realizada).length;
		Promise.all([
			frappe.db.count("Hallazgo Auditoria", { filters: { auditoria: frm.doc.name } }),
			frappe.db.count("Hallazgo Auditoria", { filters: { auditoria: frm.doc.name, estado: "Abierto" } }),
		]).then(([hallazgos, abiertos]) => {
			pintar(__("Actividades hechas: {0}/{1}", [hechas, actividades.length]),
				actividades.length && hechas === actividades.length ? "green" : "blue");
			pintar(__("Hallazgos: {0}", [hallazgos]), hallazgos ? "blue" : "gray");
			pintar(__("Hallazgos abiertos: {0}", [abiertos]), abiertos ? "orange" : "green");
		});
	},
});

// Esta auditoría en el tablero de la capa de presentación (/sgc/auditoria/<nombre>, 1.17.0): cumplimiento en
// puntos, una casilla por punto de la lista y lo que falta antes de cerrar (no conformes sin hallazgo, conformes
// sin evidencia). Solo lee: se trabaja en la lista de verificación.
frappe.ui.form.on("Auditoria", {
	refresh(frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(__("Ver en el tablero"), () => {
			window.location.href = `/sgc/auditoria/${encodeURIComponent(frm.doc.name)}`;
		});
	},
});

// 1.18.0 (acta de la DPGC del 15-dic): la lista sale de la ficha del procedimiento, y la DPGC reasigna auditores.
frappe.ui.form.on("Auditoria", {
	refresh(frm) {
		if (frm.is_new()) return;
		if (frm.doc.estado === "Planificada" && frm.doc.procedimiento && frm.perm[0] && frm.perm[0].write) {
			frm.add_custom_button(__("Generar lista desde la ficha"), () => {
				frm.call("generar_lista_desde_procedimiento").then((r) => {
					if (r.message) frappe.set_route("Form", "Lista Verificacion", r.message);
				});
			});
		}
		const coordina = frappe.user.has_role("DPGC") || frappe.user.has_role("System Manager");
		if (coordina && ["Planificada", "En ejecucion"].includes(frm.doc.estado) && (frm.doc.equipo || []).length) {
			frm.add_custom_button(__("Reasignar auditor"), () => {
				const d = new frappe.ui.Dialog({
					title: __("Reasignar auditor"),
					fields: [
						{ fieldname: "actual", fieldtype: "Select", label: __("Auditor que sale"), reqd: 1,
							options: frm.doc.equipo.map((m) => m.usuario) },
						{ fieldname: "nuevo", fieldtype: "Link", options: "User", label: __("Auditor que entra"), reqd: 1 },
						{ fieldname: "motivo", fieldtype: "Small Text", label: __("Motivo"), reqd: 1 },
					],
					primary_action_label: __("Reasignar"),
					primary_action(v) {
						frm.call("reasignar_auditor", v).then(() => { d.hide(); frm.reload_doc(); });
					},
				});
				d.show();
			});
		}
	},
});

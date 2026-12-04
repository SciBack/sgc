// Copyright (c) 2026, SciBack and contributors
// For license information, please see license.txt

frappe.ui.form.on("Comite", {
	setup(frm) {
		// En «Responsables por estándar» solo se eligen estándares, no criterios ni dimensiones.
		frm.set_query("estandar", "responsables_estandar", () => ({ filters: { tipo: "Estandar" } }));
	},
});

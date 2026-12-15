// Copyright (c) 2026, SciBack and contributors
// For license information, please see license.txt

frappe.query_reports["Cobertura de Requisitos"] = {
	filters: [
		{
			fieldname: "marco_normativo",
			label: __("Marco normativo"),
			fieldtype: "Link",
			options: "Marco Normativo",
			reqd: 1,
		},
		{
			fieldname: "estado",
			label: __("Estado"),
			fieldtype: "Select",
			options: ["", "Con proceso", "Solo apoyo", "Sin proceso"],
		},
		{
			fieldname: "proceso",
			label: __("Proceso"),
			fieldtype: "Link",
			options: "Proceso",
		},
	],
	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (column.fieldname === "estado" && data) {
			const color = { "Con proceso": "green", "Solo apoyo": "orange", "Sin proceso": "red" }[data.estado];
			if (color) value = `<span class="indicator-pill ${color}">${value}</span>`;
		}
		return value;
	},
};

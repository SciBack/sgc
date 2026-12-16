// Copyright (c) 2026, SciBack and contributors
// For license information, please see license.txt

frappe.query_reports['Consolidado de Auditoria'] = {
	filters: [
		{ fieldname: 'programa_auditoria', label: __('Programa de auditoría'), fieldtype: 'Link', options: 'Programa Auditoria' },
		{ fieldname: 'periodo_academico', label: __('Periodo'), fieldtype: 'Link', options: 'Periodo Academico' },
		{ fieldname: 'proceso', label: __('Proceso'), fieldtype: 'Link', options: 'Proceso' },
		{
			fieldname: 'agrupar_por',
			label: __('Agrupar por'),
			fieldtype: 'Select',
			options: ['Auditoría', 'Dependencia dueña del proceso', 'Sede', 'Facultad', 'Modalidad'],
			default: 'Dependencia dueña del proceso',
		},
		{
			// El informe oficial solo cuenta lo cerrado o con informe aprobado; lo demás es preliminar.
			fieldname: 'solo_oficiales',
			label: __('Solo resultados oficiales'),
			fieldtype: 'Check',
			default: 0,
		},
	],
};

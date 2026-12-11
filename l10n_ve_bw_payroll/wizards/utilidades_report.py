# Copyright 2026 BWEALTHICS LLC
# Part of l10n_ve_bw_payroll. License LGPL-3.
"""Reportes de utilidades (arts. 131-132 LOTTT): recibo de pago para firma,
estado de cuenta por trabajador y resumen general del ejercicio."""
import base64
import io
from datetime import date as dt_date

import xlsxwriter

from odoo import _, api, fields, models
from odoo.exceptions import UserError


def _check_year(year):
    if not 1900 <= (year or 0) <= 9999:
        raise UserError(_("Indique un ejercicio válido (p. ej. 2026)."))


class L10nVeUtilidadesWizard(models.TransientModel):
    _name = "l10n.ve.utilidades.wizard"
    _description = "Reportes de utilidades del ejercicio (Venezuela)"

    company_id = fields.Many2one(
        "res.company", required=True, default=lambda self: self.env.company)
    year = fields.Integer(
        string="Ejercicio", required=True,
        default=lambda self: fields.Date.context_today(self).year)
    employee_ids = fields.Many2many(
        "hr.employee", string="Trabajadores",
        help="Vacío = todos los trabajadores con nómina en el ejercicio.")
    include_terminated = fields.Boolean(
        string="Incluir egresados",
        help="Los trabajadores liquidados cobraron sus utilidades "
             "fraccionadas en el finiquito; por defecto no se listan.")
    file = fields.Binary(string="Archivo generado", readonly=True)
    filename = fields.Char()

    def _employees(self):
        self.ensure_one()
        _check_year(self.year)
        if self.employee_ids:
            return self.employee_ids
        slips = self.env["hr.payslip"].search([
            ("company_id", "=", self.company_id.id),
            ("state", "in", ("validated", "paid")),
            ("struct_id.code", "=", "VEREG"),
            ("date_to", ">=", dt_date(self.year, 1, 1)),
            ("date_to", "<=", dt_date(self.year, 12, 31)),
        ])
        employees = slips.employee_id
        if not self.include_terminated:
            liquidated = self.env["hr.payslip"].search([
                ("company_id", "=", self.company_id.id),
                ("struct_id.code", "=", "VELIQ"),
                ("state", "!=", "cancel"),
                ("date_to", ">=", dt_date(self.year, 1, 1)),
            ]).employee_id
            employees -= liquidated
        if not employees:
            raise UserError(_(
                "No hay trabajadores con nómina en %s.", self.year))
        return employees.sorted("name")

    def _rows(self):
        return [emp._l10n_ve_utilidades(self.year)
                for emp in self._employees()]

    def action_print_summary(self):
        self.ensure_one()
        self._employees()
        return self.env.ref(
            "l10n_ve_bw_payroll.action_report_utilidades_summary"
        ).report_action(self)

    def action_print_statements(self):
        self.ensure_one()
        return self.env.ref(
            "l10n_ve_bw_payroll.action_report_utilidades_statement"
        ).report_action(self._employees(), data={"year": self.year})

    XLSX_COLUMNS = [
        ("Trabajador", lambda r: r["employee"].name),
        ("C.I.", lambda r: r["employee"].identification_id or ""),
        ("Ingreso", lambda r: str(r["start"] or "")),
        ("Meses con recibo", lambda r: r["months_count"]),
        ("Salario normal del ejercicio", lambda r: r["normal_total"]),
        ("Promedio mensual", lambda r: r["average"]),
        ("Salario diario promedio", lambda r: r["daily"]),
        ("Meses completos", lambda r: r["months_worked"]),
        ("Días sugeridos (UTIL_D)", lambda r: float(r["suggested_days"])),
        ("Utilidades estimadas", lambda r: r["estimate"]),
        ("Provisionado", lambda r: r["provision"]),
        ("Provisionado Bs", lambda r: r["provision_bs"]),
        ("Pagado (bruto)", lambda r: r["paid"]),
        ("Neto pagado", lambda r: r["paid_net"]),
        ("Neto pagado Bs", lambda r: r["paid_net_bs"]),
        ("Provisión - pagado", lambda r: r["difference"]),
    ]

    def action_xlsx(self):
        self.ensure_one()
        rows = self._rows()
        output = io.BytesIO()
        # strings_to_formulas=False: nombres libres no deben ejecutarse como
        # fórmulas al abrir el archivo (mismo criterio que declaraciones).
        workbook = xlsxwriter.Workbook(
            output, {"in_memory": True, "strings_to_formulas": False})
        try:
            bold = workbook.add_format({"bold": True})
            num = workbook.add_format({"num_format": "#,##0.00"})
            sheet = workbook.add_worksheet("Resumen %s" % self.year)
            sheet.write_row(0, 0, [c[0] for c in self.XLSX_COLUMNS], bold)
            for i, row in enumerate(rows, start=1):
                for j, (_label, getter) in enumerate(self.XLSX_COLUMNS):
                    value = getter(row)
                    if isinstance(value, float):
                        sheet.write_number(i, j, value, num)
                    else:
                        sheet.write(i, j, value)
            sheet.set_column(0, len(self.XLSX_COLUMNS) - 1, 18)

            detail = workbook.add_worksheet("Detalle por recibo")
            headers = ["Trabajador", "Desde", "Hasta", "Salario normal",
                       "Salario normal Bs", "Provisión", "Provisión Bs",
                       "Acumulado", "Tasa BCV"]
            detail.write_row(0, 0, headers, bold)
            i = 1
            for row in rows:
                for line in row["slip_rows"]:
                    detail.write(i, 0, row["employee"].name)
                    detail.write(i, 1, str(line["date_from"]))
                    detail.write(i, 2, str(line["date_to"]))
                    for j, key in enumerate(
                            ("normal", "normal_bs", "provision",
                             "provision_bs", "cumulative", "rate"), start=3):
                        detail.write_number(i, j, line[key], num)
                    i += 1
            detail.set_column(0, len(headers) - 1, 16)
        finally:
            workbook.close()
        self.write({
            "file": base64.b64encode(output.getvalue()),
            "filename": "utilidades_%s.xlsx" % self.year,
        })
        return {
            "type": "ir.actions.act_window",
            "res_model": self._name,
            "res_id": self.id,
            "view_mode": "form",
            "target": "new",
        }


class UtilidadesReceiptReport(models.AbstractModel):
    _name = "report.l10n_ve_bw_payroll.report_utilidades_receipt"
    _description = "Recibo de pago de utilidades"

    @api.model
    def _get_report_values(self, docids, data=None):
        slips = self.env["hr.payslip"].browse(docids)
        wrong = slips.filtered(lambda s: s.struct_id.code != "VEUTIL")
        if wrong:
            raise UserError(_(
                "El recibo de utilidades solo se imprime para recibos de la "
                "estructura «Venezuela: Utilidades»: %s.",
                ", ".join(wrong.mapped("name"))))
        values = {}
        for slip in slips:
            data_emp = slip.employee_id._l10n_ve_utilidades(
                slip.l10n_ve_util_year or slip.date_to.year, slip.date_to)
            data_emp["payment"] = slip._l10n_ve_util_payment_values()
            values[slip.id] = data_emp
        return {
            "doc_ids": docids,
            "doc_model": "hr.payslip",
            "docs": slips,
            "util": values,
        }


class UtilidadesStatementReport(models.AbstractModel):
    _name = "report.l10n_ve_bw_payroll.report_utilidades_statement"
    _description = "Estado de cuenta de utilidades por trabajador"

    @api.model
    def _get_report_values(self, docids, data=None):
        year = (data or {}).get("year") or fields.Date.context_today(self).year
        _check_year(year)
        employees = self.env["hr.employee"].browse(docids)
        return {
            "doc_ids": docids,
            "doc_model": "hr.employee",
            "docs": employees,
            "year": year,
            "util": {emp.id: emp._l10n_ve_utilidades(year) for emp in employees},
        }

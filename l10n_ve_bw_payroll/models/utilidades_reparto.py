# Copyright 2026 BWEALTHICS LLC
# Part of l10n_ve_bw_payroll. License LGPL-3.
"""Reparto definitivo de utilidades (art. 131 LOTTT).

La entidad reparte al menos el 15 % de sus beneficios líquidos del
ejercicio (enriquecimiento neto de la declaración de ISLR) en proporción al
salario de cada trabajador, con piso de los días de la compañía (mínimo 30)
y techo de 120 días, ambos fraccionados por meses completos (art. 132).
Lo ya pagado en el ejercicio (anticipo de diciembre) se descuenta, y el
saldo se paga en un recibo de Utilidades con el input UTIL_MONTO.
"""
from datetime import date as dt_date

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

MAX_DAYS = 120


class L10nVeUtilidadesReparto(models.Model):
    _name = "l10n.ve.utilidades.reparto"
    _description = "Reparto de utilidades del ejercicio (art. 131 LOTTT)"
    _order = "year desc, id desc"

    name = fields.Char(compute="_compute_name", store=True)
    company_id = fields.Many2one(
        "res.company", required=True, default=lambda self: self.env.company)
    currency_id = fields.Many2one(related="company_id.currency_id")
    year = fields.Integer(
        string="Ejercicio", required=True,
        default=lambda self: fields.Date.context_today(self).year - 1)
    profit = fields.Monetary(
        string="Beneficio líquido del ejercicio",
        help="Enriquecimiento neto gravable más el exonerado de la "
             "declaración de ISLR del ejercicio (art. 131 LOTTT), en la "
             "moneda de la compañía. Cero o pérdida: se paga el mínimo "
             "(bonificación de fin de año).")
    percentage = fields.Float(
        string="% a repartir", default=15.0, required=True,
        help="Mínimo legal 15 %; mayor si hay pacto o convención.")
    payment_date = fields.Date(
        string="Fecha de pago",
        help="Fecha de los recibos de ajuste (dentro de los dos meses "
             "siguientes al cierre del ejercicio).")
    state = fields.Selection(
        [("draft", "Borrador"), ("done", "Recibos creados"),
         ("cancel", "Cancelado")],
        default="draft", required=True, copy=False)
    line_ids = fields.One2many(
        "l10n.ve.utilidades.reparto.line", "reparto_id", copy=False)
    share_pool = fields.Monetary(
        string="Monto a repartir", compute="_compute_totals")
    salary_total = fields.Monetary(
        string="Salarios del ejercicio", compute="_compute_totals")
    factor = fields.Float(
        string="Factor de reparto", digits=(16, 6),
        compute="_compute_totals")
    total = fields.Monetary(
        string="Utilidades del ejercicio", compute="_compute_totals")
    to_pay = fields.Monetary(string="Ajuste a pagar", compute="_compute_totals")
    move_id = fields.Many2one(
        "account.move", string="Ajuste de provisión", readonly=True,
        copy=False)
    payslip_ids = fields.Many2many(
        "hr.payslip", compute="_compute_payslip_ids", string="Recibos")

    @api.constrains("percentage")
    def _check_percentage(self):
        for rec in self:
            if not 15.0 <= rec.percentage <= 100.0:
                raise ValidationError(_(
                    "El porcentaje a repartir no puede ser menor al 15 % "
                    "(art. 131 LOTTT)."))

    @api.constrains("company_id", "year", "state")
    def _check_unique_year(self):
        for rec in self.filtered(lambda r: r.state != "cancel"):
            if self.search_count([
                    ("id", "!=", rec.id),
                    ("company_id", "=", rec.company_id.id),
                    ("year", "=", rec.year),
                    ("state", "!=", "cancel")], limit=1):
                raise ValidationError(_(
                    "Ya existe un reparto de utilidades de %s para %s.",
                    rec.year, rec.company_id.name))

    @api.depends("year")
    def _compute_name(self):
        for rec in self:
            rec.name = _("Reparto de utilidades %s", rec.year or "")

    @api.depends("profit", "percentage", "line_ids.salary",
                 "line_ids.total", "line_ids.to_pay")
    def _compute_totals(self):
        for rec in self:
            rec.share_pool = max(rec.profit, 0.0) * rec.percentage / 100.0
            rec.salary_total = sum(rec.line_ids.mapped("salary"))
            rec.factor = (rec.share_pool / rec.salary_total
                          if rec.salary_total else 0.0)
            rec.total = sum(rec.line_ids.mapped("total"))
            rec.to_pay = sum(rec.line_ids.mapped("to_pay"))

    @api.depends("line_ids.slip_id")
    def _compute_payslip_ids(self):
        for rec in self:
            rec.payslip_ids = rec.line_ids.slip_id

    @api.ondelete(at_uninstall=False)
    def _unlink_only_draft(self):
        if any(rec.state == "done" for rec in self):
            raise UserError(_(
                "Cancele el reparto antes de eliminarlo."))

    # ------------------------------------------------------------------

    def _employees(self):
        """Trabajadores con nómina regular validada en el ejercicio, sin
        los liquidados (su fracción se pagó en el finiquito)."""
        self.ensure_one()
        Payslip = self.env["hr.payslip"]
        employees = Payslip.search([
            ("company_id", "=", self.company_id.id),
            ("state", "in", ("validated", "paid")),
            ("struct_id.code", "=", "VEREG"),
            ("date_to", ">=", dt_date(self.year, 1, 1)),
            ("date_to", "<=", dt_date(self.year, 12, 31)),
        ]).employee_id
        liquidated = Payslip.search([
            ("company_id", "=", self.company_id.id),
            ("struct_id.code", "=", "VELIQ"),
            ("state", "!=", "cancel"),
            ("date_to", ">=", dt_date(self.year, 1, 1)),
        ]).employee_id
        return (employees - liquidated).sorted("name")

    def action_compute(self):
        for rec in self:
            if rec.state != "draft":
                raise UserError(_("Solo se recalcula un reparto en borrador."))
            if not 1900 <= rec.year <= 9999:
                raise UserError(_("Indique un ejercicio válido."))
            rec.line_ids.unlink()
            datas = [emp._l10n_ve_utilidades(rec.year)
                     for emp in rec._employees()]
            if not datas:
                raise UserError(_(
                    "No hay trabajadores con nómina en %s.", rec.year))
            salary_total = sum(d["normal_total"] for d in datas)
            pool = max(rec.profit, 0.0) * rec.percentage / 100.0
            factor = pool / salary_total if salary_total else 0.0
            vals_list = []
            for d in datas:
                fraction = d["months_worked"] / 12.0
                minimum = d["daily"] * d["company_days"] * fraction
                maximum = d["daily"] * MAX_DAYS * fraction
                share = d["normal_total"] * factor
                total = min(max(share, minimum), maximum)
                vals_list.append({
                    "reparto_id": rec.id,
                    "employee_id": d["employee"].id,
                    "months_worked": d["months_worked"],
                    "salary": d["normal_total"],
                    "daily": d["daily"],
                    "minimum": minimum,
                    "maximum": maximum,
                    "share": share,
                    "total": total,
                    "advance": d["paid"],
                    "provisioned": d["provision"],
                })
            self.env["l10n.ve.utilidades.reparto.line"].create(vals_list)
        return True

    def _account(self, code):
        self.ensure_one()
        account = self.env["account.account"].with_company(
            self.company_id).search([
                ("code", "=", code),
                ("company_ids", "in", self.company_id.id)], limit=1)
        if not account:
            raise UserError(_(
                "No existe la cuenta %s en la compañía %s.",
                code, self.company_id.name))
        return account

    def _journal(self):
        journal = self.env.ref(
            "l10n_ve_bw_payroll.structure_ve_utilidades").with_company(
            self.company_id).journal_id
        if not journal:
            raise UserError(_(
                "Configure el diario en la estructura 'Venezuela: "
                "Utilidades'."))
        return journal

    def action_post_provision(self):
        """Lleva la provisión 210601 al total del ejercicio: un asiento
        BORRADOR al 31-dic (Dr 610403 / Cr 210601 por trabajador, o al
        revés si lo devengado en los recibos excede lo que corresponde).
        Un humano lo revisa y lo publica."""
        for rec in self:
            if not rec.line_ids:
                raise UserError(_("Calcule el reparto primero."))
            if rec.move_id:
                raise UserError(_(
                    "El reparto ya tiene su asiento de ajuste %s.",
                    rec.move_id.display_name))
            expense = rec._account("610403")
            liability = rec._account("210601")
            label = _("Ajuste provisión utilidades %s", rec.year)
            move_lines = []
            for line in rec.line_ids:
                amount = rec.currency_id.round(line.provision_adjust)
                if rec.currency_id.is_zero(amount):
                    continue
                partner = line.employee_id.work_contact_id.id
                debit, credit = ((expense, liability) if amount > 0
                                 else (liability, expense))
                move_lines += [
                    (0, 0, {"account_id": debit.id, "partner_id": partner,
                            "name": label, "debit": abs(amount)}),
                    (0, 0, {"account_id": credit.id, "partner_id": partner,
                            "name": label, "credit": abs(amount)}),
                ]
            if not move_lines:
                raise UserError(_("La provisión ya cuadra: no hay ajuste."))
            rec.move_id = self.env["account.move"].create({
                "journal_id": rec._journal().id,
                "date": dt_date(rec.year, 12, 31),
                "ref": label,
                "line_ids": move_lines,
            })
        return True

    def action_create_payslips(self):
        """Recibos de Utilidades en borrador por el saldo de cada
        trabajador (UTIL_MONTO), imputados al ejercicio del reparto."""
        struct = self.env.ref("l10n_ve_bw_payroll.structure_ve_utilidades")
        input_type = self.env.ref("l10n_ve_bw_payroll.input_type_util_monto")
        for rec in self:
            if rec.state != "draft":
                raise UserError(_("El reparto ya generó sus recibos."))
            if not rec.payment_date:
                raise UserError(_("Indique la fecha de pago."))
            if not rec.line_ids:
                raise UserError(_("Calcule el reparto primero."))
            for line in rec.line_ids.filtered(
                    lambda l: not l.slip_id
                    and rec.currency_id.compare_amounts(l.to_pay, 0.0) > 0):
                slip = self.env["hr.payslip"].create({
                    "name": _("Utilidades %(year)s (reparto) - %(emp)s",
                              year=rec.year, emp=line.employee_id.name),
                    "employee_id": line.employee_id.id,
                    "company_id": rec.company_id.id,
                    "struct_id": struct.id,
                    "date_from": rec.payment_date,
                    "date_to": rec.payment_date,
                    "l10n_ve_util_year": rec.year,
                    "input_line_ids": [(0, 0, {
                        "input_type_id": input_type.id,
                        "amount": rec.currency_id.round(line.to_pay),
                    })],
                })
                slip.compute_sheet()
                line.slip_id = slip
            rec.state = "done"
        return True

    def action_cancel(self):
        for rec in self:
            slips = rec.line_ids.slip_id
            if slips.filtered(lambda s: s.state not in ("draft", "cancel")):
                raise UserError(_(
                    "Hay recibos del reparto ya validados: cancélelos "
                    "primero desde Nómina."))
            if rec.move_id and rec.move_id.state != "draft":
                raise UserError(_(
                    "El asiento %s está publicado: revérselo antes de "
                    "cancelar el reparto.", rec.move_id.name))
            rec.move_id.unlink()
            rec.line_ids.slip_id = False
            slips.unlink()
            rec.state = "cancel"
        return True

    def action_draft(self):
        self.filtered(lambda r: r.state == "cancel").state = "draft"
        return True

    def action_view_payslips(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Recibos de utilidades"),
            "res_model": "hr.payslip",
            "view_mode": "list,form",
            "domain": [("id", "in", self.payslip_ids.ids)],
        }


class L10nVeUtilidadesRepartoLine(models.Model):
    _name = "l10n.ve.utilidades.reparto.line"
    _description = "Línea de reparto de utilidades"
    _order = "employee_id"

    reparto_id = fields.Many2one(
        "l10n.ve.utilidades.reparto", required=True, ondelete="cascade",
        index=True)
    company_id = fields.Many2one(related="reparto_id.company_id", store=True)
    currency_id = fields.Many2one(related="reparto_id.currency_id")
    employee_id = fields.Many2one("hr.employee", required=True)
    months_worked = fields.Integer(string="Meses completos")
    salary = fields.Monetary(string="Salario del ejercicio")
    daily = fields.Float(string="Salario diario", digits=(16, 4))
    minimum = fields.Monetary(string="Mínimo (días cía.)")
    maximum = fields.Monetary(string="Tope (120 días)")
    share = fields.Monetary(string="Participación (15 %)")
    total = fields.Monetary(string="Corresponde")
    advance = fields.Monetary(string="Anticipos pagados")
    to_pay = fields.Monetary(
        string="Saldo a pagar", compute="_compute_to_pay", store=True)
    provisioned = fields.Monetary(string="Provisionado")
    provision_adjust = fields.Monetary(
        string="Ajuste de provisión", compute="_compute_to_pay", store=True)
    slip_id = fields.Many2one("hr.payslip", string="Recibo", readonly=True)

    @api.depends("total", "advance", "provisioned")
    def _compute_to_pay(self):
        for line in self:
            line.to_pay = max(line.total - line.advance, 0.0)
            line.provision_adjust = line.total - line.provisioned

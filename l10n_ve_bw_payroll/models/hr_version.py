# Copyright 2026 BWEALTHICS LLC
# Part of l10n_ve_bw_payroll. License LGPL-3.
from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class HrVersion(models.Model):
    _inherit = "hr.version"

    # hr.version ya versiona por fecha en Odoo 19: cambiar el % del AR-I en
    # marzo/junio/septiembre/diciembre crea una versión nueva con su vigencia.
    l10n_ve_ari_percentage = fields.Float(
        string="% Retención ISLR (AR-I)", digits=(5, 2), tracking=True,
        groups="hr_payroll.group_hr_payroll_user",
        help="Porcentaje de retención autodeterminado por el trabajador en su "
             "AR-I vigente (Decreto 1.808). En 0, no se retiene ISLR.")
    l10n_ve_ivss_contributor = fields.Boolean(
        string="Cotiza IVSS/RPE", default=True, tracking=True,
        groups="hr_payroll.group_hr_payroll_user",
        help="Desmarcar solo para trabajadores no sujetos a cotización "
             "(p. ej. pensionados del IVSS reincorporados).")
    l10n_ve_cesta_ticket = fields.Boolean(
        string="Recibe cesta ticket", default=True, tracking=True,
        groups="hr_payroll.group_hr_payroll_user",
        help="Beneficio de alimentación (cesta ticket socialista) indexado "
             "en USD a la tasa BCV de la fecha de pago.")
    l10n_ve_cesta_complement_usd = fields.Float(
        string="Complemento de cestaticket (USD/mes)", digits=(16, 2),
        tracking=True, groups="hr_payroll.group_hr_payroll_user",
        help="Complemento MENSUAL del beneficio de alimentación pactado por "
             "la empresa, adicional a la cesta ticket legal. Carácter social "
             "NO remunerativo (art. 105.2 LOTTT, SCS/TSJ N° 523 del "
             "13-11-2025): no cotiza IVSS/RPE/FAOV, no integra el salario "
             "normal ni las prestaciones, no grava ISLR; sí integra la base "
             "de la Contribución Especial de Pensiones. Se prorratea por "
             "período de pago.")

    # Sueldo pactado en Bs con compañía en USD: el monto en Bs vive en un
    # campo propio y se convierte en cada recibo a la tasa BCV de la fecha
    # de pago. No se escribe en `wage`: los lectores del core (tablero de
    # costos, montos de worked days) lo tomarían en la moneda de la compañía
    # y quedarían errados por el tipo de cambio.
    l10n_ve_wage_currency = fields.Selection(
        [("company", "Moneda de la compañía"), ("ves", "Bolívares (Bs)")],
        string="Moneda del sueldo base", default="company", required=True,
        tracking=True, groups="hr_payroll.group_hr_payroll_user",
        help="Moneda en que se pactó el sueldo base. En Bolívares, la nómina "
             "VE usa el campo Sueldo base en Bs y lo convierte a la moneda "
             "de la compañía con la tasa BCV de la fecha de pago de cada "
             "recibo; el campo Salario estándar queda solo como referencia.")
    l10n_ve_wage_ves = fields.Float(
        string="Sueldo base en Bs", digits=(16, 2), tracking=True,
        groups="hr_payroll.group_hr_payroll_user",
        help="Sueldo base POR PERÍODO de pago en Bolívares (misma semántica "
             "que el salario del contrato: quincenal = la mitad del mensual).")

    @api.constrains("l10n_ve_wage_currency", "l10n_ve_wage_ves", "wage_type")
    def _check_l10n_ve_wage_ves(self):
        for version in self.filtered(
                lambda v: v.l10n_ve_wage_currency == "ves"):
            if version.wage_type == "hourly":
                raise ValidationError(_(
                    "El sueldo en Bolívares solo aplica a contratos con "
                    "sueldo fijo; en contratos por hora cargue la tarifa en "
                    "la moneda de la compañía."))
            if version.l10n_ve_wage_ves <= 0:
                raise ValidationError(_(
                    "Indique el sueldo base en Bs (mayor que cero)."))

    def _l10n_ve_wage(self, ves_rate=None, date=None):
        """Sueldo POR PERÍODO en la moneda de la compañía. Con sueldo en Bs
        divide entre `ves_rate` (Bs por unidad de la moneda de la compañía,
        p. ej. la tasa congelada del recibo) o, sin ella, la tasa BCV de
        `date`."""
        self.ensure_one()
        if self.l10n_ve_wage_currency != "ves":
            return self.wage or 0.0
        if not ves_rate:
            ves_rate = self._l10n_ve_ves_rate(date or fields.Date.today())
        return (self.l10n_ve_wage_ves or 0.0) / ves_rate

    def _l10n_ve_ves_rate(self, date):
        """Bs por unidad de la moneda de la compañía a `date`. Sin tasa
        cargada falla: _convert caería en silencio a 1:1 y tomaría los Bs
        como dólares."""
        self.ensure_one()
        company = self.company_id or self.env.company
        ves = self.env.ref("base.VES")
        if not self.env["res.currency.rate"].sudo().search_count([
                ("currency_id", "=", ves.id),
                ("company_id", "in", [company.id, False]),
                ("name", "<=", date)], limit=1):
            raise UserError(_(
                "No hay tasa BCV (Bs) cargada al %(date)s para convertir el "
                "sueldo en Bs de %(employee)s.",
                date=date, employee=self.employee_id.name))
        return self.env["res.currency"]._get_conversion_rate(
            company.currency_id, ves, company, date)

    @api.constrains("l10n_ve_cesta_complement_usd")
    def _check_l10n_ve_cesta_complement_usd(self):
        # Un signo equivocado pasaría inadvertido: la categoría CESTA no toca
        # el NET y reduciría 610201/210502 y la base CEPP en silencio.
        for version in self:
            if version.l10n_ve_cesta_complement_usd < 0:
                raise ValidationError(_(
                    "El complemento de cestaticket no puede ser negativo."))

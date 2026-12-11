# Copyright 2026 BWEALTHICS LLC
# Part of l10n_ve_bw_payroll. License LGPL-3.
"""Datos de utilidades del ejercicio por trabajador (arts. 131-132 LOTTT).

Fuente única de los tres reportes (recibo de pago, estado de cuenta y
resumen general): replica el promedio de hr_payslip._ve_util_average_daily
para que lo impreso cuadre con lo que calculó la regla VE_UTIL.
"""
from datetime import date as dt_date, timedelta

from dateutil.relativedelta import relativedelta

from odoo import models

from .hr_payslip import PERIOD_RATIOS

DONE_STATES = ("validated", "paid")


class HrEmployee(models.Model):
    _inherit = "hr.employee"

    def _l10n_ve_util_start(self, regular_slips):
        """Ingreso efectivo: el más antiguo entre el contrato vigente, el
        primer contrato y el primer recibo regular. Un contrato renovado
        trae su propia fecha de inicio, posterior al ingreso real."""
        self.ensure_one()
        candidates = [
            self.version_id.contract_date_start,
            self._get_first_contract_date(),
            regular_slips[:1].date_from,
        ]
        candidates = [d for d in candidates if d]
        return min(candidates) if candidates else False

    def _l10n_ve_utilidades(self, year, date_to=None):
        """Dict con el cálculo de utilidades de `year` hasta `date_to`
        (fin de año por defecto): salario normal por mes, promedio, días
        sugeridos por meses completos (art. 131), provisión devengada en
        cada recibo (VE_PROV_UTIL) y pagos de la estructura Utilidades.
        Montos en la moneda de la compañía; Bs a la tasa congelada de cada
        recibo."""
        self.ensure_one()
        year_start = dt_date(year, 1, 1)
        year_end = dt_date(year, 12, 31)
        date_to = min(date_to or year_end, year_end)
        Payslip = self.env["hr.payslip"]
        regular = Payslip.search([
            ("employee_id", "=", self.id),
            ("state", "in", DONE_STATES),
            ("struct_id.code", "=", "VEREG"),
            ("date_from", ">=", year_start),
            ("date_to", "<=", date_to),
        ], order="date_from, id")

        slip_rows, months = [], {}
        cumulative = 0.0
        for slip in regular:
            rate = slip.l10n_ve_bcv_rate or 0.0
            normal = sum(line.total for line in slip.line_ids
                         if line.salary_rule_id.l10n_ve_in_salario_normal)
            prov = sum(line.total for line in slip.line_ids
                       if line.code == "VE_PROV_UTIL")
            cumulative += prov
            slip_rows.append({
                "slip": slip,
                "date_from": slip.date_from,
                "date_to": slip.date_to,
                "normal": normal,
                "normal_bs": normal * rate,
                "provision": prov,
                "provision_bs": prov * rate,
                "cumulative": cumulative,
                "rate": rate,
            })
            key = (slip.date_to.year, slip.date_to.month)
            month = months.setdefault(key, {
                "month": dt_date(key[0], key[1], 1),
                "normal": 0.0, "normal_bs": 0.0,
                "provision": 0.0, "provision_bs": 0.0})
            month["normal"] += normal
            month["normal_bs"] += normal * rate
            month["provision"] += prov
            month["provision_bs"] += prov * rate
        month_rows = [months[k] for k in sorted(months)]

        if month_rows:
            average = sum(m["normal"] for m in month_rows) / len(month_rows)
            from_contract = False
        else:
            # Mismo fallback que la regla: sin recibos, el sueldo del contrato.
            version = self.version_id
            ratio = PERIOD_RATIOS.get(version.schedule_pay or "monthly")
            average = (version._l10n_ve_wage(date=date_to) / ratio
                       if ratio else 0.0)
            from_contract = True
        daily = average / 30.0

        company_days = self.company_id.l10n_ve_utilidades_days or 30
        start = self._l10n_ve_util_start(regular)
        end = min(year_end, self.version_id.contract_date_end or year_end)
        months_worked = 0
        if start and start <= end:
            # Meses COMPLETOS del ejercicio, conteo inclusivo del último día
            # (mismo criterio que las utilidades fraccionadas del finiquito).
            delta = relativedelta(end + timedelta(days=1), max(start, year_start))
            months_worked = min(max(delta.years * 12 + delta.months, 0), 12)
        suggested_days = round(company_days * months_worked / 12.0, 2)

        payments = []
        for slip in Payslip.search([
                ("employee_id", "=", self.id),
                ("state", "in", DONE_STATES),
                ("struct_id.code", "=", "VEUTIL"),
                ("l10n_ve_util_year", "=", year)], order="date_to, id"):
            payments.append(slip._l10n_ve_util_payment_values())

        provision = sum(r["provision"] for r in slip_rows)
        paid = sum(p["gross"] for p in payments)
        return {
            "employee": self,
            "year": year,
            "start": start,
            "end": end,
            "slip_rows": slip_rows,
            "month_rows": month_rows,
            "months_count": len(month_rows),
            "normal_total": sum(m["normal"] for m in month_rows),
            "average": average,
            "daily": daily,
            "from_contract": from_contract,
            "company_days": company_days,
            "months_worked": months_worked,
            "suggested_days": suggested_days,
            "estimate": daily * suggested_days,
            "provision": provision,
            "provision_bs": sum(r["provision_bs"] for r in slip_rows),
            "payments": payments,
            "paid": paid,
            "paid_net": sum(p["net"] for p in payments),
            "paid_net_bs": sum(p["net_bs"] for p in payments),
            "difference": provision - paid,
        }


class HrPayslip(models.Model):
    _inherit = "hr.payslip"

    def _l10n_ve_util_payment_values(self):
        """Montos de un recibo de la estructura Utilidades, leídos de sus
        propias líneas (lo impreso es lo que se contabilizó)."""
        self.ensure_one()

        def total(code):
            return sum(self.line_ids.filtered(
                lambda l: l.code == code).mapped("total"))

        def input_amount(code):
            lines = self.input_line_ids.filtered(
                lambda l: l.input_type_id.code == code)
            return sum(lines.mapped("amount")) if lines else None

        gross = total("VE_UTIL")
        by_amount = input_amount("UTIL_MONTO") is not None
        if by_amount:
            # Ajuste del reparto: monto fijado por el 15 %; los días son
            # el equivalente al salario diario promedio del ejercicio.
            daily = self._ve_util_average_daily()
            days = round(gross / daily, 2) if daily else 0.0
        else:
            days = input_amount("UTIL_D")
            if days is None:
                days = self.company_id.l10n_ve_utilidades_days or 30
            daily = gross / days if days else 0.0
        rate = self.l10n_ve_bcv_rate or 0.0
        net = total("NET")
        return {
            "slip": self,
            "date": self.l10n_ve_payment_date or self.date_to,
            "by_amount": by_amount,
            "days": days,
            "daily": daily,
            "gross": gross,
            "inces": total("VE_INCES_UTIL"),
            "islr": total("VE_ISLR"),
            "net": net,
            "rate": rate,
            "gross_bs": gross * rate,
            "net_bs": net * rate,
        }

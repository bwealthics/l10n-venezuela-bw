# Copyright 2026 BWEALTHICS LLC
# Part of l10n_ve_bw_payroll. License LGPL-3.
from odoo import fields
from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged

from .common import PayslipVeCommon

# xmlid del input/regla -> (código, cuenta de gasto)
ART105 = {
    "transp_ns": ("VE_TRANSP_NS", "610204"),
    "utiles_ns": ("VE_UTILES_NS", "610204"),
    "juguetes_ns": ("VE_JUGUETES_NS", "610204"),
    "ropa_ns": ("VE_ROPA_NS", "610202"),
    "beca_ns": ("VE_BECA_NS", "610203"),
}


@tagged("post_install", "-at_install")
class TestArt105(PayslipVeCommon):
    """Beneficios sociales no remunerativos del art. 105 LOTTT cargados
    como Ajuste salarial: mismo tratamiento que VE_BONO_NS."""

    def test_conceptos_fuera_de_bases_y_dentro_del_neto(self):
        base = self._make_payslip()
        for xmlid, (code, _account) in ART105.items():
            slip = self._make_payslip(inputs={xmlid: 100})
            self.assertAlmostEqual(self._line(slip, code), 100.0, places=2)
            # No cotiza ni integra salario normal / INCES
            for other in ("VE_IVSS_EMP", "VE_RPE_EMP", "VE_FAOV_EMP",
                          "VE_INCES_PAT", "GROSS"):
                expected = self._line(base, other)
                if other == "GROSS":
                    expected += 100.0
                self.assertAlmostEqual(
                    self._line(slip, other), expected, places=2,
                    msg="%s altera %s" % (code, other))
            # ISLR conservador: 10 % AR-I sobre 500 + 100
            self.assertAlmostEqual(
                self._line(slip, "VE_ISLR"), -60.0, delta=0.01)
            # CEPP: (500 + 100 + 40) × 9 %
            self.assertAlmostEqual(
                self._line(slip, "VE_CEPP_PAT"), 57.60, delta=0.02)
            self.assertAlmostEqual(
                self._line(slip, "NET"), self._line(base, "NET") + 90.0,
                delta=0.01)
            rule = self.env.ref(
                "l10n_ve_bw_payroll.rule_ve_reg_%s" % xmlid)
            self.assertFalse(rule.l10n_ve_salarial)
            self.assertFalse(rule.l10n_ve_in_salario_normal)
            self.assertFalse(rule.l10n_ve_in_inces_base)

    def test_cuentas_contables(self):
        for xmlid, (_code, account) in ART105.items():
            rule = self.env.ref(
                "l10n_ve_bw_payroll.rule_ve_reg_%s" % xmlid
            ).with_company(self.company)
            self.assertEqual(rule.account_debit.code, account)
            self.assertFalse(rule.account_credit)

    def test_ajuste_salarial_se_inyecta_y_se_cierra_al_pagar(self):
        # El código del input debe igualar el de la regla: hr.payslip.write
        # registra el pago del ajuste buscando esa línea.
        input_type = self.env.ref("l10n_ve_bw_payroll.input_type_ropa_ns")
        self.assertTrue(input_type.available_in_attachments)
        attachment = self.env["hr.salary.attachment"].create({
            "employee_ids": [(6, 0, self.employee.ids)],
            "other_input_type_id": input_type.id,
            "description": "Dotación de uniformes",
            "monthly_amount": 80.0,
            "date_start": "2026-07-01",
            "duration_type": "one",
        })
        slip = self._make_payslip()
        self.assertAlmostEqual(
            self._line(slip, "VE_ROPA_NS"), 80.0, places=2)
        slip.action_payslip_done()
        slip.write({"state": "paid"})
        self.assertAlmostEqual(attachment.paid_amount, 80.0, places=2)
        self.assertEqual(attachment.state, "close")


@tagged("post_install", "-at_install")
class TestWageCurrency(PayslipVeCommon):
    """Sueldo base pactado en Bs con la compañía en USD."""

    def _set_ves_wage(self, amount=50000.0):
        self.version.write({
            "l10n_ve_wage_currency": "ves",
            "l10n_ve_wage_ves": amount,
        })

    def test_sueldo_en_moneda_compania_sin_cambio(self):
        self.assertEqual(self.version.l10n_ve_wage_currency, "company")
        slip = self._make_payslip()
        self.assertAlmostEqual(self._line(slip, "BASIC"), 500.0, places=2)

    def test_sueldo_en_bs_se_convierte_a_tasa_del_recibo(self):
        base = self._make_payslip()
        self._set_ves_wage()  # 50.000 Bs / 100 = 500 USD
        slip = self._make_payslip()
        for code in ("BASIC", "VE_IVSS_EMP", "VE_FAOV_EMP", "VE_ISLR",
                     "NET"):
            self.assertAlmostEqual(
                self._line(slip, code), self._line(base, code), places=2)
        # Tasa del recibo corregida a mano: rige la conversión
        slip.l10n_ve_bcv_rate = 200.0
        slip.compute_sheet()
        self.assertAlmostEqual(self._line(slip, "BASIC"), 250.0, places=2)
        # Salario diario (HE/feriados) sale del mismo sueldo convertido
        self.assertAlmostEqual(slip._ve_daily_wage(), 250.0 / 30, places=4)

    def test_sueldo_en_bs_sin_tasa_falla(self):
        self._set_ves_wage()
        with self.assertRaises(UserError):
            self.version._l10n_ve_wage(date="2025-06-30")

    def test_sueldo_en_bs_en_base_de_provisiones(self):
        self._set_ves_wage(60000.0)
        Provision = self.env["l10n.ve.payroll.provision"]
        base = Provision._employee_monthly_base(
            self.employee, fields.Date.to_date("2026-07-31"),
            "l10n_ve_in_salario_normal")
        self.assertAlmostEqual(base, 600.0, places=2)

    def test_sueldo_en_bs_exige_monto_y_sueldo_fijo(self):
        with self.assertRaises(ValidationError):
            self.version.write({"l10n_ve_wage_currency": "ves"})
        with self.assertRaises(ValidationError):
            self.version.write({
                "l10n_ve_wage_currency": "ves",
                "l10n_ve_wage_ves": 50000.0,
                "wage_type": "hourly",
            })

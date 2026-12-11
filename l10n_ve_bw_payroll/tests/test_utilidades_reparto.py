# Copyright 2026 BWEALTHICS LLC
# Part of l10n_ve_bw_payroll. License LGPL-3.
from odoo.exceptions import ValidationError
from odoo.tests import tagged

from .common import PayslipVeCommon

# Escenario (mismo trabajador de common: ingreso 2026-01-15, 500/mes):
#   Recibos regulares validados jul + ago → salario del ejercicio 1.000,
#   diario 16,6667, provisión en recibos 83,34. Meses completos 2026: 11.
#   Mínimo 30 d × 11/12 = 27,5 d → 458,33 · tope 120 d × 11/12 = 110 d → 1.833,33
#   Anticipo de diciembre validado: UTIL_D 12,5 → 208,33


@tagged("post_install", "-at_install")
class TestUtilidadesReparto(PayslipVeCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company.l10n_ve_util_accrual_payslip = True
        slips = cls._make_payslip(cls) | cls._make_payslip(
            cls, date_from="2026-08-01", date_to="2026-08-31")
        slips.action_payslip_done()
        cls.advance = cls._make_payslip(
            cls, struct=cls.struct_util,
            date_from="2026-12-01", date_to="2026-12-15",
            inputs={"util_d": 12.5})
        cls.advance.action_payslip_done()

    def _reparto(self, profit):
        reparto = self.env["l10n.ve.utilidades.reparto"].create({
            "company_id": self.company.id,
            "year": 2026,
            "profit": profit,
            "payment_date": "2027-01-15",
        })
        reparto.action_compute()
        return reparto

    def test_sin_beneficio_paga_el_minimo(self):
        reparto = self._reparto(0.0)
        line = reparto.line_ids
        self.assertEqual(line.employee_id, self.employee)
        self.assertEqual(line.months_worked, 11)
        self.assertAlmostEqual(line.minimum, 458.33, delta=0.01)
        self.assertAlmostEqual(line.total, 458.33, delta=0.01)
        self.assertAlmostEqual(line.advance, 208.33, delta=0.01)
        self.assertAlmostEqual(line.to_pay, 250.0, delta=0.02)
        self.assertAlmostEqual(line.provision_adjust, 458.33 - 83.34, delta=0.02)

    def test_participacion_entre_minimo_y_tope(self):
        # 15 % de 6.000 = 900 sobre salarios 1.000 → factor 0,9 → 900
        reparto = self._reparto(6000.0)
        self.assertAlmostEqual(reparto.factor, 0.9, places=6)
        self.assertAlmostEqual(reparto.line_ids.total, 900.0, delta=0.01)
        self.assertAlmostEqual(reparto.line_ids.to_pay, 691.67, delta=0.01)

    def test_tope_de_120_dias(self):
        reparto = self._reparto(100000.0)
        self.assertAlmostEqual(reparto.line_ids.maximum, 1833.33, delta=0.01)
        self.assertAlmostEqual(reparto.line_ids.total, 1833.33, delta=0.01)

    def test_recibo_de_ajuste(self):
        reparto = self._reparto(6000.0)
        reparto.action_create_payslips()
        self.assertEqual(reparto.state, "done")
        slip = reparto.line_ids.slip_id
        self.assertEqual(slip.struct_id, self.struct_util)
        self.assertEqual(slip.l10n_ve_util_year, 2026)
        self.assertAlmostEqual(self._line(slip, "VE_UTIL"), 691.67, delta=0.01)
        # El promedio del ejercicio 2026 se calcula aunque el recibo sea de 2027
        self.assertAlmostEqual(slip._ve_util_average_daily(), 16.6667, places=3)
        values = slip._l10n_ve_util_payment_values()
        self.assertTrue(values["by_amount"])
        self.assertAlmostEqual(values["days"], 41.5, delta=0.01)
        slip.action_payslip_done()
        data = self.employee._l10n_ve_utilidades(2026)
        self.assertAlmostEqual(data["paid"], 900.0, delta=0.02)
        html = self.env["ir.actions.report"]._render_qweb_html(
            "l10n_ve_bw_payroll.report_utilidades_receipt", slip.ids)[0].decode()
        self.assertIn("reparto del 15", html)
        self.assertIn("208.33", html)

    def test_ajuste_de_provision(self):
        reparto = self._reparto(6000.0)
        reparto.action_post_provision()
        move = reparto.move_id
        self.assertEqual(move.state, "draft")
        self.assertEqual(str(move.date), "2026-12-31")
        debit = sum(move.line_ids.filtered(
            lambda l: l.account_id.code == "610403").mapped("debit"))
        credit = sum(move.line_ids.filtered(
            lambda l: l.account_id.code == "210601").mapped("credit"))
        self.assertAlmostEqual(debit, 900.0 - 83.34, delta=0.02)
        self.assertAlmostEqual(credit, debit, places=2)

    def test_cancelar_borra_recibos_y_asiento(self):
        reparto = self._reparto(0.0)
        reparto.action_post_provision()
        reparto.action_create_payslips()
        slip = reparto.line_ids.slip_id
        reparto.action_cancel()
        self.assertEqual(reparto.state, "cancel")
        self.assertFalse(slip.exists())
        self.assertFalse(reparto.move_id)

    def test_porcentaje_minimo_y_unico_por_ejercicio(self):
        with self.assertRaises(ValidationError):
            self.env["l10n.ve.utilidades.reparto"].create({
                "company_id": self.company.id, "year": 2026,
                "percentage": 10.0})
        self._reparto(0.0)
        with self.assertRaises(ValidationError):
            self._reparto(0.0)

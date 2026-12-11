# Copyright 2026 BWEALTHICS LLC
# Part of l10n_ve_bw_payroll. License LGPL-3.
import base64
import io

from odoo.exceptions import UserError
from odoo.tests import tagged

from .common import PayslipVeCommon

# Escenario: ingreso 2026-01-15, sueldo 500/mes, provisión en el recibo.
#   Recibos regulares validados: julio y agosto → promedio 500, diario 16,6667
#   Provisión por recibo: 500 × 8,3333 % = 41,67 → acumulado 83,33
#   Meses completos 2026 (15-ene → 31-dic): 11 → días sugeridos 27,5
#   Pago: UTIL_D 12,5 → 208,33; INCES ½ % = -1,04; ISLR 10 % = -20,83


@tagged("post_install", "-at_install")
class TestUtilidadesReports(PayslipVeCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company.l10n_ve_util_accrual_payslip = True
        cls.july = cls._make_payslip(cls)
        cls.august = cls._make_payslip(
            cls, date_from="2026-08-01", date_to="2026-08-31")
        (cls.july | cls.august).action_payslip_done()
        cls.util_slip = cls._make_payslip(
            cls, struct=cls.struct_util,
            date_from="2026-12-01", date_to="2026-12-15",
            inputs={"util_d": 12.5})

    def test_datos_del_ejercicio(self):
        data = self.employee._l10n_ve_utilidades(2026)
        self.assertEqual(data["months_count"], 2)
        self.assertAlmostEqual(data["average"], 500.0, places=2)
        self.assertAlmostEqual(data["daily"], 16.6667, places=4)
        self.assertAlmostEqual(data["provision"], 83.34, delta=0.02)
        self.assertAlmostEqual(
            data["slip_rows"][-1]["cumulative"], data["provision"], places=2)
        self.assertEqual(data["months_worked"], 11)
        self.assertAlmostEqual(data["suggested_days"], 27.5, places=2)
        self.assertAlmostEqual(data["estimate"], 458.33, delta=0.01)
        # El recibo de utilidades aún no está validado: no cuenta como pago.
        self.assertFalse(data["payments"])

    def test_pago_y_diferencia(self):
        self.util_slip.action_payslip_done()
        data = self.employee._l10n_ve_utilidades(2026)
        self.assertEqual(len(data["payments"]), 1)
        pay = data["payments"][0]
        self.assertEqual(pay["days"], 12.5)
        self.assertAlmostEqual(pay["gross"], 208.33, delta=0.01)
        self.assertAlmostEqual(pay["daily"], 16.6667, places=3)
        self.assertAlmostEqual(pay["net_bs"], pay["net"] * 100.0, delta=0.5)
        self.assertAlmostEqual(
            data["difference"], data["provision"] - 208.33, delta=0.02)

    def test_recibo_utilidades(self):
        html = self.env["ir.actions.report"]._render_qweb_html(
            "l10n_ve_bw_payroll.report_utilidades_receipt",
            self.util_slip.ids)[0].decode()
        self.assertIn("Recibo de Pago de Utilidades", html)
        self.assertIn("Recibí conforme", html)
        self.assertIn("12.50", html)
        # Bs principal: neto 208,33 - 1,04 - 20,83 = 186,46 → 18.646 Bs
        self.assertIn("18,6", html)

    def test_recibo_solo_para_utilidades(self):
        with self.assertRaises(UserError):
            self.env["ir.actions.report"]._render_qweb_html(
                "l10n_ve_bw_payroll.report_utilidades_receipt",
                self.july.ids)

    def test_estado_de_cuenta(self):
        html = self.env["ir.actions.report"]._render_qweb_html(
            "l10n_ve_bw_payroll.report_utilidades_statement",
            self.employee.ids, data={"year": 2026})[0].decode()
        self.assertIn("Estado de Cuenta de Utilidades", html)
        self.assertIn("41.67", html)
        self.assertIn("27.50", html)

    def test_resumen_pdf_y_excel(self):
        wizard = self.env["l10n.ve.utilidades.wizard"].create({
            "company_id": self.company.id, "year": 2026})
        rows = wizard._rows()
        self.assertEqual([r["employee"] for r in rows], [self.employee])
        html = self.env["ir.actions.report"]._render_qweb_html(
            "l10n_ve_bw_payroll.report_utilidades_summary",
            wizard.ids)[0].decode()
        self.assertIn("Resumen de Utilidades", html)
        self.assertIn("458.33", html)
        wizard.action_xlsx()
        self.assertTrue(wizard.file)
        self.assertEqual(wizard.filename, "utilidades_2026.xlsx")
        try:
            import openpyxl
        except ImportError:
            self.skipTest("openpyxl no instalado")
        book = openpyxl.load_workbook(io.BytesIO(base64.b64decode(wizard.file)))
        summary = book["Resumen 2026"]
        self.assertEqual(summary.cell(2, 1).value, self.employee.name)
        self.assertEqual(book["Detalle por recibo"].max_row, 3)

    def test_resumen_sin_nomina(self):
        wizard = self.env["l10n.ve.utilidades.wizard"].create({
            "company_id": self.company.id, "year": 2020})
        with self.assertRaises(UserError):
            wizard._rows()

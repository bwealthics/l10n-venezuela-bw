# Copyright 2026 BWEALTHICS LLC
# Part of l10n_ve_bw_payroll. License LGPL-3.
"""v5: hr.payslip.l10n_ve_util_year (ejercicio de las utilidades) y regla
rule_ve_liq_util_aj en RULE_ACCOUNTS. El ORM calcula el ejercicio al crear
la columna; el UPDATE cubre recibos que hubieran quedado sin valor. Las
cuentas se re-mapean (post_init_hook no corre en -u)."""
from odoo import SUPERUSER_ID, api

from odoo.addons.l10n_ve_bw_payroll.hooks import post_init_hook


def migrate(cr, version):
    cr.execute("""
        UPDATE hr_payslip
           SET l10n_ve_util_year = EXTRACT(YEAR FROM date_to)::int
         WHERE l10n_ve_util_year IS NULL AND date_to IS NOT NULL
    """)
    post_init_hook(api.Environment(cr, SUPERUSER_ID, {}))

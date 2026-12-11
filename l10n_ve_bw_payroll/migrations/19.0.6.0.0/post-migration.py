# Copyright 2026 BWEALTHICS LLC
# Part of l10n_ve_bw_payroll. License LGPL-3.
"""v6: reglas de los beneficios del art. 105 LOTTT en RULE_ACCOUNTS (y
cuentas 610202-610204 en compañías sin ellas) y moneda del sueldo base en
hr.version. Los contratos existentes quedan en la moneda de la compañía
(default del ORM al crear la columna; el UPDATE cubre nulos). Las cuentas
se re-mapean porque post_init_hook no corre en -u."""
from odoo import SUPERUSER_ID, api

from odoo.addons.l10n_ve_bw_payroll.hooks import post_init_hook


def migrate(cr, version):
    cr.execute("""
        UPDATE hr_version
           SET l10n_ve_wage_currency = 'company'
         WHERE l10n_ve_wage_currency IS NULL
    """)
    post_init_hook(api.Environment(cr, SUPERUSER_ID, {}))

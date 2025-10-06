# -*- coding: utf-8 -*-
from odoo import fields, models

class CcEmployee(models.Model):
    _inherit = "cc.employee"

    cc_zapchast_line_ids = fields.One2many(
        "cc.employee.zapchast", "employee_id",
        string="Zapchast qoldiqlari",
        help="Ustaga biriktirilgan zapchastlar qoldig‘i"
    )
    cc_zapchast_move_ids = fields.One2many(
        "cc.zapchast.move", "employee_id",
        string="Zapchastlar tarixi",
        help="Ustaning zapchast harakatlari (kirim/chiqim/tuzatish)"
    )

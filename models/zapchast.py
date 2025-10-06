# -*- coding: utf-8 -*-
import re
from odoo import api, fields, models
from odoo.exceptions import ValidationError

UOM_SEL = [
    ("dona", "dona"),
    ("kg", "kg"),
    ("rulo", "rulo"),
    ("litr", "litr"),
    ("metr", "metr"),
]


class CcZapchastCategory(models.Model):
    _name = "cc.zapchast.category"
    _description = "Zapchast kategoriyasi"
    _order = "name"

    name = fields.Char(string="Nomi", required=True)
    code = fields.Char(string="Kod")
    active = fields.Boolean(default=True)


class CcZapchast(models.Model):
    _name = "cc.zapchast"
    _description = "Zapchast (ehtiyot qism)"
    _order = "code asc, name asc"

    code = fields.Char(
        string="Kod",
        index=True,
        help="Yagona zapchast kodi (masalan: ZP-00123). Kod katta harflarga normallashtiriladi.",
    )
    name = fields.Char(string="Nomi", required=True)
    category_id = fields.Many2one("cc.zapchast.category", string="Kategoriya", ondelete="restrict")
    uom = fields.Selection(UOM_SEL, string="O‘lchov birligi", default="dona", required=True)
    default_unit_price_uzs = fields.Float(string="Standart narx (UZS)")
    note = fields.Text(string="Izoh")
    active = fields.Boolean(default=True)

    cc_zapchast_move_ids = fields.One2many("cc.zapchast.move", "zapchast_id", string="Harakatlar (tarix)")

    _sql_constraints = [
        ("name_uom_uniq", "unique(name, uom)", "Bu nom va o‘lchov birligidagi zapchast allaqachon mavjud!"),
        ("code_uniq", "unique(code)", "Zapchast kodi takrorlanmasligi kerak!"),
    ]

    # --- Normalize code ---
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("code"):
                vals["code"] = self._normalize_code(vals["code"])
        return super().create(vals_list)

    def write(self, vals):
        if "code" in vals and vals["code"]:
            vals = vals.copy()
            vals["code"] = self._normalize_code(vals["code"])
        return super().write(vals)

    @staticmethod
    def _normalize_code(s: str) -> str:
        s = (s or "").strip().upper()
        # Keep only A-Z, 0-9, dash, underscore
        return re.sub(r"[^A-Z0-9\-_]+", "", s)

    # --- Display & search helpers ---
    def name_get(self):
        res = []
        for rec in self:
            if rec.code:
                res.append((rec.id, f"[{rec.code}] {rec.name}"))
            else:
                res.append((rec.id, rec.name))
        return res

    @api.model
    def name_search(self, name, args=None, operator="ilike", limit=80):
        args = args or []
        if name:
            domain = ["|", ("code", "ilike", name), ("name", operator, name)]
        else:
            domain = []
        recs = self.search(domain + args, limit=limit, order="code asc, name asc, id asc")
        return recs.name_get()


class CcEmployeeZapchast(models.Model):
    _name = "cc.employee.zapchast"
    _description = "Hodim zapchast qoldig‘i"
    _order = "employee_id, zapchast_code, zapchast_name"

    employee_id = fields.Many2one(
        "cc.employee",
        string="Hodim",
        required=True,
        ondelete="cascade",
        domain=[("is_usta", "=", True)],
    )
    zapchast_id = fields.Many2one(
        "cc.zapchast",
        string="Zapchast",
        required=True,
        ondelete="restrict",
    )

    # 🔑 add these
    zapchast_code = fields.Char(related="zapchast_id.code", store=True, index=True)
    zapchast_name = fields.Char(related="zapchast_id.name", store=True, index=True)

    uom = fields.Selection(related="zapchast_id.uom", string="Birlik", store=True, readonly=True)
    qty = fields.Float(string="Miqdor", default=0.0)

    last_unit_price_uzs = fields.Float(string="Oxirgi narx (UZS)")
    total_value_uzs = fields.Monetary(
        string="Joriy qiymat (UZS)",
        currency_field="currency_id",
        compute="_compute_total_value",
        store=False,
    )
    currency_id = fields.Many2one(
        "res.currency",
        default=lambda self: self.env.company.currency_id.id,
    )

    last_update_user_id = fields.Many2one("res.users", default=lambda self: self.env.user, readonly=True)
    last_update_date = fields.Datetime(default=fields.Datetime.now, readonly=True)

    note = fields.Char(string="Izoh")

    _sql_constraints = [
        ("unique_line", "unique(employee_id, zapchast_id)", "Bu hodimga bu zapchast allaqachon biriktirilgan!"),
    ]

    @api.constrains("qty")
    def _check_qty_non_negative(self):
        for rec in self:
            if not rec.qty >= 0:
                raise ValidationError("Miqdor manfiy bo‘lishi mumkin emas.")

    @api.depends("qty", "last_unit_price_uzs")
    def _compute_total_value(self):
        for rec in self:
            rec.total_value_uzs = (rec.qty or 0.0) * (rec.last_unit_price_uzs or 0.0)


class CcZapchastMove(models.Model):
    _name = "cc.zapchast.move"
    _description = "Zapchast harakati (tarix)"
    _order = "date desc, id desc"

    MOVE_TYPES = [
        ("in", "Kirim"),
        ("out", "Chiqim"),
        ("adjust", "Tuzatish"),
    ]

    date = fields.Datetime(string="Sana/vaqt", default=fields.Datetime.now, required=True, index=True)
    move_type = fields.Selection(MOVE_TYPES, string="Harakat turi", default="out", required=True)

    employee_id = fields.Many2one(
        "cc.employee", string="Usta", ondelete="set null",
        domain=[("is_usta", "=", True)],
        help="Qaysi ustaga tegishli harakat (chiqimda majburiy bo‘lishi odatiy).",
    )
    zapchast_id = fields.Many2one("cc.zapchast", string="Zapchast", required=True, ondelete="restrict")
    
    zapchast_code = fields.Char(related="zapchast_id.code", store=True, index=True)
    zapchast_name = fields.Char(related="zapchast_id.name", store=True, index=True)
    
    uom = fields.Selection(related="zapchast_id.uom", string="Birlik", store=True, readonly=True)

    qty = fields.Float(string="Miqdor", required=True, help="Ijobiy son kiriting")
    unit_price_uzs = fields.Float(string="Narx (UZS)",
                                  help="Ushbu harakatdagi birlik narx (UZS). Bo‘sh qoldirilsa zapchastdagi standart narx olinadi.")
    amount_uzs = fields.Monetary(string="Jami (UZS)", currency_field="currency_id", compute="_compute_amount", store=False)
    currency_id = fields.Many2one("res.currency", string="Valyuta",
                                  default=lambda self: self.env.company.currency_id.id)

    crm_service_id = fields.Many2one("crm.lead", string="Xizmat (CRM)", ondelete="set null",
                                     help="Ushbu chiqim qaysi xizmat ishiga sarflandi.")
    note = fields.Char(string="Izoh")

    state = fields.Selection([("draft", "Qoralama"), ("posted", "Yakunlandi")], default="posted", string="Holat")

    @api.constrains("qty")
    def _check_qty_positive(self):
        for rec in self:
            if rec.qty <= 0:
                raise ValidationError("Miqdor ijobiy bo‘lishi kerak.")

    @api.depends("qty", "unit_price_uzs", "zapchast_id")
    def _compute_amount(self):
        for rec in self:
            price = rec.unit_price_uzs or rec.zapchast_id.default_unit_price_uzs or 0.0
            rec.amount_uzs = (rec.qty or 0.0) * price

    # --- Balance update ---
    def _apply_to_balance(self, sign):
        for rec in self:
            if not rec.employee_id:
                continue
            line = self.env["cc.employee.zapchast"].sudo().search([
                ("employee_id", "=", rec.employee_id.id),
                ("zapchast_id", "=", rec.zapchast_id.id),
            ], limit=1)
            if not line:
                line = self.env["cc.employee.zapchast"].sudo().create({
                    "employee_id": rec.employee_id.id,
                    "zapchast_id": rec.zapchast_id.id,
                })
            price = rec.unit_price_uzs or rec.zapchast_id.default_unit_price_uzs or 0.0
            delta = rec.qty * sign
            line.sudo().write({
                "qty": (line.qty or 0.0) + delta,
                "last_unit_price_uzs": price or line.last_unit_price_uzs,
                "last_update_user_id": self.env.user.id,
                "last_update_date": fields.Datetime.now(),
            })
            if line.qty < 0:
                raise ValidationError("Qoldiq manfiy bo‘lib qoldi! Iltimos, miqdorni tekshiring.")

    @api.model_create_multi
    def create(self, vals_list):
        recs = super().create(vals_list)
        for rec in recs:
            if rec.move_type == "in":
                rec._apply_to_balance(+1)
            elif rec.move_type == "out":
                rec._apply_to_balance(-1)
            else:
                rec._apply_to_balance(+1)
        return recs

    def unlink(self):
        for rec in self:
            if rec.move_type == "in":
                rec._apply_to_balance(-1)
            elif rec.move_type == "out":
                rec._apply_to_balance(+1)
            else:
                rec._apply_to_balance(-1)
        return super().unlink()

    def write(self, vals):
        originals = {r.id: (r.move_type, r.employee_id.id, r.zapchast_id.id, r.qty) for r in self}
        res = super().write(vals)
        for rec in self:
            old_type, old_emp, old_zp, old_qty = originals[rec.id]
            if old_emp:
                if old_type == "in":
                    rec.with_context()._apply_to_balance(-1)
                elif old_type == "out":
                    rec.with_context()._apply_to_balance(+1)
                else:
                    rec.with_context()._apply_to_balance(-1)
            if rec.move_type == "in":
                rec._apply_to_balance(+1)
            elif rec.move_type == "out":
                rec._apply_to_balance(-1)
            else:
                rec._apply_to_balance(+1)
        return res

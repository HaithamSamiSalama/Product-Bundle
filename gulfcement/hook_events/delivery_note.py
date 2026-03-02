import json

import frappe
from frappe import _
from frappe.utils import flt, cstr
from erpnext.stock.doctype.delivery_note.delivery_note import DeliveryNote
from erpnext.stock.doctype.batch.batch import set_batch_nos
from erpnext.controllers.selling_controller import SellingController
from erpnext.stock.doctype.packed_item.packed_item import make_packing_list


class OverrideSellingController(SellingController):
    def cus_validate(self):
        super(OverrideSellingController, self).validate()

class OverrideDeliveryNote(DeliveryNote, OverrideSellingController):

    def validate(self):
        self.validate_posting_time()
        super(OverrideDeliveryNote, self).cus_validate()
        self.set_status()
        self.so_required()
        self.validate_proj_cust()
        self.check_sales_order_on_hold_or_close("against_sales_order")
        self.validate_warehouse()
        self.validate_uom_is_integer("stock_uom", "stock_qty")
        self.validate_uom_is_integer("uom", "qty")
        self.validate_with_previous_doc()

        if not self.packed_items:
            make_packing_list(self)

        if self._action != 'submit' and not self.is_return:
            set_batch_nos(self, 'warehouse', throw=True)
            set_batch_nos(self, 'warehouse', throw=True, child_table="packed_items")

        self.update_current_stock()

        if not self.installation_status: self.installation_status = 'Not Installed'

    def on_submit(self):
        for res in self.items:
            if res.so_detail:
                doc = frappe.get_doc("Sales Order Item",res.so_detail)
                if round(res.qty, 2) > round(doc.qty - doc.delivered_qty, 2):
                    frappe.throw("Can not delivered Qty {0} more than Order qty {1}".format(round(res.qty,2), round(doc.qty - doc.delivered_qty, 2)))

        for res in self.packed_items:
            if res.sales_order_pack_item:
                doc = frappe.get_doc("Packed Item", res.sales_order_pack_item)
                if round(res.qty, 2) > round(doc.qty - doc.delivered_qty, 2):
                    frappe.throw("Can not Pack delivered Qty {0} more than Pack Order qty {1}".format(round(res.qty,2), round(doc.qty - doc.delivered_qty, 2)))
                else:
                    doc.delivered_qty += res.qty
                    doc.db_update()
        super(OverrideDeliveryNote, self).on_submit()

    @frappe.whitelist()
    def update_pack_item(self):
        if self:
            make_packing_list(self)
            self.save(ignore_permissions=True)

    def get_item_list(self):
        il = []
        for d in self.get("items"):
            if d.qty is None:
                frappe.throw(_("Row {0}: Qty is mandatory").format(d.idx))

            if self.has_product_bundle(d.item_code):
                for p in self.get("packed_items"):
                    if p.parent_item == d.item_code:
                        # the packing details table's qty is already multiplied with parent's qty
                        il.append(frappe._dict({
                            'warehouse': p.warehouse or d.warehouse,
                            'item_code': p.item_code,
                            'qty': flt(p.qty),
                            'uom': p.uom,
                            'batch_no': cstr(p.batch_no).strip(),
                            'serial_no': cstr(p.serial_no).strip(),
                            'name': d.name,
                            'target_warehouse': p.target_warehouse,
                            'company': self.company,
                            'voucher_type': self.doctype,
                            'allow_zero_valuation': d.allow_zero_valuation_rate,
                            'sales_invoice_item': d.get("sales_invoice_item"),
                            'dn_detail': d.get("dn_detail"),
                            'incoming_rate': p.get("incoming_rate")
                        }))
            else:
                il.append(frappe._dict({
                    'warehouse': d.warehouse,
                    'item_code': d.item_code,
                    'qty': d.stock_qty,
                    'uom': d.uom,
                    'stock_uom': d.stock_uom,
                    'conversion_factor': d.conversion_factor,
                    'batch_no': cstr(d.get("batch_no")).strip(),
                    'serial_no': cstr(d.get("serial_no")).strip(),
                    'name': d.name,
                    'target_warehouse': d.target_warehouse,
                    'company': self.company,
                    'voucher_type': self.doctype,
                    'allow_zero_valuation': d.allow_zero_valuation_rate,
                    'sales_invoice_item': d.get("sales_invoice_item"),
                    'dn_detail': d.get("dn_detail"),
                    'incoming_rate': d.get("incoming_rate")
                }))
        return il

@frappe.whitelist()
def get_total_pack_qty(pack_items,doc):
    if pack_items:
        item_details = {}
        pack_items = json.loads(pack_items)
        doc = json.loads(doc)
        data = []
        for res in pack_items:
            sales_order = res.get('sales_order')
            for i in doc.get('items'):
                if res.get('parent_item') == i.get('item_code'):
                    sales_order = i.get('against_sales_order')
                    break
            total_sale_item_qty = float(frappe.db.sql("""Select sum(qty) from `tabSales Order Item` 
                            where parent = %s and item_code = %s""", (sales_order, res.get('parent_item')))[0][0] or 0)

            total_sale_pack_item_qty = float(frappe.db.sql("""Select sum(qty) from `tabPacked Item` 
                            where parent = %s and parent_item = %s""", (sales_order, res.get('parent_item')))[0][0] or 0)
            total_item_qty = (res.get('qty') / total_sale_pack_item_qty) * total_sale_item_qty

            key = (sales_order, res.get('parent_item'))
            item_details.setdefault(key, {"total_qty": 0})
            item_details[key]["total_qty"] = item_details[key]["total_qty"] + total_item_qty

        for res in doc.get('items'):
            for key in item_details.keys():
                s, i = key
                if res.get('item_code') == 1 and res.get('against_sales_order') == s:
                    res['qty'] = item_details[key]["total_qty"]

        for key in item_details.keys():
            s, i = key
            data.append({
                'sales_order': s,
                'item': i,
                'total_qty': item_details[key]["total_qty"]
            })
        return data


def update_delivery_note_stock_ledger():
    delivery_notes = frappe.get_list("Delivery Note", filters={'creation': (">=", '2021-12-01'), 'docstatus':('=', 1)}, fields=['name'], order_by='creation')
    for res in delivery_notes:
        ste = frappe.db.sql("""select * from `tabStock Ledger Entry` where 
                            voucher_type = 'Delivery Note' 
                            and voucher_no = '{0}'""".format(res.name))
        if not ste:
            try:
                delivery_note = frappe.get_doc("Delivery Note", res.name)
                delivery_note.update_stock_ledger()
                print(res.name)
            except Exception as e:
                print("-----------------error--", e)
                continue



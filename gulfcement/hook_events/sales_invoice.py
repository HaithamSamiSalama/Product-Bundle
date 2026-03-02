import json

import frappe
from frappe import _, msgprint, throw
from frappe.utils import cint
from erpnext.accounts.doctype.sales_invoice.sales_invoice import SalesInvoice
from erpnext.stock.doctype.packed_item.packed_item import make_packing_list

class OverrideSalesInvoice(SalesInvoice):
	def update_packing_list(self):
		if cint(self.update_stock) == 1:
			if not self.packed_items:
				make_packing_list(self)
		else:
			self.set('packed_items', [])

	@frappe.whitelist()
	def update_pack_item(self):
		if self:
			make_packing_list(self)
			self.save(ignore_permissions=True)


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
					sales_order = i.get('sales_order')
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
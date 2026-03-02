frappe.ui.form.on("Sales Order", {
	amount_paid: function (frm) {
		if(frm.doc.amount_paid > 0) {
			frm.doc.apply_discount_on = "Net Total";
			frm.doc.net_total = frm.doc.amount_paid*100/105;
			frm.doc.discount_amount = frm.doc.total - frm.doc.net_total;
			frm.doc.additional_discount_percentage = (frm.doc.discount_amount / frm.doc.total) * 100;
		}
		if(frm.doc.amount_paid === 0 || frm.doc.amount_paid === "") {
			frm.doc.apply_discount_on = "";
			frm.doc.discount_amount = 0;
			frm.doc.additional_discount_percentage = 0;
		}
	},
	validate: function (frm) {
		if(frm.doc.amount_paid > 0) {
			frm.doc.apply_discount_on = "Net Total";
			frm.doc.net_total = frm.doc.amount_paid*100/105;
			frm.doc.discount_amount = frm.doc.total - frm.doc.net_total;
			frm.doc.additional_discount_percentage = (frm.doc.discount_amount / frm.doc.total) * 100;
		}
		if(frm.doc.amount_paid === 0 || frm.doc.amount_paid === "") {
			frm.doc.apply_discount_on = "";
			frm.doc.discount_amount = 0;
			frm.doc.additional_discount_percentage = 0;
		}
	},
});
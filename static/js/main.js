/* Digital Procurement Ecosystem - Client Interactivity */

document.addEventListener('DOMContentLoaded', () => {
  // 1. AJAX Compare Toggle Buttons
  document.querySelectorAll('.js-compare-add').forEach((btn) => {
    btn.addEventListener('click', async (event) => {
      event.preventDefault();
      const url = btn.getAttribute('href');
      if (!url) return;

      try {
        const resp = await fetch(url, {
          headers: { 'X-Requested-With': 'XMLHttpRequest' },
        });
        const data = await resp.json();
        const badge = document.getElementById('nav-compare-count');
        if (badge && typeof data.count === 'number') {
          badge.textContent = data.count;
          badge.classList.toggle('d-none', data.count === 0);
        }
        if (data.ok) {
          btn.classList.remove('btn-outline-secondary');
          btn.classList.add('btn-success');
          btn.innerHTML = '<i class="bi bi-check2-circle me-1"></i>In Compare';
        } else if (data.message) {
          alert(data.message);
        }
      } catch (err) {
        window.location.href = url;
      }
    });
  });

  // 1b. AJAX Add-to-Quote Basket Buttons
  document.querySelectorAll('.js-quote-add').forEach((btn) => {
    btn.addEventListener('click', async (event) => {
      event.preventDefault();
      const url = btn.getAttribute('href');
      if (!url) return;

      try {
        const resp = await fetch(url, {
          headers: { 'X-Requested-With': 'XMLHttpRequest' },
        });
        const data = await resp.json();
        const badge = document.getElementById('nav-quote-count');
        if (badge && typeof data.count === 'number') {
          badge.textContent = data.count;
          badge.classList.toggle('d-none', data.count === 0);
        }
        const listCount = document.getElementById('list-quote-count');
        if (listCount && typeof data.count === 'number') {
          listCount.textContent = data.count;
        }
        if (data.ok) {
          btn.classList.remove('btn-outline-success');
          btn.classList.add('btn-success');
          btn.innerHTML = '<i class="bi bi-check2-circle me-1"></i>In Quote';
        } else if (data.message) {
          alert(data.message);
        }
      } catch (err) {
        window.location.href = url;
      }
    });
  });

  // 2. Live Quotation Total Calculator on Supplier Quotation Form
  const quoteForm = document.getElementById('quotation-form');
  if (quoteForm) {
    const recalculateQuoteTotals = () => {
      let subtotal = 0;
      quoteForm.querySelectorAll('.quote-item-row').forEach((row) => {
        const qtyInput = row.querySelector('.qty-input');
        const priceInput = row.querySelector('.price-input');
        const lineTotalEl = row.querySelector('.line-total-display');
        const qty = parseFloat(qtyInput ? qtyInput.value : 0) || 0;
        const unitPrice = parseFloat(priceInput ? priceInput.value : 0) || 0;
        const lineTotal = qty * unitPrice;
        subtotal += lineTotal;
        if (lineTotalEl) {
          lineTotalEl.textContent = lineTotal.toLocaleString(undefined, {
            minimumFractionDigits: 2,
            maximumFractionDigits: 2,
          });
        }
      });

      const deliveryInput = quoteForm.querySelector('[name="delivery_cost"]');
      const taxInput = quoteForm.querySelector('[name="tax_amount"]');
      const delivery = parseFloat(deliveryInput ? deliveryInput.value : 0) || 0;
      const tax = parseFloat(taxInput ? taxInput.value : 0) || 0;
      const grandTotal = subtotal + delivery + tax;

      const subtotalEl = document.getElementById('quote-subtotal-display');
      const totalEl = document.getElementById('quote-total-display');
      if (subtotalEl) {
        subtotalEl.textContent = subtotal.toLocaleString(undefined, {
          minimumFractionDigits: 2,
          maximumFractionDigits: 2,
        });
      }
      if (totalEl) {
        totalEl.textContent = grandTotal.toLocaleString(undefined, {
          minimumFractionDigits: 2,
          maximumFractionDigits: 2,
        });
      }
    };

    quoteForm.addEventListener('input', recalculateQuoteTotals);
    recalculateQuoteTotals();
  }

  // 3. Submit Loading Indicators on forms marked .js-loading-form
  document.querySelectorAll('form.js-loading-form').forEach((form) => {
    form.addEventListener('submit', () => {
      const submitBtn = form.querySelector('button[type="submit"]');
      if (submitBtn) {
        submitBtn.disabled = true;
        const originalText = submitBtn.innerHTML;
        submitBtn.dataset.originalText = originalText;
        submitBtn.innerHTML =
          '<span class="spinner-border spinner-border-sm me-2" role="status" aria-hidden="true"></span>Processing...';
      }
    });
  });
});

(() => {
  const params = new URLSearchParams(location.search);
  const restaurant = params.get('restaurant') || 'servex-demo';
  const initialTable = (params.get('table') || 'T01').trim().slice(0, 16) || 'T01';
  const state = { items: [], categories: [], category: 'All', diet: 'all', search: '', cart: {}, lastOrder: null, taxRate: 0 };
  const $ = (id) => document.getElementById(id);
  const cartStorageKey = `servex-cart:${restaurant}:${initialTable}`;
  const rupees = (value) => new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 2 }).format(value);
  const esc = (value) => String(value ?? '').replace(/[&<>"']/g, (ch) => ({ '&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;' }[ch]));
  let toastTimer;
  function toast(message) { const node = $('toast'); node.textContent = message; node.classList.add('show'); clearTimeout(toastTimer); toastTimer = setTimeout(() => node.classList.remove('show'), 2400); }
  function loadCart() { try { state.cart = JSON.parse(localStorage.getItem(cartStorageKey) || '{}') || {}; } catch { state.cart = {}; } }
  function saveCart() { localStorage.setItem(cartStorageKey, JSON.stringify(state.cart)); }
  function cartCount() { return Object.values(state.cart).reduce((sum, qty) => sum + qty, 0); }
  function cartSubtotal() { return state.items.reduce((sum, item) => sum + item.price * (state.cart[item.id] || 0), 0); }
  function cartTax() { return Math.round(cartSubtotal() * 100 * state.taxRate) / 100; }
  function cartTotal() { return cartSubtotal() + cartTax(); }
  function filteredItems() {
    const search = state.search.trim().toLowerCase();
    return state.items.filter((item) => (state.category === 'All' || item.category === state.category)
      && (state.diet === 'all' || (state.diet === 'veg' ? item.is_veg : !item.is_veg))
      && (!search || `${item.name} ${item.description} ${item.category}`.toLowerCase().includes(search)));
  }
  function renderCategories() {
    $('category-row').innerHTML = ['All', ...state.categories].map((category) => `<button class="category-chip ${state.category === category ? 'active' : ''}" data-category="${esc(category)}">${category === 'All' ? 'Everything' : esc(category)}</button>`).join('');
  }
  function renderMenu() {
    const items = filteredItems();
    $('menu-count').textContent = `${items.length} ${items.length === 1 ? 'ITEM' : 'ITEMS'}`;
    $('menu-grid').innerHTML = items.length ? items.map((item) => {
      const qty = state.cart[item.id] || 0;
      return `<article class="menu-card"><div class="menu-card-top"><div class="food-emoji">${esc(item.emoji)}</div><span class="food-tag ${item.is_veg ? 'veg' : 'nonveg'}">${item.is_veg ? '● VEG' : '● NON-VEG'}${item.is_spicy ? ' · SPICY' : ''}</span></div><h3>${esc(item.name)}</h3><p>${esc(item.description)}</p><div class="menu-card-bottom"><strong class="food-price">${rupees(item.price)}</strong><button class="add-button ${qty ? 'added' : ''}" data-add="${esc(item.id)}">${qty ? `ADDED · ${qty}` : '+ ADD'}</button></div></article>`;
    }).join('') : '<div class="empty-results">No dishes match that search. Try another name or category.</div>';
  }
  function renderCart() {
    const entries = state.items.filter((item) => state.cart[item.id]);
    const count = cartCount();
    $('cart-count').textContent = count;
    $('cart-empty').hidden = entries.length > 0;
    $('cart-bottom').hidden = entries.length === 0;
    $('cart-lines').innerHTML = entries.map((item) => `<div class="cart-line"><div><div class="cart-line-name">${esc(item.name)}</div><div class="cart-line-price">${rupees(item.price * state.cart[item.id])}</div></div><div class="qty-control"><button data-qty="${esc(item.id)}" data-delta="-1" aria-label="Remove one ${esc(item.name)}">−</button><b>${state.cart[item.id]}</b><button data-qty="${esc(item.id)}" data-delta="1" aria-label="Add one ${esc(item.name)}">+</button></div></div>`).join('');
    $('cart-subtotal').textContent = rupees(cartSubtotal());
    $('cart-tax-note').textContent = rupees(cartTax());
    $('cart-total').textContent = rupees(cartTotal());
    $('modal-total').textContent = rupees(cartTotal());
  }
  function render() { renderCategories(); renderMenu(); renderCart(); }
  async function loadMenu() {
    const response = await fetch(`/api/v1/menu?restaurant=${encodeURIComponent(restaurant)}`);
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || 'Could not load this restaurant menu.');
    state.items = data.items; state.categories = data.categories; state.taxRate = Number(data.tax_rate || 0);
    $('venue-name').textContent = data.restaurant.name;
    $('table-label').textContent = initialTable;
    $('customer-table').value = initialTable;
    render();
  }
  function addItem(id, delta) {
    const current = state.cart[id] || 0;
    const next = Math.max(0, Math.min(20, current + delta));
    if (next === 0) delete state.cart[id]; else state.cart[id] = next;
    saveCart(); renderMenu(); renderCart();
  }
  function openModal(id) { $(id).hidden = false; document.body.style.overflow = 'hidden'; }
  function closeModal(id) { $(id).hidden = true; if ($('checkout-modal').hidden && $('tracking-modal').hidden) document.body.style.overflow = ''; }
  $('menu-grid').addEventListener('click', (event) => { const button = event.target.closest('[data-add]'); if (!button) return; addItem(button.dataset.add, 1); });
  $('category-row').addEventListener('click', (event) => { const button = event.target.closest('[data-category]'); if (!button) return; state.category = button.dataset.category; render(); });
  document.querySelector('.diet-filters').addEventListener('click', (event) => { const button = event.target.closest('[data-diet]'); if (!button) return; state.diet = button.dataset.diet; document.querySelectorAll('.diet-chip').forEach((chip) => chip.classList.toggle('active', chip === button)); renderMenu(); });
  $('search-input').addEventListener('input', (event) => { state.search = event.target.value; renderMenu(); });
  $('cart-lines').addEventListener('click', (event) => { const button = event.target.closest('[data-qty]'); if (!button) return; addItem(button.dataset.qty, Number(button.dataset.delta)); });
  $('checkout-open').addEventListener('click', () => { if (!cartCount()) return; openModal('checkout-modal'); $('customer-name').focus(); });
  document.querySelectorAll('[data-close]').forEach((button) => button.addEventListener('click', () => closeModal(button.dataset.close)));
  document.querySelectorAll('.modal-backdrop').forEach((backdrop) => backdrop.addEventListener('click', (event) => { if (event.target === backdrop) closeModal(backdrop.id); }));
  $('checkout-form').addEventListener('submit', async (event) => {
    event.preventDefault();
    const button = $('place-order-button'); button.disabled = true; button.textContent = 'Sending order…';
    const payload = { restaurant, customer_name: $('customer-name').value.trim(), table_number: $('customer-table').value.trim(), notes: $('customer-notes').value.trim(), items: Object.entries(state.cart).map(([item_id, quantity]) => ({ item_id, quantity })) };
    try {
      const idem = (crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random().toString(16).slice(2)}`);
      const response = await fetch('/api/v1/orders', { method: 'POST', headers: { 'Content-Type': 'application/json', 'Idempotency-Key': idem }, body: JSON.stringify(payload) });
      const data = await response.json(); if (!response.ok) throw new Error(data.detail || 'Could not place your order.');
      state.lastOrder = data; state.cart = {}; saveCart(); renderCart(); renderMenu(); closeModal('checkout-modal');
      $('tracking-id').textContent = data.id; updateTracking(data); openModal('tracking-modal');
      $('checkout-form').reset(); $('customer-table').value = initialTable;
    } catch (error) { toast(error.message || 'Something went wrong. Please try again.'); }
    finally { button.disabled = false; button.innerHTML = 'Place order <span>↗</span>'; }
  });
  function updateTracking(order) {
    const labels = { placed: ['Order placed', 'The restaurant will confirm your order shortly.'], accepted: ['Order accepted', 'The restaurant has accepted your order.'], preparing: ['Being prepared', 'The kitchen is preparing your food.'], ready: ['Ready to serve', 'Your order is ready. Please check with the staff.'], served: ['Served', 'Enjoy your meal.'], cancelled: ['Order cancelled', 'Please speak with the restaurant team.'] };
    const status = labels[order.status] || labels.placed; $('tracking-status-label').textContent = status[0]; $('tracking-status-copy').textContent = status[1];
  }
  $('copy-order-id').addEventListener('click', async () => { try { await navigator.clipboard.writeText($('tracking-id').textContent); toast('Order reference copied.'); } catch { toast('Select and copy the order reference.'); } });
  // Refresh the latest status while the confirmation card is open.
  setInterval(async () => {
    if (!state.lastOrder || $('tracking-modal').hidden) return;
    try {
      const response = await fetch(`/api/v1/orders/${encodeURIComponent(state.lastOrder.id)}`);
      if (!response.ok) return;
      state.lastOrder = await response.json(); updateTracking(state.lastOrder);
    } catch { /* A temporary connection issue should not interrupt ordering. */ }
  }, 10000);
  loadCart();
  loadMenu().catch((error) => { $('menu-grid').innerHTML = `<div class="empty-results">${esc(error.message)} Please check the restaurant link and refresh.</div>`; });
})();

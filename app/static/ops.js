(() => {
  'use strict';

  // --------------------------------------------------
  // SERVEX OPERATIONS CONSOLE
  // --------------------------------------------------

  const $ = (id) => document.getElementById(id);

  const isKitchen =
    location.pathname.replace(/\/$/, '') === '/kitchen';

  const storageKey = 'servex-dashboard-key';

  const rupees = (value) =>
    new Intl.NumberFormat('en-IN', {
      style: 'currency',
      currency: 'INR',
      maximumFractionDigits: 2
    }).format(Number(value) || 0);

  const esc = (value) =>
    String(value ?? '').replace(/[&<>"']/g, (ch) => ({
      '&': '&amp;',
      '<': '&lt;',
      '>': '&gt;',
      '"': '&quot;',
      "'": '&#39;'
    }[ch]));

  let key = localStorage.getItem(storageKey) || '';
  let allOrders = [];
  let toastTimer;

  // --------------------------------------------------
  // NOTIFICATIONS
  // --------------------------------------------------

  function toast(message) {
    const node = $('toast');

    if (!node) {
      console.log('[ServeX]', message);
      return;
    }

    node.textContent = message;
    node.classList.add('show');

    clearTimeout(toastTimer);

    toastTimer = setTimeout(() => {
      node.classList.remove('show');
    }, 2600);
  }

  // --------------------------------------------------
  // API CONFIGURATION
  // --------------------------------------------------

  function headers() {
    return {
      'X-ServeX-Admin-Key': key
    };
  }

  async function api(path, options = {}) {
    const response = await fetch(path, {
      ...options,
      headers: {
        ...headers(),
        ...(options.headers || {})
      }
    });

    const data = await response.json().catch(() => ({}));

    if (!response.ok) {
      throw new Error(
        data.detail || `Request failed (${response.status}).`
      );
    }

    return data;
  }

  // --------------------------------------------------
  // HELPERS
  // --------------------------------------------------

  function shortId(id) {
    return String(id || '').slice(0, 8).toUpperCase();
  }

  function timeLabel(value) {
    const date = new Date(value);

    if (Number.isNaN(date.getTime())) {
      return '';
    }

    return date.toLocaleTimeString('en-IN', {
      hour: '2-digit',
      minute: '2-digit'
    });
  }

  function nextActions(status) {
    return {
      placed: ['accepted', 'cancelled'],
      accepted: ['preparing', 'cancelled'],
      preparing: ['ready', 'cancelled'],
      ready: ['served'],
      served: [],
      cancelled: []
    }[status] || [];
  }

  // --------------------------------------------------
  // DASHBOARD ORDER RENDERING
  // --------------------------------------------------

  function renderOrders() {
    const body = $('orders-body');

    if (!body) {
      console.error(
        '[ServeX] Missing HTML element: orders-body'
      );
      return;
    }

    const filter = $('order-filter')?.value || 'all';

    const orders = filter === 'all'
      ? allOrders
      : allOrders.filter(
          (order) => order.status === filter
        );

    body.innerHTML = orders.length
      ? orders.map((order) => {
          const items = (order.items || [])
            .map((item) =>
              `${item.quantity}× ${esc(item.name)}`
            )
            .join(', ');

          const actions = nextActions(order.status);

          return `
            <tr>
              <td>
                <span class="order-id">
                  #${shortId(order.id)}
                </span>

                <span class="order-sub">
                  ${timeLabel(order.created_at)}
                  · ${esc(order.table_number)}
                </span>
              </td>

              <td>
                ${esc(order.table_number)}

                <span class="order-sub">
                  ${esc(order.customer_name)}
                </span>
              </td>

              <td class="order-items-cell">
                ${items}
              </td>

              <td>
                <b>${rupees(order.total)}</b>
              </td>

              <td>
                <span class="status-badge ${esc(order.status)}">
                  ${esc(order.status)}
                </span>
              </td>

              <td>
                ${
                  actions.length
                    ? `
                      <select
                        class="action-select"
                        data-status-order="${esc(order.id)}"
                      >
                        <option value="">Update…</option>

                        ${actions.map((status) => `
                          <option value="${status}">
                            ${status[0].toUpperCase() + status.slice(1)}
                          </option>
                        `).join('')}
                      </select>
                    `
                    : '<span class="order-sub">—</span>'
                }
              </td>
            </tr>
          `;
        }).join('')
      : `
        <tr>
          <td colspan="6" class="table-empty">
            No orders in this view yet.
          </td>
        </tr>
      `;
  }

  // --------------------------------------------------
  // DASHBOARD METRICS
  // --------------------------------------------------

  async function updateMetrics() {
    const data = await api('/api/v1/admin/summary');

    if ($('metric-orders')) {
      $('metric-orders').textContent = data.today_orders ?? 0;
    }

    if ($('metric-sales')) {
      $('metric-sales').textContent =
        rupees(data.today_revenue);
    }

    if ($('metric-kitchen')) {
      const counts = data.status_counts || {};

      $('metric-kitchen').textContent =
        (counts.accepted || 0) +
        (counts.preparing || 0);
    }

    if ($('metric-menu')) {
      $('metric-menu').textContent =
        data.available_menu_items ?? 0;
    }
  }

  // --------------------------------------------------
  // KITCHEN DISPLAY
  // --------------------------------------------------

  function renderKitchen() {
    const grid = $('kitchen-grid');

    if (!grid) {
      console.error(
        '[ServeX] Missing HTML element: kitchen-grid'
      );
      return;
    }

    const active = allOrders.filter((order) =>
      ['placed', 'accepted', 'preparing', 'ready']
        .includes(order.status)
    );

    const count = $('queue-count');

    if (count) {
      count.textContent = active.length;
    }

    grid.innerHTML = active.length
      ? active.map((order) => {
          const next = nextActions(order.status)
            .filter((status) => status !== 'cancelled');

          const primary = next[0];

          return `
            <article class="ticket-card">

              <div class="ticket-top">
                <div>
                  <div class="ticket-table">
                    ${esc(order.table_number)}
                  </div>

                  <div class="ticket-guest">
                    ${esc(order.customer_name)}
                    · #${shortId(order.id)}
                  </div>
                </div>

                <div class="ticket-time">
                  ${timeLabel(order.created_at)}
                  <br>

                  <span class="status-badge ${esc(order.status)}">
                    ${esc(order.status)}
                  </span>
                </div>
              </div>

              <div class="ticket-items">
                ${(order.items || []).map((item) => `
                  <div class="ticket-item">
                    <span>
                      ${item.quantity} × ${esc(item.name)}
                    </span>

                    <span>
                      ${rupees(item.line_total)}
                    </span>
                  </div>
                `).join('')}
              </div>

              ${
                order.notes
                  ? `
                    <div class="ticket-note">
                      NOTE · ${esc(order.notes)}
                    </div>
                  `
                  : ''
              }

              <div class="ticket-actions">

                <button
                  data-ticket-action="${esc(order.id)}"
                  data-next="${primary || ''}"
                  ${primary ? '' : 'disabled'}
                >
                  ${
                    primary === 'accepted'
                      ? 'Accept ticket'
                      : primary === 'preparing'
                      ? 'Start preparing'
                      : primary === 'ready'
                      ? 'Mark ready'
                      : primary === 'served'
                      ? 'Mark served'
                      : 'No next step'
                  }
                </button>

                ${
                  order.status === 'placed'
                    ? `
                      <button
                        data-ticket-action="${esc(order.id)}"
                        data-next="cancelled"
                      >
                        Cancel
                      </button>
                    `
                    : ''
                }

              </div>
            </article>
          `;
        }).join('')
      : `
        <div class="kitchen-empty">
          <strong>All caught up.</strong>
          No active kitchen tickets right now.
        </div>
      `;
  }

  // --------------------------------------------------
  // LOAD ORDERS
  // --------------------------------------------------

  async function loadOrders() {
    const data = await api(
      '/api/v1/admin/orders?limit=100'
    );

    allOrders = Array.isArray(data.orders)
      ? data.orders
      : [];

    // Kitchen and dashboard use different HTML elements.

    if (isKitchen) {
      renderKitchen();
    } else {
      renderOrders();
    }
  }

  // --------------------------------------------------
  // LOAD DASHBOARD / KITCHEN
  // --------------------------------------------------

  async function loadDashboard() {
    if (!key) {
      toast(
        'Enter the dashboard key to load protected restaurant data.'
      );
      return;
    }

    try {
      if (!isKitchen) {
        await updateMetrics();
      }

      await loadOrders();

    } catch (error) {
      console.error('[ServeX] Loading error:', error);
      toast(error.message);
    }
  }

  // --------------------------------------------------
  // UPDATE ORDER STATUS
  // --------------------------------------------------

  async function changeStatus(orderId, status) {
    if (!orderId || !status) {
      return;
    }

    try {
      await api(
        `/api/v1/admin/orders/${encodeURIComponent(orderId)}/status`,
        {
          method: 'PATCH',

          headers: {
            'Content-Type': 'application/json'
          },

          body: JSON.stringify({ status })
        }
      );

      toast(`Order moved to ${status}.`);

      await loadDashboard();

    } catch (error) {
      console.error('[ServeX] Status update error:', error);
      toast(error.message);
    }
  }

  // --------------------------------------------------
  // INITIALISE ACCESS KEY
  // --------------------------------------------------

  const adminKeyInput = $('admin-key');
  const saveKeyButton = $('save-key');

  if (adminKeyInput) {
    adminKeyInput.value = key;
  }

  if (saveKeyButton) {
    saveKeyButton.addEventListener('click', () => {
      key = adminKeyInput?.value.trim() || '';

      localStorage.setItem(storageKey, key);

      loadDashboard();
    });
  }

  // --------------------------------------------------
  // REFRESH BUTTON
  // --------------------------------------------------

  const refreshButton = $('refresh-dashboard');

  if (refreshButton) {
    refreshButton.addEventListener(
      'click',
      loadDashboard
    );
  }

  // --------------------------------------------------
  // DASHBOARD FILTER
  // --------------------------------------------------

  const orderFilter = $('order-filter');

  if (orderFilter) {
    orderFilter.addEventListener(
      'change',
      renderOrders
    );
  }

  // --------------------------------------------------
  // DASHBOARD STATUS SELECTOR
  // --------------------------------------------------

  const ordersBody = $('orders-body');

  if (ordersBody) {
    ordersBody.addEventListener('change', (event) => {
      const select = event.target.closest(
        '[data-status-order]'
      );

      if (!select || !select.value) {
        return;
      }

      changeStatus(
        select.dataset.statusOrder,
        select.value
      );
    });
  }

  // --------------------------------------------------
  // KITCHEN TICKET BUTTONS
  // --------------------------------------------------

  const kitchenGrid = $('kitchen-grid');

  if (kitchenGrid) {
    kitchenGrid.addEventListener('click', (event) => {
      const button = event.target.closest(
        '[data-ticket-action]'
      );

      if (!button || !button.dataset.next) {
        return;
      }

      changeStatus(
        button.dataset.ticketAction,
        button.dataset.next
      );
    });
  }

  // --------------------------------------------------
  // INITIAL LOAD
  // --------------------------------------------------

  if (key) {
    loadDashboard();

  } else if (isKitchen) {
    const grid = $('kitchen-grid');

    if (grid) {
      grid.innerHTML = `
        <div class="kitchen-empty">
          <strong>Staff access required.</strong>
          Enter the dashboard key below to load kitchen tickets.
        </div>
      `;
    }
  }

  // --------------------------------------------------
  // KITCHEN AUTO REFRESH
  // --------------------------------------------------

  if (isKitchen) {
    setInterval(() => {
      if (key) {
        loadDashboard();
      }
    }, 12000);
  }

})();
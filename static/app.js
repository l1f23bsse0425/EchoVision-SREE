// EchoVision Version 1.0 Frontend Logic
let authToken = localStorage.getItem("ev_token") || "";
let currentUser = null;
let selectedCategory = "All";
let currentCart = { items: [], total: 0, item_count: 0 };
let activeModalProduct = null;

function announce(msg, shouldSpeak = false) {
  const banner = document.getElementById("live-banner");
  if (banner) banner.textContent = msg;
  if (shouldSpeak) speak(msg);
}

function speak(text) {
  if (!("speechSynthesis" in window)) return;
  window.speechSynthesis.cancel();
  const utter = new SpeechSynthesisUtterance(text);
  utter.rate = 0.95;
  window.speechSynthesis.speak(utter);
}

function stopSpeech() {
  if ("speechSynthesis" in window) window.speechSynthesis.cancel();
}

async function api(url, opts = {}) {
  const headers = Object.assign({ "Content-Type": "application/json" }, opts.headers || {});
  if (authToken) headers["Authorization"] = `Bearer ${authToken}`;
  const res = await fetch(url, Object.assign({}, opts, { headers }));
  const data = await res.json().catch(() => ({}));
  return { ok: res.ok, status: res.status, data };
}

function switchView(name) {
  document.querySelectorAll(".view").forEach(v => v.classList.remove("active"));
  document.querySelectorAll(".nav-btn").forEach(b => b.classList.toggle("active", b.dataset.view === name));
  const target = document.getElementById(`view-${name}`);
  if (target) target.classList.add("active");
  if (name === "cart") loadCart();
  if (name === "orders") loadOrders();
  if (name === "companion") loadCompanion();
}

async function refreshSession() {
  if (!authToken) {
    currentUser = null;
    updateAuthUI();
    return;
  }
  const res = await api("/api/me");
  currentUser = res.ok ? res.data.user : null;
  if (!currentUser) {
    authToken = "";
    localStorage.removeItem("ev_token");
  }
  updateAuthUI();
  if (currentUser) loadCart();
}

function updateAuthUI() {
  const navBtn = document.getElementById("nav-auth-btn");
  const loggedIn = document.getElementById("auth-logged-in");
  const forms = document.getElementById("auth-forms");
  if (currentUser) {
    navBtn.textContent = currentUser.name.split(" ")[0];
    document.getElementById("user-greeting").textContent = `Logged in as ${currentUser.name} (${currentUser.email})`;
    loggedIn.classList.remove("hidden");
    forms.classList.add("hidden");
  } else {
    navBtn.textContent = "Login / Register";
    loggedIn.classList.add("hidden");
    forms.classList.remove("hidden");
    document.getElementById("nav-cart-count").textContent = "0";
  }
}

async function loadCategories() {
  const res = await api("/api/categories");
  if (!res.ok) return;
  const wrap = document.getElementById("category-tabs");
  const cats = ["All", ...res.data.categories];
  wrap.innerHTML = cats.map(c =>
    `<button type="button" class="cat-btn ${c === selectedCategory ? "active" : ""}" data-cat="${c}">${c}</button>`
  ).join("");
  wrap.querySelectorAll(".cat-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      selectedCategory = btn.dataset.cat;
      loadCategories();
      loadProducts(document.getElementById("search-input").value.trim());
    });
  });
}

async function loadProducts(query = "") {
  const aiPanel = document.getElementById("ai-search-panel");
  const useAI = document.getElementById("ai-search-toggle")?.checked;

  if (query && useAI) {
    const res = await api("/api/search/ai", {
      method: "POST",
      body: JSON.stringify({ query }),
    });
    if (!res.ok) return;
    const d = res.data;
    const badgeMap = {
      "gemini-api": `Live Gemini API (${d.model || "gemini"})`,
      "local-nlp-fallback": "AI Fallback Mode (Local NLP)",
      "keyword-fallback": "Keyword Backup Mode",
    };
    document.getElementById("ai-mode-badge").textContent = badgeMap[d.mode] || "AI Search";
    document.getElementById("ai-latency").textContent = `Response time: ${d.latency_ms} ms`;
    document.getElementById("ai-summary-text").textContent = d.summary || "";
    const f = d.filters || {};
    const fParts = [];
    if (f.category) fParts.push(`Category: ${f.category}`);
    if (f.color) fParts.push(`Color: ${f.color}`);
    if (f.max_price != null) fParts.push(`Max price: Rs. ${f.max_price.toLocaleString()}`);
    if (f.min_price != null) fParts.push(`Min price: Rs. ${f.min_price.toLocaleString()}`);
    if (f.sort === "price_asc") fParts.push("Sort: Lowest price first");
    document.getElementById("ai-filters-text").textContent =
      fParts.length ? `Detected intent: ${fParts.join(" • ")}` : (d.warning || "Processed via EchoVision AI search service.");
    aiPanel.classList.remove("hidden");
    renderProducts(d.products, query);
    announce(d.summary, true);
    return;
  }

  aiPanel.classList.add("hidden");
  const params = new URLSearchParams();
  if (selectedCategory !== "All") params.set("category", selectedCategory);
  if (query) params.set("q", query);
  const res = await api(`/api/products?${params.toString()}`);
  if (!res.ok) return;
  renderProducts(res.data.products, query);
}

function renderProducts(products, query = "") {
  const grid = document.getElementById("product-grid");
  if (!products.length) {
    grid.innerHTML = `<div class="card"><p>No matching products found${query ? ` for "${query}"` : ""}.</p></div>`;
    announce(`No products found${query ? ` for ${query}` : ""}.`, false);
    return;
  }
  grid.innerHTML = products.map(p => `
    <article class="product-card" aria-label="${p.name}, ${p.price} rupees">
      <div>
        <p class="badge-cat">${p.category} &bull; ${p.color}</p>
        <h3>${p.name}</h3>
        <p class="price">Rs. ${p.price.toLocaleString()}</p>
        <p class="muted">Rating: ${p.rating} / 5</p>
      </div>
      <div class="card-actions">
        <button type="button" class="btn-outline" onclick="openProduct(${p.id})">Details</button>
        <button type="button" class="btn-outline" onclick="listenProduct(${p.id})">Listen</button>
        <button type="button" class="btn-primary" onclick="addToCart(${p.id})">Add to Cart</button>
      </div>
    </article>
  `).join("");
}

async function openProduct(id) {
  const res = await api(`/api/products/${id}`);
  if (!res.ok) return;
  const p = res.data.product;
  activeModalProduct = p;
  document.getElementById("modal-category").textContent = `${p.category} • ${p.color}`;
  document.getElementById("modal-title").textContent = p.name;
  document.getElementById("modal-price").textContent = `Rs. ${p.price.toLocaleString()}`;
  document.getElementById("modal-meta").textContent = `Customer rating: ${p.rating} out of 5`;
  document.getElementById("modal-description").textContent = p.description;
  document.getElementById("product-modal").classList.remove("hidden");
}

async function listenProduct(id) {
  const res = await api(`/api/products/${id}`);
  if (!res.ok) return;
  const p = res.data.product;
  announce(`${p.name}. Price ${p.price} rupees. ${p.description}`, true);
}

async function addToCart(productId) {
  if (!currentUser) {
    announce("Please log in first to add items to your cart.", true);
    switchView("auth");
    return;
  }
  const res = await api("/api/cart/add", {
    method: "POST",
    body: JSON.stringify({ product_id: productId, quantity: 1 }),
  });
  if (res.ok) {
    currentCart = res.data.cart;
    document.getElementById("nav-cart-count").textContent = currentCart.item_count;
    announce(res.data.message, true);
  } else {
    announce(res.data.error || "Could not add item.", true);
  }
}

async function loadCart() {
  const wrap = document.getElementById("cart-content");
  const chkBox = document.getElementById("checkout-box");
  if (!currentUser) {
    wrap.innerHTML = `<div class="card"><p>Please log in to view your shopping cart.</p></div>`;
    chkBox.classList.add("hidden");
    return;
  }
  const res = await api("/api/cart");
  if (!res.ok) return;
  currentCart = res.data;
  document.getElementById("nav-cart-count").textContent = currentCart.item_count;
  if (!currentCart.items.length) {
    wrap.innerHTML = `<div class="card"><p>Your shopping cart is empty. Browse products to add items.</p></div>`;
    chkBox.classList.add("hidden");
    return;
  }
  wrap.innerHTML = `
    <div class="card">
      <table class="cart-table">
        <thead><tr><th>Product</th><th>Price</th><th>Qty</th><th>Subtotal</th><th>Actions</th></tr></thead>
        <tbody>
          ${currentCart.items.map(i => `
            <tr>
              <td><strong>${i.name}</strong></td>
              <td>Rs. ${i.price.toLocaleString()}</td>
              <td>${i.quantity}</td>
              <td>Rs. ${i.subtotal.toLocaleString()}</td>
              <td>
                <button type="button" class="btn-outline" onclick="changeQty(${i.product_id}, ${i.quantity - 1})">-</button>
                <button type="button" class="btn-outline" onclick="changeQty(${i.product_id}, ${i.quantity + 1})">+</button>
                <button type="button" class="btn-danger" onclick="changeQty(${i.product_id}, 0)">Remove</button>
              </td>
            </tr>
          `).join("")}
        </tbody>
      </table>
      <p class="summary-line">Cart Total: Rs. ${currentCart.total.toLocaleString()} (${currentCart.item_count} item(s))</p>
    </div>
  `;
  document.getElementById("chk-summary").textContent =
    `Order summary: ${currentCart.item_count} item(s), total Rs. ${currentCart.total.toLocaleString()}.`;
  chkBox.classList.remove("hidden");
}

async function changeQty(productId, qty) {
  const res = await api("/api/cart/update", {
    method: "POST",
    body: JSON.stringify({ product_id: productId, quantity: qty }),
  });
  if (res.ok) {
    announce(res.data.message, true);
    loadCart();
  }
}

async function loadOrders() {
  const wrap = document.getElementById("orders-list");
  if (!currentUser) {
    wrap.innerHTML = `<div class="card"><p>Log in to see your past orders, or enter any order number above.</p></div>`;
    return;
  }
  const res = await api("/api/orders");
  if (!res.ok) return;
  if (!res.data.orders.length) {
    wrap.innerHTML = `<div class="card"><p>You have not placed any orders yet.</p></div>`;
    return;
  }
  wrap.innerHTML = res.data.orders.map(o => `
    <div class="card">
      <h3>Order ${o.order_number} &mdash; ${o.status}</h3>
      <p class="muted">Delivered to: ${o.delivery_name}, ${o.address} &bull; Total: Rs. ${o.total_amount.toLocaleString()}</p>
      <ul>${o.items.map(it => `<li>${it.product_name} × ${it.quantity} (Rs. ${it.price})</li>`).join("")}</ul>
    </div>
  `).join("");
}

async function loadCompanion() {
  const wrap = document.getElementById("companion-list");
  if (!currentUser) {
    wrap.innerHTML = `<div class="card"><p>Please log in to invite or approve a trusted companion.</p></div>`;
    return;
  }
  const res = await api("/api/companion");
  if (!res.ok) return;
  if (!res.data.sessions.length) {
    wrap.innerHTML = `<div class="card"><p>No companion invites yet.</p></div>`;
    return;
  }
  wrap.innerHTML = res.data.sessions.map(s => `
    <div class="card">
      <h3>${s.companion_name} (${s.companion_email})</h3>
      <p>Status: <strong>${s.status}</strong></p>
      <div class="row-actions">
        ${s.status === "Pending" ? `<button type="button" class="btn-success" onclick="updateCompanion(${s.id}, 'Approved')">Approve</button>` : ""}
        ${s.status !== "Ended" ? `<button type="button" class="btn-danger" onclick="updateCompanion(${s.id}, 'Ended')">End Session</button>` : ""}
      </div>
    </div>
  `).join("");
}

async function updateCompanion(id, status) {
  const res = await api("/api/companion/status", {
    method: "POST",
    body: JSON.stringify({ session_id: id, status }),
  });
  if (res.ok) {
    announce(res.data.message, true);
    loadCompanion();
  }
}

document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll(".nav-btn").forEach(btn => {
    btn.addEventListener("click", () => switchView(btn.dataset.view));
  });

  document.getElementById("toggle-contrast").addEventListener("click", () => {
    document.body.classList.toggle("high-contrast");
  });
  document.getElementById("toggle-font").addEventListener("click", () => {
    document.body.classList.toggle("large-font");
  });
  document.getElementById("stop-global-speech").addEventListener("click", stopSpeech);

  document.getElementById("search-form").addEventListener("submit", e => {
    e.preventDefault();
    loadProducts(document.getElementById("search-input").value.trim());
  });
  document.getElementById("clear-search-btn").addEventListener("click", () => {
    document.getElementById("search-input").value = "";
    selectedCategory = "All";
    document.getElementById("ai-search-panel").classList.add("hidden");
    loadCategories();
    loadProducts("");
  });

  document.querySelectorAll(".chip-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      document.getElementById("search-input").value = btn.dataset.query;
      document.getElementById("ai-search-toggle").checked = true;
      selectedCategory = "All";
      loadCategories();
      loadProducts(btn.dataset.query);
    });
  });

  document.getElementById("voice-search-btn").addEventListener("click", () => {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) {
      announce("Voice input is not available in this browser. Please type your search.", false);
      return;
    }
    const rec = new SR();
    rec.lang = "en-US";
    rec.onresult = ev => {
      const text = ev.results[0][0].transcript;
      document.getElementById("search-input").value = text;
      loadProducts(text);
    };
    rec.start();
  });

  document.getElementById("modal-close").addEventListener("click", () => {
    document.getElementById("product-modal").classList.add("hidden");
    stopSpeech();
  });
  document.getElementById("modal-read").addEventListener("click", () => {
    if (activeModalProduct) {
      speak(`${activeModalProduct.name}. Price ${activeModalProduct.price} rupees. ${activeModalProduct.description}`);
    }
  });
  document.getElementById("modal-pause").addEventListener("click", () => {
    if (!("speechSynthesis" in window)) return;
    if (window.speechSynthesis.paused) window.speechSynthesis.resume();
    else window.speechSynthesis.pause();
  });
  document.getElementById("modal-stop").addEventListener("click", stopSpeech);
  document.getElementById("modal-add-cart").addEventListener("click", () => {
    if (activeModalProduct) addToCart(activeModalProduct.id);
  });

  document.getElementById("register-form").addEventListener("submit", async e => {
    e.preventDefault();
    const res = await api("/api/auth/register", {
      method: "POST",
      body: JSON.stringify({
        name: document.getElementById("reg-name").value,
        email: document.getElementById("reg-email").value,
        password: document.getElementById("reg-password").value,
      }),
    });
    if (res.ok) {
      announce(res.data.message, true);
      e.target.reset();
    } else {
      announce(res.data.error, true);
    }
  });

  document.getElementById("login-form").addEventListener("submit", async e => {
    e.preventDefault();
    const res = await api("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({
        email: document.getElementById("login-email").value,
        password: document.getElementById("login-password").value,
      }),
    });
    if (res.ok) {
      authToken = res.data.token;
      localStorage.setItem("ev_token", authToken);
      announce(res.data.message, true);
      await refreshSession();
      switchView("browse");
    } else {
      announce(res.data.error, true);
    }
  });

  document.getElementById("logout-btn").addEventListener("click", async () => {
    await api("/api/auth/logout", { method: "POST" });
    authToken = "";
    localStorage.removeItem("ev_token");
    currentUser = null;
    updateAuthUI();
    announce("You have been logged out.", true);
  });

  document.getElementById("read-summary-btn").addEventListener("click", () => {
    speak(document.getElementById("chk-summary").textContent);
  });

  document.getElementById("checkout-form").addEventListener("submit", async e => {
    e.preventDefault();
    const res = await api("/api/orders", {
      method: "POST",
      body: JSON.stringify({
        delivery_name: document.getElementById("chk-name").value,
        address: document.getElementById("chk-address").value,
        phone: document.getElementById("chk-phone").value,
      }),
    });
    if (res.ok) {
      announce(res.data.message, true);
      e.target.reset();
      loadCart();
      switchView("orders");
    } else {
      announce(res.data.error, true);
    }
  });

  document.getElementById("track-form").addEventListener("submit", async e => {
    e.preventDefault();
    const no = document.getElementById("track-input").value.trim();
    const res = await api(`/api/orders/track?order_number=${encodeURIComponent(no)}`);
    const box = document.getElementById("track-result");
    if (!res.ok) {
      box.innerHTML = `<p>${res.data.error}</p>`;
      announce(res.data.error, true);
      return;
    }
    const { order, stages } = res.data;
    const idx = stages.indexOf(order.status);
    box.innerHTML = `
      <p><strong>${order.order_number}</strong> &mdash; Current status: <strong>${order.status}</strong> (Total Rs. ${order.total_amount.toLocaleString()})</p>
      <div class="stage-bar">
        ${stages.map((st, i) => `<span class="stage-pill ${i <= idx ? "done" : ""}">${st}</span>`).join("")}
      </div>
    `;
    announce(res.data.message, true);
  });

  document.getElementById("support-form").addEventListener("submit", async e => {
    e.preventDefault();
    const res = await api("/api/support", {
      method: "POST",
      body: JSON.stringify({
        email: document.getElementById("sup-email").value,
        message: document.getElementById("sup-message").value,
      }),
    });
    const box = document.getElementById("support-result");
    if (res.ok) {
      box.innerHTML = `<p><strong>${res.data.message}</strong></p>`;
      announce(res.data.message, true);
      e.target.reset();
    } else {
      box.innerHTML = `<p>${res.data.error}</p>`;
      announce(res.data.error, true);
    }
  });

  document.getElementById("companion-form").addEventListener("submit", async e => {
    e.preventDefault();
    if (!currentUser) {
      announce("Please log in first to invite a companion.", true);
      switchView("auth");
      return;
    }
    const res = await api("/api/companion/invite", {
      method: "POST",
      body: JSON.stringify({
        companion_name: document.getElementById("comp-name").value,
        companion_email: document.getElementById("comp-email").value,
      }),
    });
    if (res.ok) {
      announce(res.data.message, true);
      e.target.reset();
      loadCompanion();
    } else {
      announce(res.data.error, true);
    }
  });

  refreshSession();
  loadCategories();
  loadProducts();
});

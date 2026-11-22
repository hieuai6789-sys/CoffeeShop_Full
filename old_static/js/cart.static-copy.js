// cart.js – giỏ hàng lưu trong trình duyệt (localStorage)
// Giỏ chỉ là {id: số lượng}; luôn dùng id vì có 2 sản phẩm trùng tên "PHINDI CASSIA".
const CART_KEY = "coffeeshop_cart";

function getCart() {
  try { return JSON.parse(localStorage.getItem(CART_KEY)) || {}; }
  catch { return {}; }
}
function saveCart(cart) {
  try { localStorage.setItem(CART_KEY, JSON.stringify(cart)); } catch { /* trình duyệt chặn lưu */ }
  updateCartBadge();
}
function addToCart(id, qty = 1) {
  const cart = getCart();
  cart[id] = Math.min((cart[id] || 0) + qty, 99);
  saveCart(cart);
  toast("Đã thêm vào giỏ hàng");
}
function setQty(id, qty) {
  const cart = getCart();
  if (qty <= 0) delete cart[id]; else cart[id] = Math.min(qty, 99);
  saveCart(cart);
}
function cartCount() {
  return Object.values(getCart()).reduce((a, b) => a + b, 0);
}
function updateCartBadge() {
  document.querySelectorAll("[data-cart-count]").forEach(el => { el.textContent = cartCount(); });
}
function toast(msg) {
  let t = document.getElementById("toast");
  if (!t) { t = document.createElement("div"); t.id = "toast"; document.body.appendChild(t); }
  t.innerHTML = `<i class="fa-solid fa-circle-check"></i> ${msg}`;
  t.classList.add("show");
  clearTimeout(t._h); t._h = setTimeout(() => t.classList.remove("show"), 1600);
}

// Nút "Thêm" ở bất kỳ trang nào
document.addEventListener("click", e => {
  const b = e.target.closest("[data-add]");
  if (b) addToCart(Number(b.dataset.add));
});

// Menu trên điện thoại
document.addEventListener("click", e => {
  if (e.target.closest(".nav-toggle")) document.querySelector(".nav").classList.toggle("open");
});
document.addEventListener("DOMContentLoaded", updateCartBadge);

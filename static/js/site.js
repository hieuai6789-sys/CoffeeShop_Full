// site.js – bật/tắt menu trên điện thoại (giỏ hàng nay lưu trên máy chủ)
document.addEventListener("click", e => {
  if (e.target.closest(".nav-toggle")) document.querySelector(".nav").classList.toggle("open");
});

// Nút hiện/ẩn mật khẩu
document.addEventListener("click", e => {
  const btn = e.target.closest(".pw-toggle");
  if (!btn) return;
  const input = btn.parentElement.querySelector("input");
  const show = input.type === "password";
  input.type = show ? "text" : "password";
  btn.setAttribute("aria-pressed", show);
  btn.setAttribute("aria-label", show ? "Ẩn mật khẩu" : "Hiện mật khẩu");
  btn.querySelector("i").className = show ? "fa-solid fa-eye-slash" : "fa-solid fa-eye";
});

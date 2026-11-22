// data.js – đọc dữ liệu CSV và các hàm dùng chung cho mọi trang
// Lưu ý: fetch() chỉ chạy khi mở website qua máy chủ web (http://localhost:8000),
// mở trực tiếp file index.html (file://) trình duyệt sẽ chặn đọc CSV.

// Tách CSV có hỗ trợ dấu ngoặc kép, dấu phẩy và xuống dòng bên trong ô
function parseCSV(text) {
  const rows = [];
  let row = [], cell = "", inQuotes = false;
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (inQuotes) {
      if (ch === '"' && text[i + 1] === '"') { cell += '"'; i++; }
      else if (ch === '"') inQuotes = false;
      else cell += ch;
    } else if (ch === '"') inQuotes = true;
    else if (ch === ",") { row.push(cell); cell = ""; }
    else if (ch === "\n" || ch === "\r") {
      if (ch === "\r" && text[i + 1] === "\n") i++;
      row.push(cell); rows.push(row); row = []; cell = "";
    } else cell += ch;
  }
  if (cell !== "" || row.length) { row.push(cell); rows.push(row); }
  const header = rows.shift();
  return rows.filter(r => r.length === header.length)
             .map(r => Object.fromEntries(header.map((h, i) => [h.trim(), r[i]])));
}

async function loadCSV(path) {
  const res = await fetch(path);
  if (!res.ok) throw new Error(`Không đọc được ${path} (HTTP ${res.status})`);
  return parseCSV(await res.text());
}

// Tải sản phẩm + danh mục, chuẩn hóa kiểu dữ liệu
async function loadShop() {
  const [products, categories] = await Promise.all([
    loadCSV("data/product.csv"), loadCSV("data/category.csv"),
  ]);
  products.forEach(p => {
    p.id = Number(p.id);
    p.price = Number(p.price);
    p.category_id = Number(p.category_id);
  });
  categories.forEach(c => { c.id = Number(c.id); });
  return { products, categories };
}

// 72090 -> "72.090 ₫"
const formatVND = n => n.toLocaleString("vi-VN") + " ₫";

// Mô tả có thể chứa HTML (sản phẩm id 1) hoặc rỗng: chỉ lấy chữ, không chèn HTML lạ vào trang
function plainText(html) {
  const doc = new DOMParser().parseFromString(html || "", "text/html");
  const t = (doc.body.textContent || "").replace(/\s+/g, " ").trim();
  return t || "Mô tả đang được cập nhật.";
}

// Chống chèn mã khi đưa chữ vào innerHTML
const esc = s => String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

function productCard(p, catName) {
  return `
  <article class="card">
    <a href="product.html?id=${p.id}" class="card-img">
      <img src="${esc(p.image)}" alt="${esc(p.name)}" loading="lazy">
    </a>
    <div class="card-body">
      <span class="tag">${esc(catName || "")}</span>
      <h3><a href="product.html?id=${p.id}">${esc(p.name)}</a></h3>
      <div class="card-foot">
        <strong class="price">${formatVND(p.price)}</strong>
        <button class="btn btn-sm" data-add="${p.id}" aria-label="Thêm ${esc(p.name)} vào giỏ">
          <i class="fa-solid fa-cart-plus"></i> Thêm
        </button>
      </div>
    </div>
  </article>`;
}

function showError(el, err) {
  el.innerHTML = `<p class="error"><i class="fa-solid fa-triangle-exclamation"></i>
    ${esc(err.message)}. Hãy mở website qua máy chủ web, ví dụ chạy
    <code>python3 -m http.server 8000</code> rồi vào <code>http://localhost:8000</code>.</p>`;
}

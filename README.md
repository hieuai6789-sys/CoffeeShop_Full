# Website mẫu CoffeeShop (frontend) – đáp án TH4, Vibe Coding (1)

Chạy: mở Terminal trong thư mục này, gõ `python3 -m http.server 8000` (Windows: `python -m http.server 8000`), vào `http://localhost:8000`.
Mở trực tiếp `index.html` (file://) sẽ không đọc được CSV, trang báo lỗi kèm hướng dẫn – đây là chủ ý để minh họa vai trò máy chủ web.

| File | Vai trò |
|---|---|
| `index.html` | Trang chủ: hero, 4 danh mục, 8 món mới |
| `menu.html` | Thực đơn: lọc danh mục, tìm không dấu, sắp xếp |
| `product.html?id=…` | Chi tiết món, chọn số lượng, món cùng danh mục |
| `cart.html` | Giỏ hàng lưu trong trình duyệt (localStorage) |
| `js/data.js` | Đọc CSV, định dạng giá, xử lý mô tả rỗng/HTML |
| `js/cart.js` | Thêm/sửa/xóa giỏ, cập nhật số lượng trên menu |
| `css/style.css` | Giao diện, responsive |
| `vendor/fontawesome/` | Font Awesome Free 7.2.0 (icon), giấy phép trong LICENSE.txt |

Dữ liệu `data/` và ảnh `images/products/` lấy từ CoffeeShop_Data – chỉ dùng học tập trong lớp.

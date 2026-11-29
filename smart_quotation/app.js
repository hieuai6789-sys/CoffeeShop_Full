const DEFAULT_AREA = 200;
const DEFAULT_UNIT_PRICE = 15000;
const CUSTOM_SERVICE_VALUE = '__custom__';

const SERVICE_OPTIONS = [
  {
    value: 'Vệ sinh văn phòng định kỳ (Hàng ngày / Hàng tuần)',
    label: 'Vệ sinh văn phòng định kỳ (Hàng ngày / Hàng tuần) – 15.000 đ/m²',
    price: 15000,
  },
  {
    value: 'Giặt thảm văn phòng',
    label: 'Giặt thảm văn phòng – 20.000 đ/m²',
    price: 20000,
  },
  {
    value: 'Tổng vệ sinh văn phòng trọn gói',
    label: 'Tổng vệ sinh văn phòng trọn gói – 20.000 đ/m²',
    price: 20000,
  },
  {
    value: 'Vệ sinh văn phòng sau xây dựng / sửa chữa',
    label: 'Vệ sinh văn phòng sau xây dựng / sửa chữa – 25.000 đ/m²',
    price: 25000,
  },
  {
    value: 'Vệ sinh kính & ghế văn phòng',
    label: 'Vệ sinh kính & ghế văn phòng – 18.000 đ/m²',
    price: 18000,
  },
  {
    value: CUSTOM_SERVICE_VALUE,
    label: 'Dịch vụ khác (Tự nhập tên dịch vụ)...',
    price: null,
  },
];

const elements = {
  form: document.getElementById('quotationForm'),
  customerName: document.getElementById('customerName'),
  customerPhone: document.getElementById('customerPhone'),
  companyName: document.getElementById('companyName'),
  serviceItemsContainer: document.getElementById('serviceItemsContainer'),
  addServiceBtn: document.getElementById('addServiceBtn'),
  vatRadios: document.querySelectorAll('input[name="vatRate"]'),
  resetBtn: document.getElementById('resetBtn'),
  exportPdfBtn: document.getElementById('exportPdfBtn'),

  errorBanner: document.getElementById('errorBanner'),
  errorList: document.getElementById('errorList'),
  customerNameError: document.getElementById('customerNameError'),
  customerPhoneError: document.getElementById('customerPhoneError'),
  companyNameError: document.getElementById('companyNameError'),

  quoteCode: document.getElementById('quoteCode'),
  quoteDate: document.getElementById('quoteDate'),
  previewCustomerName: document.getElementById('previewCustomerName'),
  previewCustomerPhone: document.getElementById('previewCustomerPhone'),
  previewCompanyName: document.getElementById('previewCompanyName'),
  previewTableBody: document.getElementById('previewTableBody'),
  summarySubtotal: document.getElementById('summarySubtotal'),
  summaryVatRate: document.getElementById('summaryVatRate'),
  summaryVatAmount: document.getElementById('summaryVatAmount'),
  summaryTotal: document.getElementById('summaryTotal'),
  quotationSheet: document.getElementById('quotationSheet'),
};

let nextServiceId = 1;
let serviceItems = [];

/**
 * Tạo dữ liệu một dòng dịch vụ mới.
 */
function createServiceItem(serviceIndex = 0, area = DEFAULT_AREA, unitPrice = null) {
  const option = SERVICE_OPTIONS[serviceIndex] || SERVICE_OPTIONS[0];
  return {
    id: nextServiceId++,
    serviceOption: option.value,
    customServiceName: '',
    area: String(area),
    unitPrice: String(unitPrice !== null ? unitPrice : option.price || DEFAULT_UNIT_PRICE),
  };
}

/**
 * Lấy tên dịch vụ hiển thị của một dòng (tên có sẵn hoặc tên tự nhập).
 */
function getDisplayServiceName(item) {
  if (item.serviceOption === CUSTOM_SERVICE_VALUE) {
    return item.customServiceName.trim() || 'Dịch vụ khác (chưa nhập tên)';
  }
  return item.serviceOption;
}

/**
 * Định dạng số tiền VNĐ theo chuẩn Việt Nam (ví dụ: 3.300.000 đ).
 */
function formatCurrency(amount) {
  return `${Math.round(amount).toLocaleString('vi-VN')} đ`;
}

/**
 * Định dạng diện tích m².
 */
function formatArea(area) {
  return `${Number(area).toLocaleString('vi-VN')} m²`;
}

/**
 * Chống chèn HTML khi hiển thị dữ liệu văn bản vào bảng.
 */
function escapeHtml(str) {
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

/**
 * Lấy mức VAT hiện đang chọn (8 hoặc 10).
 */
function getSelectedVatRate() {
  const checked = document.querySelector('input[name="vatRate"]:checked');
  return checked ? Number(checked.value) : 10;
}

/**
 * Sinh mã báo giá và ngày lập hiện tại.
 */
function initMetadata() {
  const now = new Date();
  const day = String(now.getDate()).padStart(2, '0');
  const month = String(now.getMonth() + 1).padStart(2, '0');
  const year = now.getFullYear();
  elements.quoteDate.textContent = `${day}/${month}/${year}`;
  elements.quoteCode.textContent = `BG-${year}${month}${day}-001`;
}

/**
 * Vẽ danh sách các dòng dịch vụ trong form.
 */
function renderServiceItems() {
  const canRemove = serviceItems.length > 1;

  elements.serviceItemsContainer.innerHTML = serviceItems
    .map((item, idx) => {
      const optionsHtml = SERVICE_OPTIONS.map(
        (opt) =>
          `<option value="${escapeHtml(opt.value)}" ${
            opt.price !== null ? `data-price="${opt.price}"` : ''
          } ${opt.value === item.serviceOption ? 'selected' : ''}>${escapeHtml(opt.label)}</option>`
      ).join('');

      const isCustom = item.serviceOption === CUSTOM_SERVICE_VALUE;
      const customInputHtml = isCustom
        ? `
          <div class="form-group">
            <label for="customService-${item.id}">
              Tên dịch vụ tự nhập <span class="required">*</span>
            </label>
            <input
              type="text"
              id="customService-${item.id}"
              data-field="customServiceName"
              data-id="${item.id}"
              value="${escapeHtml(item.customServiceName)}"
              placeholder="Ví dụ: Đánh bóng sàn đá, khử khuẩn văn phòng..."
            />
            <span class="field-error" id="customServiceError-${item.id}"></span>
          </div>
        `
        : '';

      const removeBtnHtml = canRemove
        ? `<button type="button" class="btn-remove-service" data-action="remove" data-id="${item.id}">Xóa</button>`
        : '';

      return `
        <div class="service-item-card" data-id="${item.id}">
          <div class="service-item-header">
            <span class="service-item-badge">Dịch vụ #${idx + 1}</span>
            ${removeBtnHtml}
          </div>
          <div class="form-group">
            <label for="serviceType-${item.id}">
              Dịch vụ vệ sinh văn phòng <span class="required">*</span>
            </label>
            <select id="serviceType-${item.id}" data-field="serviceOption" data-id="${item.id}">
              ${optionsHtml}
            </select>
          </div>
          ${customInputHtml}
          <div class="form-row">
            <div class="form-group">
              <label for="area-${item.id}">
                Diện tích (m²) <span class="required">*</span>
              </label>
              <div class="input-with-unit">
                <input
                  type="number"
                  id="area-${item.id}"
                  data-field="area"
                  data-id="${item.id}"
                  value="${escapeHtml(item.area)}"
                  min="1"
                  step="any"
                  placeholder="Ví dụ: 200"
                />
                <span class="unit-tag">m²</span>
              </div>
              <span class="field-error" id="areaError-${item.id}"></span>
            </div>
            <div class="form-group">
              <label for="unitPrice-${item.id}">
                Đơn giá (đồng/m²) <span class="required">*</span>
              </label>
              <div class="input-with-unit">
                <input
                  type="number"
                  id="unitPrice-${item.id}"
                  data-field="unitPrice"
                  data-id="${item.id}"
                  value="${escapeHtml(item.unitPrice)}"
                  min="1"
                  step="500"
                  placeholder="15000"
                />
                <span class="unit-tag">VNĐ</span>
              </div>
              <span class="field-error" id="unitPriceError-${item.id}"></span>
            </div>
          </div>
        </div>
      `;
    })
    .join('');
}

/**
 * Kiểm tra hợp lệ toàn bộ form hoặc chỉ phần số liệu dịch vụ.
 * @param {boolean} includeCustomerInfo - true khi kiểm tra đầy đủ (lúc xuất PDF), false khi nhập liệu trực tiếp.
 */
function validateForm(includeCustomerInfo = true) {
  const errors = [];

  const customerName = elements.customerName.value.trim();
  const customerPhone = elements.customerPhone.value.trim();
  const companyName = elements.companyName.value.trim();

  clearFieldErrors();

  if (includeCustomerInfo) {
    if (!customerName) {
      const msg = 'Vui lòng nhập tên khách hàng.';
      setFieldError(elements.customerName, elements.customerNameError, msg);
      errors.push(msg);
    }

    if (!customerPhone) {
      const msg = 'Vui lòng nhập số điện thoại.';
      setFieldError(elements.customerPhone, elements.customerPhoneError, msg);
      errors.push(msg);
    } else if (!/^[0-9+\s.-]{8,15}$/.test(customerPhone)) {
      const msg = 'Số điện thoại không hợp lệ (cần 8–15 ký tự số).';
      setFieldError(elements.customerPhone, elements.customerPhoneError, msg);
      errors.push(msg);
    }

    if (!companyName) {
      const msg = 'Vui lòng nhập tên công ty.';
      setFieldError(elements.companyName, elements.companyNameError, msg);
      errors.push(msg);
    }
  }

  serviceItems.forEach((item, idx) => {
    const label = serviceItems.length > 1 ? ` (Dịch vụ #${idx + 1})` : '';
    const customInput = document.getElementById(`customService-${item.id}`);
    const customErrorEl = document.getElementById(`customServiceError-${item.id}`);
    const areaInput = document.getElementById(`area-${item.id}`);
    const areaErrorEl = document.getElementById(`areaError-${item.id}`);
    const priceInput = document.getElementById(`unitPrice-${item.id}`);
    const priceErrorEl = document.getElementById(`unitPriceError-${item.id}`);

    if (includeCustomerInfo && item.serviceOption === CUSTOM_SERVICE_VALUE && !item.customServiceName.trim()) {
      const msg = `Vui lòng nhập tên dịch vụ${label}.`;
      setFieldError(customInput, customErrorEl, msg);
      errors.push(msg);
    }

    const areaRaw = String(item.area).trim();
    const area = Number(areaRaw);
    if (areaRaw === '' || Number.isNaN(area)) {
      const msg = `Vui lòng nhập diện tích văn phòng (m²)${label}.`;
      setFieldError(areaInput, areaErrorEl, msg);
      errors.push(msg);
    } else if (area <= 0) {
      const msg = `Diện tích văn phòng phải lớn hơn 0 m² (không được bằng 0 hoặc số âm)${label}.`;
      setFieldError(areaInput, areaErrorEl, msg);
      errors.push(msg);
    }

    const priceRaw = String(item.unitPrice).trim();
    const unitPrice = Number(priceRaw);
    if (priceRaw === '' || Number.isNaN(unitPrice)) {
      const msg = `Vui lòng nhập đơn giá (đồng/m²)${label}.`;
      setFieldError(priceInput, priceErrorEl, msg);
      errors.push(msg);
    } else if (unitPrice <= 0) {
      const msg = `Đơn giá phải lớn hơn 0 đồng/m² (không được bằng 0 hoặc số âm)${label}.`;
      setFieldError(priceInput, priceErrorEl, msg);
      errors.push(msg);
    }
  });

  renderErrorBanner(errors);
  return errors.length === 0;
}

function setFieldError(inputEl, errorEl, message) {
  if (inputEl) inputEl.classList.add('input-invalid');
  if (errorEl) errorEl.textContent = message;
}

function clearFieldErrors() {
  const staticInputs = [elements.customerName, elements.customerPhone, elements.companyName];
  const staticErrors = [
    elements.customerNameError,
    elements.customerPhoneError,
    elements.companyNameError,
  ];
  staticInputs.forEach((input) => input && input.classList.remove('input-invalid'));
  staticErrors.forEach((el) => {
    if (el) el.textContent = '';
  });

  serviceItems.forEach((item) => {
    const customInput = document.getElementById(`customService-${item.id}`);
    const customErrorEl = document.getElementById(`customServiceError-${item.id}`);
    const areaInput = document.getElementById(`area-${item.id}`);
    const priceInput = document.getElementById(`unitPrice-${item.id}`);
    const areaErrorEl = document.getElementById(`areaError-${item.id}`);
    const priceErrorEl = document.getElementById(`unitPriceError-${item.id}`);
    if (customInput) customInput.classList.remove('input-invalid');
    if (customErrorEl) customErrorEl.textContent = '';
    if (areaInput) areaInput.classList.remove('input-invalid');
    if (priceInput) priceInput.classList.remove('input-invalid');
    if (areaErrorEl) areaErrorEl.textContent = '';
    if (priceErrorEl) priceErrorEl.textContent = '';
  });
}

function renderErrorBanner(errors) {
  if (errors.length === 0) {
    elements.errorBanner.classList.add('hidden');
    elements.errorList.innerHTML = '';
    return;
  }

  elements.errorList.innerHTML = errors.map((err) => `<li>${escapeHtml(err)}</li>`).join('');
  elements.errorBanner.classList.remove('hidden');
}

/**
 * Cập nhật văn bản xem trước thông tin khách hàng.
 */
function updateCustomerPreview(previewEl, value, placeholder) {
  const trimmed = value.trim();
  if (trimmed) {
    previewEl.textContent = trimmed;
    previewEl.classList.remove('placeholder-text');
  } else {
    previewEl.textContent = placeholder;
    previewEl.classList.add('placeholder-text');
  }
}

/**
 * Tự động tính toán thành tiền từng dịch vụ, tổng thành tiền, VAT, tổng thanh toán và cập nhật bảng báo giá.
 */
function calculateAndRender() {
  updateCustomerPreview(
    elements.previewCustomerName,
    elements.customerName.value,
    'Chưa nhập tên khách hàng'
  );
  updateCustomerPreview(
    elements.previewCustomerPhone,
    elements.customerPhone.value,
    'Chưa nhập số điện thoại'
  );
  updateCustomerPreview(
    elements.previewCompanyName,
    elements.companyName.value,
    'Chưa nhập tên công ty'
  );

  const vatRate = getSelectedVatRate();
  elements.summaryVatRate.textContent = vatRate;

  const numericValid = validateForm(false);

  if (!numericValid) {
    elements.previewTableBody.innerHTML = serviceItems
      .map(
        (item, idx) => `
          <tr>
            <td class="col-stt">${idx + 1}</td>
            <td>${escapeHtml(getDisplayServiceName(item))}</td>
            <td class="col-num">0 m²</td>
            <td class="col-num">0 đ</td>
            <td class="col-num font-semibold">0 đ</td>
          </tr>
        `
      )
      .join('');
    elements.summarySubtotal.textContent = '0 đ';
    elements.summaryVatAmount.textContent = '0 đ';
    elements.summaryTotal.textContent = '0 đ';
    return;
  }

  let subtotalSum = 0;

  elements.previewTableBody.innerHTML = serviceItems
    .map((item, idx) => {
      const area = Number(item.area);
      const unitPrice = Number(item.unitPrice);
      const lineTotal = Math.round(area * unitPrice);
      subtotalSum += lineTotal;

      return `
        <tr>
          <td class="col-stt">${idx + 1}</td>
          <td>${escapeHtml(getDisplayServiceName(item))}</td>
          <td class="col-num">${formatArea(area)}</td>
          <td class="col-num">${formatCurrency(unitPrice)}</td>
          <td class="col-num font-semibold">${formatCurrency(lineTotal)}</td>
        </tr>
      `;
    })
    .join('');

  const vatAmount = Math.round(subtotalSum * (vatRate / 100));
  const total = subtotalSum + vatAmount;

  elements.summarySubtotal.textContent = formatCurrency(subtotalSum);
  elements.summaryVatAmount.textContent = formatCurrency(vatAmount);
  elements.summaryTotal.textContent = formatCurrency(total);
}

/**
 * Tạo tên file PDF an toàn từ tên khách hàng.
 */
function buildPdfFilename() {
  const rawName = elements.customerName.value.trim() || 'KhachHang';
  const normalized = rawName
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/đ/g, 'd')
    .replace(/Đ/g, 'D')
    .replace(/[^a-zA-Z0-9]+/g, '_')
    .replace(/^_+|_+$/g, '');
  return `Bao_gia_ve_sinh_${normalized || 'KhachHang'}.pdf`;
}

/**
 * Kiểm tra dữ liệu đầy đủ và xuất báo giá PDF.
 */
async function handleExportPdf() {
  const isValid = validateForm(true);
  if (!isValid) {
    elements.errorBanner.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    return;
  }

  if (typeof window.html2pdf === 'undefined') {
    alert(
      'Không tải được thư viện xuất PDF trực tiếp (có thể do mất kết nối mạng). Trình duyệt sẽ mở hộp thoại In — bạn hãy chọn "Lưu dưới dạng PDF" (Save as PDF).'
    );
    window.print();
    return;
  }

  const originalText = elements.exportPdfBtn.textContent;
  const savedScrollX = window.scrollX;
  const savedScrollY = window.scrollY;
  elements.exportPdfBtn.disabled = true;
  elements.exportPdfBtn.textContent = 'Đang tạo file PDF...';

  try {
    // Cuộn về đầu trang để html2canvas không bị cắt mất phần dưới của bảng báo giá
    window.scrollTo(0, 0);

    const opt = {
      margin: [10, 10, 10, 10],
      filename: buildPdfFilename(),
      image: { type: 'jpeg', quality: 0.98 },
      html2canvas: {
        scale: 2,
        useCORS: true,
        scrollX: 0,
        scrollY: 0,
      },
      jsPDF: { unit: 'mm', format: 'a4', orientation: 'portrait' },
    };

    await window.html2pdf().set(opt).from(elements.quotationSheet).save();
  } catch (err) {
    console.error('Lỗi xuất PDF:', err);
    alert('Có lỗi khi tạo file PDF. Trình duyệt sẽ mở hộp thoại In để bạn lưu thành PDF.');
    window.print();
  } finally {
    window.scrollTo(savedScrollX, savedScrollY);
    elements.exportPdfBtn.disabled = false;
    elements.exportPdfBtn.textContent = originalText;
  }
}

/**
 * Đặt lại form về mặc định ban đầu (1 dịch vụ mặc định).
 */
function handleReset() {
  elements.customerName.value = '';
  elements.customerPhone.value = '';
  elements.companyName.value = '';
  serviceItems = [createServiceItem(0, DEFAULT_AREA, DEFAULT_UNIT_PRICE)];
  elements.vatRadios.forEach((radio) => {
    radio.checked = radio.value === '10';
  });
  renderServiceItems();
  clearFieldErrors();
  renderErrorBanner([]);
  calculateAndRender();
}

// Sự kiện thêm dịch vụ mới (mặc định gợi ý Giặt thảm 100 m2 nếu đang có 1 dịch vụ)
elements.addServiceBtn.addEventListener('click', () => {
  const defaultNextIndex = serviceItems.length === 1 ? 1 : 0;
  const defaultNextArea = serviceItems.length === 1 ? 100 : DEFAULT_AREA;
  serviceItems.push(createServiceItem(defaultNextIndex, defaultNextArea));
  renderServiceItems();
  calculateAndRender();
});

// Ủy quyền sự kiện cho danh sách dịch vụ động
elements.serviceItemsContainer.addEventListener('change', (e) => {
  const target = e.target;
  if (target.dataset.field === 'serviceOption') {
    const id = Number(target.dataset.id);
    const item = serviceItems.find((s) => s.id === id);
    if (!item) return;

    item.serviceOption = target.value;
    const selectedOption = target.options[target.selectedIndex];
    const suggestedPrice = selectedOption && selectedOption.dataset.price;
    if (suggestedPrice) {
      item.unitPrice = suggestedPrice;
    }
    renderServiceItems();
    calculateAndRender();

    if (item.serviceOption === CUSTOM_SERVICE_VALUE) {
      const customInput = document.getElementById(`customService-${id}`);
      if (customInput) customInput.focus();
    }
  }
});

elements.serviceItemsContainer.addEventListener('input', (e) => {
  const target = e.target;
  const field = target.dataset.field;
  if (field === 'area' || field === 'unitPrice' || field === 'customServiceName') {
    const id = Number(target.dataset.id);
    const item = serviceItems.find((s) => s.id === id);
    if (!item) return;

    item[field] = target.value;
    calculateAndRender();
  }
});

elements.serviceItemsContainer.addEventListener('click', (e) => {
  const btn = e.target.closest('[data-action="remove"]');
  if (!btn || serviceItems.length <= 1) return;

  const id = Number(btn.dataset.id);
  serviceItems = serviceItems.filter((s) => s.id !== id);
  renderServiceItems();
  calculateAndRender();
});

[elements.customerName, elements.customerPhone, elements.companyName].forEach((input) => {
  input.addEventListener('input', calculateAndRender);
});

elements.vatRadios.forEach((radio) => {
  radio.addEventListener('change', calculateAndRender);
});

elements.exportPdfBtn.addEventListener('click', handleExportPdf);
elements.resetBtn.addEventListener('click', handleReset);

// Khởi tạo lần đầu
initMetadata();
serviceItems = [createServiceItem(0, DEFAULT_AREA, DEFAULT_UNIT_PRICE)];
renderServiceItems();
calculateAndRender();

// Lưu trữ trạng thái ứng dụng
let currentImageFile = null;
let currentItems = [];

// DOM Elements
const toggleSettingsBtn = document.getElementById("toggleSettingsBtn");
const settingsCard = document.getElementById("settingsCard");
const apiKeyInput = document.getElementById("apiKey");
const webhookUrlInput = document.getElementById("webhookUrl");
const modelSelect = document.getElementById("modelSelect");
const saveSettingsBtn = document.getElementById("saveSettingsBtn");
const alertBox = document.getElementById("alertBox");

const dropzone = document.getElementById("dropzone");
const fileInput = document.getElementById("fileInput");
const previewContainer = document.getElementById("previewContainer");
const previewImg = document.getElementById("previewImg");
const clearImgBtn = document.getElementById("clearImgBtn");
const extractBtn = document.getElementById("extractBtn");

const tableBody = document.getElementById("tableBody");
const syncBtn = document.getElementById("syncBtn");
const statsBadge = document.getElementById("statsBadge");
const totalBadge = document.getElementById("totalBadge");
const strikeBadge = document.getElementById("strikeBadge");

// ----------------- CẤU HÌNH & LOCALSTORAGE -----------------
function loadSettings() {
  const savedKey = localStorage.getItem("gemini_api_key") || "";
  const savedUrl = localStorage.getItem("sheets_webhook_url") || "";
  const savedModel = localStorage.getItem("gemini_model") || "gemini-3.5-flash-lite";

  apiKeyInput.value = savedKey;
  webhookUrlInput.value = savedUrl;
  modelSelect.value = savedModel;

  if (!savedKey || !savedUrl) {
    settingsCard.classList.add("open");
  }
  checkReadyToExtract();
}

saveSettingsBtn.addEventListener("click", () => {
  localStorage.setItem("gemini_api_key", apiKeyInput.value.trim());
  localStorage.setItem("sheets_webhook_url", webhookUrlInput.value.trim());
  localStorage.setItem("gemini_model", modelSelect.value);
  showAlert("success", "Đã lưu cấu hình thành công!");
  settingsCard.classList.remove("open");
  checkReadyToExtract();
});

toggleSettingsBtn.addEventListener("click", () => {
  settingsCard.classList.toggle("open");
});

function showAlert(type, message) {
  alertBox.className = `alert alert-${type}`;
  alertBox.innerHTML = message;
  alertBox.style.display = "block";
  if (type === "success") {
    setTimeout(() => { alertBox.style.display = "none"; }, 5000);
  }
}

async function parseApiResponse(res) {
  const raw = await res.text();
  try {
    return JSON.parse(raw);
  } catch {
    throw new Error(`Máy chủ phản hồi lỗi (HTTP ${res.status}): ${raw.slice(0, 150)}`);
  }
}

function compressImageForUpload(file, maxDim = 1600, quality = 0.9) {
  return new Promise((resolve) => {
    const img = new Image();
    const url = URL.createObjectURL(file);
    img.onload = () => {
      URL.revokeObjectURL(url);
      let { width, height } = img;
      if (Math.max(width, height) > maxDim) {
        const scale = maxDim / Math.max(width, height);
        width = Math.round(width * scale);
        height = Math.round(height * scale);
      }
      const canvas = document.createElement("canvas");
      canvas.width = width;
      canvas.height = height;
      const ctx = canvas.getContext("2d");
      ctx.fillStyle = "#FFFFFF";
      ctx.fillRect(0, 0, width, height);
      ctx.drawImage(img, 0, 0, width, height);
      canvas.toBlob(
        (blob) => {
          if (blob) {
            resolve(new File([blob], "upload.jpg", { type: "image/jpeg" }));
          } else {
            resolve(file);
          }
        },
        "image/jpeg",
        quality
      );
    };
    img.onerror = () => {
      URL.revokeObjectURL(url);
      resolve(file);
    };
    img.src = url;
  });
}

// ----------------- XỬ LÝ ẢNH -----------------
function handleImage(file) {
  if (!file || !file.type.startsWith("image/")) {
    showAlert("error", "Vui lòng chọn một file hình ảnh hợp lệ (PNG, JPG, WEBP).");
    return;
  }
  currentImageFile = file;

  const reader = new FileReader();
  reader.onload = (e) => {
    previewImg.src = e.target.result;
    previewContainer.style.display = "flex";
    dropzone.style.display = "none";
    checkReadyToExtract();
  };
  reader.readAsDataURL(file);
}

// Click chọn ảnh
dropzone.addEventListener("click", () => fileInput.click());
fileInput.addEventListener("change", (e) => {
  if (e.target.files.length > 0) {
    handleImage(e.target.files[0]);
  }
});

// Drag & drop
dropzone.addEventListener("dragover", (e) => {
  e.preventDefault();
  dropzone.classList.add("dragover");
});

dropzone.addEventListener("dragleave", () => {
  dropzone.classList.remove("dragover");
});

dropzone.addEventListener("drop", (e) => {
  e.preventDefault();
  dropzone.classList.remove("dragover");
  if (e.dataTransfer.files.length > 0) {
    handleImage(e.dataTransfer.files[0]);
  }
});

// Dán trực tiếp Ctrl+V
window.addEventListener("paste", (e) => {
  const items = (e.clipboardData || e.originalEvent.clipboardData).items;
  for (const item of items) {
    if (item.type.indexOf("image") === 0) {
      const blob = item.getAsFile();
      handleImage(blob);
      break;
    }
  }
});

clearImgBtn.addEventListener("click", () => {
  currentImageFile = null;
  previewImg.src = "";
  fileInput.value = "";
  previewContainer.style.display = "none";
  dropzone.style.display = "flex";
  checkReadyToExtract();
});

function checkReadyToExtract() {
  const hasKey = apiKeyInput.value.trim().length > 0;
  const hasImg = currentImageFile !== null;
  extractBtn.disabled = !(hasKey && hasImg);
}

// ----------------- TRÍCH XUẤT BẰNG AI -----------------
extractBtn.addEventListener("click", async () => {
  if (!currentImageFile) return;
  const apiKey = apiKeyInput.value.trim();
  if (!apiKey) {
    showAlert("error", "Vui lòng nhập Gemini API Key trong phần Cài đặt!");
    settingsCard.classList.add("open");
    return;
  }

  extractBtn.disabled = true;
  extractBtn.innerHTML = "⏳ Đang phân tích ảnh bằng AI...";
  showAlert("info", "Đang gửi hình ảnh đến Gemini Vision và nhận diện nét gạch ngang...");

  const startTime = Date.now();
  try {
    const uploadFile = await compressImageForUpload(currentImageFile);
    const formData = new FormData();
    formData.append("file", uploadFile);
    formData.append("api_key", apiKey);
    formData.append("model_name", modelSelect.value);

    const res = await fetch("/api/extract", {
      method: "POST",
      body: formData
    });

    const data = await parseApiResponse(res);
    if (!res.ok || data.status !== "success") {
      throw new Error(data.detail || data.message || "Lỗi không xác định từ máy chủ");
    }

    const elapsed = ((Date.now() - startTime) / 1000).toFixed(2);
    currentItems = data.items || [];

    renderTable();
    showAlert("success", `⚡ Trích xuất thành công <strong>${currentItems.length} dòng</strong> trong <strong>${elapsed}s</strong>! (Mô hình: ${data.model_used})`);
  } catch (err) {
    showAlert("error", `Lỗi xử lý: ${err.message}`);
  } finally {
    extractBtn.disabled = false;
    extractBtn.innerHTML = "🚀 Bắt đầu đọc hình ảnh bằng AI";
  }
});

// ----------------- HIỂN THỊ BẢNG & CHỈNH SỬA -----------------
function renderTable() {
  if (!currentItems || currentItems.length === 0) {
    tableBody.innerHTML = `<tr><td colspan="4" style="text-align: center; color: #888; padding: 40px 10px;">Không có dữ liệu tác vụ nào.</td></tr>`;
    syncBtn.disabled = true;
    statsBadge.style.display = "none";
    return;
  }

  let html = "";
  let strikeCount = 0;

  currentItems.forEach((item, index) => {
    const isStrike = Boolean(item.is_strikethrough);
    if (isStrike) strikeCount++;
    const rowClass = isStrike ? "is-strikethrough" : "";

    html += `
      <tr class="${rowClass}" data-index="${index}">
        <td style="text-align: center; color: var(--text-muted);">${index + 1}</td>
        <td>
          <input type="text" class="cell-input task-name-input" value="${escapeHtml(item.task_name)}" data-field="task_name">
        </td>
        <td style="text-align: center;">
          <input type="text" class="cell-input start-time-input" style="text-align: center;" value="${escapeHtml(item.start_time)}" data-field="start_time">
        </td>
        <td style="text-align: center;">
          <input type="checkbox" class="strike-toggle" ${isStrike ? "checked" : ""}>
        </td>
      </tr>
    `;
  });

  tableBody.innerHTML = html;
  syncBtn.disabled = false;

  // Cập nhật thống kê
  statsBadge.style.display = "flex";
  totalBadge.innerText = `${currentItems.length} dòng`;
  strikeBadge.innerText = `${strikeCount} gạch đỏ`;

  // Gắn sự kiện sửa ô và toggle checkbox
  attachTableEvents();
}

function attachTableEvents() {
  // Thay đổi nội dung chữ
  tableBody.querySelectorAll(".cell-input").forEach(input => {
    input.addEventListener("input", (e) => {
      const tr = e.target.closest("tr");
      const idx = parseInt(tr.dataset.index, 10);
      const field = e.target.dataset.field;
      currentItems[idx][field] = e.target.value;
    });
  });

  // Toggle checkbox gạch ngang
  tableBody.querySelectorAll(".strike-toggle").forEach(chk => {
    chk.addEventListener("change", (e) => {
      const tr = e.target.closest("tr");
      const idx = parseInt(tr.dataset.index, 10);
      const isChecked = e.target.checked;
      currentItems[idx].is_strikethrough = isChecked;

      if (isChecked) {
        tr.classList.add("is-strikethrough");
      } else {
        tr.classList.remove("is-strikethrough");
      }

      // Cập nhật lại số lượng gạch đỏ
      const totalStrike = currentItems.filter(i => i.is_strikethrough).length;
      strikeBadge.innerText = `${totalStrike} gạch đỏ`;
    });
  });
}

function escapeHtml(str) {
  if (!str) return "";
  return str.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

// ----------------- ĐIỀN VÀO GOOGLE SHEET -----------------
syncBtn.addEventListener("click", async () => {
  const webhookUrl = webhookUrlInput.value.trim();
  if (!webhookUrl) {
    showAlert("error", "Vui lòng nhập Google Apps Script Webhook URL trong phần Cài đặt!");
    settingsCard.classList.add("open");
    return;
  }

  if (currentItems.length === 0) return;

  syncBtn.disabled = true;
  syncBtn.innerHTML = "⏳ Đang gửi dữ liệu đến Google Sheet...";

  try {
    const res = await fetch("/api/sync", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        webhook_url: webhookUrl,
        rows: currentItems
      })
    });

    const data = await parseApiResponse(res);
    if (!res.ok || data.status !== "success") {
      throw new Error(data.detail || data.message || "Lỗi khi gửi lên Google Sheet");
    }

    showAlert("success", `🎉 ${data.message || "Đã điền thành công vào Google Sheet!"}`);
  } catch (err) {
    showAlert("error", `Lỗi Google Sheet: ${err.message}`);
  } finally {
    syncBtn.disabled = false;
    syncBtn.innerHTML = "📤 Ghi dữ liệu vào Google Sheet";
  }
});

// Khởi tạo
loadSettings();

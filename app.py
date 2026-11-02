import os
import json
from typing import Dict, Any
import streamlit as st
import pandas as pd
from PIL import Image

from extractor import extract_tasks_from_image
from sheets_sync import send_via_webhook, send_via_service_account

CONFIG_FILE = "config.json"

st.set_page_config(
    page_title="AI Đọc Hình Ảnh & Điền Google Sheet",
    page_icon="📊",
    layout="wide"
)

def load_config() -> Dict[str, Any]:
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {
        "gemini_api_key": "",
        "model_name": "gemini-2.5-flash",
        "method": "webhook",
        "webhook_url": "",
        "spreadsheet_id": "",
        "sheet_name": "Trang tính1"
    }

def save_config(cfg: Dict[str, Any]):
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception as e:
        st.error(f"Không thể lưu cấu hình: {e}")

import time

cfg = load_config()

# ----------------- SIDEBAR CẤU HÌNH -----------------
with st.sidebar:
    st.header("⚙️ Cấu hình Hệ thống")
    
    st.subheader("1. Gemini AI")
    api_key = st.text_input(
        "Gemini API Key:",
        value=cfg.get("gemini_api_key", ""),
        type="password",
        help="Lấy API Key miễn phí tại: https://aistudio.google.com/app/apikey"
    )
    st.caption("Chưa có key? [Lấy miễn phí tại Google AI Studio](https://aistudio.google.com/app/apikey)")
    
    model_map = {
        "gemini-3.5-flash-lite (Siêu tốc & Ổn định - Khuyên dùng)": "gemini-3.5-flash-lite",
        "gemini-flash-lite-latest (Tốc độ cao)": "gemini-flash-lite-latest",
        "gemini-3.8-flash (Bản thử nghiệm - Giới hạn 20 lượt/ngày)": "gemini-3.8-flash"
    }
    
    current_model = cfg.get("model_name", "gemini-3.5-flash-lite")
    # Tìm nhãn tương ứng
    default_label = "gemini-3.5-flash-lite (Siêu tốc & Ổn định - Khuyên dùng)"
    for label, m in model_map.items():
        if m == current_model:
            default_label = label
            break

    selected_label = st.selectbox(
        "Mô hình AI:",
        list(model_map.keys()),
        index=list(model_map.keys()).index(default_label)
    )
    model_name = model_map[selected_label]

    st.divider()
    st.subheader("2. Kết nối Google Sheet")
    method = st.radio(
        "Phương thức kết nối:",
        ["Google Apps Script Webhook (Khuyên dùng)", "Google Service Account (credentials.json)"],
        index=0 if cfg.get("method") == "webhook" else 1
    )

    webhook_url = ""
    cred_file = None
    spreadsheet_id = ""
    sheet_name = ""

    if "Webhook" in method:
        method_key = "webhook"
        webhook_url = st.text_input(
            "URL Web App Google Apps Script:",
            value=cfg.get("webhook_url", ""),
            placeholder="https://script.google.com/macros/s/.../exec"
        )
        with st.expander("📖 Cách lấy Webhook URL chỉ trong 1 phút"):
            st.markdown("""
            1. Mở Google Sheet của bạn.
            2. Vào menu **Tiện ích mở rộng (Extensions)** -> **Apps Script**.
            3. Dán toàn bộ mã trong file `google_apps_script.js` vào rồi bấm **Lưu**.
            4. Bấm nút màu xanh **Triển khai (Deploy)** -> **Tổ chức triển khai mới (New deployment)**.
            5. Chọn loại **Ứng dụng web (Web app)**:
               - *Thực thi dưới dạng:* **Tôi (tài khoản của bạn)**
               - *Người có quyền truy cập:* **Bất kỳ ai (Anyone)**
            6. Bấm **Triển khai** rồi copy URL dán vào ô bên trên!
            """)
    else:
        method_key = "service_account"
        cred_file = st.file_uploader("Tải lên file credentials.json:", type=["json"])
        spreadsheet_id = st.text_input(
            "Spreadsheet ID hoặc URL:",
            value=cfg.get("spreadsheet_id", "")
        )
        sheet_name = st.text_input(
            "Tên Sheet (Tab):",
            value=cfg.get("sheet_name", "Trang tính1")
        )

    if st.button("💾 Lưu cấu hình"):
        cfg["gemini_api_key"] = api_key
        cfg["model_name"] = model_name
        cfg["method"] = method_key
        cfg["webhook_url"] = webhook_url
        cfg["spreadsheet_id"] = spreadsheet_id
        cfg["sheet_name"] = sheet_name
        save_config(cfg)
        st.success("Đã lưu cấu hình thành công!")

# ----------------- GIAO DIỆN CHÍNH -----------------
st.title("📑 AI Đọc Hình Ảnh & Tự Động Điền Google Sheet")
st.markdown("""
Công cụ tự động phân tích ảnh chụp danh sách tác vụ (Task list / RIP Queue), trích xuất **任务名称** và **开始时间**,
nhận diện các dòng **bị gạch ngang** để tự động gạch ngang và **tô đỏ** trên Google Sheet.
""")

col1, col2 = st.columns([1, 1])

with col1:
    st.subheader("1. Tải ảnh lên")
    uploaded_file = st.file_uploader(
        "Kéo thả hoặc chọn ảnh chụp màn hình:",
        type=["png", "jpg", "jpeg", "webp", "bmp"]
    )
    
    image = None
    if uploaded_file is not None:
        try:
            image = Image.open(uploaded_file)
            st.image(image, caption="Ảnh bạn đã tải lên", use_container_width=True)
        except Exception as e:
            st.error(f"Không thể mở ảnh: {e}")

    # Nút trích xuất
    can_extract = uploaded_file is not None and bool(api_key.strip())
    if not api_key.strip():
        st.warning("⚠️ Vui lòng nhập Gemini API Key ở thanh bên trái trước khi bắt đầu.")

    if st.button("🚀 Bắt đầu đọc hình ảnh bằng AI", disabled=not can_extract, type="primary"):
        with st.spinner("Đang sử dụng AI phân tích hình ảnh và nhận diện nét gạch ngang..."):
            try:
                t0 = time.time()
                items, used_model = extract_tasks_from_image(image, api_key=api_key, model_name=model_name)
                elapsed = round(time.time() - t0, 2)
                if not items:
                    st.error("Không tìm thấy dữ liệu tác vụ nào trong ảnh.")
                else:
                    st.session_state["extracted_items"] = items
                    if used_model != model_name:
                        st.warning(f"⚠️ Model '{model_name}' đã hết hạn ngạch ngày (Quota 20 lượt/ngày). Tool đã tự động chuyển sang '{used_model}' thành công!")
                    st.success(f"⚡ Trích xuất thành công {len(items)} dòng chỉ trong **{elapsed} giây** (Mô hình: `{used_model}`)!")
            except Exception as e:
                st.error(f"Lỗi: {e}")

with col2:
    st.subheader("2. Kết quả nhận diện & Chỉnh sửa")
    
    if "extracted_items" in st.session_state and st.session_state["extracted_items"]:
        items = st.session_state["extracted_items"]
        
        # Tạo dataframe cho người dùng xem và sửa
        df = pd.DataFrame(items)
        df.rename(columns={
            "task_name": "任务名称",
            "start_time": "开始时间",
            "is_strikethrough": "Bị gạch ngang"
        }, inplace=True)
        
        st.caption("💡 Bạn có thể chỉnh sửa trực tiếp nội dung hoặc tick chọn lại cột 'Bị gạch ngang' bên dưới trước khi điền vào Sheet:")
        
        edited_df = st.data_editor(
            df,
            num_rows="dynamic",
            use_container_width=True,
            column_config={
                "任务名称": st.column_config.TextColumn("任务名称 (Tên tác vụ)", width="large"),
                "开始时间": st.column_config.TextColumn("开始时间 (Thời gian)", width="medium"),
                "Bị gạch ngang": st.column_config.CheckboxColumn("Bị gạch ngang (Tô đỏ)", default=False)
            }
        )

        st.divider()
        st.subheader("3. Điền vào Google Sheet")
        
        # Thống kê nhanh
        strikethrough_count = edited_df["Bị gạch ngang"].sum()
        st.info(f"📊 Tổng cộng: **{len(edited_df)} dòng** | Có **{strikethrough_count} dòng** bị gạch ngang & sẽ được tô đỏ.")
        
        if st.button("📤 Ghi dữ liệu vào Google Sheet", type="primary"):
            # Chuyển DataFrame ngược lại list dict
            rows_to_send = []
            for _, r in edited_df.iterrows():
                rows_to_send.append({
                    "task_name": str(r["任务名称"]),
                    "start_time": str(r["开始时间"]),
                    "is_strikethrough": bool(r["Bị gạch ngang"])
                })

            with st.spinner("Đang đẩy dữ liệu lên Google Sheet và định dạng màu..."):
                if "Webhook" in method:
                    if not webhook_url.strip():
                        st.error("Vui lòng nhập URL Google Apps Script Webhook ở thanh bên trái!")
                    else:
                        result = send_via_webhook(webhook_url.strip(), rows_to_send)
                        if result["success"]:
                            st.balloons()
                            st.success(f"🎉 {result['message']}")
                        else:
                            st.error(f"❌ {result['message']}")
                else:
                    cred_path = "credentials.json"
                    if cred_file is not None:
                        with open(cred_path, "wb") as f:
                            f.write(cred_file.getbuffer())
                    
                    if not os.path.exists(cred_path):
                        st.error("Vui lòng tải lên file credentials.json!")
                    elif not spreadsheet_id.strip():
                        st.error("Vui lòng nhập Spreadsheet ID hoặc URL!")
                    else:
                        result = send_via_service_account(
                            cred_path,
                            spreadsheet_id.strip(),
                            sheet_name.strip(),
                            rows_to_send
                        )
                        if result["success"]:
                            st.balloons()
                            st.success(f"🎉 {result['message']}")
                        else:
                            st.error(f"❌ {result['message']}")
    else:
        st.info("👈 Hãy tải ảnh lên và bấm nút **'Bắt đầu đọc hình ảnh bằng AI'** để hiển thị bảng dữ liệu ở đây.")

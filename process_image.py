import os
import sys
import json

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from extractor import extract_tasks_from_image
from sheets_sync import send_via_webhook, send_via_service_account

def main():
    if len(sys.argv) < 2:
        print("Cú pháp sử dụng: python process_image.py <duong_dan_anh>")
        sys.exit(1)

    image_path = sys.argv[1]
    if not os.path.exists(image_path):
        print(f"Lỗi: Không tìm thấy file ảnh tại '{image_path}'")
        sys.exit(1)

    # Đọc cấu hình từ config.json hoặc biến môi trường
    config_file = "config.json"
    cfg = {}
    if os.path.exists(config_file):
        with open(config_file, "r", encoding="utf-8") as f:
            cfg = json.load(f)

    api_key = os.environ.get("GEMINI_API_KEY") or cfg.get("gemini_api_key")
    if not api_key:
        print("Lỗi: Chưa cấu hình GEMINI_API_KEY. Vui lòng thêm vào config.json hoặc đặt biến môi trường GEMINI_API_KEY.")
        sys.exit(1)

    print(f"[*] Đang dùng Gemini Vision đọc ảnh '{image_path}'...")
    try:
        items, used_model = extract_tasks_from_image(image_path, api_key=api_key, model_name=cfg.get("model_name", "gemini-2.5-flash"))
        print(f"[+] Trích xuất thành công {len(items)} dòng (Sử dụng model: {used_model}):")
        for idx, it in enumerate(items, 1):
            strikethrough_tag = " [BỊ GẠCH NGANG - TÔ ĐỎ]" if it["is_strikethrough"] else ""
            print(f"  {idx}. {it['task_name']} | {it['start_time']}{strikethrough_tag}")

        method = cfg.get("method", "webhook")
        if method == "webhook" and cfg.get("webhook_url"):
            print("[*] Đang gửi dữ liệu đến Google Sheet qua Apps Script Webhook...")
            res = send_via_webhook(cfg["webhook_url"], items)
            print(f"[+] Kết quả: {res['message']}")
        elif method == "service_account" and os.path.exists("credentials.json") and cfg.get("spreadsheet_id"):
            print("[*] Đang gửi dữ liệu đến Google Sheet qua Service Account...")
            res = send_via_service_account(
                "credentials.json",
                cfg["spreadsheet_id"],
                cfg.get("sheet_name", ""),
                items
            )
            print(f"[+] Kết quả: {res['message']}")
        else:
            print("[i] Chưa cấu hình Google Sheet webhook_url hoặc credentials.json trong config.json. Dữ liệu chỉ hiển thị trên màn hình.")

    except Exception as e:
        print(f"[-] Đã xảy ra lỗi: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()

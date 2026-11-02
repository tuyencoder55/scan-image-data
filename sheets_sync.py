import json
from typing import List, Dict, Any
import requests

def send_via_webhook(webhook_url: str, rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Gửi dữ liệu trực tiếp đến Google Apps Script Web App URL.
    Không cần cài đặt Google Cloud Project hay Service Account phức tạp.
    """
    if not webhook_url or not webhook_url.startswith("http"):
        return {"success": False, "message": "URL Google Apps Script Webhook không hợp lệ."}

    payload = {"rows": rows}
    try:
        response = requests.post(
            webhook_url,
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=30,
            allow_redirects=True
        )
        try:
            res_json = response.json()
            if res_json.get("status") == "success":
                return {
                    "success": True,
                    "message": res_json.get("message", "Ghi vào Google Sheet thành công!"),
                    "inserted": res_json.get("inserted", len(rows))
                }
            else:
                return {
                    "success": False,
                    "message": f"Apps Script báo lỗi: {res_json.get('message', response.text)}"
                }
        except Exception:
            if response.status_code == 200:
                return {"success": True, "message": "Đã gửi dữ liệu thành công đến Google Sheet!"}
            return {
                "success": False,
                "message": f"Mã phản hồi từ Google: {response.status_code}. Phản hồi: {response.text[:200]}"
            }
    except Exception as e:
        return {"success": False, "message": f"Lỗi kết nối đến Google Apps Script: {str(e)}"}

def send_via_service_account(
    credentials_path: str,
    spreadsheet_id_or_url: str,
    sheet_name: str,
    rows: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """
    Gửi dữ liệu qua Google Sheets API sử dụng Service Account JSON credentials.
    """
    try:
        import gspread
        gc = gspread.service_account(filename=credentials_path)
        
        if spreadsheet_id_or_url.startswith("http"):
            sh = gc.open_by_url(spreadsheet_id_or_url)
        else:
            sh = gc.open_by_key(spreadsheet_id_or_url)
            
        if sheet_name:
            worksheet = sh.worksheet(sheet_name)
        else:
            worksheet = sh.sheet1

        # Kiểm tra tiêu đề
        existing_values = worksheet.get_all_values()
        start_row = len(existing_values) + 1
        
        if len(existing_values) == 0:
            worksheet.append_row(["任务名称", "开始时间"])
            start_row = 2

        # Chuẩn bị dữ liệu ghi
        data_to_append = [[r["task_name"], r["start_time"]] for r in rows]
        worksheet.append_rows(data_to_append)

        # Định dạng dòng gạch ngang và tô đỏ
        requests_list = []
        for i, r in enumerate(rows):
            current_row_idx = (start_row - 1) + i  # 0-indexed cho API
            if r.get("is_strikethrough"):
                requests_list.append({
                    "repeatCell": {
                        "range": {
                            "sheetId": worksheet.id,
                            "startRowIndex": current_row_idx,
                            "endRowIndex": current_row_idx + 1,
                            "startColumnIndex": 0,
                            "endColumnIndex": 2
                        },
                        "cell": {
                            "userEnteredFormat": {
                                "textFormat": {
                                    "strikethrough": True,
                                    "foregroundColor": {"red": 0.77, "green": 0.13, "blue": 0.12} # #C5221F
                                },
                                "backgroundColor": {"red": 0.99, "green": 0.91, "blue": 0.90} # #FCE8E6
                            }
                        },
                        "fields": "userEnteredFormat(textFormat(strikethrough,foregroundColor),backgroundColor)"
                    }
                })

        if requests_list:
            sh.batch_update({"requests": requests_list})

        return {
            "success": True,
            "message": f"Đã điền thành công {len(rows)} dòng vào Google Sheet qua Service Account!"
        }
    except Exception as e:
        return {"success": False, "message": f"Lỗi Google Sheets API: {str(e)}"}

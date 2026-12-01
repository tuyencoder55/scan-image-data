import io
import os
import json
import base64
from urllib.parse import parse_qs
from typing import List, Dict, Any, Optional
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from PIL import Image
from pydantic import BaseModel, Field
from google import genai
from google.genai import types
import requests

app = FastAPI(title="AI Image to Google Sheets API", version="1.0.1")


class VercelPathRewriteMiddleware:
    """Khôi phục đường dẫn gốc khi Vercel rewrite /api/(.*) -> /api/index.py?__path=$1."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope.get("type") == "http":
            raw_qs = scope.get("query_string", b"").decode("utf-8", errors="ignore")
            qs = parse_qs(raw_qs)
            rewritten = qs.get("__path", [None])[0]
            if rewritten:
                clean = rewritten.strip("/")
                scope = dict(scope)
                scope["path"] = f"/api/{clean}"
        await self.app(scope, receive, send)


app.add_middleware(VercelPathRewriteMiddleware)

# Cấu hình CORS để cho phép frontend gọi từ bất kỳ domain nào
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class TaskItem(BaseModel):
    task_name: str = Field(description="Tên tác vụ")
    start_time: str = Field(description="Thời gian bắt đầu")
    is_strikethrough: bool = Field(description="True nếu chữ có nét gạch ngang qua, False nếu bình thường.")


class TaskExtraction(BaseModel):
    items: List[TaskItem]


class SyncRequest(BaseModel):
    webhook_url: str
    rows: List[Dict[str, Any]]


SYSTEM_PROMPT = """Chuyên gia OCR & phân tích ảnh. Đọc danh sách tác vụ từ trên xuống dưới:
1. task_name: Tên tác vụ (bỏ icon nhánh cây/thư mục).
2. start_time: Chuỗi thời gian bên phải (ví dụ: '今天 13:58', '2026/10/09 11:00').
3. is_strikethrough: True nếu dòng đó có nét gạch ngang xuyên qua chữ (chữ gạch bỏ / strikethrough), False nếu không.
Trả về đúng cấu trúc JSON yêu cầu."""


def _prepare_image_bytes(image: Image.Image) -> bytes:
    if image.mode != "RGB":
        image = image.convert("RGB")
    max_dim = 1600
    w, h = image.size
    if max(w, h) > max_dim:
        scale = max_dim / max(w, h)
        image = image.resize((int(w * scale), int(h * scale)), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    image.save(buf, format="JPEG", quality=90, optimize=True)
    return buf.getvalue()


@app.get("/api/health")
@app.get("/health")
def health():
    return {"status": "ok", "service": "AI Sheet Vision API"}


@app.post("/api/extract")
@app.post("/extract")
async def extract_api(
    file: Optional[UploadFile] = File(None),
    image_base64: Optional[str] = Form(None),
    api_key: str = Form(...),
    model_name: str = Form("gemini-3.5-flash-lite")
):
    """
    Nhận diện văn bản và dòng gạch ngang từ ảnh bằng Gemini Vision API.
    """
    if not api_key or not api_key.strip():
        raise HTTPException(status_code=400, detail="Vui lòng cung cấp Gemini API Key.")

    # Đọc ảnh từ file upload hoặc base64
    image = None
    if file:
        file_bytes = await file.read()
        image = Image.open(io.BytesIO(file_bytes))
    elif image_base64:
        if "," in image_base64:
            image_base64 = image_base64.split(",")[1]
        decoded = base64.b64decode(image_base64)
        image = Image.open(io.BytesIO(decoded))
    else:
        raise HTTPException(status_code=400, detail="Không tìm thấy dữ liệu hình ảnh.")

    # Nén ảnh
    jpeg_bytes = _prepare_image_bytes(image)
    image_part = types.Part.from_bytes(data=jpeg_bytes, mime_type="image/jpeg")
    prompt = "Trích xuất toàn bộ tác vụ trong ảnh: task_name, start_time, is_strikethrough."

    client = genai.Client(api_key=api_key.strip())

    # Danh sách model thử nghiệm theo thứ tự ưu tiên
    model_candidates = [model_name]
    for m in ["gemini-3.5-flash-lite", "gemini-flash-lite-latest", "gemini-3.8-flash"]:
        if m not in model_candidates:
            model_candidates.append(m)

    last_error = None
    for curr_model in model_candidates:
        configs = [
            types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                response_mime_type="application/json",
                response_schema=TaskExtraction,
                temperature=0.1,
                thinking_config=types.ThinkingConfig(thinking_budget=0)
            ),
            types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                response_mime_type="application/json",
                response_schema=TaskExtraction,
                temperature=0.1
            )
        ]
        for cfg in configs:
            try:
                response = client.models.generate_content(
                    model=curr_model,
                    contents=[image_part, prompt],
                    config=cfg
                )
                if response.text:
                    data = json.loads(response.text)
                    items = data.get("items", []) if isinstance(data, dict) else data
                    return {
                        "status": "success",
                        "items": items,
                        "model_used": curr_model,
                        "count": len(items)
                    }
            except Exception as e:
                err_str = str(e)
                last_error = err_str
                if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str or "quota" in err_str.lower():
                    break
                continue

    raise HTTPException(status_code=500, detail=f"Lỗi AI xử lý ảnh: {last_error}")


@app.post("/api/sync")
@app.post("/sync")
def sync_to_google_sheet(req: SyncRequest):
    """
    Gửi dữ liệu đã trích xuất đến Google Apps Script Webhook.
    """
    if not req.webhook_url or not req.webhook_url.startswith("http"):
        raise HTTPException(status_code=400, detail="URL Webhook Google Apps Script không hợp lệ.")

    try:
        response = requests.post(
            req.webhook_url,
            json={"rows": req.rows},
            headers={"Content-Type": "application/json"},
            timeout=35,
            allow_redirects=True
        )
        if "accounts.google.com" in response.url:
            raise HTTPException(
                status_code=403,
                detail="Apps Script yêu cầu đăng nhập. Hãy chọn quyền truy cập 'Bất kỳ ai (Anyone)' khi Deploy Web App."
            )
        try:
            res_json = response.json()
            if res_json.get("status") == "success":
                return {
                    "status": "success",
                    "message": res_json.get("message", "Ghi vào Google Sheet thành công!"),
                    "inserted": res_json.get("inserted", len(req.rows))
                }
            else:
                return {
                    "status": "error",
                    "message": res_json.get("message", response.text)
                }
        except Exception:
            content_type = response.headers.get("Content-Type", "")
            if response.status_code == 200 and "text/html" not in content_type:
                return {"status": "success", "message": "Đã điền thành công vào Google Sheet!"}
            raise HTTPException(
                status_code=502,
                detail=f"Google Apps Script không trả về JSON hợp lệ (HTTP {response.status_code}). Vui lòng kiểm tra lại bản triển khai Web App."
            )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi kết nối Webhook: {str(e)}")


# Chỉ mount static files khi chạy local qua uvicorn (trên Vercel static được CDN phục vụ trực tiếp)
if not os.environ.get("VERCEL"):
    from fastapi.staticfiles import StaticFiles

    public_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "public")
    if os.path.exists(public_dir):
        app.mount("/", StaticFiles(directory=public_dir, html=True), name="static")
    elif os.path.exists("public"):
        app.mount("/", StaticFiles(directory="public", html=True), name="static")

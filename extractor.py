import io
import json
import re
from typing import List, Dict, Any, Union
from PIL import Image
from pydantic import BaseModel, Field
from google import genai
from google.genai import types

class TaskItem(BaseModel):
    task_name: str = Field(description="Tên tác vụ")
    start_time: str = Field(description="Thời gian bắt đầu ở cột bên phải")
    is_strikethrough: bool = Field(description="True nếu chữ có nét gạch ngang qua (strikethrough / crossed out), False nếu chữ bình thường.")

class TaskExtraction(BaseModel):
    items: List[TaskItem]

SYSTEM_PROMPT = """Chuyên gia OCR & phân tích ảnh. Đọc danh sách tác vụ từ trên xuống dưới:
1. task_name: Tên tác vụ (bỏ icon nhánh cây/thư mục).
2. start_time: Chuỗi thời gian bên phải (ví dụ: '今天 13:58', '2026/10/09 11:00').
3. is_strikethrough: True nếu dòng đó có nét gạch ngang xuyên qua chữ (chữ gạch bỏ / strikethrough), False nếu không.
Trả về đúng cấu trúc JSON yêu cầu."""

def _prepare_image_part(image_input: Union[str, Image.Image]) -> types.Part:
    """
    Tiền xử lý và nén ảnh sang JPEG tối ưu dung lượng (giảm 80-90% thời gian tải ảnh lên mạng).
    """
    if isinstance(image_input, str):
        img = Image.open(image_input)
    else:
        img = image_input

    # Chuyển RGBA / Palette sang RGB
    if img.mode != "RGB":
        img = img.convert("RGB")

    # Giới hạn kích thước tối đa 1600px để giữ nguyên độ nét chữ nhưng không lãng phí băng thông
    max_dim = 1600
    w, h = img.size
    if max(w, h) > max_dim:
        scale = max_dim / max(w, h)
        img = img.resize((int(w * scale), int(h * scale)), Image.Resampling.LANCZOS)

    # Nén JPEG in-memory
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90, optimize=True)
    return types.Part.from_bytes(data=buf.getvalue(), mime_type="image/jpeg")

def extract_tasks_from_image(
    image_input: Union[str, Image.Image],
    api_key: str,
    model_name: str = "gemini-3.5-flash-lite"
) -> tuple[List[Dict[str, Any]], str]:
    """
    Sử dụng Gemini Vision tối ưu tốc độ cao (nén ảnh + thinking_budget=0).
    Tự động chuyển đổi sang model khác nếu gặp lỗi giới hạn hạn ngạch (429 Quota Exceeded).
    Trả về: (danh_sách_items, model_thực_sự_được_dùng)
    """
    if not api_key or not api_key.strip():
        raise ValueError("Vui lòng cung cấp Gemini API Key.")

    client = genai.Client(api_key=api_key.strip())
    image_part = _prepare_image_part(image_input)
    prompt = "Trích xuất toàn bộ tác vụ trong ảnh: task_name, start_time, is_strikethrough."

    # Danh sách các model hoạt động tốt nhất hiện nay (tránh model deprecated hoặc hết quota)
    model_candidates = [model_name]
    fallback_pool = ["gemini-3.5-flash-lite", "gemini-flash-lite-latest", "gemini-3.8-flash"]
    for m in fallback_pool:
        if m not in model_candidates:
            model_candidates.append(m)

    last_error = None

    for current_model in model_candidates:
        configs_to_try = [
            # Cấu hình 1: Siêu tốc (thinking_budget=0 + Schema JSON)
            types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                response_mime_type="application/json",
                response_schema=TaskExtraction,
                temperature=0.1,
                thinking_config=types.ThinkingConfig(thinking_budget=0)
            ),
            # Cấu hình 2: Schema JSON cơ bản
            types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                response_mime_type="application/json",
                response_schema=TaskExtraction,
                temperature=0.1
            )
        ]

        for config in configs_to_try:
            try:
                response = client.models.generate_content(
                    model=current_model,
                    contents=[image_part, prompt],
                    config=config
                )
                text = response.text
                if text:
                    data = json.loads(text)
                    if isinstance(data, dict) and "items" in data:
                        return data["items"], current_model
                    elif isinstance(data, list):
                        return data, current_model
            except Exception as e:
                err_str = str(e)
                last_error = e
                # Nếu là lỗi 429 Quota Exceeded, ngắt vòng lặp config để chuyển ngay sang model khác
                if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str or "quota" in err_str.lower():
                    break
                continue

    # Nếu tất cả đều không trích xuất được, báo lỗi chi tiết
    if last_error:
        raise RuntimeError(f"Lỗi gọi Gemini API: {str(last_error)}")

    return [], model_name

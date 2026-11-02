/**
 * GOOGLE APPS SCRIPT CHO TOOL AI ĐỌC ẢNH VÀ ĐIỀN VÀO GOOGLE SHEET
 * 
 * Hướng dẫn cài đặt (Chỉ mất 1 phút):
 * 1. Mở Google Sheet của bạn.
 * 2. Trên thanh menu, chọn: Tiện ích mở rộng (Extensions) -> Apps Script.
 * 3. Xóa hết mã cũ trong file Mã.gs (Code.gs) và dán toàn bộ đoạn mã này vào.
 * 4. Bấm "Lưu" (biểu tượng đĩa mềm hoặc Ctrl + S).
 * 5. Bấm nút màu xanh "Triển khai" (Deploy) ở góc trên bên phải -> Chọn "Tổ chức triển khai mới" (New deployment).
 * 6. Bấm vào biểu tượng bánh răng ở mục "Chọn loại" -> Chọn "Ứng dụng web" (Web app).
 * 7. Thiết lập như sau:
 *    - Mô tả: Tool AI điền Sheet
 *    - Thực thi dưới dạng (Execute as): Tôi (tài khoản email của bạn)
 *    - Người có quyền truy cập (Who has access): Bất kỳ ai (Anyone)  <-- Quan trọng để tool gửi được dữ liệu
 * 8. Bấm "Triển khai" (Deploy) -> Cấp quyền nếu Google yêu cầu -> Sao chép URL ứng dụng web (Web App URL).
 * 9. Dán URL này vào Tool AI là xong!
 */

function doPost(e) {
  var lock = LockService.getScriptLock();
  lock.tryLock(10000); // Tránh xung đột khi nhiều request gửi đồng thời
  
  try {
    var contents = e.postData.contents;
    var data = JSON.parse(contents);
    var sheet = SpreadsheetApp.getActiveSpreadsheet().getActiveSheet();
    
    // Nếu sheet còn trống, tạo hàng tiêu đề (Header)
    if (sheet.getLastRow() === 0) {
      var headerRange = sheet.getRange(1, 1, 1, 2);
      headerRange.setValues([["任务名称", "开始时间"]]);
      headerRange.setFontWeight("bold");
      headerRange.setBackground("#E8EAED");
      headerRange.setHorizontalAlignment("center");
      sheet.setFrozenRows(1);
    }
    
    var rows = data.rows; // Mảng chứa các object: { task_name, start_time, is_strikethrough }
    if (!rows || rows.length === 0) {
      return ContentService.createTextOutput(JSON.stringify({
        status: "success",
        message: "Không có dữ liệu để ghi",
        inserted: 0
      })).setMimeType(ContentService.MimeType.JSON);
    }
    
    var startRow = sheet.getLastRow() + 1;
    var values = [];
    
    for (var i = 0; i < rows.length; i++) {
      values.push([rows[i].task_name, rows[i].start_time]);
    }
    
    // Ghi toàn bộ dữ liệu vào bảng
    var targetRange = sheet.getRange(startRow, 1, values.length, 2);
    targetRange.setValues(values);
    targetRange.setVerticalAlignment("middle");
    
    // Căn chỉnh: Cột 任务名称 căn trái, 开始时间 căn giữa
    sheet.getRange(startRow, 1, values.length, 1).setHorizontalAlignment("left");
    sheet.getRange(startRow, 2, values.length, 1).setHorizontalAlignment("center");
    
    // Áp dụng định dạng: Gạch ngang và tô đỏ cho dòng nào bị gạch ngang
    for (var i = 0; i < rows.length; i++) {
      var currentRow = startRow + i;
      var rowRange = sheet.getRange(currentRow, 1, 1, 2);
      
      if (rows[i].is_strikethrough === true || rows[i].is_strikethrough === "true") {
        rowRange.setFontLine("line-through");        // Gạch ngang nội dung
        rowRange.setFontColor("#C5221F");            // Chữ màu đỏ đậm
        rowRange.setBackground("#FCE8E6");          // Tô nền màu đỏ nhạt (dễ nhìn, chuyên nghiệp)
      } else {
        rowRange.setFontLine("none");
        rowRange.setFontColor("#202124");
        rowRange.setBackground("#FFFFFF");
      }
    }
    
    // Tự động căn chỉnh độ rộng cột
    sheet.autoResizeColumn(1);
    sheet.autoResizeColumn(2);
    
    return ContentService.createTextOutput(JSON.stringify({
      status: "success",
      message: "Đã điền thành công " + rows.length + " dòng vào Google Sheet!",
      inserted: rows.length,
      startRow: startRow
    })).setMimeType(ContentService.MimeType.JSON);
    
  } catch (error) {
    return ContentService.createTextOutput(JSON.stringify({
      status: "error",
      message: error.toString()
    })).setMimeType(ContentService.MimeType.JSON);
  } finally {
    lock.releaseLock();
  }
}

// Hàm test thử trực tiếp trong trình soạn thảo Apps Script
function testAppScript() {
  var mockData = {
    postData: {
      contents: JSON.stringify({
        rows: [
          { task_name: "H-4166 trap LMV 1050 SCG", start_time: "今天 13:58", is_strikethrough: false },
          { task_name: "H-3927 trap LMV 1050 V0 SCG 642", start_time: "今天 10:58", is_strikethrough: true }
        ]
      })
    }
  };
  var res = doPost(mockData);
  Logger.log(res.getContent());
}

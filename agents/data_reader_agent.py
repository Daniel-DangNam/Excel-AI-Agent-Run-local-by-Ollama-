import pandas as pd
import pdfplumber
import os

class DataReaderAgent:
    """
    Agent 1: Data Reader & Handler Agent
    Nhiệm vụ:
    - Đọc file gốc (Excel, PDF)
    - Tóm tắt và cắt tỉa dữ liệu tránh tràn RAM
    - Gọi AI cấu trúc hóa thành bảng Markdown chuẩn
    """
    def __init__(self, call_ai_function):
        # Nhận hàm gọi AI local từ app.py truyền vào
        self.call_ai = call_ai_function

    def _read_excel(self, file_path):
        """Đọc file Excel và chống lỗi WinError 32"""
        noi_dung_file = ""
        with pd.ExcelFile(file_path) as xls:
            for sheet in xls.sheet_names:
                df = pd.read_excel(xls, sheet_name=sheet).fillna("")
                noi_dung_file += f"\n--- SHEET: {sheet} ---\n"
                noi_dung_file += df.to_string(index=False) + "\n"
                
        if len(noi_dung_file) > 15000:
            noi_dung_file = noi_dung_file[:15000] + "\n...[Dữ liệu đã được rút gọn để đảm bảo tốc độ AI]..."
        return noi_dung_file

    def _read_pdf(self, file_path):
        """Bóc tách chữ từ file PDF"""
        text_content = ""
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                text = page.extract_text()
                if text: text_content += text + "\n"
        return text_content

    def process_and_clean_data(self, model_name, file_paths):
        """Hàm chính: Nạp danh sách file và xuất ra Markdown sạch"""
        print(">>> [Agent 1 - Data Reader]: Đang đọc file gốc...")
        combined_context = ""
        
        for file_path in file_paths:
            filename = os.path.basename(file_path).replace("temp_", "")
            
            if file_path.endswith('.pdf'):
                data_text = self._read_pdf(file_path)
            else:
                data_text = self._read_excel(file_path)
                
            combined_context += f"\n--- DỮ LIỆU TỪ FILE: {filename} ---\n{data_text}\n"

        print(">>> [Agent 1 - Data Handler]: Đang nhờ AI làm sạch và cấu trúc hóa dữ liệu...")
        system_prompt = (
            "Bạn là Data Agent chuyên nghiệp. Hãy đọc nội dung thô được cung cấp và chuyển đổi nó thành bảng Markdown.\n"
            "YÊU CẦU BẮT BUỘC:\n"
            "1. Sử dụng định dạng bảng Markdown chuẩn với các ký tự thanh đứng `|` để phân tách rõ ràng từng cột.\n"
            "2. Giữ nguyên 100% tên hàng, tên cột và số liệu gốc. Tuyệt đối không viết gộp các hàng dữ liệu.\n"
            "3. KHÔNG thêm bất kỳ nhận xét, lời giải thích hay kết luận nào. Chỉ trả về duy nhất cấu trúc bảng."
        )
        
        # Truyền vào hàm call_ai của app.py
        return self.call_ai(model_name, system_prompt, combined_context)
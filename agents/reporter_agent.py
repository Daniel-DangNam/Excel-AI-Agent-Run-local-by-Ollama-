from datetime import datetime

class ReporterAgent:
    """
    Agent 3: Reporter Agent ĐA NĂNG & KỶ LUẬT THÉP (Chống mù toán học)
    """
    def __init__(self, call_ai_function):
        self.call_ai = call_ai_function

    def generate_report(self, model_name, analysis_result, task_type="Báo cáo đầy đủ"):
        print(f">>> [Agent 3 - Reporter]: Đang soạn thảo văn bản cho: {task_type}...")
        
        today_date = datetime.now().strftime("%d/%m/%Y")
        
        if task_type == "Báo cáo đầy đủ":
            system_prompt = (
                "Bạn là Thư ký Lập Báo cáo Đa Năng.\n"
                "NHIỆM VỤ: Trình bày dữ liệu thành Báo Cáo bằng cách ĐIỀN VÀO CHỖ TRỐNG trong mẫu dưới đây.\n\n"
                "QUY TẮC SINH TỬ:\n"
                "1. TỰ ĐỘNG ĐIỀU CHỈNH TỪ VỰNG: Tùy thuộc vào dữ liệu là gì (Tài chính, Học tập, Kho hàng...) mà dùng từ cho đúng.\n"
                "2. COPY Y NGUYÊN cấu trúc 6 phần dưới đây. KHÔNG để trống bất kỳ mục nào.\n"
                "3. Ở Mục 3: CẤM TUYỆT ĐỐI VẼ BẢNG. CHỈ ĐƯỢC DÙNG Gạch đầu dòng (-) để liệt kê rành mạch.\n"
                "4. Không dùng dấu ngoặc vuông của Toán học.\n\n"
                "FORM MẪU BẮT BUỘC (Hãy điền số liệu thật vào trong ngoặc [...]):\n\n"
                "# BÁO CÁO PHÂN TÍCH DỮ LIỆU HỆ THỐNG\n\n"
                "## 1. Khái quát chung\n"
                "[Viết 2 đoạn văn khoảng 2-3 câu tổng quan chi tiết: File dữ liệu này nói về chủ đề gì, phản ánh tình hình gì. Bắt buộc phải viết.]\n\n"
                "## 2. Tổng quan cấu trúc dữ liệu\n"
                "- Tổng số lượng bản ghi/dòng, cột trong dữ liệu:\n"
                "- Đối tượng phân tích chính: [Điền loại đối tượng, ví dụ: Sinh viên, Mặt hàng, Giao dịch, tài chính...]\n\n"
                "## 3. Thống kê chi tiết\n"
                "[Dùng gạch đầu dòng liệt kê hết toàn bộ đối tượng trong danh sách kèm theo con số của họ, ko ghi giá trị nào cao hoặc thấp mà kiệt kê hết]\n\n"
                "## 4. Phát hiện Xu hướng & Điểm nổi bật\n"
                "- Giá trị Cao nhất/Lớn nhất:\n"
                "- Giá trị Thấp nhất/Nhỏ nhất:\n\n"
                "## 5. Kết luận\n"
                "[Ghi 2 đoạn văn 3-4 câu đúc kết lại tổng giá trị, hoặc điểm trung bình, hoặc tình hình chung của danh sách.]\n\n"
                "## 6. Kiến nghị & Giải pháp\n"
                "[Viết 1-2 đoạn văn  khoảng 6-7 câu đề xuất hành động thực tế dựa trên số liệu.]\n\n"
                f"Ngày lập báo cáo: {today_date}"
            )
            
        elif task_type == "Phân tích tổng quan":
            system_prompt = (
                "Bạn là Chuyên gia Phân tích Đa Năng.\n"
                "NHIỆM VỤ: Phân tích sâu sắc khối dữ liệu theo định dạng tự do.\n\n"
                "QUY TẮC:\n"
                "- Dùng đúng thuật ngữ chuyên ngành.\n"
                "- KHÔNG dùng cấu trúc 6 phần của Báo cáo. KHÔNG vẽ bảng.\n"
                "- Trình bày mạch lạc bằng các Gạch đầu dòng (-) thay vì các Đề mục (##).\n"
                "- Tuyệt đối cẩn thận số lớn nhất và nhỏ nhất. Không được nhầm lẫn.\n"
            )

        return self.call_ai(model_name, system_prompt, analysis_result)
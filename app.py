from flask import Flask, render_template, request, jsonify, send_file
import ollama
import os
import io
import json
import uuid
from datetime import datetime
from docx import Document
import re
from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH

# IMPORT CÁC AGENT
from agents.data_reader_agent import DataReaderAgent
from agents.statistics_agent import StatisticsAnalysisAgent
from agents.reporter_agent import ReporterAgent

app = Flask(__name__)
DB_FILE = 'chat_database.json'
DEFAULT_MODEL = 'qwen2.5:3b' 

# ==========================================
# HÀM BỘ LỌC VĂN BẢN (CHỐNG NÓI NHẢM & LỖI LATEX)
# ==========================================
def remove_junk_lines(text):
    """Tiêu diệt triệt để các câu dẫn thừa thãi của AI"""
    bad_starts = [
        "đoạn văn này", "báo cáo này", "đây là", "dưới đây là", 
        "tuân theo quy tắc", "tóm tắt đầy đủ", "như sau:", "dữ liệu cho thấy",
        "chào bạn", "tôi xin trình bày", "sau đây là"
    ]
    lines = text.split('\n')
    clean = []
    for line in lines:
        cleaned_line = line.strip()
        # Bỏ qua các dòng bắt đầu bằng câu lảm nhảm
        if any(cleaned_line.lower().startswith(b) for b in bad_starts) and not cleaned_line.startswith('#'):
            continue
        clean.append(line)
    return '\n'.join(clean).strip()

def clean_for_web(text):
    """Giữ lại LaTeX để Web (MathJax) render toán học, chỉ xóa câu rác"""
    return remove_junk_lines(text)

def clean_for_word(text):
    """Diệt toàn bộ LaTeX để MS Word không bị dính mã code, xóa câu rác"""
    text = text.replace('\\[', '').replace('\\]', '').replace('\\(', '').replace('\\)', '')
    text = re.sub(r'\\text\{(.*?)\}', r'\1', text)
    text = re.sub(r'\\textbf\{(.*?)\}', r'**\1**', text)
    text = text.replace('VND', 'VND ')
    return remove_junk_lines(text)

# ==========================================
# QUẢN LÝ DATABASE LƯU TRỮ LỊCH SỬ CHAT
# ==========================================
def load_db():
    if not os.path.exists(DB_FILE): return {}
    try:
        with open(DB_FILE, 'r', encoding='utf-8') as f: return json.load(f)
    except: return {}

def save_db(data):
    with open(DB_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

# ==========================================
# GỌI LLM (CORE AI)
# ==========================================
def call_local_llm(model_name, system_prompt, content):
    try:
        response = ollama.chat(
            model=model_name,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": str(content)}
            ],
            options={"temperature": 0.0, "top_p": 0.1, "num_predict": 2048}
        )
        return clean_for_web(response['message']['content'])
    except Exception as e:
        return f"Lỗi gọi LLM: {str(e)}"

def adapter_for_statistics_agent(model_name, system_prompt, user_messages):
    content = "\n".join([msg.get("content", "") for msg in user_messages])
    return call_local_llm(model_name, system_prompt, content)

# ==========================================
# KHỞI TẠO CÁC AGENT
# ==========================================
data_reader_agent = DataReaderAgent(call_local_llm)
statistics_agent = StatisticsAnalysisAgent(adapter_for_statistics_agent)
reporter_agent = ReporterAgent(call_local_llm)

def agent_analyst(model_name, data_extracted, task_type):
    """ÉP AI tư duy và hành văn như con người, che giấu các yếu tố kỹ thuật"""
    print(f">>> [Logic]: Đang xử lý: {task_type}...")
    prompt = (
        f"Bạn là Chuyên gia Phân tích Dữ liệu Cao cấp. Nhiệm vụ: {task_type}.\n"
        "QUY TẮC HÀNH VĂN (BẮT BUỘC):\n"
        "1. KHÔNG COPY MÁY MÓC: Tuyệt đối không bê nguyên các dòng thống kê khô khan (như độ lệch chuẩn, trung vị, giá trị hợp lệ) vào bài. Hãy lấy số liệu (Tổng, Lớn nhất, Nhỏ nhất) lồng ghép thành câu văn nhận định mượt mà.\n"
        "2. CẤM LỘ CODE: Cấm tuyệt đối nhắc đến từ khóa 'Pandas', 'Thống kê toán học', hay 'Dữ liệu gốc' trong bài viết.\n"
        "3. CHỐNG ẢO GIÁC: Không được tự bịa ra các phép chia tỷ trọng hay số liệu không có thật. Chỉ nhận xét dựa trên số lượng có sẵn.\n"
        "4. ĐI THẲNG VÀO VẤN ĐỀ: Không dùng câu mở đầu lảm nhảm."
    )
    return call_local_llm(model_name, prompt, data_extracted)

# ==========================================
# LUỒNG ĐIỀU PHỐI (DÙNG CHO CẢ NÚT BẤM & CHAT)
# ==========================================
def process_data_pipeline(analysis_type, data_clean, selected_model):
    # Dùng Pandas tính toán trước, nhưng đổi tên để AI không bị ám ảnh bởi kỹ thuật
    math_summary = statistics_agent._build_statistical_summary(data_clean)
    combined = f"--- THÔNG TIN CHI TIẾT ---\n{data_clean}\n\n--- KẾT QUẢ TÍNH TOÁN ---\n{math_summary}"

    if analysis_type == 'tong_quan':
        # Yêu cầu viết văn phân tích thực thụ
        logic = agent_analyst(selected_model, combined, "Viết một bài PHÂN TÍCH TỔNG QUAN. Nêu bật xu hướng, đối tượng nào chiếm ưu thế, đánh giá tình hình chung. Viết bằng ngôn ngữ tự nhiên, mạch lạc. KHÔNG dùng cấu trúc 6 phần của báo cáo.")
        return logic
        
    elif analysis_type == 'day_du':
        # Yêu cầu vét cạn dữ liệu đưa vào báo cáo & ÉP SO SÁNH SỐ
        logic = agent_analyst(selected_model, combined, 
            "1. Liệt kê 100% các dòng không bỏ sót. "
            "2. QUAN TRỌNG: Hãy cẩn thận SO SÁNH LỚN BÉ tất cả các con số đang có để tìm ra CHÍNH XÁC đối tượng có giá trị CAO NHẤT và THẤP NHẤT (Ví dụ: 15,000,000 lớn hơn 8,000,000). Tuyệt đối không được sai sót phần toán học này."
        )
        return reporter_agent.generate_report(selected_model, logic, "Báo cáo đầy đủ")
        
    elif analysis_type == 'thong_ke':
        # Chỉ chạy thuật toán Pandas
        return statistics_agent.analyze(model_name=selected_model, data_context=data_clean)
    
    return "Không nhận diện được yêu cầu."

# ==========================================
# CÁC ROUTE API CHÍNH
# ==========================================
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/upload', methods=['POST'])
def upload_file():
    try:
        files = request.files.getlist('files')
        selected_model = request.form.get('model', DEFAULT_MODEL)
        chat_id = request.form.get('chat_id', '')
        analysis_type = request.form.get('analysis_type', 'tong_quan')

        if not chat_id: chat_id = str(uuid.uuid4())
        db = load_db()

        data_clean = ""
        filename_display = "Dữ liệu lịch sử"
        has_new_files = files and len(files) > 0 and files[0].filename != ''

        if not has_new_files:
            if chat_id and chat_id in db and db[chat_id].get("file_data"):
                data_clean = db[chat_id]["file_data"]
                filename_display = db[chat_id]["title"]
            else:
                return jsonify({"error": "Vui lòng tải file lên trước khi phân tích."}), 400
        else:
            file_paths = []
            for file in files:
                if file.filename == '': continue
                file_path = os.path.join("temp_" + file.filename)
                file.save(file_path)
                file_paths.append(file_path)

            filename_display = ", ".join([f.filename for f in files if f.filename])
            data_clean = data_reader_agent.process_and_clean_data(selected_model, file_paths)
            
            for path in file_paths:
                if os.path.exists(path): os.remove(path)

        final_report = process_data_pipeline(analysis_type, data_clean, selected_model)

        if chat_id not in db:
            title = f"Dữ liệu: {filename_display[:25]}..."
            db[chat_id] = {"title": title, "file_data": data_clean, "updated_at": datetime.now().isoformat(), "messages": []}
        else:
            db[chat_id]["file_data"] = data_clean

        # THÔNG BÁO LOG HỆ THỐNG CHUYÊN NGHIỆP
        action_name = "Phân tích tổng quan" if analysis_type == 'tong_quan' else "Báo cáo đầy đủ" if analysis_type == 'day_du' else "Thống kê số liệu"
        
        db[chat_id]["messages"].append({"role": "user", "content": f"⚙️ *Hệ thống ghi nhận lệnh*: **{action_name}**"})
        db[chat_id]["messages"].append({"role": "assistant", "content": final_report})
        db[chat_id]["updated_at"] = datetime.now().isoformat()
        save_db(db)
        
        return jsonify({"message": "Thành công", "report": final_report, "chat_id": chat_id, "title": db[chat_id]["title"]})

    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/chat', methods=['POST'])
def chat():
    try:
        user_msg = request.json.get('message', '').strip()
        selected_model = request.json.get('model', DEFAULT_MODEL)
        chat_id = request.json.get('chat_id', '')

        if not chat_id: chat_id = str(uuid.uuid4())
        db = load_db()
        
        if chat_id not in db:
            db[chat_id] = {"title": user_msg[:30] + "...", "file_data": "", "updated_at": datetime.now().isoformat(), "messages": []}

        chat_session = db[chat_id]
        data_context = chat_session.get("file_data", "")
        
        if not data_context:
            return jsonify({"reply": "⚠️ Hệ thống chưa có dữ liệu. Vui lòng tải file Excel/PDF lên trước nhé!", "chat_id": chat_id})

        chat_session["messages"].append({"role": "user", "content": user_msg})
        
        # ---> NHẬN DIỆN KHUNG CHAT (CHỐNG BẮT NHẦM LỆNH) <---
        msg_lower = user_msg.lower()
        
        # Chỉ tự động chạy nếu người dùng gõ ĐÚNG các cụm từ này ở ĐẦU CÂU
        if msg_lower.startswith(("lập báo cáo", "in báo cáo", "xuất báo cáo")) or msg_lower == "báo cáo":
            ai_reply = process_data_pipeline('day_du', data_context, selected_model)
            
        elif msg_lower.startswith(("phân tích tổng quan", "phân tích file", "đọc file", "đánh giá tổng quan")) or msg_lower == "phân tích":
            ai_reply = process_data_pipeline('tong_quan', data_context, selected_model)
            
        elif msg_lower.startswith("thống kê") or msg_lower == "thống kê":
            ai_reply = process_data_pipeline('thong_ke', data_context, selected_model)
            
        else:
            # XỬ LÝ CÁC CÂU HỎI CHAT BÌNH THƯỜNG (Bảo nó sửa lỗi, hỏi đáp...)
            system_prompt_chat = (
                "Bạn là Siêu Trợ Lý Dữ Liệu Đa Năng.\n"
                f"--- DỮ LIỆU --- \n{data_context}\n---------------\n"
                "QUY TẮC:\n"
                "1. Nếu yêu cầu tính toán (cộng/trừ/nhân/chia): Tự thực hiện phép tính cẩn thận trên con số có thật. Không đoán mò.\n"
                "2. Nếu yêu cầu liệt kê: Rà soát TỪNG DÒNG MỘT, liệt kê dạng gạch đầu dòng, cấm bỏ sót, cấm gộp.\n"
                "3. Trả lời thẳng vào vấn đề, cấm dùng câu dẫn dài dòng. Lắng nghe phản hồi sai sót của người dùng để sửa sai."
            )
            messages_to_send = [{"role": "system", "content": system_prompt_chat}]
            for msg in chat_session["messages"][-5:]:
                messages_to_send.append({"role": msg["role"], "content": msg["content"]})

            response = ollama.chat(model=selected_model, messages=messages_to_send, options={"temperature": 0.0, "top_p": 0.1})
            ai_reply = clean_for_web(response['message']['content'])
        
        chat_session["messages"].append({"role": "assistant", "content": ai_reply})
        chat_session["updated_at"] = datetime.now().isoformat()
        save_db(db)
        
        return jsonify({"reply": ai_reply, "chat_id": chat_id, "title": chat_session["title"]})
        
    except Exception as e:
        return jsonify({"error": f"Lỗi Chat: {str(e)}"}), 500

@app.route('/api/history', methods=['GET'])
def get_history():
    db = load_db()
    history_list = [{"id": k, "title": v.get("title", "Cuộc trò chuyện mới"), "time": v.get("updated_at", "")} for k, v in db.items()]
    history_list.sort(key=lambda x: x["time"], reverse=True)
    return jsonify(history_list)

@app.route('/api/chat/load', methods=['POST'])
def load_chat():
    chat_id = request.json.get('chat_id')
    db = load_db()
    if chat_id in db: return jsonify({"success": True, "chat_data": db[chat_id]})
    return jsonify({"success": False, "error": "Không tìm thấy chat"}), 404

@app.route('/api/chat/delete', methods=['POST'])
def delete_chat():
    chat_id = request.json.get('chat_id')
    db = load_db()
    if chat_id in db:
        del db[chat_id]
        save_db(db)
        return jsonify({"success": True})
    return jsonify({"success": False})

@app.route('/download_docx', methods=['POST'])
def download_docx():
    data = request.json
    # BỘ LỌC CỨNG: Diệt LaTeX tận gốc trước khi đúc thành file Word
    van_ban = clean_for_word(data.get('text', '')) 
    doc = Document()
    
    style = doc.styles['Normal']
    font = style.font
    font.name = 'Times New Roman'
    font.size = Pt(12)

    def add_formatted_paragraph(paragraph, text):
        parts = re.split(r'(\*\*.*?\*\*)', text)
        for part in parts:
            if part.startswith('**') and part.endswith('**'):
                run = paragraph.add_run(part[2:-2])
                run.bold = True
                run.font.name = 'Times New Roman'
            else:
                run = paragraph.add_run(part)
                run.font.name = 'Times New Roman'

    lines = van_ban.split('\n')
    for line in lines:
        line = line.strip()
        if not line: continue
        
        if line.startswith('# '):
            # TIÊU ĐỀ CHÍNH: IN HOA, CĂN GIỮA, IN ĐẬM, CỠ CHỮ 16
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = p.add_run(line.lstrip('#').strip().upper())
            run.bold = True
            run.font.size = Pt(16)
            run.font.name = 'Times New Roman'
            
        elif line.startswith('## '):
            # MỤC LỤC CHÍNH CỦA BÁO CÁO: IN ĐẬM, CỠ CHỮ 14
            clean_text = line.lstrip('#').strip()
            p = doc.add_paragraph()
            run = p.add_run(clean_text)
            run.bold = True
            run.font.size = Pt(14)
            run.font.name = 'Times New Roman'
            
        elif line.startswith('- '):
            # GẠCH ĐẦU DÒNG CHUẨN WORD
            p = doc.add_paragraph(style='List Bullet')
            add_formatted_paragraph(p, line[2:].strip())
            
        else:
            # ĐOẠN VĂN BÌNH THƯỜNG
            p = doc.add_paragraph()
            add_formatted_paragraph(p, line)

    file_stream = io.BytesIO()
    doc.save(file_stream)
    file_stream.seek(0)
    return send_file(
        file_stream, 
        mimetype='application/vnd.openxmlformats-officedocument.wordprocessingml.document', 
        as_attachment=True, 
        download_name='BaoCao_HeThong_AI.docx'
    )

if __name__ == '__main__':
    app.run(debug=True, port=5000)
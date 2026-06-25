// ==========================================
// CẤU HÌNH BIẾN TOÀN CỤC
// ==========================================
const chatBox = document.getElementById('chat-box');
const loading = document.getElementById('loading');
let currentChatId = ""; 
let selectedFilesArray = []; // Hàng đợi file chuẩn bị tải lên
let loadingInterval; 

// Khởi tạo khi trang tải xong
window.onload = () => {
    loadHistoryList();
    startNewChat(); 
};

// ==========================================
// QUẢN LÝ GIAO DIỆN & FILE
// ==========================================
function toggleSidebar() { 
    document.getElementById('sidebar').classList.toggle('hidden'); 
}

function startNewChat() {
    currentChatId = ""; 
    chatBox.innerHTML = `
        <div class="message ai-msg">
            <div class="text-content">Chào bạn! Hãy <b>+ Thêm nguồn tài liệu</b> vào để hệ thống AI bắt đầu phân tích nhé.</div>
        </div>
    `;
    document.getElementById('header-title').innerText = "Excel AI Agent";
    document.querySelectorAll('.history-item').forEach(el => el.classList.remove('active'));
    
    selectedFilesArray = [];
    document.getElementById('file-input').value = '';
    renderSelectedFiles();
}

function handleFileSelect(event) {
    const files = Array.from(event.target.files);
    selectedFilesArray = selectedFilesArray.concat(files);
    renderSelectedFiles();
    event.target.value = ''; 
}

function removeSelectedFile(index) {
    selectedFilesArray.splice(index, 1);
    renderSelectedFiles();
}

function renderSelectedFiles() {
    const listContainer = document.getElementById('selected-files-list');
    listContainer.innerHTML = '';
    
    selectedFilesArray.forEach((file, index) => {
        const div = document.createElement('div');
        div.className = 'selected-file-item';
        let icon = file.name.endsWith('.pdf') ? '📄' : '📊';
        
        div.innerHTML = `
            <div class="file-info">
                <span>${icon}</span>
                <span class="file-name" title="${file.name}">${file.name}</span>
            </div>
            <button class="remove-file-btn" onclick="removeSelectedFile(${index})" title="Gỡ file này">✖</button>
        `;
        listContainer.appendChild(div);
    });
}

// ==========================================
// HIỆU ỨNG MULTI-AGENT LOADING 
// ==========================================
function startAgentLoading(analysisType) {
    loading.style.display = 'block';
    
    if (!document.getElementById('agent-loading-text')) {
        loading.innerHTML = `<div class="spinner"></div><div id="agent-loading-text" style="margin-top:10px; font-weight:bold; color:#1a73e8;">Hệ thống đang khởi động...</div>`;
    }
    
    const loadingText = document.getElementById('agent-loading-text');
    let stages = [];

    if (analysisType === 'tong_quan' || analysisType === 'thong_ke') {
        stages = [
            " Agent 1: Đang làm việc...",
            " Agent 2: Đang làm việc...",
            " Đang hoàn thiện kết quả cuối cùng..."
        ];
    } else { 
        stages = [
            " Agent 1: Đang làm việc...",
            " Agent 2: Đang làm việc...",
            " Agent 3: Đang làm việc..."
        ];
    }
    
    let step = 0;
    loadingText.innerText = stages[step];
    
    if (window.loadingInterval) clearInterval(window.loadingInterval);
    
    window.loadingInterval = setInterval(() => {
        step++;
        if (step < stages.length) {
            loadingText.innerText = stages[step];
        } else {
            clearInterval(window.loadingInterval);
        }
    }, 3000); 
}

function stopAgentLoading() {
    loading.style.display = 'none';
    if (window.loadingInterval) clearInterval(window.loadingInterval);
}

// ==========================================
// GIAO TIẾP VỚI BACKEND (API)
// ==========================================
async function uploadFiles(analysisType, customUserMessage = null) {
    if (selectedFilesArray.length === 0 && currentChatId === "") {
        alert("Vui lòng bấm vào nút '➕ Thêm nguồn tài liệu' để chọn file trước khi yêu cầu!");
        return;
    }

    if (customUserMessage) {
        appendMessage('user', customUserMessage);
    } else {
        let tenHanhDong = analysisType === 'tong_quan' ? "Phân tích tổng quan" : analysisType === 'thong_ke' ? "Thống kê dữ liệu" : "Báo cáo đầy đủ";
        appendMessage('user', `**${tenHanhDong}**`);
    }
    
    startAgentLoading(analysisType);

    const formData = new FormData();
    if (selectedFilesArray.length > 0) {
        selectedFilesArray.forEach(file => { formData.append('files', file); });
    }
    formData.append('chat_id', currentChatId);
    formData.append('analysis_type', analysisType);

    try {
        const response = await fetch('/upload', { method: 'POST', body: formData });
        const data = await response.json();
        
        stopAgentLoading();

        if (data.report) {
            if (data.chat_id) currentChatId = data.chat_id; 
            appendMessage('ai', data.report);
            if (data.title) document.getElementById('header-title').innerText = data.title; 
            loadHistoryList(); 
            
            selectedFilesArray = [];
            renderSelectedFiles();
        } else {
            appendMessage('ai', "Lỗi từ hệ thống: " + (data.error || "Không có phản hồi"));
        }
    } catch (err) {
        stopAgentLoading();
        appendMessage('ai', "Lỗi kết nối đến máy chủ Backend.");
        console.error(err);
    }
}

async function sendMessage() {
    const inputField = document.getElementById('user-input');
    const text = inputField.value.trim();
    if (!text) return;

    // 🔥 AUTO-UPLOAD: Xử lý logic đồng bộ gắt gao giống hệt app.py
    if (selectedFilesArray.length > 0) {
        let autoType = 'tong_quan'; // Mặc định nếu không nhận diện được lệnh cụ thể
        let msgLower = text.toLowerCase();
        
        // Chỉ kích hoạt khi cụm từ nằm đúng ở ĐẦU câu hoặc gõ ĐÚNG CHỮ ĐÓ
        if (msgLower.startsWith("lập báo cáo") || msgLower.startsWith("in báo cáo") || msgLower.startsWith("xuất báo cáo") || msgLower === "báo cáo") {
            autoType = 'day_du';
        } else if (msgLower.startsWith("thống kê") || msgLower === "thống kê") {
            autoType = 'thong_ke';
        } else if (msgLower.startsWith("phân tích tổng quan") || msgLower.startsWith("phân tích file") || msgLower === "phân tích") {
            autoType = 'tong_quan';
        }
        
        inputField.value = '';
        await uploadFiles(autoType, text); 
        return; 
    }

    // LUỒNG CHAT BÌNH THƯỜNG
    appendMessage('user', text);
    inputField.value = '';
    
    loading.style.display = 'block';
    if(document.getElementById('agent-loading-text')) {
        document.getElementById('agent-loading-text').innerText = "AI đang suy nghĩ và phân tích...";
    }

    try {
        const response = await fetch('/chat', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ message: text, chat_id: currentChatId })
        });
        const data = await response.json();
        
        loading.style.display = 'none';

        if (data.reply) {
            if (data.chat_id) currentChatId = data.chat_id; 
            appendMessage('ai', data.reply);
            if (data.title) document.getElementById('header-title').innerText = data.title; 
            loadHistoryList(); 
        } else {
            appendMessage('ai', "Lỗi từ hệ thống: " + (data.error || "Không có phản hồi"));
        }
    } catch (err) {
        loading.style.display = 'none';
        appendMessage('ai', "Lỗi kết nối đến máy chủ.");
    }
}

function handleEnter(event) { 
    if (event.key === "Enter") sendMessage(); 
}

// ==========================================
// QUẢN LÝ LỊCH SỬ CHAT
// ==========================================
async function loadHistoryList() {
    try {
        const response = await fetch('/api/history');
        const historyList = await response.json();
        const historyContainer = document.getElementById('history-list');
        historyContainer.innerHTML = '';

        historyList.forEach(chat => {
            const div = document.createElement('div');
            div.className = `history-item ${chat.id === currentChatId ? 'active' : ''}`;
            div.innerHTML = `
                <span onclick="loadChatContent('${chat.id}', '${chat.title}')">${chat.title}</span>
                <button class="delete-btn" onclick="deleteChat('${chat.id}', event)">❌</button>
            `;
            historyContainer.appendChild(div);
        });
    } catch (err) { 
        console.error("Lỗi tải lịch sử chat:", err); 
    }
}

async function loadChatContent(chatId, title) {
    currentChatId = chatId;
    document.getElementById('header-title').innerText = title;
    
    selectedFilesArray = [];
    renderSelectedFiles();
    loadHistoryList(); 

    try {
        loading.style.display = 'block';
        if(document.getElementById('agent-loading-text')) {
            document.getElementById('agent-loading-text').innerText = "Đang tải dữ liệu...";
        }
        chatBox.innerHTML = ''; 

        const response = await fetch('/api/chat/load', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ chat_id: chatId })
        });
        const data = await response.json();
        loading.style.display = 'none';

        if (data.success && data.chat_data && data.chat_data.messages) {
            data.chat_data.messages.forEach(msg => {
                appendMessage(msg.role === 'user' ? 'user' : 'ai', msg.content);
            });
        }
    } catch (err) {
        loading.style.display = 'none';
        alert("Lỗi tải cuộc trò chuyện");
    }
}

async function deleteChat(chatId, event) {
    event.stopPropagation(); 
    if(!confirm("Bạn có chắc muốn xóa cuộc trò chuyện này?")) return;
    
    try {
        await fetch('/api/chat/delete', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ chat_id: chatId })
        });
        
        if(currentChatId === chatId) startNewChat();
        loadHistoryList();
    } catch (err) {
        console.error("Lỗi xóa chat:", err);
    }
}

// ==========================================
// ĐỊNH DẠNG MARKDOWN & XUẤT BÁO CÁO
// ==========================================
function formatMarkdown(text) {
    let formatted = text.replace(/</g, "&lt;").replace(/>/g, "&gt;");
    formatted = formatted.replace(/^### (.*$)/gim, '<h3 style="color:#1a73e8; margin-top:15px;">$1</h3>');
    formatted = formatted.replace(/^## (.*$)/gim, '<h2 style="color:#1a73e8; border-bottom: 1px solid #ddd; padding-bottom: 5px; margin-top:15px;">$1</h2>');
    formatted = formatted.replace(/^# (.*$)/gim, '<h1 style="color:#1a73e8; text-align:center; text-transform:uppercase;">$1</h1>');
    formatted = formatted.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
    formatted = formatted.replace(/\*(.*?)\*/g, '<em>$1</em>');
    formatted = formatted.replace(/\n/g, '<br>');
    return formatted;
}

function appendMessage(sender, text) {
    const msgDiv = document.createElement('div');
    msgDiv.className = `message ${sender === 'user' ? 'user-msg' : 'ai-msg'}`;
    const formattedText = formatMarkdown(text);
    
    if (sender === 'ai') {
        msgDiv.innerHTML = `
            <div class="text-content" id="report-content-${Date.now()}">${formattedText}</div>
            <div class="action-buttons">
                <span class="btn-action" onclick="copyText(this)">📋 Sao chép</span>
                <span class="btn-action" onclick="downloadDocx(this)">📝 Tải Word</span>
                <span class="btn-action" onclick="downloadPdf(this)">📄 Tải PDF</span>
            </div>
        `;
    } else {
        msgDiv.innerHTML = `<div class="text-content">${formattedText}</div>`;
    }
    
    chatBox.appendChild(msgDiv);
    chatBox.scrollTop = chatBox.scrollHeight; 

    // Render Toán Học (LaTeX) nếu có
    if (window.MathJax) {
        MathJax.typesetPromise([msgDiv]).catch((err) => console.error('MathJax Error:', err));
    }
}

function copyText(btn) {
    const htmlContent = btn.closest('.message').querySelector('.text-content').innerHTML;
    const tempDiv = document.createElement("div");
    tempDiv.innerHTML = htmlContent.replace(/<br>/g, "\n");
    const text = tempDiv.innerText;

    navigator.clipboard.writeText(text).then(() => {
        btn.innerText = "✅ Đã sao chép!";
        setTimeout(() => { btn.innerText = "📋 Sao chép"; }, 2000);
    });
}

async function downloadDocx(btn) {
    btn.innerText = "⏳ Đang tải...";
    const htmlContent = btn.closest('.message').querySelector('.text-content').innerHTML;
    const tempDiv = document.createElement("div");
    tempDiv.innerHTML = htmlContent.replace(/<br>/g, "\n");
    const rawText = tempDiv.innerText;
    
    try {
        const response = await fetch('/download_docx', {
            method: 'POST', 
            headers: { 'Content-Type': 'application/json' }, 
            body: JSON.stringify({ text: rawText })
        });
        
        if (response.ok) {
            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a'); 
            a.href = url; 
            a.download = 'BaoCao_HeThong_AI.docx';
            document.body.appendChild(a); 
            a.click(); 
            a.remove();
        } else {
            alert("Lỗi khi tạo file Word từ Server.");
        }
    } catch (err) { 
        alert("Lỗi kết nối khi tải Word."); 
    } finally {
        btn.innerText = "📝 Tải Word";
    }
}

function downloadPdf(btn) {
    btn.innerText = "⏳ Đang tải...";
    const textContentElement = btn.closest('.message').querySelector('.text-content');
    
    const element = document.createElement('div');
    element.style = "padding: 40px; color: #000; background: #fff; font-family: Arial, sans-serif; line-height: 1.6;";
    element.innerHTML = `
        <h2 style="text-align:center; color:#1a73e8; margin-bottom:20px; text-transform: uppercase;">BÁO CÁO PHÂN TÍCH DỮ LIỆU</h2>
        <hr style="margin-bottom: 20px;">
        <div>${textContentElement.innerHTML}</div>
    `;
    
    const opt = {
        margin:       15,
        filename:     'BaoCao_HeThong_AI.pdf',
        image:        { type: 'jpeg', quality: 0.98 },
        html2canvas:  { scale: 2, useCORS: true },
        jsPDF:        { unit: 'mm', format: 'a4', orientation: 'portrait' }
    };
    
    html2pdf().set(opt).from(element).save().then(() => {
        btn.innerText = "📄 Tải PDF";
    });
}
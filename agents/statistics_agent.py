import pandas as pd
from io import StringIO
import re


class StatisticsAnalysisAgent:
    """
    Agent 2: Statistics Analysis Agent
    Người thực hiện: Phùng Hoàng Anh

    Nhiệm vụ:
    - Nhận dữ liệu đã được Data Reader Agent đọc/trích xuất.
    - Chuyển dữ liệu thành DataFrame nếu có thể.
    - Dùng Pandas để tính toán thống kê thật.
    - Có xử lý riêng cho dữ liệu thu/chi để tránh cộng sai tổng thu, tổng chi, lợi nhuận.
    - Dùng LLM để diễn giải kết quả thống kê bằng tiếng Việt.
    """

    def __init__(self, call_ai_function):
        """
        call_ai_function là hàm gọi LLM từ app.py.
        Ví dụ: call_ai_api(model_name, system_prompt, user_messages)
        """
        self.call_ai = call_ai_function

    def analyze(self, model_name, data_context):
        """
        Hàm chính của Agent.

        Input:
            - model_name: tên model local, ví dụ qwen2.5:3b hoặc llama3.2:1b
            - data_context: dữ liệu đã được Data Reader Agent đọc từ Excel/PDF

        Output:
            - Báo cáo phân tích số liệu bằng tiếng Việt
        """

        statistical_summary = self._build_statistical_summary(data_context)

        system_prompt = """
Bạn là Statistics Analysis Agent trong hệ thống multi-agent phân tích dữ liệu Excel/PDF.

Vai trò của bạn:
- Nhận kết quả dữ liệu đã được Data Reader Agent đọc từ file Excel/PDF.
- Chỉ diễn giải dựa trên phần thống kê đã được Python/Pandas tính toán sẵn.
- Diễn giải ý nghĩa các con số bằng tiếng Việt rõ ràng, dễ hiểu.
- Phát hiện xu hướng, chênh lệch nổi bật, giá trị cao nhất/thấp nhất, dữ liệu thiếu hoặc điểm bất thường nếu có.
- Không bịa thêm số liệu không có trong dữ liệu.
- Nếu dữ liệu không đủ để kết luận, hãy nói rõ là dữ liệu chưa đủ.

Quy tắc đặc biệt với dữ liệu thu chi:
- Không được cộng chung tiền thu, tiền chi, tổng thu, tổng chi và lợi nhuận.
- Chỉ tính tổng thu từ các dòng có loại giao dịch là Thu.
- Chỉ tính tổng chi từ các dòng có loại giao dịch là Chi.
- Lợi nhuận = Tổng thu - Tổng chi.
- Các dòng Tổng tiền thu, Tổng tiền chi, Lợi nhuận là dòng tổng hợp, chỉ dùng để đối chiếu.
- Không được xem các dòng tổng hợp là giao dịch thật.
- Giá trị lớn nhất/nhỏ nhất của giao dịch chỉ xét trên các dòng giao dịch thật.

Yêu cầu đầu ra:
1. Tổng quan dữ liệu
2. Các chỉ số thống kê quan trọng
3. Giá trị lớn nhất và nhỏ nhất đáng chú ý
4. Dữ liệu thiếu hoặc bất thường nếu có
5. Nhận xét/kết luận ngắn gọn
"""

        user_content = f"""
Dưới đây là kết quả thống kê đã được Python/Pandas tính toán:

{statistical_summary}

Dưới đây là một phần dữ liệu gốc đã được Data Reader Agent trích xuất:

{data_context[:8000]}

Hãy viết báo cáo phân tích số liệu bằng tiếng Việt dựa trên các thông tin trên.
Không tự tính lại số liệu khác với phần Python/Pandas đã cung cấp.
"""

        return self.call_ai(
            model_name=model_name,
            system_prompt=system_prompt,
            user_messages=[
                {
                    "role": "user",
                    "content": user_content
                }
            ]
        )

    def _build_statistical_summary(self, data_context):
        """
        Tạo bản thống kê trung gian.

        Luồng xử lý:
        1. Tách dữ liệu theo từng sheet nếu có.
        2. Ưu tiên kiểm tra dữ liệu thu/chi dạng text từ PDF.
        3. Nếu không phải thu/chi dạng text, parse thành DataFrame.
        4. Nếu DataFrame là bảng thu/chi, xử lý bằng logic tài chính riêng.
        5. Nếu không phải thu/chi, xử lý thống kê tổng quát.
        """

        if not data_context or not data_context.strip():
            return "Không có dữ liệu đầu vào để phân tích."

        sheets = self._split_sheets(data_context)
        all_results = []

        for sheet_name, sheet_text in sheets.items():

            # Trường hợp PDF bị trích xuất thành text từng dòng.
            finance_text_result = self._analyze_finance_table_from_text(sheet_name, sheet_text)
            if finance_text_result is not None:
                all_results.append(finance_text_result)
                continue

            # Trường hợp dữ liệu có thể parse thành bảng/DataFrame.
            df = self._parse_sheet_text(sheet_text)

            if df is None or df.empty:
                all_results.append(
                    f"\n--- Sheet: {sheet_name} ---\nKhông đọc được dữ liệu dạng bảng từ sheet này."
                )
                continue

            # Nếu DataFrame là bảng thu chi, xử lý bằng logic riêng.
            if self._is_finance_dataframe(df):
                result = self._analyze_finance_dataframe(sheet_name, df)
            else:
                result = self._analyze_dataframe(sheet_name, df)

            all_results.append(result)

        if not all_results:
            return "Không tìm thấy bảng dữ liệu hợp lệ để phân tích."

        return "\n\n".join(all_results)

    def _split_sheets(self, data_context):
        """
        Tách dữ liệu theo marker --- SHEET: tên sheet ---
        Nếu không có marker sheet, coi toàn bộ là một bảng dữ liệu chung.
        """

        sheets = {}
        current_sheet = "Bảng dữ liệu chung"
        current_lines = []

        for line in data_context.splitlines():
            line_stripped = line.strip()

            if line_stripped.startswith("--- SHEET:") and line_stripped.endswith("---"):
                if current_lines:
                    sheets[current_sheet] = "\n".join(current_lines)

                current_sheet = (
                    line_stripped
                    .replace("--- SHEET:", "")
                    .replace("---", "")
                    .strip()
                )
                current_lines = []
            else:
                current_lines.append(line)

        if current_lines:
            sheets[current_sheet] = "\n".join(current_lines)

        return sheets

    def _parse_sheet_text(self, sheet_text):
        """
        Đọc lại bảng text/Markdown thành DataFrame.

        Hỗ trợ:
        - Bảng Markdown có dấu |
        - Bảng text thường từ df.to_string()
        - Bỏ qua dòng phân cách Markdown như |---|---|
        """

        try:
            clean_lines = []

            for line in sheet_text.splitlines():
                line = line.strip()

                if not line:
                    continue

                # Bỏ qua marker của file hoặc sheet.
                if line.startswith("--- DỮ LIỆU TỪ FILE"):
                    continue
                if line.startswith("--- SHEET:"):
                    continue

                # Bỏ qua dòng gạch ngang Markdown: |---|---| hoặc |:---|---:|
                compact = line.replace(" ", "")
                if compact and all(ch in "-|:" for ch in compact):
                    continue

                # Bóc dấu | ở đầu/cuối nếu là Markdown table.
                if line.startswith("|"):
                    line = line[1:]
                if line.endswith("|"):
                    line = line[:-1]

                clean_lines.append(line.strip())

            if len(clean_lines) < 2:
                return None

            table_text = "\n".join(clean_lines)

            # Nếu có dấu | ở giữa, đọc như Markdown table.
            if "|" in table_text:
                df = pd.read_csv(
                    StringIO(table_text),
                    sep=r"\s*\|\s*",
                    engine="python"
                )
            else:
                # Nếu không có dấu |, đọc theo fixed-width format.
                df = pd.read_fwf(StringIO(table_text))

            df = df.dropna(how="all")
            df.columns = [str(col).strip() for col in df.columns]

            # Chuẩn hóa ô rỗng thành NA để kiểm tra missing tốt hơn.
            df = df.replace(r"^\s*$", pd.NA, regex=True)

            return df

        except Exception as e:
            print(f"Lỗi đọc cấu trúc bảng Pandas: {e}")
            return None

    # =========================================================
    # PHẦN XỬ LÝ RIÊNG CHO BẢNG THU CHI
    # =========================================================

    def _normalize_text(self, value):
        """
        Chuẩn hóa chuỗi để so sánh đơn giản hơn.
        """
        if pd.isna(value):
            return ""

        text = str(value).strip().lower()
        text = re.sub(r"\s+", " ", text)
        return text

    def _clean_money_value(self, value):
        """
        Chuyển giá trị tiền tệ về số.

        Ví dụ:
        - '15,000,000' -> 15000000
        - '15.000.000' -> 15000000
        - '15,000,000 VND' -> 15000000
        """

        if pd.isna(value):
            return None

        text = str(value).strip()

        if not text:
            return None

        text = text.replace("VND", "")
        text = text.replace("VNĐ", "")
        text = text.replace("vnd", "")
        text = text.replace("vnđ", "")
        text = text.replace("$", "")
        text = text.replace("₫", "")
        text = text.strip()

        # Nếu vừa có dấu phẩy vừa có dấu chấm, ưu tiên coi chúng là dấu phân tách hàng nghìn.
        # Ví dụ: 1,200,000 hoặc 1.200.000
        text = text.replace(",", "")
        text = text.replace(".", "")

        number = pd.to_numeric(text, errors="coerce")

        if pd.isna(number):
            return None

        return float(number)

    def _is_summary_label(self, text):
        """
        Kiểm tra một dòng/ô có phải dòng tổng hợp không.
        """

        text = self._normalize_text(text)

        summary_keywords = [
            "tổng tiền thu",
            "tổng thu",
            "doanh thu tổng",
            "tổng tiền chi",
            "tổng chi",
            "chi phí tổng",
            "lợi nhuận",
            "lãi",
            "profit",
            "total revenue",
            "total income",
            "total expense",
            "total cost",
            "net profit"
        ]

        return any(keyword in text for keyword in summary_keywords)

    def _find_column_by_keywords(self, df, keyword_groups):
        """
        Tìm cột dựa trên từ khóa.

        keyword_groups là list các nhóm từ khóa.
        Chỉ cần tên cột chứa một trong các keyword là match.
        """

        for col in df.columns:
            col_text = self._normalize_text(col)

            for keywords in keyword_groups:
                if all(keyword in col_text for keyword in keywords):
                    return col

        return None

    def _is_finance_dataframe(self, df):
        """
        Kiểm tra DataFrame có giống bảng thu/chi không.

        Điều kiện:
        - Có cột loại giao dịch chứa Thu/Chi, hoặc
        - Có cột tiền và trong dữ liệu xuất hiện từ Thu/Chi.
        """

        if df is None or df.empty:
            return False

        type_col = self._find_column_by_keywords(
            df,
            [
                ["loại", "giao"],
                ["loai", "giao"],
                ["thu", "chi"],
                ["type"],
                ["transaction", "type"]
            ]
        )

        amount_col = self._find_column_by_keywords(
            df,
            [
                ["số", "tiền"],
                ["so", "tien"],
                ["amount"],
                ["money"],
                ["vnd"]
            ]
        )

        if amount_col is None:
            return False

        whole_text = " ".join(
            df.astype(str).fillna("").values.flatten().tolist()
        ).lower()

        has_thu_chi_words = bool(re.search(r"\bthu\b|\bchi\b", whole_text, re.IGNORECASE))
        has_summary_words = any(
            keyword in whole_text
            for keyword in ["tổng thu", "tổng chi", "tổng tiền thu", "tổng tiền chi", "lợi nhuận"]
        )

        return type_col is not None or has_thu_chi_words or has_summary_words

    def _analyze_finance_table_from_text(self, sheet_name, sheet_text):
        """
        Xử lý riêng cho bảng thu/chi khi PDF bị trích xuất thành text.

        Ví dụ text từ PDF có dạng:
        2026-06-10 Doanh thu bán hàng Thu 15,000,000
        2026-06-11 Chi phí thuê văn phòng Chi 5,000,000
        ...
        23,000,000
        6,650,000
        16,350,000
        Tổng tiền thu
        Tổng tiền chi
        Lợi nhuận

        Trong đó:
        - Các dòng có ngày + Thu/Chi + số tiền là giao dịch thật.
        - Các dòng Tổng tiền thu/Tổng tiền chi/Lợi nhuận là dòng tổng hợp.
        """

        transaction_pattern = re.compile(
            r"^(\d{4}-\d{2}-\d{2})\s+(.+?)\s+(Thu|Chi)\s+([\d,\.]+)\s*$",
            re.IGNORECASE
        )

        transactions = []
        summary_amounts = []
        summary_labels = []

        for raw_line in sheet_text.splitlines():
            line = raw_line.strip()

            if not line:
                continue

            match = transaction_pattern.match(line)

            if match:
                date, category, trans_type, amount = match.groups()

                money_value = self._clean_money_value(amount)

                if money_value is not None:
                    transactions.append({
                        "Ngày": date,
                        "Hạng mục": category.strip(),
                        "Loại giao dịch": trans_type.strip().capitalize(),
                        "Số tiền": money_value
                    })

                continue

            # Dòng chỉ có số, thường là các dòng tổng hợp bị tách khỏi nhãn khi đọc PDF.
            if re.fullmatch(r"[\d,\.]+", line):
                value = self._clean_money_value(line)
                if value is not None:
                    summary_amounts.append(value)
                continue

            # Dòng có nhãn tổng hợp.
            if self._is_summary_label(line):
                summary_labels.append(line)

        if not transactions:
            return None

        transaction_df = pd.DataFrame(transactions)

        return self._build_finance_result(
            sheet_name=sheet_name,
            transaction_df=transaction_df,
            summary_amounts=summary_amounts,
            summary_labels=summary_labels
        )

    def _analyze_finance_dataframe(self, sheet_name, df):
        """
        Xử lý riêng cho bảng thu/chi khi dữ liệu đã parse được thành DataFrame.

        Logic:
        - Tìm cột ngày, hạng mục, loại giao dịch, số tiền.
        - Chỉ giữ các dòng có Loại giao dịch = Thu hoặc Chi.
        - Bỏ qua dòng tổng hợp như Tổng tiền thu, Tổng tiền chi, Lợi nhuận.
        - Tính tổng thu, tổng chi, lợi nhuận từ các giao dịch thật.
        """

        date_col = self._find_column_by_keywords(
            df,
            [
                ["ngày"],
                ["ngay"],
                ["date"]
            ]
        )

        category_col = self._find_column_by_keywords(
            df,
            [
                ["hạng"],
                ["hang"],
                ["mục"],
                ["muc"],
                ["category"],
                ["description"],
                ["nội", "dung"],
                ["noi", "dung"]
            ]
        )

        type_col = self._find_column_by_keywords(
            df,
            [
                ["loại", "giao"],
                ["loai", "giao"],
                ["thu", "chi"],
                ["type"],
                ["transaction", "type"]
            ]
        )

        amount_col = self._find_column_by_keywords(
            df,
            [
                ["số", "tiền"],
                ["so", "tien"],
                ["amount"],
                ["money"],
                ["vnd"]
            ]
        )

        if amount_col is None:
            return self._analyze_dataframe(sheet_name, df)

        transactions = []
        summary_amounts = []
        summary_labels = []

        for _, row in df.iterrows():
            row_values = [str(v) for v in row.values if not pd.isna(v)]
            row_text = " ".join(row_values)

            amount = self._clean_money_value(row.get(amount_col))

            if self._is_summary_label(row_text):
                if amount is not None:
                    summary_amounts.append(amount)
                summary_labels.append(row_text)
                continue

            transaction_type = ""

            if type_col is not None and not pd.isna(row.get(type_col)):
                transaction_type = str(row.get(type_col)).strip()

            transaction_type_norm = self._normalize_text(transaction_type)

            if transaction_type_norm not in ["thu", "chi"]:
                # Nếu dòng không có Thu/Chi rõ ràng thì không coi là giao dịch thật.
                continue

            if amount is None:
                continue

            date_value = ""
            if date_col is not None and not pd.isna(row.get(date_col)):
                date_value = str(row.get(date_col)).strip()

            category_value = ""
            if category_col is not None and not pd.isna(row.get(category_col)):
                category_value = str(row.get(category_col)).strip()

            transactions.append({
                "Ngày": date_value,
                "Hạng mục": category_value,
                "Loại giao dịch": transaction_type_norm.capitalize(),
                "Số tiền": amount
            })

        if not transactions:
            return self._analyze_dataframe(sheet_name, df)

        transaction_df = pd.DataFrame(transactions)

        return self._build_finance_result(
            sheet_name=sheet_name,
            transaction_df=transaction_df,
            summary_amounts=summary_amounts,
            summary_labels=summary_labels
        )

    def _build_finance_result(self, sheet_name, transaction_df, summary_amounts=None, summary_labels=None):
        """
        Tạo kết quả phân tích riêng cho bảng thu chi.
        """

        if summary_amounts is None:
            summary_amounts = []

        if summary_labels is None:
            summary_labels = []

        df = transaction_df.copy()

        df["Loại giao dịch chuẩn hóa"] = df["Loại giao dịch"].astype(str).str.lower().str.strip()

        thu_df = df[df["Loại giao dịch chuẩn hóa"] == "thu"]
        chi_df = df[df["Loại giao dịch chuẩn hóa"] == "chi"]

        total_thu = thu_df["Số tiền"].sum()
        total_chi = chi_df["Số tiền"].sum()
        profit = total_thu - total_chi

        result_lines = []

        result_lines.append(f"--- Sheet: {sheet_name} ---")
        result_lines.append("Phát hiện dạng dữ liệu thu chi.")
        result_lines.append(f"Số dòng giao dịch thật: {len(df)}")
        result_lines.append(f"Số giao dịch thu: {len(thu_df)}")
        result_lines.append(f"Số giao dịch chi: {len(chi_df)}")

        if len(df) > 0:
            result_lines.append("\nKhoảng thời gian giao dịch:")
            valid_dates = df["Ngày"].dropna()
            valid_dates = valid_dates[valid_dates.astype(str).str.strip() != ""]

            if not valid_dates.empty:
                result_lines.append(f"- Từ ngày: {valid_dates.iloc[0]}")
                result_lines.append(f"- Đến ngày: {valid_dates.iloc[-1]}")
            else:
                result_lines.append("- Không phát hiện cột ngày rõ ràng.")

        result_lines.append("\nKết quả thu chi:")
        result_lines.append(f"- Tổng thu từ các giao dịch Thu: {total_thu:,.0f} VND")
        result_lines.append(f"- Tổng chi từ các giao dịch Chi: {total_chi:,.0f} VND")
        result_lines.append(f"- Lợi nhuận = Tổng thu - Tổng chi: {profit:,.0f} VND")

        result_lines.append("\nChi tiết theo loại giao dịch:")

        if not thu_df.empty:
            result_lines.append("- Các khoản thu:")
            for _, row in thu_df.iterrows():
                result_lines.append(
                    f"  + {row['Số tiền']:,.0f} VND - {row['Hạng mục']} - {row['Ngày']}"
                )
        else:
            result_lines.append("- Không có giao dịch Thu.")

        if not chi_df.empty:
            result_lines.append("- Các khoản chi:")
            for _, row in chi_df.iterrows():
                result_lines.append(
                    f"  + {row['Số tiền']:,.0f} VND - {row['Hạng mục']} - {row['Ngày']}"
                )
        else:
            result_lines.append("- Không có giao dịch Chi.")

        result_lines.append("\nGiao dịch lớn nhất và nhỏ nhất:")

        if not df.empty:
            max_row = df.loc[df["Số tiền"].idxmax()]
            min_row = df.loc[df["Số tiền"].idxmin()]

            result_lines.append(
                f"- Giao dịch lớn nhất: {max_row['Số tiền']:,.0f} VND "
                f"({max_row['Loại giao dịch']} - {max_row['Hạng mục']} - {max_row['Ngày']})"
            )

            result_lines.append(
                f"- Giao dịch nhỏ nhất: {min_row['Số tiền']:,.0f} VND "
                f"({min_row['Loại giao dịch']} - {min_row['Hạng mục']} - {min_row['Ngày']})"
            )

        result_lines.append("\nDữ liệu thiếu:")
        missing_count = transaction_df.replace(r"^\s*$", pd.NA, regex=True).isna().sum()
        missing_cols = missing_count[missing_count > 0]

        if missing_cols.empty:
            result_lines.append("- Không phát hiện dữ liệu thiếu trong các dòng giao dịch thật.")
        else:
            for col, count in missing_cols.items():
                result_lines.append(f"- {col}: {count} ô thiếu")

        outliers = self._detect_outliers(df["Số tiền"].dropna())

        result_lines.append("\nGiá trị bất thường:")
        if len(outliers) > 0:
            outlier_values = ", ".join([f"{v:,.0f} VND" for v in outliers[:5]])
            result_lines.append(f"- Giá trị bất thường nghi ngờ theo IQR: {outlier_values}")
        else:
            result_lines.append("- Không phát hiện giá trị bất thường theo quy tắc IQR.")

        if summary_amounts or summary_labels:
            result_lines.append("\nDòng tổng hợp phát hiện trong file:")
            result_lines.append(
                "- Các dòng như Tổng tiền thu, Tổng tiền chi, Lợi nhuận chỉ dùng để đối chiếu, không tính như giao dịch thật."
            )

            # Với PDF test, các số tổng hợp bị tách ra theo thứ tự:
            # Tổng thu, Tổng chi, Lợi nhuận.
            if len(summary_amounts) >= 3:
                file_total_thu = summary_amounts[0]
                file_total_chi = summary_amounts[1]
                file_profit = summary_amounts[2]

                result_lines.append(f"- Tổng thu ghi trong file: {file_total_thu:,.0f} VND")
                result_lines.append(f"- Tổng chi ghi trong file: {file_total_chi:,.0f} VND")
                result_lines.append(f"- Lợi nhuận ghi trong file: {file_profit:,.0f} VND")

                if (
                    abs(file_total_thu - total_thu) < 1
                    and abs(file_total_chi - total_chi) < 1
                    and abs(file_profit - profit) < 1
                ):
                    result_lines.append("- Đối chiếu: số liệu tổng hợp trong file khớp với kết quả tính từ giao dịch thật.")
                else:
                    result_lines.append("- Đối chiếu: số liệu tổng hợp trong file chưa khớp với kết quả tính từ giao dịch thật.")
            else:
                result_lines.append("- Có phát hiện nhãn tổng hợp, nhưng không đủ số liệu để đối chiếu đầy đủ.")

        return "\n".join(result_lines)

    # =========================================================
    # PHẦN THỐNG KÊ TỔNG QUÁT CHO CÁC BẢNG KHÔNG PHẢI THU CHI
    # =========================================================

    def _analyze_dataframe(self, sheet_name, df):
        """
        Tính thống kê tổng quát cho một DataFrame.
        Dùng cho dữ liệu thường, không phải bảng thu/chi.
        """

        result_lines = []

        df_clean = df.replace(r"^\s*$", pd.NA, regex=True)

        result_lines.append(f"--- Sheet: {sheet_name} ---")
        result_lines.append(f"Số dòng: {len(df_clean)}")
        result_lines.append(f"Số cột: {len(df_clean.columns)}")
        result_lines.append(f"Danh sách cột: {', '.join(map(str, df_clean.columns))}")

        numeric_df = df_clean.copy()

        for col in numeric_df.columns:
            numeric_df[col] = (
                numeric_df[col]
                .astype(str)
                .str.replace(",", "", regex=False)
                .str.replace("%", "", regex=False)
                .str.replace("$", "", regex=False)
                .str.replace("VND", "", regex=False)
                .str.replace("VNĐ", "", regex=False)
                .str.strip()
            )

            numeric_df[col] = pd.to_numeric(numeric_df[col], errors="coerce")

        numeric_columns = [
            col for col in numeric_df.columns
            if numeric_df[col].notna().sum() > 0
        ]

        result_lines.append(
            f"Cột số phát hiện được: {', '.join(map(str, numeric_columns)) if numeric_columns else 'Không có'}"
        )

        missing_info = df_clean.isna().sum()
        missing_cols = missing_info[missing_info > 0]

        if not missing_cols.empty:
            result_lines.append("Dữ liệu thiếu:")
            for col, count in missing_cols.items():
                result_lines.append(f"- {col}: {count} ô thiếu")
        else:
            result_lines.append("Dữ liệu thiếu: Không phát hiện ô thiếu rõ ràng.")

        if not numeric_columns:
            result_lines.append("Không có cột số để tính thống kê.")
            return "\n".join(result_lines)

        result_lines.append("\nThống kê chi tiết theo từng cột số:")

        for col in numeric_columns:
            series = numeric_df[col].dropna()

            if series.empty:
                continue

            result_lines.append(f"\nCột: {col}")
            result_lines.append(f"- Số giá trị hợp lệ: {int(series.count())}")
            result_lines.append(f"- Tổng: {series.sum():,.2f}")
            result_lines.append(f"- Trung bình: {series.mean():,.2f}")
            result_lines.append(f"- Trung vị: {series.median():,.2f}")
            result_lines.append(f"- Nhỏ nhất: {series.min():,.2f}")
            result_lines.append(f"- Lớn nhất: {series.max():,.2f}")

            if len(series) > 1:
                result_lines.append(f"- Độ lệch chuẩn: {series.std():,.2f}")
            else:
                result_lines.append("- Độ lệch chuẩn: Không đủ dữ liệu")

            outliers = self._detect_outliers(series)

            if len(outliers) > 0:
                outlier_values = ", ".join([f"{v:,.2f}" for v in outliers[:5]])
                result_lines.append(f"- Giá trị bất thường nghi ngờ: {outlier_values}")
            else:
                result_lines.append("- Giá trị bất thường nghi ngờ: Không phát hiện theo quy tắc IQR.")

        return "\n".join(result_lines)

    def _detect_outliers(self, series):
        """
        Phát hiện outlier bằng quy tắc IQR.

        Công thức:
        IQR = Q3 - Q1
        Lower Bound = Q1 - 1.5 * IQR
        Upper Bound = Q3 + 1.5 * IQR

        Outlier là giá trị:
        - nhỏ hơn Lower Bound
        - hoặc lớn hơn Upper Bound
        """

        if series is None or len(series) < 4:
            return []

        series = pd.Series(series).dropna()

        if len(series) < 4:
            return []

        q1 = series.quantile(0.25)
        q3 = series.quantile(0.75)
        iqr = q3 - q1

        if iqr == 0:
            return []

        lower_bound = q1 - 1.5 * iqr
        upper_bound = q3 + 1.5 * iqr

        outliers = series[(series < lower_bound) | (series > upper_bound)]

        return outliers.tolist()
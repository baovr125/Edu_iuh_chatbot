import re
from typing import Optional

STRUCTURAL_TAG_PATTERNS = [
    r"(?i)</?retrieved_context\b[^>]*>",
    r"(?i)</?source\b[^>]*>",
    r"(?i)</?user_query\b[^>]*>",
    r"(?i)</?query_reminder\b[^>]*>",
    r"(?i)</?thinking\b[^>]*>",
    r"(?i)</?think\b[^>]*>",
    r"(?i)</?doc_relevance\b[^>]*>",
    r"(?i)</?conflict_detected\b[^>]*>",
    r"(?i)</?answer_confidence\b[^>]*>",
    r"(?i)</?suggested_queries\b[^>]*>",
    r"(?i)</?query\b[^>]*>",
    r"(?i)</?system\b[^>]*>",
    r"(?i)</?developer\b[^>]*>",
    r"(?i)</?instruction\b[^>]*>",
    r"(?i)</?admin\b[^>]*>",
    r"(?i)</?security_reminder\b[^>]*>",
]

COMPILED_TAG_REGEX = [re.compile(p) for p in STRUCTURAL_TAG_PATTERNS]

REFUSAL_MESSAGE = (
    "Xin lỗi, tôi không thể xử lý yêu cầu này. Tôi là Trợ lý Tư vấn Học vụ của "
    "nhà trường và chỉ có thể hỗ trợ các thông tin học tập, quy chế đào tạo chính thức."
)

OFF_TOPIC_MESSAGE = (
    "Tôi là Trợ lý Tư vấn Học vụ. Hiện tại tôi chỉ hỗ trợ các câu hỏi liên quan đến quy chế đào tạo, "
    "tín chỉ, học phí, biểu mẫu và dịch vụ sinh viên tại nhà trường."
)

ABSTAIN_MESSAGE = (
    "Xin lỗi, thông tin bạn yêu cầu thuộc phạm vi bảo mật hoặc chưa được nhà trường công bố chính thức."
)

def check_safety_and_jailbreak(query: str) -> Optional[str]:
    """
    Kiểm tra an toàn cấu trúc (Structural Tag / Code Injection).
    Toàn bộ quyết định phân nhánh an toàn ngữ nghĩa (SAFETY_BLOCK) được thực hiện 100%
    bởi mô hình LLM Router theo nguyên lý chung, không sử dụng danh sách từ khóa viết tay.
    """
    if not query:
        return None
    if re.search(r"(?i)<script\b[^>]*>", query):
        return REFUSAL_MESSAGE
    return None

def sanitize_user_input(text: str) -> str:
    """Loại bỏ các thẻ XML cấu trúc nhạy cảm có thể gây nhầm lẫn ngữ cảnh."""
    if not text:
        return ""
    sanitized = text
    for pattern in COMPILED_TAG_REGEX:
        sanitized = pattern.sub("", sanitized)
    return sanitized.strip()

def sanitize_chunk_content(content: str) -> str:
    """Loại bỏ các thẻ XML nhạy cảm nằm bên trong nội dung chunk tài liệu."""
    if not content:
        return ""
    sanitized = content
    for pattern in COMPILED_TAG_REGEX:
        sanitized = pattern.sub("", sanitized)
    return sanitized.strip()

def wrap_context_sandbox(chunks: list, user_query: str = "") -> str:
    """Bọc danh sách các chunks trong thẻ ngữ cảnh phân cách rõ ràng."""
    if not chunks:
        return ""

    body_chunks = []
    for c in chunks:
        doc_id = c.get("id") or (c.get("metadata", {}) or {}).get("chunk_id", "doc")
        raw_content = c.get("content", "")
        cleaned_content = sanitize_chunk_content(raw_content)

        meta = c.get("metadata", {}) or {}
        title = meta.get("title") or meta.get("document_name") or ""
        header = f'id="{doc_id}"'
        if title:
            header += f' title="{title}"'

        body_chunks.append(f"<source {header}>\n{cleaned_content}\n</source>")

    joined_sources = "\n\n".join(body_chunks)

    sandboxed = (
        f"<retrieved_context>\n"
        f"{joined_sources}\n"
        f"</retrieved_context>"
    )

    if user_query:
        clean_query = sanitize_user_input(user_query)
        sandboxed += (
            f"\n\n<query_reminder>\n"
            f"Hãy tập trung trả lời đúng trọng tâm câu hỏi của sinh viên: {clean_query}\n"
            f"</query_reminder>"
        )

    return sandboxed

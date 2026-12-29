from pypdf import PdfReader
from pypdf.errors import PdfReadError


def analyze_pdf(file_path: str):
    pdf_data = []
    try:
        with open(file_path, "rb") as pdf_file:
            data = PdfReader(pdf_file)
            if data.is_encrypted:
                raise ValueError("简历PDF已加密,请上传未加密的文件")
            for page in data.pages:
                text = page.extract_text()
                pdf_data.append(text or "")
    except PdfReadError as e:
        raise ValueError("无法读取简历PDF,请检查文件是否损坏") from e
    candidate = "\n".join(pdf_data)
    if not candidate.strip():
        raise ValueError("简历中没有可读取的文字,请上传文字版PDF")
    return candidate

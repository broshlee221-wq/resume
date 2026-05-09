import pdfplumber
import docx

def parse_txt(file_path):
    with open(file_path, "r", encoding="utf-8") as f:
        return f.read()

def parse_pdf(file_path):
    text = ""
    with pdfplumber.open(file_path) as pdf:
        for page in pdf.pages:
            text += page.extract_text() or ""
    # print (text)
    return text


def parse_docx(file_path):
    doc = docx.Document(file_path)
    return "\n".join([para.text for para in doc.paragraphs])


def extract_text(file_path, filename):
    if filename.endswith(".pdf"):
        return parse_pdf(file_path)
    elif filename.endswith(".docx"):
        return parse_docx(file_path)
    elif filename.endswith(".txt"):
        return parse_txt(file_path)
    else:
        raise ValueError("Unsupported file format")
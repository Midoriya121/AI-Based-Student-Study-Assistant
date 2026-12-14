"""Step 1: read selectable text. Step 2: choose what fits in a prompt."""
from io import BytesIO
import re

from pypdf import PdfReader

MAX_PAGES = 100
MAX_CHARS = 200_000
SECTION_SIZE = 3000


def extract_pages(data):
    if not data.startswith(b"%PDF-"):
        raise ValueError("Choose a PDF file with selectable text.")
    try:
        reader = PdfReader(BytesIO(data))
        if reader.is_encrypted:
            raise ValueError("This PDF is locked. Upload an unlocked copy.")
        if len(reader.pages) > MAX_PAGES:
            raise ValueError(f"Please upload at most {MAX_PAGES} pages at once.")
        pages = []
        total = 0
        for page in reader.pages:
            text = (page.extract_text() or "").strip()
            total += len(text)
            if total > MAX_CHARS:
                raise ValueError("Too much text. Split the PDF into smaller chapters.")
            pages.append(text)
    except ValueError:
        raise
    except Exception as error:
        raise ValueError("Cannot read this PDF. Try exporting a fresh copy.") from error

    if not any(pages):
        raise ValueError("No selectable text found. Scanned pages need OCR first.")
    return pages  # Keep empty pages so source numbers stay correct.


def passages(pages, limit=850):
    """Break long pages at sentence or word boundaries when possible."""
    for number, page in enumerate(pages, 1):
        rest = page.strip()
        while rest:
            end = limit
            if len(rest) > limit:
                for separator in (". ", "\n", " "):
                    split = rest.rfind(separator, limit // 2, limit)
                    if split != -1:
                        end = split + 1
                        break
            yield f"[Page {number}]\n{rest[:end].strip()}"
            rest = rest[end:].strip()


def sections(pages):
    """Pack consecutive passages together. Every passage is used once."""
    result = []
    current = ""
    for passage in passages(pages):
        if current and len(current) + len(passage) + 2 > SECTION_SIZE:
            result.append(current)
            current = ""
        current = (current + "\n\n" + passage).strip()
    if current:
        result.append(current)
    return result


STOP_WORDS = set("a an and are as at be by can did do does for from how i in is it of on or "
                 "that the this to was what when where which who why with would you".split())


def keywords(text):
    return set(re.findall(r"\w+", text.casefold())) - STOP_WORDS


def relevant_text(parts, question):
    """Simple retrieval for Q&A: rank passages by distinct shared words."""
    whole = "\n\n".join(parts)
    if len(whole) <= SECTION_SIZE:
        return whole
    candidates = re.split(r"\n\n(?=\[Page \d+\]\n)", whole)
    terms = keywords(question)

    def score(passage):
        return len(terms & keywords(passage.partition("\n")[2]))

    ranked = sorted(candidates, key=score, reverse=True)
    return "\n\n".join(ranked[:3])[:SECTION_SIZE]

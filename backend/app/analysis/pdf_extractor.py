"""PyMuPDF helper for reading publicly available DRHP/RHP PDF documents locally."""

from typing import Any, Dict, List
import fitz  # PyMuPDF

SECTION_KEYWORDS = {
    "risk_factors": ("risk factors", "internal risk", "material litigation"),
    "objects_of_issue": ("objects of the offer", "objects of the issue", "fresh issue"),
    "financial_summary": ("restated financial", "summary of financial", "profit after tax", "ebitda"),
    "related_party": ("related party transactions", "related parties"),
}


def extract_ipo_pdf_highlights(pdf_bytes: bytes, max_pages_to_scan: int = 40) -> Dict[str, Any]:
    """
    Scan an uploaded public DRHP/RHP PDF using PyMuPDF and return verified page excerpts.
    Never invents or estimates missing financial numbers.
    """
    if not pdf_bytes:
        raise ValueError("Empty PDF payload.")

    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    try:
        total_pages = doc.page_count
        pages_scanned = min(total_pages, max_pages_to_scan)
        snippets: Dict[str, List[Dict[str, Any]]] = {k: [] for k in SECTION_KEYWORDS}

        for page_idx in range(pages_scanned):
            text = doc.load_page(page_idx).get_text("text") or ""
            lower = text.lower()
            compact = " ".join(text.split())
            if not compact:
                continue

            for section, keywords in SECTION_KEYWORDS.items():
                if len(snippets[section]) >= 2:
                    continue
                for kw in keywords:
                    pos = lower.find(kw)
                    if pos != -1:
                        start = max(0, pos - 80)
                        end = min(len(compact), pos + 320)
                        snippets[section].append(
                            {
                                "page": page_idx + 1,
                                "matched_keyword": kw,
                                "excerpt": compact[start:end],
                            }
                        )
                        break

        return {
            "total_pages": total_pages,
            "pages_scanned": pages_scanned,
            "sections": snippets,
            "note": "Extracted directly from uploaded PDF text via PyMuPDF. Verify figures against official SEBI RHP tables.",
        }
    finally:
        doc.close()

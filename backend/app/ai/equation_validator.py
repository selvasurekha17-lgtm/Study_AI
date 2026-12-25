"""Chemical equation & mathematical expression normalization and corruption detector.

Protects students from seeing garbled chemistry equations (e.g. missing subscripts,
dropped reaction arrows, repeated stems, ASCII-art bonds) or broken math expressions
extracted from bilingual CBSE PDFs.
"""

from __future__ import annotations

import re

# Unicode subscript / superscript translation maps
_SUB_DIGITS = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")
_SUP_CHARS = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻", "0123456789+-")

# Chemical species that commonly lose subscripts/charges during PDF text extraction
# (e.g. MnO4- extracted as bare MnO, Cr2O7^2- as CrO, SO4^2- as SO, CO3^2- as CO)
_SUSPICIOUS_OXOANIONS = re.compile(
    r"(?:(?:\bMnO\b(?!\s*\(?[24]))|(?:\bCrO\b(?!\s*3))|(?:\bCr2O\b)|(?:\bSO\b(?!\s*[234]))|"
    r"(?:\bNO\b(?=\s*[+\-–→]|$))|(?:\bPO\b(?!\s*[34])))"
)

# Redox / ionic clues indicating an actual chemical equation line
_EQ_SPECIES_RE = re.compile(
    r"(?:Fe\s*2\+|MnO|Cr2O7|H\s*\+|OH\s*[-–−]|I\s*[-–−]|H2O|CO2|SO4|SO2|NO3|Cl2|H2SO4|KMnO4|K2Cr2O7|O2|e[-–−])"
)
_ARROW_RE = re.compile(r"(?:→|⟶|⇌|⇄|-->|->|=>|<=|=|\u2192|\u21cc|\uf0ae|\uf0e0)")

# Private-use glyphs or legacy font artifacts
_PUA_RE = re.compile(r"[\uf000-\uf8ff]")
_BROKEN_ASCII_BOND_RE = re.compile(r"\|\s*\|\s*|\b[A-Z][a-z]?\d*\s*\|\s*[A-Z]")
_DUP_STEM_PROMPT_RE = re.compile(
    r"(.{20,80})\s+(?:Complete and balance|Write the IUPAC|Give reason|Calculate)[^:]*:\s*\1",
    re.IGNORECASE,
)


def normalize_scientific_text(text: str) -> str:
    """Normalize extracted scientific punctuation without fabricating missing chemical symbols."""
    s = text or ""
    # Replace middle-dot decimal points inside numbers: "1·86" -> "1.86", "412·5" -> "412.5"
    s = re.sub(r"(\d)\s*[·•]\s*(\d)", r"\1.\2", s)
    # Normalize unicode minus / en-dash inside ionic charges & exponents: "mol–1" -> "mol⁻1", "I –" -> "I⁻"
    s = re.sub(r"(\b(?:Fe|Cu|Zn|Mg|Al|Mn|Sc|Ti|Cr|Ag|Na|K|Ca|Cl|Br|I|OH|SO4|NO3|CO3|PO4|MnO4|Cr2O7)\d*)\s*[–−](?=\s|\+|$|,|\.)", r"\1⁻", s)
    s = re.sub(r"mol\s*[–−-]\s*1", "mol⁻¹", s)
    s = re.sub(r"cm\s*[–−-]\s*1", "cm⁻¹", s)
    s = re.sub(r"m\s*[–−-]\s*2", "m⁻²", s)
    s = re.sub(r"s\s*[–−-]\s*1", "s⁻¹", s)
    s = re.sub(r"\bEo\b", "E°", s)
    # Normalize common PDF arrow PUA codes (Wingdings/Symbol right arrows)
    s = s.replace("\uf0ae", "→").replace("\uf0e0", "→").replace("⟶", "→")
    s = s.replace("-->", "→").replace("->", "→")
    s = re.sub(r"\s+", " ", s).strip()
    return s


def detect_equation_corruption(text: str) -> tuple[bool, list[str]]:
    """Inspect an extracted question and return (is_corrupted, reasons)."""
    if not text:
        return True, ["Empty question text."]

    reasons: list[str] = []
    lower = text.lower()

    # 1. Duplicate equation/structure pasted before AND after prompt verb
    if _DUP_STEM_PROMPT_RE.search(text):
        reasons.append("Duplicated equation/structure fragment detected in extracted stem.")
    elif ("complete and balance" in lower or "write the iupac" in lower) and text.count("MnO") >= 4:
        reasons.append("Duplicate unbalanced MnO equation extracted twice.")

    # 2. Chemical equation prompt or multiple ionic species WITHOUT any reaction arrow
    species_hits = _EQ_SPECIES_RE.findall(text)
    if ("complete and balance" in lower or "balance the following" in lower) and not _ARROW_RE.search(text):
        reasons.append("Chemical equation is missing its reaction arrow (→).")
    elif len(species_hits) >= 3 and "+" in text and not _ARROW_RE.search(text):
        # Multiple ionic reactants/products combined with '+' but no arrow
        if not any(k in lower for k in ["give reason", "which of the following", "compare", "differentiate"]):
            reasons.append("Multiple chemical species detected without a reaction arrow (→).")

    # 3. Truncated oxoanion subscripts (e.g. bare 'MnO' instead of 'MnO₄⁻' or 'MnO₂')
    if _SUSPICIOUS_OXOANIONS.search(text) and ("+" in text or "balance" in lower or "equation" in lower):
        reasons.append("Chemical formula appears missing its subscript/charge (e.g., MnO instead of MnO₄⁻ / MnO₂).")

    # 4. Leftover private-use font glyphs (often dropped math operators, π, ∫, matrices, arrows)
    if _PUA_RE.search(text):
        reasons.append("Contains unreadable private-use font symbol(s) from PDF.")

    # 5. Broken ASCII structural formula (vertical pipes from chemical diagrams — NOT math determinant bars like |A|, |B|, |2AB|!)
    is_math_det_or_vec = any(k in lower for k in ["matrix", "matrices", "determinant", "vector", "|a|", "|b|", "|x|"])
    if not is_math_det_or_vec and (_BROKEN_ASCII_BOND_RE.search(text) or text.count("|") >= 3):
        reasons.append("Contains flattened chemical structure diagram requiring admin verification.")

    # 6. Dropped trigonometric/matrix variables like "If A = cos sin – sin cos satisfies A + A = I, then the value of is :"
    if re.search(r"then the value of\s+is\s*:", lower) or re.search(r"\b(?:cos|sin|tan)\s+(?:sin|cos|tan)\s*[–−-]", lower):
        reasons.append("Mathematical expression appears missing variables/symbols (matrix or angle dropped).")
    if re.search(r"let\s*→\s*,\s*→", lower) or re.search(r"→\s*→\s*=", lower):
        reasons.append("Vector equation is missing variable names (symbols dropped during PDF extraction).")

    # 7. Repeated bare 'MnO' + 'H2O' pattern without subscripts
    if "mno + h+" in lower and "mno + h2o" in lower:
        reasons.append("Corrupted redox equation: 'MnO' missing oxygen subscript (expected MnO₄⁻ / MnO₂).")

    return (len(reasons) > 0), reasons

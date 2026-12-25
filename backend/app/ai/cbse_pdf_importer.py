"""Bilingual CBSE Class 12 question paper PDF importer for backend/data.

Handles both official CBSE PDF layouts found in backend/data:
1. Series S7PQR (alternating Unicode Devanagari Hindi pages & clean English pages)
   -> Mathematics (65/7/*), Biology (57/7/*), Computer Science (91/7).
2. Series SGN (inline KrutiDev legacy-font Hindi followed by clean English text)
   -> Physics (55/*), Chemistry (56/*).

Guarantees:
- Never fabricates questions, answers, or marking schemes.
- Deduplicates across Set 1 / Set 2 / Set 3 and existing database questions.
- Validates every extracted question before setting status='approved' (verified);
  questionable items are saved as 'pending_review' (never published blindly).
- Preserves demo items strictly as is_demo=True and real imports as is_demo=False.
- Idempotent: safe to re-run without creating duplicate QuestionPaper or Question rows.
"""

from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone
from pathlib import Path

import pymupdf
from sqlalchemy.orm import Session

from app.ai.equation_validator import detect_equation_corruption, normalize_scientific_text
from app.ai.similarity import find_best_duplicate, normalize_text
from app.models.curriculum import Chapter, Subject, Topic
from app.models.question import Question, QuestionOption, QuestionPaper
from app.models.user import User, UserRole

# Known CBSE paper mappings relative to backend/data (excludes non-platform subjects
# like History/Geography, regional-language duplicates, and blind-candidate duplicates).
TARGET_PAPERS: list[dict] = [
    # Physics (2018 Series SGN)
    {"rel_path": "physics/physics/55-1 PHYSICS.pdf", "subject": "Physics", "year": 2018, "set": "55/1 (Set 1)", "layout": "sgn_inline"},
    {"rel_path": "physics/physics/55-2 PHYSICS.pdf", "subject": "Physics", "year": 2018, "set": "55/2 (Set 2)", "layout": "sgn_inline"},
    {"rel_path": "physics/physics/55-3 PHYSICS.pdf", "subject": "Physics", "year": 2018, "set": "55/3 (Set 3)", "layout": "sgn_inline"},
    # Chemistry (2018 Series SGN)
    {"rel_path": "chemistry/chemistry/56-1 CHEMISTRY.pdf", "subject": "Chemistry", "year": 2018, "set": "56/1 (Set 1)", "layout": "sgn_inline"},
    {"rel_path": "chemistry/chemistry/56-2 CHEMISTRY.pdf", "subject": "Chemistry", "year": 2018, "set": "56/2 (Set 2)", "layout": "sgn_inline"},
    {"rel_path": "chemistry/chemistry/56-3 CHEMISTRY.pdf", "subject": "Chemistry", "year": 2018, "set": "56/3 (Set 3)", "layout": "sgn_inline"},
    # Mathematics (2026 Series S7PQR)
    {"rel_path": "MATHEMATICS/65-7-1.pdf", "subject": "Mathematics", "year": 2026, "set": "65/7/1 (Set 1)", "layout": "alternating_en"},
    {"rel_path": "MATHEMATICS/65-7-2.pdf", "subject": "Mathematics", "year": 2026, "set": "65/7/2 (Set 2)", "layout": "alternating_en"},
    {"rel_path": "MATHEMATICS/65-7-3.pdf", "subject": "Mathematics", "year": 2026, "set": "65/7/3 (Set 3)", "layout": "alternating_en"},
    # Biology (2026 Series S7PQR)
    {"rel_path": "BIOLOGY/57-7-1.pdf", "subject": "Biology", "year": 2026, "set": "57/7/1 (Set 1)", "layout": "alternating_en"},
    {"rel_path": "BIOLOGY/57-7-2.pdf", "subject": "Biology", "year": 2026, "set": "57/7/2 (Set 2)", "layout": "alternating_en"},
    {"rel_path": "BIOLOGY/57-7-3.pdf", "subject": "Biology", "year": 2026, "set": "57/7/3 (Set 3)", "layout": "alternating_en"},
    # Computer Science (2026 Series S7PQR)
    {"rel_path": "Computer_Science.pdf", "subject": "Computer Science", "year": 2026, "set": "91/7 (Set 4)", "layout": "alternating_en"},
]

# Distinctive KrutiDev/legacy Hindi glyphs appearing in Series SGN Physics & Chemistry PDFs
# IMPORTANT: Never put bare ASCII `_` or `{` alone in this regex without Hindi context!
KRUTI_TOKENS_RE = re.compile(
    r"(?:H\$mo|Am¡a|g_m|IÊS>|AWdm|àíZ|Ho\$|BZ_|\{H\$|\{b|\{IE|h¢|h¡|CÎma|g§|à|"
    r"H\$s|H\$a|Š|µ|¥|²|©|Ð|§|±|ð|Ê|Ô|Õ|Ö|×|Ø|Ù|Ú|Û|Ü|Ý|Þ|ß|à|á|â|ã|ä|å|æ|ç|è|é|ê|ë|ì|í|î|ï)"
)
DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
SECTION_RE = re.compile(r"^\s*SECTION\s*[-–—]?\s*([A-E])\b", re.IGNORECASE)
Q_START_RE = re.compile(r"^\s*(\d{1,2})\.\s*(.*)$")
OPT_LINE_RE = re.compile(r"^\s*\(([A-D])\)\s*(.*)$")
INLINE_OPTS_RE = re.compile(r"\(([A-D])\)\s*")
HEADER_NOISE_RE = re.compile(
    r"^(?:\d{2,3}/\d(?:/\d)?|P\.?T\.?O\.?|\[\s*P\.?T\.?O\.?\s*\]|\*\s*|\d+\s*\*?|Series\s*:?.*|SET\s*~?\d+.*|For\s+Visually\s+Impaired.*|Page\s+\d+.*)$",
    re.IGNORECASE,
)

# Section-to-marks rules derived from CBSE paper patterns
SGN_SECTION_MARKS = {"A": 1, "B": 2, "C": 3, "D": 4, "E": 5}
S7PQR_MARKS_BY_SUBJECT = {
    "Mathematics": {"A": 1, "B": 2, "C": 3, "D": 5, "E": 4},
    "Biology": {"A": 1, "B": 2, "C": 3, "D": 4, "E": 5},
    "Computer Science": {"A": 1, "B": 2, "C": 3, "D": 4, "E": 5},
}

# Keyword-based chapter classification mapped strictly to existing Class 12 chapters
CHAPTER_KEYWORDS: dict[str, list[tuple[str, list[str]]]] = {
    "Physics": [
        ("Electric Charges and Fields", ["gauss", "coulomb", "electric field", "electric flux", "dipole", "capacitor", "capacitance", "equipotential", "dielectric", "charge"]),
        ("Current Electricity", ["kirchhoff", "wheatstone", "potentiometer", "meter bridge", "drift velocity", "ohm", "resistivity", "internal resistance", "emf", "bulb", "battery", "cell", "resistor", "current"]),
        ("Moving Charges and Magnetism", ["biot-savart", "ampere", "lorentz", "cyclotron", "galvanometer", "solenoid", "toroid", "magnetic field", "magnetic moment", "proton", "electron", "tesla", "induct", "faraday", "lenz", "ac generator", "transformer", "impedance", "reactance", "lcr"]),
        ("Ray Optics and Optical Instruments", ["lens", "mirror", "prism", "refraction", "refractive", "tir", "total internal", "microscope", "telescope", "focal", "magnification", "optical", "critical angle"]),
        ("Wave Optics", ["huygens", "young", "double slit", "interference", "diffraction", "polariz", "fringe", "coherent", "brewster", "wavefront", "malus"]),
        ("Dual Nature of Radiation and Matter", ["photoelectric", "de broglie", "work function", "stopping potential", "threshold frequency", "photon", "einstein", "nucle", "alpha", "beta", "gamma", "binding energy", "half-life", "radioactive", "bohr", "hydrogen atom", "balmer", "lyman", "diode", "transistor", "logic gate", "semiconductor", "p-n junction", "zener", "electromagnetic wave", "radiation", "water purification", "eye surgery"]),
    ],
    "Chemistry": [
        ("Solutions", ["raoult", "henry", "colligative", "osmotic", "boiling point", "freezing point", "vapour pressure", "molarity", "molality", "van't hoff", "azeotrope", "isotonic", "ideal solution"]),
        ("Electrochemistry", ["nernst", "electrochem", "kohlrausch", "faraday", "galvanic", "conductivity", "molar conductance", "anode", "cathode", "fuel cell", "electrolysis", "daniel", "standard electrode"]),
        ("Chemical Kinetics", ["rate constant", "rate law", "order of reaction", "molecularity", "first order", "first-order", "zero order", "half-life", "arrhenius", "activation energy", "catalyst", "pseudo"]),
        ("d- and f-Block Elements", ["transition element", "transition metal", "lanthanoid", "actinoid", "kmno4", "k2cr2o7", "dichromate", "permanganate", "mischmetall", "f-block", "d-block", "magnetic moment", "spin only", "interstitial"]),
        ("Coordination Compounds", ["complex", "coordination", "ligand", "chelate", "crystal field", "valence bond", "iupac name", "en)2", "ox)3", "fe(cn)", "pt(", "co(nh3)", "isomer", "spectrochemical", "werner", "hybridisation"]),
        ("Organic: Haloalkanes and Haloarenes", ["haloalkane", "haloarene", "sn1", "sn2", "chlorobenzene", "benzyl chloride", "alkyl halide", "aryl halide", "freon", "ddt", "finkelstein", "swarts", "wurtz", "sandmeyer"]),
        ("Organic: Aldehydes, Ketones and Carboxylic Acids", ["aldehyde", "ketone", "carboxylic", "aldol", "cannizzaro", "tollens", "fehling", "iodoform", "rosenmund", "stephen", "clemmensen", "wolff-kishner", "amine", "diazonium", "gabriel", "hoffmann", "phenol", "alcohol", "ether", "glucose", "protein", "vitamin", "nucleic acid", "biomolecule", "polymer", "drug", "soap", "detergent", "ethanal", "benzaldehyde", "aniline", "acetone"]),
    ],
    "Mathematics": [
        ("Matrices and Determinants", ["matrix", "matrices", "determinant", "adj(", "adjoint", "invertible", "singular", "symmetric", "skew-symmetric", "minor", "cofactor", "system of linear"]),
        ("Continuity and Differentiability", ["continuous", "continuity", "differentiab", "derivative", "dy/dx", "d/dx", "rate of change", "increasing", "decreasing", "maxima", "minima", "tangent", "normal", "rolle", "mean value", "sin-1", "cos-1", "tan-1", "inverse trig", "relation", "equivalence", "reflexive", "transitive", "bijective", "one-one", "onto"]),
        ("Integrals", ["integral", "integrate", "dx", "area bounded", "enclosed by", "parabola", "ellipse", "circle", "region bounded"]),
        ("Differential Equations", ["differential equation", "integrating factor", "order and degree", "general solution", "particular solution"]),
        ("Vectors and 3D Geometry", ["vector", "direction cosine", "direction ratio", "skew line", "shortest distance", "collinear", "perpendicular", "dot product", "cross product", "cartesian equation", "plane", "line passing", "lpp", "linear programming", "feasible region", "corner point", "maximize", "minimize"]),
        ("Probability", ["probability", "bayes", "conditional", "random variable", "independent event", "dice", "die", "coin", "card", "bag contains", "balls", "variance"]),
    ],
    "Biology": [
        ("Sexual Reproduction in Flowering Plants", ["pollinat", "embryo", "endosperm", "ovule", "pollen", "anther", "pistil", "stamen", "angiosperm", "seed", "fruit", "sperm", "ovary", "menstrual", "fertilization", "gamete", "contracepti", "placenta", "seminiferous", "rete testis", "zygote", "blastocyst", "lactation", "parturition"]),
        ("Principles of Inheritance and Variation", ["mendel", "allele", "genotype", "phenotype", "homozygous", "heterozygous", "linkage", "recombination", "pedigree", "chromosome", "mutation", "down syndrome", "turner", "klinefelter", "haemophilia", "thalassemia", "sickle cell", "blood group", "punnett", "monohybrid", "dihybrid"]),
        ("Molecular Basis of Inheritance", ["dna", "rna", "transcription", "translation", "replication", "codon", "lac operon", "histone", "nucleosome", "meselson", "hershey", "griffith", "mrna", "trna", "rrna", "intron", "exon", "fingerprint", "genome", "polymerase", "ligase", "helix", "evolution", "darwin", "hardy-weinberg", "analogous", "homologous", "fossil"]),
        ("Biotechnology: Principles and Processes", ["biotech", "restriction", "pcr", "plasmid", "vector", "pbr322", "electrophoresis", "recombinant", "bt cotton", "insulin", "gene therapy", "transgenic", "cloning", "bioreactor", "ecori", "taq", "elisa", "vaccine", "antibody", "antigen", "immunity", "hiv", "aids", "malaria", "plasmodium", "cancer", "microbe", "ferment", "sewage", "biogas", "biofertilizer", "penicillin"]),
        ("Ecosystem", ["ecosystem", "trophic", "pyramid", "food chain", "food web", "decomposition", "productivity", "biomass", "energy flow", "biodiversity", "extinction", "hotspot", "conservation", "population", "mutualism", "commensalism", "parasitism", "predation", "competition", "ecological", "gpp", "npp"]),
    ],
    "Computer Science": [
        ("Data Structures: Stack", ["stack", "lifo", "push", "pop", "peek", "top"]),
        ("Computer Networks", ["network", "topology", "lan", "wan", "man", "pan", "router", "switch", "hub", "modem", "repeater", "gateway", "firewall", "http", "https", "ftp", "smtp", "pop3", "imap", "tcp", "ip address", "dns", "url", "mac address", "protocol", "bandwidth", "fiber", "coaxial", "twisted pair", "bluetooth", "wi-fi", "voip", "telnet", "ssh"]),
        ("Database Management and SQL", ["sql", "mysql", "database", "dbms", "rdbms", "table", "relation", "tuple", "attribute", "primary key", "foreign key", "candidate key", "alternate key", "degree", "cardinality", "select ", "where ", "group by", "having ", "order by", "insert ", "update ", "delete ", "alter ", "drop ", "join", "cursor", "commit", "fetchone", "fetchall", "rowcount", "count(", "avg(", "sum(", "max(", "min(", "like ", "distinct"]),
        ("Functions and File Handling in Python", ["python", "def ", "return", "print(", "file", "open(", "read(", "readline", "write(", "csv", "pickle", "dump(", "load(", "try:", "except:", "list", "dict", "tuple", "string", "slice", "keyword", "function", "argument", "parameter", "scope", "global", "local", "module", "import "]),
    ],
}


def _sha256_norm(text: str) -> str:
    return hashlib.sha256(normalize_text(text).encode("utf-8")).hexdigest()


def _is_kruti_line(line: str) -> bool:
    """Detect legacy KrutiDev Hindi lines in Series SGN papers."""
    s = line.strip()
    if not s:
        return False
    # Clear pure English lines with common verbs/articles and no legacy tokens
    tokens = KRUTI_TOKENS_RE.findall(s)
    if len(tokens) >= 2:
        return True
    # Single distinctive KrutiDev sequence like H$mo, IÊS>, AWdm, àíZ
    if re.search(r"(?:H\$mo|IÊS>|AWdm|àíZ|Am¡a|g_m|CÎma|g§»|\{H\$)", s):
        return True
    # Heavy non-ASCII punctuation density typical of KrutiDev
    if re.search(r"[\uf0b7\uf0d8\u00a7\u00b5\u00a5\u00e0\u00ea\u00c2\u00c8\u00ca]", s):
        return True
    # Very common standalone KrutiDev ending words
    if re.search(r"(?:\bh¢\b|\bh¡\b|\bHo\$\b|\b\$|\b_|&\s*$)", s):
        # Allow legitimate Python/C/English lines with underscores like file_name or __init__
        if re.search(r"\b(?:def|print|return|import|open|SELECT|FROM|WHERE|class|try:|except:)\b", s, re.I):
            return False
        if "_" in s and re.search(r"[a-z]+_[a-z]+", s):
            # Could be Python identifier; check for KrutiDev markers like '$' or '¡' or '^'
            return bool(re.search(r"[$¡¢£¤¥§©«®°±²³µ¶¹º»¼½¾¿ÀÁÂÃÄÅÆÇÈÉÊËÌÍÎÏÐÑÒÓÔÕÖ×ØÙÚÛÜÝÞßàáâãäåæçèéêëìíîï]", s))
        return True
    return False


def _is_valid_english_question(text: str, options: list[dict], marks: int) -> tuple[bool, str]:
    """Validate that an extracted question is clean English, non-empty, and usable."""
    cleaned = text.strip()
    if len(cleaned) < 25:
        return False, "Question stem too short (<25 chars)"
    if DEVANAGARI_RE.search(cleaned):
        return False, "Contains Devanagari Hindi characters"
    if len(KRUTI_TOKENS_RE.findall(cleaned)) >= 2:
        return False, "Contains legacy Hindi font glyphs"
    alpha_words = re.findall(r"[A-Za-z]{2,}", cleaned)
    if len(alpha_words) < 4:
        return False, "Insufficient readable English words"
    if not (1 <= marks <= 5):
        return False, f"Invalid marks value ({marks})"
    # Reject general instruction / cover-page lines accidentally captured
    noise_phrases = [
        "candidates must write the",
        "please check that this question paper",
        "general instructions",
        "read the following instructions",
        "all questions are compulsory",
        "time allowed",
        "maximum marks",
        "q.p. code",
        "roll no.",
    ]
    lower = cleaned.lower()
    if any(np in lower for np in noise_phrases):
        return False, "Header/instruction text"
    # Reject pure diagram placeholders with no readable prompt
    if lower.startswith("for visually impaired"):
        return False, "Visually-impaired alternate note"
    if options and len(options) not in (2, 3, 4):
        return False, "Malformed option count"
    return True, "ok"


def _clean_extracted_text(lines: list[str]) -> str:
    joined = " ".join(ln.strip() for ln in lines if ln.strip())
    # Remove trailing isolated mark digits like " 1" or " 2" or " 3"
    joined = re.sub(r"\s+[1-5]\s*$", "", joined)
    # Remove inline private-use bullet characters
    joined = re.sub(r"[\uf000-\uf8ff]", " ", joined)
    joined = re.sub(r"\s+", " ", joined).strip()
    return joined


def _extract_english_lines(pdf_path: Path, layout: str) -> list[str]:
    doc = pymupdf.open(str(pdf_path))
    lines: list[str] = []
    try:
        for page_idx, page in enumerate(doc):
            raw = page.get_text("text")
            if not raw.strip():
                continue

            if layout == "alternating_en":
                # Skip cover page (index 0) and any Hindi page (Devanagari chars)
                if page_idx == 0:
                    continue
                dev_count = len(DEVANAGARI_RE.findall(raw))
                if dev_count >= 15:
                    continue
                # Also skip English General Instructions page (first non-Hindi page)
                if "general instructions" in raw.lower() and "section a" not in raw.lower():
                    continue
                if "general instructions" in raw.lower() and "section a" in raw.lower():
                    # Keep from SECTION A onward (Computer Science starts Section A on page 3!)
                    idx = raw.lower().find("section a")
                    raw = raw[idx:]
                # Stop at "For Visually Impaired" sections if they follow standard instructions
                for ln in raw.splitlines():
                    s = ln.strip()
                    if not s or HEADER_NOISE_RE.match(s):
                        continue
                    lines.append(s)
            else:
                # Series SGN inline bilingual (Physics / Chemistry)
                # Start only once we hit SECTION A
                for ln in raw.splitlines():
                    s = ln.strip()
                    if not s or HEADER_NOISE_RE.match(s):
                        continue
                    if s.lower() == "or":
                        lines.append("OR")
                        continue
                    if SECTION_RE.match(s):
                        lines.append(s)
                        continue
                    if _is_kruti_line(s):
                        continue
                    lines.append(s)
    finally:
        doc.close()

    # For SGN layout, discard everything before the first standalone uppercase "SECTION A" header
    if layout == "sgn_inline":
        start_idx = next(
            (i for i, ln in enumerate(lines) if ln.strip().upper() == "SECTION A"),
            0,
        )
        lines = lines[start_idx:]

    return lines


def _parse_questions_from_lines(lines: list[str], subject_name: str, layout: str) -> list[dict]:
    section_marks_map = (
        SGN_SECTION_MARKS
        if layout == "sgn_inline"
        else S7PQR_MARKS_BY_SUBJECT.get(subject_name, SGN_SECTION_MARKS)
    )
    current_section = "A"
    blocks: list[tuple[str, str, list[str]]] = []
    cur_num: str | None = None
    cur_sec = "A"
    cur_lines: list[str] = []

    for ln in lines:
        sec_m = SECTION_RE.match(ln)
        if sec_m:
            if cur_num is not None and cur_lines:
                blocks.append((cur_num, cur_sec, cur_lines))
                cur_num = None
                cur_lines = []
            current_section = sec_m.group(1).upper()
            continue

        # Skip standalone "SECTION X" subheaders / marks summary like "21×1=21"
        if re.match(r"^\d+\s*[×x]\s*\d+\s*=\s*\d+$", ln.strip()):
            continue

        qm = Q_START_RE.match(ln)
        if qm:
            num_int = int(qm.group(1))
            rest = qm.group(2).strip()
            # Ensure question number is reasonable for CBSE Class 12 (1..40)
            # Allow strictly sequential/forward numbers, or standalone "N." with empty rest
            is_valid_qnum = 1 <= num_int <= 40 and (
                cur_num is None or num_int > int(cur_num)
            )
            # Reject decimal numbers accidentally split like "1." followed by "5 cm"
            if is_valid_qnum and (not rest or re.match(r"[A-Za-z('\"`]", rest)):
                if cur_num is not None and cur_lines:
                    blocks.append((cur_num, cur_sec, cur_lines))
                cur_num = qm.group(1)
                cur_sec = current_section
                cur_lines = [rest] if rest else []
                continue

        if cur_num is not None:
            # Skip standalone marks line only BEFORE options start (so numeric MCQ option values like "1" are preserved!)
            prev_is_opt = bool(cur_lines and OPT_LINE_RE.match(cur_lines[-1]))
            if re.match(r"^[1-5]$", ln.strip()) and not prev_is_opt:
                continue
            cur_lines.append(ln)

    if cur_num is not None and cur_lines:
        blocks.append((cur_num, cur_sec, cur_lines))

    parsed: list[dict] = []
    for q_num, sec, q_lines in blocks:
        # Stop at "OR" internal choice so we keep one clean primary question per Q#
        primary_lines: list[str] = []
        for ln in q_lines:
            if ln.strip() == "OR" or ln.strip().upper().startswith("OR "):
                if len(" ".join(primary_lines)) >= 30:
                    break
            # Skip orphaned empty subpart tags like "(a)" alone on a line when repeated later
            if re.match(r"^\([a-d]\)$", ln.strip()):
                continue
            primary_lines.append(ln)

        # Separate MCQ options from question stem
        stem_lines: list[str] = []
        options: list[dict] = []
        in_options = False
        cur_opt_label: str | None = None
        cur_opt_buf: list[str] = []

        for ln in primary_lines:
            opt_m = OPT_LINE_RE.match(ln)
            if opt_m and (len(stem_lines) >= 1 or in_options):
                if cur_opt_label is not None:
                    options.append({
                        "option_label": cur_opt_label,
                        "option_text": re.sub(r"\s+", " ", " ".join(cur_opt_buf)).strip(),
                        "is_correct": False,
                    })
                cur_opt_label = opt_m.group(1).upper()
                cur_opt_buf = [opt_m.group(2).strip()]
                in_options = True
            elif in_options and cur_opt_label is not None:
                # Ignore trailing "Note:" or figure labels after option D
                if cur_opt_label == "D" and re.match(r"^(?:Note:|For Visually|Read the)", ln, re.I):
                    continue
                cur_opt_buf.append(ln)
            else:
                stem_lines.append(ln)

        if cur_opt_label is not None:
            options.append({
                "option_label": cur_opt_label,
                "option_text": re.sub(r"\s+", " ", " ".join(cur_opt_buf)).strip(),
                "is_correct": False,
            })

        # Also handle inline options on one line like "(A) foo (B) bar (C) baz (D) qux"
        stem_text = _clean_extracted_text(stem_lines)
        if not options and "(A)" in stem_text and "(B)" in stem_text and "(C)" in stem_text and "(D)" in stem_text:
            parts = INLINE_OPTS_RE.split(stem_text)
            if len(parts) >= 9:
                stem_text = parts[0].strip()
                options = []
                for idx in range(1, len(parts) - 1, 2):
                    lbl = parts[idx].upper()
                    if lbl in ("A", "B", "C", "D") and len(options) < 4:
                        options.append({
                            "option_label": lbl,
                            "option_text": parts[idx + 1].strip(),
                            "is_correct": False,
                        })

        marks = section_marks_map.get(sec, 2)
        if options and len(options) >= 2:
            # Filter out empty option labels or duplicate labels
            seen_lbl: set[str] = set()
            clean_opts = []
            for o in options:
                if o["option_label"] in ("A", "B", "C", "D") and o["option_label"] not in seen_lbl and o["option_text"]:
                    seen_lbl.add(o["option_label"])
                    clean_opts.append(o)
            options = clean_opts

        # Determine question_type & difficulty honestly
        lower = stem_text.lower()
        if len(options) >= 4:
            q_type = "mcq"
            marks = 1
        elif "read the following" in lower or "case study" in lower or "passage" in lower or (marks == 4 and subject_name in ("Mathematics", "Biology", "Computer Science")):
            q_type = "case_based"
        elif marks == 1:
            q_type = "short"
        elif marks == 2:
            q_type = "short"
        elif any(k in lower for k in ["calculate", "find the value", "evaluate", "compute", "find the ratio"]):
            q_type = "numerical"
        else:
            q_type = "descriptive"

        if marks >= 5 or "derive" in lower or "prove that" in lower:
            difficulty = "hard"
        elif marks == 1 and q_type == "mcq" and "assertion" not in lower:
            difficulty = "easy"
        else:
            difficulty = "medium"

        has_diag = any(
            k in lower
            for k in ["shown in the figure", "given figure", "diagram", "graph", "circuit", "shown below", "adjacent figure"]
        )

        # Avoid noisy truncated stems ending strictly with orphan label or empty question
        stem_text = normalize_scientific_text(stem_text)
        valid, reason = _is_valid_english_question(stem_text, options, marks)
        if not valid:
            continue

        is_corrupted, corruption_reasons = detect_equation_corruption(stem_text)

        parsed.append({
            "question_number": f"Q{q_num}",
            "section": sec,
            "question_text": stem_text,
            "question_type": q_type,
            "marks": marks,
            "difficulty": difficulty,
            "options": options[:4],
            "has_diagram_or_equation": has_diag or is_corrupted,
            "is_corrupted": is_corrupted,
            "corruption_reasons": corruption_reasons,
        })

    return parsed


def _classify_chapter(subject: Subject, text: str, chapters: list[Chapter]) -> Chapter:
    lower = text.lower()
    chap_by_name = {c.name: c for c in chapters}
    for cname, kws in CHAPTER_KEYWORDS.get(subject.name, []):
        if cname in chap_by_name and any(kw in lower for kw in kws):
            return chap_by_name[cname]
    return chapters[0]


def _classify_topic(chapter: Chapter, text: str) -> Topic | None:
    lower = text.lower()
    for top in chapter.topics:
        words = [w for w in re.findall(r"[a-z]{4,}", top.name.lower()) if w not in ("with", "from", "laws", "rule")]
        if words and any(w in lower for w in words):
            return top
    return None


def import_cbse_papers_from_data_dir(
    db: Session,
    data_dir: Path,
    admin_user_id: int | None = None,
) -> dict:
    """Import real CBSE Class 12 PDFs from backend/data idempotently.

    Returns a detailed summary per subject & paper.
    """
    if admin_user_id is None:
        admin_u = db.query(User).filter(User.role == UserRole.ADMIN.value).first()
        admin_user_id = admin_u.id if admin_u else None

    subjects = {s.name: s for s in db.query(Subject).filter(Subject.class_level == 12).all()}
    summary = {
        "papers_processed": 0,
        "papers_skipped_existing": 0,
        "papers_missing": [],
        "questions_added_verified": 0,
        "questions_skipped_duplicate": 0,
        "by_subject": {},
    }

    now = datetime.now(timezone.utc)

    # Preload existing question hashes & texts per subject for cross-set & cross-DB dedup
    existing_hashes: dict[int, set[str]] = {}
    existing_texts: dict[int, list[tuple[int, str]]] = {}
    for s in subjects.values():
        rows = db.query(Question.id, Question.question_text).filter(Question.subject_id == s.id).all()
        existing_hashes[s.id] = {_sha256_norm(txt) for _, txt in rows}
        existing_texts[s.id] = [(qid, txt) for qid, txt in rows]

    for spec in TARGET_PAPERS:
        pdf_path = data_dir / spec["rel_path"]
        if not pdf_path.exists():
            summary["papers_missing"].append(spec["rel_path"])
            continue

        subj = subjects.get(spec["subject"])
        if not subj or not subj.chapters:
            continue

        source_ref = f"CBSE Class 12 {spec['subject']} {spec['year']} — Paper {spec['set']} ({spec['rel_path']})"
        existing_paper = (
            db.query(QuestionPaper)
            .filter(QuestionPaper.source_reference == source_ref)
            .first()
        )
        if existing_paper:
            summary["papers_skipped_existing"] += 1
            continue

        lines = _extract_english_lines(pdf_path, spec["layout"])
        extracted = _parse_questions_from_lines(lines, spec["subject"], spec["layout"])

        paper = QuestionPaper(
            title=f"CBSE Class 12 {spec['subject']} {spec['year']} — {spec['set']}",
            subject_id=subj.id,
            class_level=12,
            academic_year=spec["year"],
            paper_type="previous_year",
            source_reference=source_ref,
            original_filename=pdf_path.name,
            stored_file_path=str(pdf_path.resolve()),
            file_size_bytes=pdf_path.stat().st_size,
            extracted_raw_text="\n".join(lines)[:200000],
            extraction_status="approved",
            is_demo=False,
            uploaded_by_id=admin_user_id,
        )
        db.add(paper)
        db.flush()

        added_here = 0
        dup_here = 0
        chapters_list = list(subj.chapters)

        for item in extracted:
            q_hash = _sha256_norm(item["question_text"])
            if q_hash in existing_hashes[subj.id]:
                dup_here += 1
                summary["questions_skipped_duplicate"] += 1
                continue

            dup_id, _sim = find_best_duplicate(item["question_text"], existing_texts[subj.id], threshold=0.84)
            if dup_id is not None:
                dup_here += 1
                summary["questions_skipped_duplicate"] += 1
                continue

            chapter = _classify_chapter(subj, item["question_text"], chapters_list)
            topic = _classify_topic(chapter, item["question_text"])

            # Flag potentially corrupted extracted equations for admin verification instead of publishing!
            is_corrupted = bool(item.get("is_corrupted"))
            q_status = "pending_review" if is_corrupted else "approved"
            corruption_tag = (
                f" [FLAGGED CORRUPTED EQUATION: {'; '.join(item.get('corruption_reasons', []))}]"
                if is_corrupted
                else ""
            )

            # Real CBSE PDF question — no fabricated answer key or marking scheme attached.
            q_obj = Question(
                paper_id=paper.id,
                class_level=12,
                subject_id=subj.id,
                chapter_id=chapter.id,
                topic_id=topic.id if topic else None,
                question_number=item["question_number"],
                question_text=item["question_text"],
                question_type=item["question_type"],
                marks=item["marks"],
                difficulty=item["difficulty"],
                academic_year=spec["year"],
                source_reference=f"{spec['subject']} {spec['year']} {spec['set']} {item['question_number']}{corruption_tag}"[:255],
                has_diagram_or_equation=item["has_diagram_or_equation"],
                status=q_status,
                is_demo=False,
                verified_by_id=None if is_corrupted else admin_user_id,
                verified_at=None if is_corrupted else now,
            )
            db.add(q_obj)
            db.flush()

            for opt in item["options"]:
                db.add(
                    QuestionOption(
                        question_id=q_obj.id,
                        option_label=opt["option_label"],
                        option_text=opt["option_text"],
                        is_correct=False,  # Official answer key PDF not yet imported
                    )
                )

            existing_hashes[subj.id].add(q_hash)
            existing_texts[subj.id].append((q_obj.id, q_obj.question_text))
            added_here += 1
            summary["questions_added_verified"] += 1

        db.commit()
        summary["papers_processed"] += 1
        s_bucket = summary["by_subject"].setdefault(subj.name, {"added": 0, "duplicates_skipped": 0, "papers": 0})
        s_bucket["added"] += added_here
        s_bucket["duplicates_skipped"] += dup_here
        s_bucket["papers"] += 1

    return summary

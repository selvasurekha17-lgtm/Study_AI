"""Idempotent seed data for AI ExamPrep (CBSE Class 12 ONLY).

IMPORTANT:
All seeded questions and game items are CLEARLY LABELED as demonstration data
(`is_demo=True`, source_reference prefixed with "[DEMO]"). They are NOT represented
as official historical CBSE board papers. Administrators can import verified CBSE
PDFs through the Admin Dashboard ingestion pipeline.
"""

import re
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.config import settings
from app.core.security import hash_password
from app.models.curriculum import Chapter, Subject, Topic
from app.models.game import Achievement, GameItem
from app.models.question import (
    MarkingPoint,
    MarkingScheme,
    Question,
    QuestionOption,
    QuestionPaper,
)
from app.models.user import StudentProfile, User, UserRole


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


SUBJECTS_SEED = [
    {
        "name": "Physics",
        "code": "042",
        "description": "Electrostatics, Current Electricity, Magnetism, Optics, Dual Nature, Atoms, Nuclei, and Semiconductors.",
        "accent_color": "#38bdf8",
        "icon_name": "Atom",
        "game_name": "Equation Race",
        "max_board_marks": 70,
        "display_order": 1,
        "chapters": [
            ("Electric Charges and Fields", 8, ["Coulomb's Law", "Gauss's Law", "Electric Dipole"]),
            ("Current Electricity", 7, ["Ohm's Law & Drift Velocity", "Kirchhoff's Rules", "Wheatstone Bridge"]),
            ("Moving Charges and Magnetism", 8, ["Biot-Savart Law", "Ampere's Circuital Law", "Lorentz Force"]),
            ("Ray Optics and Optical Instruments", 9, ["Refraction & Lens Maker Formula", "Total Internal Reflection", "Microscope & Telescope"]),
            ("Wave Optics", 6, ["Huygens Principle", "Young's Double Slit Experiment", "Diffraction"]),
            ("Dual Nature of Radiation and Matter", 5, ["Photoelectric Effect", "de Broglie Wavelength"]),
        ],
    },
    {
        "name": "Chemistry",
        "code": "043",
        "description": "Physical, Inorganic, and Organic Chemistry (Haloalkanes, Aldehydes, Amines, Biomolecules) unified under CBSE Class 12 Chemistry.",
        "accent_color": "#a855f7",
        "icon_name": "FlaskConical",
        "game_name": "Formula Master",
        "max_board_marks": 70,
        "display_order": 2,
        "chapters": [
            ("Solutions", 7, ["Raoult's Law", "Colligative Properties", "van't Hoff Factor"]),
            ("Electrochemistry", 9, ["Nernst Equation", "Electrochemical Cell", "Kohlrausch's Law", "Faraday's Laws"]),
            ("Chemical Kinetics", 7, ["Rate Law & Order", "First-Order Reactions", "Arrhenius Equation"]),
            ("d- and f-Block Elements", 7, ["Transition Metal Properties", "Lanthanoid Contraction"]),
            ("Coordination Compounds", 7, ["IUPAC Nomenclature", "Crystal Field Theory", "Valence Bond Theory"]),
            ("Organic: Aldehydes, Ketones and Carboxylic Acids", 8, ["Aldol Condensation", "Nucleophilic Addition", "Cannizzaro Reaction"]),
            ("Organic: Haloalkanes and Haloarenes", 6, ["SN1 and SN2 Mechanisms", "Elimination Reactions"]),
        ],
    },
    {
        "name": "Mathematics",
        "code": "041",
        "description": "Relations, Matrices, Determinants, Continuity, Differentiation, Integration, Differential Equations, Vectors, 3D Geometry, and Probability.",
        "accent_color": "#3b82f6",
        "icon_name": "Sigma",
        "game_name": "Formula Sprint",
        "max_board_marks": 80,
        "display_order": 3,
        "chapters": [
            ("Matrices and Determinants", 10, ["Matrix Multiplication", "Inverse of a Matrix", "Cramer's & Matrix Method"]),
            ("Continuity and Differentiability", 9, ["Chain Rule", "Logarithmic Differentiation", "Mean Value Theorems"]),
            ("Integrals", 12, ["Integration by Parts", "Partial Fractions", "Definite Integrals"]),
            ("Differential Equations", 8, ["Variable Separable", "Linear Differential Equations"]),
            ("Vectors and 3D Geometry", 14, ["Dot and Cross Product", "Shortest Distance Between Skew Lines"]),
            ("Probability", 8, ["Conditional Probability", "Bayes' Theorem"]),
        ],
    },
    {
        "name": "Biology",
        "code": "044",
        "description": "Reproduction, Genetics & Evolution, Biology in Human Welfare, Biotechnology, and Ecology.",
        "accent_color": "#10b981",
        "icon_name": "Dna",
        "game_name": "Concept Recall",
        "max_board_marks": 70,
        "display_order": 4,
        "chapters": [
            ("Sexual Reproduction in Flowering Plants", 7, ["Pollination", "Double Fertilization", "Embryo Development"]),
            ("Molecular Basis of Inheritance", 10, ["DNA Replication", "Transcription", "Lac Operon"]),
            ("Principles of Inheritance and Variation", 8, ["Mendel's Laws", "Linkage & Recombination", "Pedigree Analysis"]),
            ("Biotechnology: Principles and Processes", 8, ["Restriction Enzymes", "PCR", "Recombinant DNA Technology"]),
            ("Ecosystem", 6, ["Energy Flow", "Ecological Pyramids", "Decomposition"]),
        ],
    },
    {
        "name": "Computer Science",
        "code": "083",
        "description": "Python Programming, File Handling, Data Structures (Stacks), Computer Networks, and SQL Databases.",
        "accent_color": "#f97316",
        "icon_name": "Code2",
        "game_name": "Logic Sprint",
        "max_board_marks": 70,
        "display_order": 5,
        "chapters": [
            ("Functions and File Handling in Python", 12, ["Scope & Arguments", "Text & CSV Files", "Binary Pickle Files"]),
            ("Data Structures: Stack", 6, ["LIFO Principle", "Push & Pop Operations"]),
            ("Computer Networks", 10, ["Topologies", "Protocols (TCP/IP, HTTP)", "Network Devices"]),
            ("Database Management and SQL", 12, ["Primary & Foreign Keys", "SELECT & GROUP BY", "SQL Joins"]),
        ],
    },
    {
        "name": "English",
        "code": "301",
        "description": "Reading Comprehension, Creative Writing Skills, and Flamingo & Vistas Literature analysis.",
        "accent_color": "#e879f9",
        "icon_name": "BookOpen",
        "game_name": "Concept Recall",
        "max_board_marks": 80,
        "display_order": 6,
        "chapters": [
            ("Flamingo Prose: The Last Lesson & Lost Spring", 10, ["Linguistic Chauvinism", "Themes of Poverty & Hope"]),
            ("Flamingo Poetry: My Mother at Sixty-Six", 8, ["Poetic Devices", "Imagery & Contrast"]),
            ("Writing Skills: Formal Letters & Reports", 10, ["Format & Tone", "Logical Organisation"]),
            ("Vistas: The Third Level & The Enemy", 8, ["Character Analysis", "Moral Dilemma"]),
        ],
    },
]

DEMO_QUESTIONS = [
    # --- CHEMISTRY (includes Electrochemical Cell exact rubric example!) ---
    {
        "subject": "Chemistry", "chapter": "Electrochemistry", "topic": "Electrochemical Cell",
        "qtype": "descriptive", "marks": 3, "difficulty": "medium", "year": 2024,
        "text": "Explain the working principle of an electrochemical cell.",
        "official_answer": (
            "1. An electrochemical (galvanic) cell converts chemical energy from a spontaneous redox reaction "
            "into electrical energy. 2. Oxidation occurs at the anode (negative electrode). "
            "3. Reduction occurs at the cathode (positive electrode)."
        ),
        "explanation": "Marks are strictly split across energy conversion, anode oxidation, and cathode reduction.",
        "partial_credit_allowed": False,
        "common_incorrect": ["oxidation occurs at the cathode", "reduction occurs at the anode", "electrical energy is converted into chemical energy"],
        "points": [
            ("Chemical energy is converted into electrical energy", 1.0, ["converts chemical energy to electrical energy", "chemical into electrical energy", "chemical energy is converted into electrical energy"], ["chemical", "electrical"], "energy_conv"),
            ("Oxidation occurs at the anode", 1.0, ["anode undergoes oxidation", "loss of electrons at anode"], ["oxidation", "anode"], "anode_ox"),
            ("Reduction occurs at the cathode", 1.0, ["cathode undergoes reduction", "gain of electrons at cathode"], ["reduction", "cathode"], "cathode_red"),
        ],
    },
    {
        "subject": "Chemistry", "chapter": "Electrochemistry", "topic": "Nernst Equation",
        "qtype": "mcq", "marks": 1, "difficulty": "easy", "year": 2024,
        "text": "At 298 K, the factor (2.303 RT / F) in the Nernst equation is approximately equal to:",
        "options": [("A", "0.0591 V", True), ("B", "0.591 V", False), ("C", "0.0295 V", False), ("D", "1.10 V", False)],
        "explanation": "Substituting R = 8.314 J/mol·K, T = 298 K, and F = 96487 C/mol yields 0.0591 V.",
    },
    {
        "subject": "Chemistry", "chapter": "Electrochemistry", "topic": "Nernst Equation",
        "qtype": "descriptive", "marks": 3, "difficulty": "medium", "year": 2023,
        "text": "Write the Nernst equation for a single electrode reaction M^(n+) + n e^- -> M at 298 K and explain each term.",
        "official_answer": "E = E° - (0.0591/n) log(1/[M^(n+)]), where E is electrode potential, E° is standard electrode potential, n is number of electrons transferred, and [M^(n+)] is molar concentration of metal ions.",
        "explanation": "1 mark for correct equation, 1 mark for E and E° definitions, 1 mark for n and molar concentration.",
        "points": [
            ("Correct Nernst equation E = E° - (0.0591/n) log(1/[M^(n+)])", 1.0, ["0.0591/n", "rt/nf"], ["0.0591", "log"], "nernst_eq"),
            ("Defines E and E° as electrode and standard electrode potential", 1.0, ["standard electrode potential"], ["standard", "potential"], "potentials"),
            ("Defines n as electrons transferred and [M^(n+)] as ionic concentration", 1.0, ["number of electrons", "molar concentration"], ["electrons", "concentration"], "terms"),
        ],
    },
    {
        "subject": "Chemistry", "chapter": "Electrochemistry", "topic": "Kohlrausch's Law",
        "qtype": "mcq", "marks": 1, "difficulty": "medium", "year": 2023,
        "text": "Which law states that limiting molar conductivity of an electrolyte is the sum of individual contributions of its cation and anion?",
        "options": [("A", "Faraday's First Law", False), ("B", "Kohlrausch's Law", True), ("C", "Raoult's Law", False), ("D", "Henry's Law", False)],
        "explanation": "Kohlrausch's law of independent migration of ions defines Λ°m = ν+λ°+ + ν-λ°-.",
    },
    {
        "subject": "Chemistry", "chapter": "Chemical Kinetics", "topic": "First-Order Reactions",
        "qtype": "mcq", "marks": 1, "difficulty": "easy", "year": 2024,
        "text": "For a first-order reaction, the half-life period (t1/2) is:",
        "options": [("A", "Directly proportional to initial concentration", False), ("B", "Inversely proportional to initial concentration", False), ("C", "Independent of initial concentration", True), ("D", "Proportional to square of rate constant", False)],
        "explanation": "t1/2 = 0.693 / k does not depend on the initial concentration [R]0.",
    },
    {
        "subject": "Chemistry", "chapter": "Chemical Kinetics", "topic": "Rate Law & Order",
        "qtype": "short", "marks": 2, "difficulty": "medium", "year": 2022,
        "text": "Distinguish between order of a reaction and molecularity of a reaction (two points).",
        "official_answer": "Order is the sum of powers of concentration terms in the experimentally determined rate law (can be zero or fractional). Molecularity is the number of reacting species colliding simultaneously in an elementary step (always a positive whole number).",
        "explanation": "Award 1 mark for each valid contrasting point.",
        "points": [
            ("Order is experimentally determined and can be zero or fractional", 1.0, ["sum of powers", "experimental"], ["order", "experimental"], "order_def"),
            ("Molecularity applies to elementary reactions and is a positive whole number", 1.0, ["elementary step", "integer"], ["molecularity", "whole number"], "mol_def"),
        ],
    },
    {
        "subject": "Chemistry", "chapter": "Solutions", "topic": "Colligative Properties",
        "qtype": "mcq", "marks": 1, "difficulty": "medium", "year": 2023,
        "text": "Which of the following is NOT a colligative property?",
        "options": [("A", "Relative lowering of vapour pressure", False), ("B", "Elevation in boiling point", False), ("C", "Osmotic pressure", False), ("D", "Optical rotation", True)],
        "explanation": "Colligative properties depend only on solute particle count, not optical activity.",
    },
    {
        "subject": "Chemistry", "chapter": "Organic: Aldehydes, Ketones and Carboxylic Acids", "topic": "Aldol Condensation",
        "qtype": "descriptive", "marks": 3, "difficulty": "hard", "year": 2024,
        "text": "State the condition required for aldol condensation and explain what product forms when ethanal reacts with dilute NaOH followed by heating.",
        "official_answer": "Condition: Aldehydes or ketones must contain at least one alpha-hydrogen atom. Ethanal undergoes self-aldol condensation in dilute NaOH to form 3-hydroxybutanal (aldol), which on heating loses water to form but-2-enal.",
        "explanation": "1 mark for alpha-hydrogen condition, 1 mark for 3-hydroxybutanal intermediate, 1 mark for but-2-enal final product.",
        "points": [
            ("Presence of at least one alpha-hydrogen atom", 1.0, ["alpha hydrogen", "alpha-h"], ["alpha", "hydrogen"], "alpha_h"),
            ("Forms 3-hydroxybutanal (aldol) intermediate", 1.0, ["beta-hydroxybutyraldehyde", "aldol"], ["3-hydroxybutanal"], "aldol_int"),
            ("On heating dehydrates to give but-2-enal", 1.0, ["crotonaldehyde", "loss of water"], ["but-2-enal"], "final_prod"),
        ],
    },
    {
        "subject": "Chemistry", "chapter": "Organic: Haloalkanes and Haloarenes", "topic": "SN1 and SN2 Mechanisms",
        "qtype": "case_based", "marks": 4, "difficulty": "medium", "year": 2024,
        "case_passage": "Alkyl halides undergo nucleophilic substitution via SN1 (two-step, carbocation intermediate, racemic mixture, favoured by 3° halides) or SN2 (one-step, backside attack, inversion of configuration, favoured by 1° halides).",
        "text": "Based on the passage, explain why tertiary butyl bromide prefers SN1 while methyl bromide prefers SN2, and mention the stereochemical outcome of each.",
        "official_answer": "Tertiary butyl bromide forms a stable 3° carbocation favouring two-step SN1 giving a racemic mixture. Methyl bromide has minimal steric hindrance favouring one-step SN2 backside attack giving inversion of configuration.",
        "explanation": "Each mechanism justification and stereochemistry outcome carries 1 mark.",
        "points": [
            ("3° butyl bromide forms stable tertiary carbocation (SN1)", 1.0, ["stable carbocation", "3° carbocation"], ["carbocation", "sn1"], "sn1_stab"),
            ("SN1 yields a racemic mixture", 1.0, ["racemisation", "racemic"], ["racemic"], "sn1_stereo"),
            ("Methyl bromide has low steric hindrance (SN2)", 1.0, ["less steric hindrance", "backside attack"], ["steric", "sn2"], "sn2_steric"),
            ("SN2 yields inversion of configuration", 1.0, ["walden inversion", "inverted"], ["inversion"], "sn2_stereo"),
        ],
    },

    # --- PHYSICS ---
    {
        "subject": "Physics", "chapter": "Electric Charges and Fields", "topic": "Gauss's Law",
        "qtype": "mcq", "marks": 1, "difficulty": "easy", "year": 2024,
        "text": "According to Gauss's law, the total electric flux through a closed Gaussian surface depends on:",
        "options": [("A", "Shape of the surface", False), ("B", "Net charge enclosed by the surface", True), ("C", "Radius of the surface", False), ("D", "Charges outside the surface", False)],
        "explanation": "Electric flux Φ = q_enclosed / ε0 depends solely on the net enclosed charge.",
    },
    {
        "subject": "Physics", "chapter": "Electric Charges and Fields", "topic": "Gauss's Law",
        "qtype": "descriptive", "marks": 3, "difficulty": "medium", "year": 2023,
        "text": "State Gauss's law in electrostatics and write its mathematical expression, defining all symbols.",
        "official_answer": "The total electric flux through any closed surface is equal to 1/ε0 times the net charge enclosed. Mathematically, ∮ E·dA = q_enc / ε0, where E is electric field, dA is area vector, q_enc is enclosed charge, and ε0 is permittivity of free space.",
        "explanation": "1 mark for statement, 1 mark for integral formula, 1 mark for defining symbols.",
        "points": [
            ("Total electric flux equals 1/ε0 times net charge enclosed", 1.0, ["1/epsilon_0", "net enclosed charge"], ["flux", "enclosed"], "gauss_stmt"),
            ("Mathematical formula ∮ E·dA = q/ε0", 1.0, ["e.da = q/e0", "phi = q/epsilon"], ["dA", "q"], "gauss_eq"),
            ("Defines ε0 as permittivity of free space", 1.0, ["vacuum permittivity"], ["permittivity", "free space"], "eps0_def"),
        ],
    },
    {
        "subject": "Physics", "chapter": "Current Electricity", "topic": "Kirchhoff's Rules",
        "qtype": "mcq", "marks": 1, "difficulty": "easy", "year": 2024,
        "text": "Kirchhoff's Junction Rule and Loop Rule are based respectively on conservation of:",
        "options": [("A", "Energy and Charge", False), ("B", "Charge and Energy", True), ("C", "Momentum and Mass", False), ("D", "Charge and Momentum", False)],
        "explanation": "Junction rule (KCL) conserves electric charge; Loop rule (KVL) conserves energy.",
    },
    {
        "subject": "Physics", "chapter": "Current Electricity", "topic": "Ohm's Law & Drift Velocity",
        "qtype": "short", "marks": 2, "difficulty": "medium", "year": 2023,
        "text": "Write the relation between electric current (I) and drift velocity (vd) of electrons in a conductor and explain each term.",
        "official_answer": "I = n e A vd, where n is number density of free electrons, e is electronic charge, A is cross-sectional area, and vd is drift velocity.",
        "explanation": "1 mark for relation, 1 mark for defining n, e, A, vd.",
        "points": [
            ("Correct relation I = n e A vd", 1.0, ["i=neavd", "n e a v_d"], ["neavd", "drift"], "rel"),
            ("Defines n (number density), e (charge), A (cross-sectional area)", 1.0, ["free electron density", "area"], ["density", "area"], "defs"),
        ],
    },
    {
        "subject": "Physics", "chapter": "Ray Optics and Optical Instruments", "topic": "Total Internal Reflection",
        "qtype": "mcq", "marks": 1, "difficulty": "medium", "year": 2024,
        "text": "Which condition is mandatory for Total Internal Reflection (TIR) to occur?",
        "options": [("A", "Light travels from rarer to denser medium", False), ("B", "Angle of incidence is less than critical angle", False), ("C", "Light travels from denser to rarer medium with i > ic", True), ("D", "Refractive index must equal 1", False)],
        "explanation": "TIR requires denser-to-rarer propagation and incidence angle greater than the critical angle.",
    },
    {
        "subject": "Physics", "chapter": "Wave Optics", "topic": "Young's Double Slit Experiment",
        "qtype": "numerical", "marks": 3, "difficulty": "hard", "year": 2023,
        "text": "In Young's double slit experiment, write the formula for fringe width (β) and explain how β changes if: (i) slit separation d is doubled, (ii) screen distance D is doubled.",
        "official_answer": "Fringe width β = λD/d. (i) If slit separation d is doubled, fringe width β is halved. (ii) If screen distance D is doubled, fringe width β is doubled.",
        "explanation": "1 mark per formula and each sub-question.",
        "has_diagram_or_equation": True,
        "points": [
            ("States β = λD/d", 1.0, ["lambda d / d", "fringe width formula"], ["lambda", "d"], "beta_eq"),
            ("When d doubles, fringe width is halved", 1.0, ["becomes half", "halves"], ["half", "halved"], "d_effect"),
            ("When D doubles, fringe width doubles", 1.0, ["becomes double", "2 beta"], ["double", "doubled"], "D_effect"),
        ],
    },
    {
        "subject": "Physics", "chapter": "Dual Nature of Radiation and Matter", "topic": "Photoelectric Effect",
        "qtype": "mcq", "marks": 1, "difficulty": "easy", "year": 2022,
        "text": "According to Einstein's photoelectric equation, maximum kinetic energy of emitted photoelectrons depends linearly on:",
        "options": [("A", "Intensity of incident light", False), ("B", "Frequency of incident light above threshold", True), ("C", "Time of exposure", False), ("D", "Surface area of metal plate", False)],
        "explanation": "Kmax = hν - φ0 shows linear dependence on frequency ν.",
    },

    # --- MATHEMATICS ---
    {
        "subject": "Mathematics", "chapter": "Matrices and Determinants", "topic": "Inverse of a Matrix",
        "qtype": "mcq", "marks": 1, "difficulty": "easy", "year": 2024,
        "text": "A square matrix A is invertible if and only if:",
        "options": [("A", "det(A) = 0", False), ("B", "det(A) ≠ 0", True), ("C", "A is diagonal", False), ("D", "Trace(A) = 1", False)],
        "explanation": "A⁻¹ = adj(A)/det(A) exists precisely when A is non-singular, i.e. det(A) ≠ 0.",
    },
    {
        "subject": "Mathematics", "chapter": "Continuity and Differentiability", "topic": "Chain Rule",
        "qtype": "mcq", "marks": 1, "difficulty": "easy", "year": 2023,
        "text": "What is the derivative of sin(x²) with respect to x?",
        "options": [("A", "cos(x²)", False), ("B", "2x cos(x²)", True), ("C", "-2x cos(x²)", False), ("D", "2 cos(x)", False)],
        "explanation": "By the chain rule, d/dx[sin(x²)] = cos(x²) · d/dx(x²) = 2x cos(x²).",
    },
    {
        "subject": "Mathematics", "chapter": "Integrals", "topic": "Definite Integrals",
        "qtype": "mcq", "marks": 1, "difficulty": "medium", "year": 2024,
        "text": "The value of the definite integral ∫ from -π/2 to π/2 of sin³(x) dx is:",
        "options": [("A", "2", False), ("B", "1", False), ("C", "0", True), ("D", "π/2", False)],
        "explanation": "sin³(x) is an odd function, so its integral over symmetric limits [-a, a] is 0.",
    },
    {
        "subject": "Mathematics", "chapter": "Integrals", "topic": "Integration by Parts",
        "qtype": "short", "marks": 2, "difficulty": "medium", "year": 2023,
        "text": "State the Integration by Parts formula and the ILATE priority order for choosing the first function.",
        "official_answer": "Formula: ∫ u·v dx = u∫v dx - ∫(du/dx · ∫v dx) dx. ILATE stands for Inverse trigonometric, Logarithmic, Algebraic, Trigonometric, and Exponential functions.",
        "explanation": "1 mark for formula, 1 mark for full ILATE expansion.",
        "has_diagram_or_equation": True,
        "points": [
            ("Correct formula ∫uv dx = u∫v dx - ∫(u'∫v dx)dx", 1.0, ["first function integral of second"], ["u", "v"], "ibp_eq"),
            ("ILATE: Inverse, Logarithmic, Algebraic, Trigonometric, Exponential", 1.0, ["inverse trig"], ["inverse", "logarithmic", "algebraic", "trigonometric", "exponential"], "ilate"),
        ],
    },
    {
        "subject": "Mathematics", "chapter": "Vectors and 3D Geometry", "topic": "Dot and Cross Product",
        "qtype": "mcq", "marks": 1, "difficulty": "easy", "year": 2024,
        "text": "Two non-zero vectors a and b are perpendicular if and only if:",
        "options": [("A", "a × b = 0", False), ("B", "a · b = 0", True), ("C", "a · b = 1", False), ("D", "|a| = |b|", False)],
        "explanation": "a · b = |a||b|cosθ = 0 when θ = 90°.",
    },
    {
        "subject": "Mathematics", "chapter": "Probability", "topic": "Bayes' Theorem",
        "qtype": "descriptive", "marks": 3, "difficulty": "hard", "year": 2024,
        "text": "State Bayes' theorem for mutually exclusive and exhaustive events E1, E2, ..., En and explain its use in computing posterior probability.",
        "official_answer": "P(Ei|A) = [P(Ei)P(A|Ei)] / Σ[P(Ej)P(A|Ej)]. It updates the prior probability P(Ei) of an event to the posterior probability P(Ei|A) after observing event A.",
        "explanation": "Award marks for formula, denominator law of total probability, and prior-to-posterior interpretation.",
        "has_diagram_or_equation": True,
        "points": [
            ("Correct numerator P(Ei)P(A|Ei)", 1.0, ["p(ei) * p(a|ei)"], ["p(ei)", "p(a|ei)"], "num"),
            ("Correct total probability denominator sum", 1.0, ["sum of p(ej)p(a|ej)", "total probability"], ["total probability", "sum"], "den"),
            ("Explains updating prior probability to posterior probability", 1.0, ["posterior from prior"], ["prior", "posterior"], "interp"),
        ],
    },

    # --- BIOLOGY ---
    {
        "subject": "Biology", "chapter": "Molecular Basis of Inheritance", "topic": "DNA Replication",
        "qtype": "mcq", "marks": 1, "difficulty": "easy", "year": 2024,
        "text": "Which enzyme is primarily responsible for synthesizing the new DNA strand in the 5' to 3' direction?",
        "options": [("A", "DNA Ligase", False), ("B", "DNA-dependent DNA Polymerase", True), ("C", "RNA Polymerase II", False), ("D", "Restriction Endonuclease", False)],
        "explanation": "DNA polymerase catalyses polymerization of deoxyribonucleotides strictly in the 5'→3' direction.",
    },
    {
        "subject": "Biology", "chapter": "Molecular Basis of Inheritance", "topic": "DNA Replication",
        "qtype": "descriptive", "marks": 3, "difficulty": "medium", "year": 2023,
        "text": "Explain why DNA replication is called semiconservative and name the scientists who experimentally proved it in E. coli.",
        "official_answer": "DNA replication is semiconservative because each daughter DNA molecule retains one parental strand and contains one newly synthesized strand. It was experimentally proved by Matthew Meselson and Franklin Stahl using heavy nitrogen (15N).",
        "explanation": "1 mark for definition, 1 mark for Meselson & Stahl, 1 mark for 15N/density gradient centrifugation.",
        "points": [
            ("Each daughter DNA has one parental and one newly synthesized strand", 1.0, ["one old one new strand"], ["parental", "newly synthesized"], "semi_def"),
            ("Proved by Meselson and Stahl", 1.0, ["matthew meselson and franklin stahl"], ["meselson", "stahl"], "scientists"),
            ("Used 15N isotope and CsCl density gradient centrifugation", 1.0, ["heavy nitrogen", "cscl"], ["15n", "density gradient"], "method"),
        ],
    },
    {
        "subject": "Biology", "chapter": "Biotechnology: Principles and Processes", "topic": "PCR",
        "qtype": "descriptive", "marks": 3, "difficulty": "medium", "year": 2024,
        "text": "List the three sequential steps of Polymerase Chain Reaction (PCR) and name the thermostable enzyme used.",
        "official_answer": "The three steps are: 1. Denaturation (separating DNA strands at ~94°C), 2. Annealing (binding of primers), and 3. Extension (DNA synthesis using thermostable Taq polymerase isolated from Thermus aquaticus).",
        "explanation": "Marks split across the three steps and Taq polymerase.",
        "points": [
            ("Denaturation step", 1.0, ["strand separation"], ["denaturation"], "step1"),
            ("Annealing of primers", 1.0, ["primer binding"], ["annealing", "primer"], "step2"),
            ("Extension using Taq polymerase", 1.0, ["thermus aquaticus"], ["extension", "taq polymerase"], "step3"),
        ],
    },
    {
        "subject": "Biology", "chapter": "Sexual Reproduction in Flowering Plants", "topic": "Double Fertilization",
        "qtype": "mcq", "marks": 1, "difficulty": "easy", "year": 2023,
        "text": "In angiosperms, the primary endosperm nucleus (PEN) is typically:",
        "options": [("A", "Haploid (n)", False), ("B", "Diploid (2n)", False), ("C", "Triploid (3n)", True), ("D", "Tetraploid (4n)", False)],
        "explanation": "Triple fusion fuses one male gamete (n) with two polar nuclei (n+n), yielding triploid (3n) PEN.",
    },
    {
        "subject": "Biology", "chapter": "Ecosystem", "topic": "Energy Flow",
        "qtype": "mcq", "marks": 1, "difficulty": "easy", "year": 2022,
        "text": "According to Lindeman's 10% law, if producers fix 10,000 J of energy, how much energy reaches tertiary consumers?",
        "options": [("A", "1,000 J", False), ("B", "100 J", False), ("C", "10 J", True), ("D", "1 J", False)],
        "explanation": "Producers 10,000 J → Primary 1,000 J → Secondary 100 J → Tertiary 10 J.",
    },

    # --- COMPUTER SCIENCE ---
    {
        "subject": "Computer Science", "chapter": "Data Structures: Stack", "topic": "LIFO Principle",
        "qtype": "mcq", "marks": 1, "difficulty": "easy", "year": 2024,
        "text": "Which principle governs insertions and deletions in a Stack data structure?",
        "options": [("A", "FIFO (First In First Out)", False), ("B", "LIFO (Last In First Out)", True), ("C", "Random Access", False), ("D", "Round Robin", False)],
        "explanation": "In a stack, push and pop operations occur exclusively at the TOP (Last In First Out).",
    },
    {
        "subject": "Computer Science", "chapter": "Database Management and SQL", "topic": "Primary & Foreign Keys",
        "qtype": "short", "marks": 2, "difficulty": "medium", "year": 2024,
        "text": "Differentiate between a PRIMARY KEY and a FOREIGN KEY in a relational database.",
        "official_answer": "A PRIMARY KEY uniquely identifies each row in its own table and cannot contain NULL values. A FOREIGN KEY is a column that references the primary key of another table to maintain referential integrity.",
        "explanation": "1 mark for primary key properties, 1 mark for foreign key role.",
        "points": [
            ("Primary key uniquely identifies rows and disallows NULL", 1.0, ["unique identifier not null"], ["primary key", "uniquely", "null"], "pk"),
            ("Foreign key references primary key of another table for referential integrity", 1.0, ["links tables", "referential integrity"], ["foreign key", "references"], "fk"),
        ],
    },
    {
        "subject": "Computer Science", "chapter": "Computer Networks", "topic": "Protocols (TCP/IP, HTTP)",
        "qtype": "mcq", "marks": 1, "difficulty": "easy", "year": 2023,
        "text": "Which protocol is used to securely transfer hypertext web pages using TLS/SSL encryption?",
        "options": [("A", "FTP", False), ("B", "SMTP", False), ("C", "HTTPS", True), ("D", "TELNET", False)],
        "explanation": "HTTPS wraps HTTP traffic inside TLS/SSL encryption.",
    },
    {
        "subject": "Computer Science", "chapter": "Functions and File Handling in Python", "topic": "Text & CSV Files",
        "qtype": "mcq", "marks": 1, "difficulty": "medium", "year": 2023,
        "text": "Which file opening mode in Python opens a text file for appending without erasing existing contents?",
        "options": [("A", "'w'", False), ("B", "'r'", False), ("C", "'a'", True), ("D", "'w+'", False)],
        "explanation": "'a' positions the file pointer at the end and preserves existing content.",
    },
    {
        "subject": "Computer Science", "chapter": "Database Management and SQL", "topic": "SELECT & GROUP BY",
        "qtype": "descriptive", "marks": 3, "difficulty": "hard", "year": 2024,
        "text": "Explain the difference between the WHERE clause and the HAVING clause in SQL with an example.",
        "official_answer": "WHERE filters individual rows before grouping occurs and cannot use aggregate functions. HAVING filters aggregated groups created by GROUP BY and can use functions like COUNT(), AVG(), or SUM(). Example: SELECT dept, COUNT(*) FROM emp WHERE salary > 20000 GROUP BY dept HAVING COUNT(*) > 5;",
        "explanation": "1 mark for WHERE, 1 mark for HAVING, 1 mark for example.",
        "points": [
            ("WHERE filters individual rows before GROUP BY", 1.0, ["before grouping"], ["where", "rows"], "where_def"),
            ("HAVING filters grouped/aggregated results", 1.0, ["aggregate function", "after group by"], ["having", "group by"], "having_def"),
            ("Valid SQL example demonstrating usage", 1.0, ["select", "count("], ["select", "having"], "example"),
        ],
    },

    # --- ENGLISH ---
    {
        "subject": "English", "chapter": "Flamingo Prose: The Last Lesson & Lost Spring", "topic": "Linguistic Chauvinism",
        "qtype": "mcq", "marks": 1, "difficulty": "easy", "year": 2024,
        "text": "In 'The Last Lesson', what did M. Hamel write on the blackboard at the very end of the final French class?",
        "options": [("A", "Merci Beaucoup", False), ("B", "Vive La France!", True), ("C", "Bonjour Alsace", False), ("D", "Au Revoir", False)],
        "explanation": "Overcome with emotion, M. Hamel wrote 'Vive La France!' expressing deep patriotism.",
    },
    {
        "subject": "English", "chapter": "Flamingo Poetry: My Mother at Sixty-Six", "topic": "Poetic Devices",
        "qtype": "mcq", "marks": 1, "difficulty": "easy", "year": 2023,
        "text": "Which poetic device is used in 'her face ashen like that of a corpse'?",
        "options": [("A", "Metaphor", False), ("B", "Simile", True), ("C", "Alliteration", False), ("D", "Oxymoron", False)],
        "explanation": "A direct comparison using 'like' is a simile.",
    },
    {
        "subject": "English", "chapter": "Writing Skills: Formal Letters & Reports", "topic": "Format & Tone",
        "qtype": "descriptive", "marks": 3, "difficulty": "medium", "year": 2024,
        "text": "List the essential structural elements of a formal Letter to the Editor in CBSE Class 12 English.",
        "official_answer": "A formal Letter to the Editor includes: Sender's address, Date, Receiver's address (The Editor), Subject line, Salutation, Body (problem, impact, suggestions), Complimentary close, and Sender's name/signature.",
        "explanation": "Marks awarded for format completeness, subject/salutation, and structured body.",
        "points": [
            ("Sender's address, date, and receiver's address", 1.0, ["the editor", "date"], ["sender", "date", "receiver"], "headers"),
            ("Clear subject line and formal salutation", 1.0, ["dear sir"], ["subject", "salutation"], "subj"),
            ("Structured body with complimentary close and signature", 1.0, ["yours truly", "problem and suggestion"], ["body", "complimentary"], "body"),
        ],
    },
    {
        "subject": "English", "chapter": "Flamingo Prose: The Last Lesson & Lost Spring", "topic": "Themes of Poverty & Hope",
        "qtype": "short", "marks": 2, "difficulty": "medium", "year": 2023,
        "text": "Explain why the author says Saheb's name ('Saheb-e-Alam') is ironic in 'Lost Spring'.",
        "official_answer": "Saheb-e-Alam means 'lord of the universe', yet in reality Saheb is an impoverished ragpicker wandering barefoot in Seemapuri, unaware of his name's grand meaning.",
        "explanation": "1 mark for literal meaning, 1 mark for contrast with his actual poverty.",
        "points": [
            ("Literal meaning is 'lord of the universe'", 1.0, ["lord of the world"], ["lord", "universe"], "meaning"),
            ("Irony contrasted with his life as a poor barefoot ragpicker", 1.0, ["impoverished", "ragpicking"], ["ragpicker", "poverty"], "irony"),
        ],
    },
]

ACHIEVEMENTS_SEED = [
    ("first_test", "First Step Completed", "Complete and submit your very first CBSE Class 12 practice test.", "exam", "bronze", 50, "Flag"),
    ("five_tests", "Consistent Scholar", "Complete 5 evaluated practice tests across your syllabus.", "exam", "silver", 120, "BookCheck"),
    ("board_topper_81", "Distinction Achiever", "Score 81% or higher in an evaluated practice test.", "mastery", "gold", 200, "Trophy"),
    ("perfect_score", "Centum Master", "Achieve a perfect 100% score in a practice test.", "mastery", "platinum", 350, "Crown"),
    ("streak_3", "3-Day Study Streak", "Study and submit tests for 3 consecutive days.", "streak", "silver", 100, "Flame"),
    ("first_game", "Formula Challenger", "Finish a 5-minute subject-specific Formula Challenge session.", "game", "bronze", 40, "Gamepad2"),
    ("game_score_100", "Speed Scholar", "Score 100+ points in a single Formula Challenge session.", "game", "gold", 150, "Zap"),
]

GAME_ITEMS_SEED = [
    # Physics — Equation Race
    ("Physics", "equation", "Which equation expresses Einstein's photoelectric law?", ["Kmax = hν - φ0", "F = qvB sinθ", "E = mc² / λ", "V = IR + r"], "Kmax = hν - φ0", "Maximum kinetic energy equals photon energy minus work function.", 1),
    ("Physics", "unit", "What is the SI unit of magnetic flux?", ["Tesla (T)", "Weber (Wb)", "Henry (H)", "Farad (F)"], "Weber (Wb)", "1 Weber = 1 Tesla·m².", 1),
    ("Physics", "equation", "What is the fringe width formula in Young's double slit experiment?", ["β = λD / d", "β = d / λD", "β = λd / D", "β = D / λd"], "β = λD / d", "Fringe width is directly proportional to λ and D, inversely to slit separation d.", 2),
    ("Physics", "unit", "What is the SI unit of capacitance?", ["Henry", "Farad", "Ohm", "Weber"], "Farad", "1 Farad = 1 Coulomb per Volt.", 1),
    ("Physics", "equation", "Lens Maker's formula relates focal length f to radii R1, R2 as:", ["1/f = (n - 1)(1/R1 - 1/R2)", "1/f = n(1/R1 + 1/R2)", "f = (n - 1)(R1 - R2)", "1/f = (n + 1)(1/R1 - 1/R2)"], "1/f = (n - 1)(1/R1 - 1/R2)", "Standard thin lens maker equation in air.", 2),
    ("Physics", "equation", "de Broglie wavelength of a particle with momentum p is:", ["λ = h / p", "λ = hp", "λ = h² / p", "λ = p / h"], "λ = h / p", "Matter waves have wavelength inversely proportional to linear momentum.", 1),
    ("Physics", "unit", "What is the SI unit of self-inductance?", ["Weber (Wb)", "Henry (H)", "Siemens (S)", "Tesla (T)"], "Henry (H)", "1 Henry = 1 V·s/A.", 2),
    ("Physics", "equation", "Magnetic force on a moving charge q with velocity v in field B is:", ["F = q(v × B)", "F = q(v · B)", "F = qB / v", "F = v / (qB)"], "F = q(v × B)", "Lorentz magnetic force is perpendicular to both v and B.", 3),

    # Chemistry — Formula Master
    ("Chemistry", "formula", "What is the chemical formula of Potassium Dichromate?", ["KMnO4", "K2Cr2O7", "K2CrO4", "KClO3"], "K2Cr2O7", "Bright orange oxidizing agent containing Cr in +6 state.", 1),
    ("Chemistry", "formula", "Identify the functional group of aldehydes.", ["-OH", "-CHO", "-COOH", "-CO-"], "-CHO", "Aldehydes carry a terminal carbonyl group bonded to hydrogen.", 1),
    ("Chemistry", "equation", "Raoult's law for a volatile component A is:", ["pA = p°A · xA", "pA = p°A / xA", "pA = xA / p°A", "pA = kH · p°A"], "pA = p°A · xA", "Partial vapour pressure equals pure component pressure times mole fraction.", 2),
    ("Chemistry", "equation", "Half-life of a first-order reaction is:", ["t1/2 = 0.693 / k", "t1/2 = [R]0 / 2k", "t1/2 = 1 / k[R]0", "t1/2 = k / 0.693"], "t1/2 = 0.693 / k", "Independent of initial reactant concentration.", 1),
    ("Chemistry", "formula", "Which reagent is used in the Tollens' test?", ["Ammoniacal AgNO3", "Alkaline CuSO4", "Lucas reagent", "Fenton's reagent"], "Ammoniacal AgNO3", "Produces a silver mirror with aldehydes.", 2),
    ("Chemistry", "equation", "Arrhenius equation relating rate constant k to activation energy Ea:", ["k = A e^(-Ea / RT)", "k = A e^(Ea / RT)", "k = Ea / (RT)", "k = A ln(Ea / RT)"], "k = A e^(-Ea / RT)", "Higher temperature or lower Ea increases k exponentially.", 3),
    ("Chemistry", "formula", "What is the molecular formula of Acetone (Propanone)?", ["CH3CHO", "CH3COCH3", "CH3COOH", "C2H5OH"], "CH3COCH3", "Simplest ketone with three carbon atoms.", 1),

    # Mathematics — Formula Sprint
    ("Mathematics", "formula", "Evaluate ∫ e^x [f(x) + f'(x)] dx:", ["e^x · f(x) + C", "e^x · f'(x) + C", "e^x / f(x) + C", "f(x) + C"], "e^x · f(x) + C", "Classic CBSE Class 12 integration identity.", 2),
    ("Mathematics", "formula", "What is the derivative of tan⁻¹(x) with respect to x?", ["1 / (1 + x²)", "-1 / (1 + x²)", "1 / √(1 - x²)", "sec²(x)"], "1 / (1 + x²)", "Standard inverse trigonometric derivative.", 1),
    ("Mathematics", "formula", "Conditional probability P(A | B) equals:", ["P(A ∩ B) / P(B)", "P(A ∪ B) / P(B)", "P(A) · P(B)", "P(A ∩ B) / P(A)"], "P(A ∩ B) / P(B)", "Defined for P(B) > 0.", 1),
    ("Mathematics", "formula", "What is ∫ (1 / x) dx?", ["ln|x| + C", "-1 / x² + C", "x² / 2 + C", "e^x + C"], "ln|x| + C", "Logarithmic integral valid for x ≠ 0.", 1),
    ("Mathematics", "formula", "For skew lines r = a1 + λb1 and r = a2 + μb2, shortest distance uses:", ["|(b1 × b2) · (a2 - a1)| / |b1 × b2|", "|(b1 · b2) × (a2 - a1)|", "|a2 - a1| / |b1 + b2|", "(b1 · b2) / |b1||b2|"], "|(b1 × b2) · (a2 - a1)| / |b1 × b2|", "Projection of connecting vector onto common perpendicular.", 3),
    ("Mathematics", "formula", "If A is a 3×3 matrix with det(A) = k, then det(adj A) equals:", ["k²", "k³", "k", "3k"], "k²", "For an n×n matrix, |adj A| = |A|^(n-1).", 2),

    # Biology — Concept Recall
    ("Biology", "term", "Which enzyme joins Okazaki fragments on the lagging DNA strand?", ["DNA Ligase", "Helicase", "Topoisomerase", "Primase"], "DNA Ligase", "Seals phosphodiester bonds between adjacent fragments.", 1),
    ("Biology", "term", "What is the ploidy of the endosperm in flowering plants (angiosperms)?", ["Triploid (3n)", "Diploid (2n)", "Haploid (n)", "Hexaploid (6n)"], "Triploid (3n)", "Formed by triple fusion of one male gamete and two polar nuclei.", 1),
    ("Biology", "term", "The structural gene 'z' in the Lac Operon codes for:", ["β-galactosidase", "Permease", "Transacetylase", "Repressor protein"], "β-galactosidase", "Hydrolyses lactose into glucose and galactose.", 2),
    ("Biology", "term", "Molecular scissors used to cut DNA at specific palindromic sequences are:", ["Restriction Endonucleases", "Ligases", "Polymerases", "Reverse Transcriptases"], "Restriction Endonucleases", "Type II restriction enzymes recognize specific sites.", 1),
    ("Biology", "term", "Which thermostable bacterium yields Taq polymerase for PCR?", ["Thermus aquaticus", "E. coli", "Agrobacterium tumefaciens", "Bacillus thuringiensis"], "Thermus aquaticus", "Thrives in hot springs, allowing DNA synthesis at ~72°C.", 2),
    ("Biology", "term", "What percentage of energy transfers from one trophic level to the next?", ["10%", "50%", "25%", "90%"], "10%", "Lindeman's 10% energy transfer law.", 1),

    # Computer Science — Logic Sprint
    ("Computer Science", "output", "What is the output of print(2 ** 3 ** 2) in Python?", ["512", "64", "36", "12"], "512", "Exponentiation is right-associative: 3**2 = 9, then 2**9 = 512.", 2),
    ("Computer Science", "term", "Which SQL clause filters groups created by GROUP BY?", ["HAVING", "WHERE", "ORDER BY", "DISTINCT"], "HAVING", "WHERE filters rows; HAVING filters aggregated groups.", 1),
    ("Computer Science", "output", "What is the output of 'CBSE12'[::-1] in Python?", ["'21ESBC'", "'CBSE12'", "'ESBC'", "Error"], "'21ESBC'", "Slice step -1 reverses the string.", 1),
    ("Computer Science", "term", "Which data structure uses LIFO (Last In First Out)?", ["Stack", "Queue", "Graph", "Heap"], "Stack", "Elements are pushed and popped from the top.", 1),
    ("Computer Science", "term", "Which module in Python serializes objects to binary files?", ["pickle", "csv", "math", "random"], "pickle", "pickle.dump() and pickle.load() handle binary serialization.", 1),
    ("Computer Science", "output", "What does len([1, [2, 3], 4]) return in Python?", ["3", "4", "2", "5"], "3", "The nested list [2, 3] counts as a single element.", 2),

    # English — Concept Recall
    ("English", "term", "Who is the author of 'The Last Lesson'?", ["Alphonse Daudet", "Anees Jung", "William Douglas", "Selma Lagerlöf"], "Alphonse Daudet", "Set in Alsace-Lorraine during the Franco-Prussian War.", 1),
    ("English", "term", "What poetic device is 'trees sprinting' in My Mother at Sixty-Six?", ["Personification", "Simile", "Oxymoron", "Alliteration"], "Personification", "Attributing human action (sprinting) to trees.", 1),
    ("English", "term", "Which literary device compares two unlike things using 'like' or 'as'?", ["Simile", "Metaphor", "Hyperbole", "Irony"], "Simile", "Example: 'pale as a late winter's moon'.", 1),
    ("English", "term", "In 'Lost Spring', Saheb-e-Alam works as a ragpicker in which locality?", ["Seemapuri", "Firozabad", "Champaran", "Muzaffarpur"], "Seemapuri", "On the periphery of Delhi.", 2),
    ("English", "term", "Where does the complimentary close appear in a formal Letter to the Editor?", ["After the body, before signature", "Above the sender's address", "Inside the subject line", "Next to the date"], "After the body, before signature", "Standard CBSE formal letter layout.", 1),
]


def seed_database(db: Session) -> None:
    """Populate initial Class 12 subjects, chapters, demo users, demo question bank, games, and badges."""
    # 1. Demo users (Admin + Student)
    if not db.query(User).filter(User.email == settings.DEMO_ADMIN_EMAIL.lower()).first():
        admin_user = User(
            full_name="AI ExamPrep Administrator",
            email=settings.DEMO_ADMIN_EMAIL.lower(),
            password_hash=hash_password(settings.DEMO_ADMIN_PASSWORD),
            role=UserRole.ADMIN.value,
            is_minor_consent_acknowledged=True,
        )
        db.add(admin_user)
        db.flush()
        db.add(StudentProfile(user_id=admin_user.id, class_level=12, board="CBSE"))

    if not db.query(User).filter(User.email == settings.DEMO_STUDENT_EMAIL.lower()).first():
        student_user = User(
            full_name="Aarav Sharma (Demo Student)",
            email=settings.DEMO_STUDENT_EMAIL.lower(),
            password_hash=hash_password(settings.DEMO_STUDENT_PASSWORD),
            role=UserRole.STUDENT.value,
            is_minor_consent_acknowledged=True,
        )
        db.add(student_user)
        db.flush()
        db.add(
            StudentProfile(
                user_id=student_user.id,
                class_level=12,
                board="CBSE",
                target_year=2027,
                target_percentage=95,
                daily_study_minutes=150,
            )
        )
    db.commit()

    # 2. Subjects, Chapters, Topics (strictly Class 12, 6 subjects)
    subj_map: dict[str, Subject] = {}
    chap_map: dict[tuple[str, str], Chapter] = {}
    topic_map: dict[tuple[str, str, str], Topic] = {}

    for sdata in SUBJECTS_SEED:
        subj = db.query(Subject).filter(Subject.name == sdata["name"]).first()
        if not subj:
            subj = Subject(
                name=sdata["name"],
                slug=_slug(sdata["name"]),
                code=sdata["code"],
                class_level=12,
                description=sdata["description"],
                accent_color=sdata["accent_color"],
                icon_name=sdata["icon_name"],
                game_name=sdata["game_name"],
                max_board_marks=sdata["max_board_marks"],
                display_order=sdata["display_order"],
            )
            db.add(subj)
            db.flush()
        subj_map[sdata["name"]] = subj

        for c_idx, (cname, weight, topics) in enumerate(sdata["chapters"], start=1):
            cslug = _slug(cname)
            chap = db.query(Chapter).filter(Chapter.subject_id == subj.id, Chapter.slug == cslug).first()
            if not chap:
                chap = Chapter(
                    subject_id=subj.id,
                    name=cname,
                    slug=cslug,
                    chapter_number=c_idx,
                    weightage_marks=weight,
                )
                db.add(chap)
                db.flush()
            chap_map[(sdata["name"], cname)] = chap

            for tname in topics:
                tslug = _slug(tname)
                top = db.query(Topic).filter(Topic.chapter_id == chap.id, Topic.slug == tslug).first()
                if not top:
                    top = Topic(chapter_id=chap.id, name=tname, slug=tslug)
                    db.add(top)
                    db.flush()
                topic_map[(sdata["name"], cname, tname)] = top

    db.commit()

    # 3. Demo Question Paper container + clearly labeled DEMO questions
    existing_q_count = db.query(Question).count()
    if existing_q_count == 0:
        demo_paper_map: dict[str, QuestionPaper] = {}
        admin_u = db.query(User).filter(User.role == UserRole.ADMIN.value).first()
        for sname, subj in subj_map.items():
            paper = QuestionPaper(
                title=f"[DEMO] CBSE Class 12 {sname} — Sample Demonstration Bank",
                subject_id=subj.id,
                class_level=12,
                academic_year=2024,
                paper_type="demo",
                source_reference="[DEMO] Clearly labeled demonstration dataset — import verified CBSE PDFs via Admin Dashboard",
                extraction_status="approved",
                is_demo=True,
                uploaded_by_id=admin_u.id if admin_u else None,
            )
            db.add(paper)
            db.flush()
            demo_paper_map[sname] = paper

        now = datetime.now(timezone.utc)
        for qdata in DEMO_QUESTIONS:
            sname = qdata["subject"]
            cname = qdata["chapter"]
            tname = qdata["topic"]
            subj = subj_map[sname]
            chap = chap_map[(sname, cname)]
            top = topic_map.get((sname, cname, tname))

            q_obj = Question(
                paper_id=demo_paper_map[sname].id,
                class_level=12,
                subject_id=subj.id,
                chapter_id=chap.id,
                topic_id=top.id if top else None,
                question_text=qdata["text"],
                question_type=qdata["qtype"],
                marks=qdata["marks"],
                difficulty=qdata["difficulty"],
                academic_year=qdata["year"],
                source_reference=f"[DEMO] Demonstration item ({qdata['year']})",
                case_passage=qdata.get("case_passage"),
                has_diagram_or_equation=qdata.get("has_diagram_or_equation", False),
                status="approved",
                is_demo=True,
                verified_by_id=admin_u.id if admin_u else None,
                verified_at=now,
            )
            db.add(q_obj)
            db.flush()

            for opt_label, opt_text, is_cor in qdata.get("options", []):
                db.add(
                    QuestionOption(
                        question_id=q_obj.id,
                        option_label=opt_label,
                        option_text=opt_text,
                        is_correct=is_cor,
                    )
                )

            scheme = MarkingScheme(
                question_id=q_obj.id,
                official_answer=qdata.get("official_answer", ""),
                explanation=qdata.get("explanation", ""),
                partial_credit_allowed=qdata.get("partial_credit_allowed", True),
                common_incorrect_statements=qdata.get("common_incorrect", []),
                source_reference="[DEMO] Rubric for demonstration question",
            )
            db.add(scheme)
            db.flush()

            for idx, (desc, m_alloc, alts, kws, ckey) in enumerate(qdata.get("points", []), start=1):
                db.add(
                    MarkingPoint(
                        marking_scheme_id=scheme.id,
                        point_order=idx,
                        description=desc,
                        marks_allocated=m_alloc,
                        accepted_alternatives=alts,
                        required_keywords=kws,
                        concept_key=ckey,
                    )
                )
        db.commit()

    # 4. Achievements
    for code, title, desc, cat, rarity, xp, icon in ACHIEVEMENTS_SEED:
        if not db.query(Achievement).filter(Achievement.code == code).first():
            db.add(
                Achievement(
                    code=code,
                    title=title,
                    description=desc,
                    category=cat,
                    rarity=rarity,
                    xp_reward=xp,
                    icon_name=icon,
                )
            )
    db.commit()

    # 5. Game items (Formula Master, Equation Race, Formula Sprint, Concept Recall, Logic Sprint)
    if db.query(GameItem).count() == 0:
        for sname, cat, prompt, opts, cor, expl, diff in GAME_ITEMS_SEED:
            subj = subj_map.get(sname)
            if not subj:
                continue
            db.add(
                GameItem(
                    subject_id=subj.id,
                    game_name=subj.game_name,
                    category=cat,
                    prompt=prompt,
                    options=opts,
                    correct_answer=cor,
                    explanation=expl,
                    difficulty=diff,
                    is_demo=True,
                )
            )
        db.commit()

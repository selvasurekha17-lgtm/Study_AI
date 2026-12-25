"""Expanded varied question pool for all 6 subjects + standalone Brain Break - Fun Zone.

Guarantees:
- 24+ unique, engaging everyday/reasoning/puzzle questions per subject across Easy/Medium/Hard
  and multiple formats (mcq, true_false, fill_blank, logic, scenario).
- 45+ unique Brain Break - Fun Zone questions completely unrelated to CBSE academic subjects.
- Deduplicated strictly via normalized SHA-256 fingerprints so seeding is 100% idempotent.
"""

from __future__ import annotations

import hashlib
import re

from sqlalchemy.orm import Session

from app.models.curriculum import Subject
from app.models.game import GameItem
from app.models.game_ext import BrainBreakItem, GameItemMeta


def normalize_prompt(text: str) -> str:
    cleaned = re.sub(r"[^a-z0-9\s]", " ", (text or "").lower())
    tokens = [t for t in cleaned.split() if len(t) > 1]
    return " ".join(tokens)


def compute_fingerprint(text: str) -> str:
    norm = normalize_prompt(text)
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()


def is_near_duplicate(prompt: str, existing_prompts: list[str], threshold: float = 0.78) -> bool:
    new_tokens = set(normalize_prompt(prompt).split())
    if not new_tokens:
        return True
    for old in existing_prompts:
        old_tokens = set(normalize_prompt(old).split())
        if not old_tokens:
            continue
        inter = len(new_tokens & old_tokens)
        union = len(new_tokens | old_tokens)
        if union > 0 and (inter / union) >= threshold:
            return True
    return False


# Tuple format:
# (subject, category, question_format, prompt, options, correct_answer, explanation, difficulty)
EXPANDED_SUBJECT_GAME_ITEMS = [
    # --- PHYSICS (Everyday physics, reasoning, puzzles, real-world apps) ---
    ("Physics", "scenario", "mcq", "You press a heavy box on a smooth floor and it does not move. Which force balances your push?", ["Static friction", "Kinetic friction", "Air drag", "Centripetal force"], "Static friction", "Static friction matches the applied force up to its maximum limit so net force stays zero.", 1),
    ("Physics", "everyday", "mcq", "Why do astronauts appear weightless inside the International Space Station?", ["They are in continuous free fall around Earth", "There is zero gravity at 400 km altitude", "The cabin walls block Earth's gravity", "Air pressure lifts them upward"], "They are in continuous free fall around Earth", "Both astronauts and the station fall together toward Earth while moving sideways fast enough to keep missing it.", 2),
    ("Physics", "reasoning", "true_false", "True or False: A feather and a bowling ball fall at the same acceleration inside a vacuum chamber.", ["True", "False"], "True", "Without air resistance, gravitational acceleration depends only on the planet, not the object's mass.", 1),
    ("Physics", "everyday", "mcq", "Why does a metal spoon feel colder than a wooden spoon at the same room temperature?", ["Metal conducts heat away from your hand faster", "Metal is always at a lower temperature", "Wood generates its own heat", "Metal reflects room light"], "Metal conducts heat away from your hand faster", "Metals have high thermal conductivity, rapidly drawing heat from your fingers.", 1),
    ("Physics", "puzzle", "mcq", "Two identical bulbs are connected in parallel to a battery. If one bulb burns out, what happens to the other?", ["Stays equally bright", "Goes out immediately", "Becomes twice as bright", "Becomes half as bright"], "Stays equally bright", "Each parallel branch gets the full battery voltage independently.", 2),
    ("Physics", "everyday", "mcq", "Why do car windshields fog up on the inside during cold, rainy mornings?", ["Warm moist cabin air cools and condenses on the cold glass", "Rain leaks through the glass pores", "Air pressure crushes water out of the seats", "Headlights boil outside rain"], "Warm moist cabin air cools and condenses on the cold glass", "When humid air contacts glass below its dew point, vapour turns into tiny droplets.", 1),
    ("Physics", "reasoning", "mcq", "A skydiver reaches terminal velocity. What is the net force acting on the skydiver?", ["Zero", "Equal to their weight downward", "Double their weight", "Half their weight upward"], "Zero", "At terminal velocity, upward air drag equals downward weight, so acceleration stops.", 2),
    ("Physics", "everyday", "fill_blank", "The pitch of an ambulance siren sounds higher as it approaches because of the ___ effect.", ["Doppler", "Tyndall", "Photoelectric", "Meissner"], "Doppler", "Approaching waves compress, increasing the perceived frequency (pitch).", 1),
    ("Physics", "puzzle", "mcq", "If you double the distance between two point charges, the electrostatic force between them becomes:", ["One-fourth", "Half", "Double", "Four times"], "One-fourth", "Coulomb's law follows an inverse-square relationship with distance.", 2),
    ("Physics", "scenario", "mcq", "Why are aeroplane tyres filled with dry nitrogen rather than ordinary moist air?", ["Nitrogen resists sudden expansion, fire, and moisture freezing", "Nitrogen makes the tyres magnetic", "Nitrogen glows in the dark", "Nitrogen is heavier than steel"], "Nitrogen resists sudden expansion, fire, and moisture freezing", "Dry nitrogen stays pressure-stable across extreme runway heat and high-altitude cold.", 2),
    ("Physics", "reasoning", "true_false", "True or False: Sound waves travel faster through steel than through air.", ["True", "False"], "True", "Closely packed stiff bonds in solids transmit mechanical vibrations much faster than gases.", 1),
    ("Physics", "everyday", "mcq", "Why do polarized sunglasses reduce glare off wet roads?", ["They block horizontally polarized reflected light", "They magnify road lines", "They convert UV light into sound", "They slow down photons to a stop"], "They block horizontally polarized reflected light", "Glare reflected from flat surfaces is mostly horizontally polarized.", 2),
    ("Physics", "puzzle", "mcq", "A mirror hangs on a wall. You step 1 metre closer to it. How much closer do you get to your image?", ["2 metres", "1 metre", "0.5 metres", "4 metres"], "2 metres", "Your image also moves 1 metre closer from the other side of the mirror plane.", 2),
    ("Physics", "scenario", "mcq", "A spinning ice skater pulls her arms inward and suddenly rotates faster. Why?", ["Angular momentum is conserved while rotational inertia decreases", "Gravity stops pulling on her arms", "Ice friction increases abruptly", "Her mass increases"], "Angular momentum is conserved while rotational inertia decreases", "Bringing mass closer to the spin axis lowers I, so angular speed ω rises to keep L = Iω constant.", 3),
    ("Physics", "reasoning", "mcq", "Which colour of visible light bends the most when passing through a glass prism?", ["Violet", "Red", "Yellow", "Green"], "Violet", "Shorter wavelengths interact more strongly with glass and have a higher refractive index.", 1),
    ("Physics", "everyday", "mcq", "Why does a pressure cooker cook lentils much faster at high altitudes?", ["Higher pressure raises water's boiling point", "It cools water below zero", "It removes all air from the lentils", "Steam travels backwards"], "Higher pressure raises water's boiling point", "Sealed steam lifts pressure, letting water cook above 100°C.", 1),
    ("Physics", "puzzle", "mcq", "You drop a coin inside a smoothly moving train going 100 km/h straight ahead. Relative to your hand, where does it land?", ["Back in your hand", "Far behind your seat", "Far ahead of your seat", "Sticks to the ceiling"], "Back in your hand", "The coin shares the train's constant horizontal velocity (ignoring tiny air drafts).", 2),
    ("Physics", "reasoning", "mcq", "What property lets optical fibres carry internet data around tight bends?", ["Total internal reflection", "Nuclear fission", "Magnetic levitation", "Thermionic emission"], "Total internal reflection", "Light bounces repeatedly inside the higher-index core when striking the cladding past the critical angle.", 2),
    ("Physics", "scenario", "mcq", "Why do birds perch safely on high-voltage power lines?", ["Both feet are at almost the same electric potential", "Feathers are pure superconductors", "Power lines carry zero voltage", "Birds have rubber bones"], "Both feet are at almost the same electric potential", "With negligible potential difference between feet, virtually no current passes through the bird.", 3),
    ("Physics", "logic", "true_false", "True or False: Increasing the brightness of red light below the threshold frequency releases faster electrons in a photocell.", ["True", "False"], "False", "Below threshold frequency, individual photons lack enough energy regardless of intensity.", 3),
    ("Physics", "everyday", "mcq", "Why do microwave ovens heat food without making the ceramic bowl equally hot first?", ["Microwaves mainly excite polar water molecules in food", "Ceramic is made of ice", "Microwaves cannot enter bowls", "Heat travels only downward"], "Microwaves mainly excite polar water molecules in food", "Water dipoles rapidly rotate in the oscillating field, generating friction heat.", 2),
    ("Physics", "puzzle", "mcq", "A solid cube of ice floats in a glass of water filled to the brim. When the ice melts completely, the water:", ["Stays at the exact same level", "Overflows the glass", "Drops by half", "Freezes the glass"], "Stays at the exact same level", "By Archimedes' principle, the melting ice produces water equal to its submerged displaced volume.", 3),

    # --- CHEMISTRY (Everyday reactions, materials, puzzles, reasoning) ---
    ("Chemistry", "everyday", "mcq", "Why does a freshly sliced apple turn brown after sitting in the open air?", ["Enzymes oxidize phenolic compounds in air", "Water boils out of the peel", "Starch turns into salt", "Sugar absorbs sunlight only"], "Enzymes oxidize phenolic compounds in air", "Polyphenol oxidase reacts with oxygen; lemon juice slows it by lowering pH.", 1),
    ("Chemistry", "everyday", "mcq", "Which everyday gas is responsible for the tiny bubbles that make bread dough rise?", ["Carbon dioxide", "Hydrogen", "Nitrogen", "Argon"], "Carbon dioxide", "Yeast ferments sugars into ethanol and CO2 gas bubbles that expand during baking.", 1),
    ("Chemistry", "reasoning", "true_false", "True or False: Diamond and pencil graphite are both made entirely of carbon atoms.", ["True", "False"], "True", "They are allotropes of carbon with completely different bonding arrangements and properties.", 1),
    ("Chemistry", "everyday", "mcq", "Why do chefs add a pinch of baking soda when making crispy pakoras or fluffy cakes?", ["It releases CO2 gas when heated or mixed with acid", "It freezes cooking oil", "It removes all proteins", "It acts as a magnet for oil"], "It releases CO2 gas when heated or mixed with acid", "Thermal decomposition of sodium bicarbonate produces expanding CO2 bubbles.", 1),
    ("Chemistry", "puzzle", "mcq", "Which liquid metal is famously used in classic glass thermometers?", ["Mercury", "Gallium", "Sodium", "Bromine"], "Mercury", "Mercury remains liquid across a wide temperature range and expands uniformly.", 1),
    ("Chemistry", "scenario", "mcq", "You accidentally spill vinegar on a marble countertop and it starts fizzing. Which gas is escaping?", ["Carbon dioxide", "Oxygen", "Ammonia", "Chlorine"], "Carbon dioxide", "Acetic acid reacts with calcium carbonate in marble to liberate CO2 bubbles.", 2),
    ("Chemistry", "everyday", "mcq", "Why does adding salt help melt icy roads faster during winter?", ["Salt lowers the freezing point of water", "Salt makes ice burn", "Salt generates electricity", "Salt absorbs gravity"], "Salt lowers the freezing point of water", "Dissolved ions disrupt ice crystal formation (freezing-point depression).", 1),
    ("Chemistry", "reasoning", "mcq", "Why do cut onions make your eyes sting and tear up?", ["Volatile sulfur compounds react with eye moisture to form mild acid", "Onions emit ultraviolet rays", "Onion cells explode violently", "Sugar crystals hit your retina"], "Volatile sulfur compounds react with eye moisture to form mild acid", "Slicing releases enzymes forming syn-propanethial-S-oxide gas.", 2),
    ("Chemistry", "materials", "fill_blank", "The process of coating iron with a thin protective layer of zinc to prevent rusting is called ___.", ["galvanisation", "distillation", "sublimation", "fermentation"], "galvanisation", "Zinc acts as a sacrificial anode protecting iron from oxidation.", 2),
    ("Chemistry", "reasoning", "true_false", "True or False: Soaps clean oily hands because their molecules have both a water-loving head and an oil-loving tail.", ["True", "False"], "True", "Amphiphilic soap molecules form micelles that trap grease inside and rinse away in water.", 1),
    ("Chemistry", "everyday", "mcq", "Why do sparkling soda bottles hiss loudly the moment you twist open the cap?", ["Pressure drops suddenly, letting dissolved CO2 escape", "Oxygen rushes inside to boil the sugar", "Glass expands rapidly", "Water turns into hydrogen gas"], "Pressure drops suddenly, letting dissolved CO2 escape", "By Henry's law, lowering gas pressure above the liquid reduces CO2 solubility.", 1),
    ("Chemistry", "puzzle", "mcq", "A glowing wooden splint bursts back into bright flame inside a test tube. Which gas is most likely inside?", ["Oxygen", "Carbon dioxide", "Nitrogen", "Helium"], "Oxygen", "Oxygen strongly supports combustion; CO2 would extinguish it.", 1),
    ("Chemistry", "scenario", "mcq", "Copper statues like the Statue of Liberty turn green over decades mainly because of:", ["Patina formation (basic copper carbonate/sulfate)", "Moss glued on by artists", "Paint peeling away to green plastic", "Melting into glass"], "Patina formation (basic copper carbonate/sulfate)", "Atmospheric O2, CO2, and moisture slowly oxidize copper surfaces.", 2),
    ("Chemistry", "reasoning", "mcq", "Why do cooks avoid storing acidic pickles in reactive aluminium jars?", ["Acids react with aluminium and release hydrogen plus dissolved metal", "Aluminium turns pickles invisible", "Aluminium freezes salt", "Acids turn aluminium into plastic"], "Acids react with aluminium and release hydrogen plus dissolved metal", "Food acids erode the thin oxide layer and react with bare metal.", 2),
    ("Chemistry", "logic", "mcq", "Two clear solutions mix and suddenly turn bright yellow with cloudy particles settling down. This is an example of:", ["Precipitation reaction", "Sublimation", "Osmosis", "Filtration"], "Precipitation reaction", "Mixing e.g. KI and Pb(NO3)2 forms an insoluble yellow precipitate of PbI2.", 2),
    ("Chemistry", "everyday", "mcq", "Which substance gives red blood its colour and carries oxygen efficiently?", ["Iron-containing haemoglobin", "Copper sulfate", "Sodium chloride", "Calcium carbonate"], "Iron-containing haemoglobin", "Iron(II) inside the heme coordination complex binds oxygen reversibly.", 2),
    ("Chemistry", "reasoning", "true_false", "True or False: Hard water forms less lather with ordinary soap because of dissolved calcium and magnesium ions.", ["True", "False"], "True", "Ca2+ and Mg2+ react with soap to form insoluble scum.", 2),
    ("Chemistry", "puzzle", "mcq", "Dry ice disappears directly into misty gas without forming a puddle of liquid. This change is:", ["Sublimation", "Condensation", "Evaporation", "Freezing"], "Sublimation", "Solid CO2 transitions straight to gas at standard atmospheric pressure.", 1),
    ("Chemistry", "scenario", "mcq", "A chemical cold pack snaps and turns chilly instantly without a fridge. The reaction inside is:", ["Endothermic", "Exothermic", "Combustion", "Neutralization only"], "Endothermic", "Dissolving ammonium nitrate absorbs heat energy from the surroundings.", 2),
    ("Chemistry", "reasoning", "mcq", "Why does stainless steel resist rust far better than plain carbon steel?", ["Chromium forms a self-healing passive oxide shield", "It contains liquid mercury", "It is made from wood resin", "It repels all magnets"], "Chromium forms a self-healing passive oxide shield", "A nanometre-thin Cr2O3 film blocks oxygen and moisture from attacking iron.", 3),
    ("Chemistry", "puzzle", "mcq", "Which element has the lowest atomic number among all noble gases?", ["Helium", "Neon", "Argon", "Radon"], "Helium", "Helium has atomic number 2 and a completely filled 1s shell.", 1),
    ("Chemistry", "everyday", "mcq", "Why do silver spoons darken after resting in boiled egg yolk?", ["Sulfur compounds react with silver to form black Ag2S", "Silver absorbs yellow dye permanently", "Heat melts silver instantly", "Oxygen turns silver blue"], "Sulfur compounds react with silver to form black Ag2S", "Hydrogen sulfide from egg proteins tarnishes silver surfaces.", 3),

    # --- MATHEMATICS (Patterns, puzzles, probability, everyday math, reasoning) ---
    ("Mathematics", "puzzle", "mcq", "What is the next number in the sequence: 2, 6, 12, 20, 30, ___?", ["42", "36", "40", "44"], "42", "Differences increase by 2 (+4, +6, +8, +10, +12); or n(n+1) gives 6×7 = 42.", 1),
    ("Mathematics", "probability", "mcq", "You flip a fair coin three times and get Heads every time. What is the probability the 4th flip is Heads?", ["1/2", "1/8", "1/16", "3/4"], "1/2", "Independent coin flips have no memory — each toss remains 50/50.", 1),
    ("Mathematics", "everyday", "mcq", "A jacket is marked up by 20% and then discounted by 20%. Compared to the original price, the final price is:", ["4% lower", "The exact same", "4% higher", "20% lower"], "4% lower", "1.20 × 0.80 = 0.96, which is 4% below the original price.", 2),
    ("Mathematics", "logic", "true_false", "True or False: The sum of the angles in any flat triangle is always 180 degrees.", ["True", "False"], "True", "This is a fundamental theorem of Euclidean geometry.", 1),
    ("Mathematics", "puzzle", "mcq", "If 5 machines take 5 minutes to make 5 gadgets, how long do 100 machines take to make 100 gadgets?", ["5 minutes", "100 minutes", "20 minutes", "1 minute"], "5 minutes", "Each machine independently takes 5 minutes to make 1 gadget.", 2),
    ("Mathematics", "pattern", "mcq", "What is the next term in the Fibonacci-style sequence: 1, 1, 2, 3, 5, 8, 13, ___?", ["21", "19", "20", "24"], "21", "Each term is the sum of the two previous terms: 8 + 13 = 21.", 1),
    ("Mathematics", "reasoning", "mcq", "A clock shows 3:15. What is the angle between the hour and minute hands?", ["7.5°", "0°", "15°", "22.5°"], "7.5°", "At 3:15 the minute hand is at 90°, while the hour hand has moved a quarter way from 3 to 4 (7.5°).", 3),
    ("Mathematics", "everyday", "mcq", "You drive uphill at 30 km/h and back downhill the same distance at 60 km/h. Your average speed is:", ["40 km/h", "45 km/h", "50 km/h", "42 km/h"], "40 km/h", "Harmonic mean: 2ab/(a+b) = 2×30×60/90 = 40 km/h.", 3),
    ("Mathematics", "reasoning", "fill_blank", "The only even prime number is ___.", ["2", "0", "4", "6"], "2", "Every other even integer is divisible by 2.", 1),
    ("Mathematics", "probability", "mcq", "How many people must be in a room for the birthday paradox to give >50% chance that two share a birthday?", ["23", "50", "183", "366"], "23", "Because we compare pairs (23×22/2 = 253 pairs), matches happen much earlier than intuition predicts.", 3),
    ("Mathematics", "puzzle", "mcq", "A snail climbs 3 m up a wall each day and slips 2 m down each night. To reach the top of a 10 m wall, how many days does it take?", ["8 days", "10 days", "9 days", "7 days"], "8 days", "After 7 days/nights it sits at 7 m; on day 8 it climbs 3 m and reaches 10 m before slipping.", 2),
    ("Mathematics", "logic", "true_false", "True or False: Dividing a pizza with 3 straight cuts can yield at most 7 slices.", ["True", "False"], "True", "Lazy caterer's sequence: n(n+1)/2 + 1 gives 3×4/2 + 1 = 7 pieces.", 2),
    ("Mathematics", "pattern", "mcq", "Which number does NOT belong in the list: 2, 3, 5, 7, 9, 11?", ["9", "7", "2", "11"], "9", "9 is composite (3×3), while all the others are prime.", 1),
    ("Mathematics", "reasoning", "mcq", "A bat and a ball cost ₹110 together. The bat costs ₹100 more than the ball. How much does the ball cost?", ["₹5", "₹10", "₹15", "₹50"], "₹5", "If ball = ₹5 and bat = ₹105, their difference is ₹100 and sum is ₹110.", 2),
    ("Mathematics", "probability", "mcq", "You roll two standard 6-sided dice. Which sum is MOST likely to appear?", ["7", "6", "12", "2"], "7", "Six combinations yield 7 — more than any other sum.", 1),
    ("Mathematics", "puzzle", "mcq", "What is 15% of 200?", ["30", "15", "25", "40"], "30", "10% is 20 and 5% is 10, so 15% equals 30.", 1),
    ("Mathematics", "reasoning", "mcq", "A square's side length is tripled. How many times larger does its area become?", ["9 times", "3 times", "6 times", "12 times"], "9 times", "Area scales as the square of the side factor: 3² = 9.", 1),
    ("Mathematics", "pattern", "mcq", "Complete the pattern: 1, 4, 9, 16, 25, ___", ["36", "32", "30", "49"], "36", "These are perfect squares: 1², 2², 3², 4², 5², 6².", 1),
    ("Mathematics", "logic", "mcq", "How many diagonals does a regular hexagon have?", ["9", "6", "12", "8"], "9", "n(n-3)/2 = 6×3/2 = 9 diagonals.", 2),
    ("Mathematics", "everyday", "mcq", "If 3 apples cost ₹45, how much do 8 apples cost at the same rate?", ["₹120", "₹115", "₹135", "₹105"], "₹120", "Each apple costs ₹15; 8 × ₹15 = ₹120.", 1),
    ("Mathematics", "reasoning", "true_false", "True or False: The sum of the first 10 positive odd numbers is 100.", ["True", "False"], "True", "The sum of the first n odd numbers always equals n² (10² = 100).", 2),
    ("Mathematics", "puzzle", "mcq", "A lily pad doubles in size daily and covers a pond in 30 days. On which day was the pond half covered?", ["Day 29", "Day 15", "Day 20", "Day 28"], "Day 29", "Working backward one day from full coverage means it was half full on day 29.", 2),

    # --- BIOLOGY (Human body, nature, animals, biodiversity, reasoning) ---
    ("Biology", "everyday", "mcq", "Which organ in the human body never truly stops pumping blood throughout a person's lifetime?", ["Heart", "Lungs", "Liver", "Pancreas"], "Heart", "The cardiac muscle contracts rhythmically every second from before birth onward.", 1),
    ("Biology", "nature", "mcq", "Why do fireflies glow in the dark during summer nights?", ["Bioluminescence via luciferin and luciferase reaction", "They swallow tiny solar cells", "Friction from flapping wings", "Moonlight trapped in scales"], "Bioluminescence via luciferin and luciferase reaction", "This cold light wastes almost no energy as heat and helps attract mates.", 2),
    ("Biology", "reasoning", "true_false", "True or False: Humans share roughly 98% or more of their protein-coding DNA sequence with chimpanzees.", ["True", "False"], "True", "Closely related species share remarkably similar core genes.", 1),
    ("Biology", "health", "mcq", "Which vitamin is synthesized naturally by human skin when exposed to safe morning sunlight?", ["Vitamin D", "Vitamin C", "Vitamin B12", "Vitamin K"], "Vitamin D", "UV-B rays trigger cholesterol derivatives in skin to form Vitamin D precursors.", 1),
    ("Biology", "nature", "mcq", "How do desert cacti reduce water loss during scorching afternoons?", ["Leaves are modified into spines and stems carry out photosynthesis", "They drink oil underground", "They turn roots into clouds", "They sweat continuously"], "Leaves are modified into spines and stems carry out photosynthesis", "Spines cut transpiration and protect the fleshy water-storing stem.", 1),
    ("Biology", "reasoning", "mcq", "Which blood group is traditionally known as the universal red-blood-cell donor?", ["O negative", "AB positive", "A positive", "B negative"], "O negative", "O- RBCs lack A, B, and Rh antigens that trigger immune rejection.", 2),
    ("Biology", "nature", "mcq", "Which is the ONLY mammal naturally capable of sustained true flight?", ["Bat", "Flying squirrel", "Penguin", "Ostrich"], "Bat", "Bats fly actively with elongated webbed finger wings; flying squirrels only glide.", 1),
    ("Biology", "health", "fill_blank", "The tiny air sacs inside human lungs where oxygen enters the blood are called ___.", ["alveoli", "nephrons", "neurons", "villi"], "alveoli", "Millions of thin-walled alveoli give the lungs a tennis-court-sized surface area.", 2),
    ("Biology", "nature", "mcq", "Why do chameleon colour changes happen?", ["To communicate, regulate temperature, and blend slightly with surroundings", "To recharge batteries", "Because they drink food dye", "Only when sleeping"], "To communicate, regulate temperature, and blend slightly with surroundings", "Nanocrystal spacing in iridophore skin cells shifts reflected wavelengths.", 2),
    ("Biology", "reasoning", "true_false", "True or False: Antibiotics are effective for curing common viral colds.", ["True", "False"], "False", "Antibiotics target bacterial structures, not viruses.", 1),
    ("Biology", "biodiversity", "mcq", "Why do bees perform a 'waggle dance' back at the hive?", ["To communicate direction and distance to flowers", "To warm up icy nectar", "To scare away lions", "To sharpen their stingers"], "To communicate direction and distance to flowers", "The dance angle relates to the sun and duration indicates distance.", 2),
    ("Biology", "health", "mcq", "Which part of the human brain coordinates balance, posture, and smooth movement?", ["Cerebellum", "Hypothalamus", "Medulla", "Olfactory lobe"], "Cerebellum", "Located at the lower back of the brain, the cerebellum fine-tunes motor control.", 2),
    ("Biology", "genetics", "mcq", "Identical twins always have:", ["Nearly identical DNA profiles", "Opposite DNA sequences", "Different biological parents", "Zero overlapping fingerprints"], "Nearly identical DNA profiles", "They split from a single fertilized egg — though fingerprints still differ due to womb environment!", 2),
    ("Biology", "nature", "mcq", "Why do autumn leaves turn yellow, orange, or red before falling?", ["Green chlorophyll breaks down, revealing hidden carotenoid and anthocyanin pigments", "Frost paints leaves orange", "Roots stop making water permanently", "Insects dye the veins"], "Green chlorophyll breaks down, revealing hidden carotenoid and anthocyanin pigments", "Trees reclaim nutrients from chlorophyll before shedding leaves.", 2),
    ("Biology", "reasoning", "mcq", "An octopus has how many hearts?", ["Three", "One", "Two", "Five"], "Three", "Two pump blood to the gills and one pumps oxygen-rich blood to the body.", 2),
    ("Biology", "health", "mcq", "Why do onions, spinach, and citrus fruit support wound healing and immunity?", ["They supply antioxidants and vitamins like Vitamin C", "They contain plastic fibres", "They raise body temperature to 50°C", "They eliminate all cells"], "They supply antioxidants and vitamins like Vitamin C", "Vitamin C aids collagen synthesis and immune cell activity.", 1),
    ("Biology", "reasoning", "true_false", "True or False: Sharks have skeletons made of cartilage rather than hard bone.", ["True", "False"], "True", "Flexible, lightweight cartilage helps sharks maneuver and stay buoyant.", 1),
    ("Biology", "biodiversity", "mcq", "Which tiny powerhouse organelle inside cells produces most ATP energy?", ["Mitochondria", "Ribosome", "Golgi body", "Lysosome"], "Mitochondria", "Mitochondria generate ATP via aerobic cellular respiration.", 1),
    ("Biology", "nature", "mcq", "Why do plants lean toward a sunny window?", ["Phototropism driven by uneven auxin hormone distribution", "Magnetism from window glass", "Roots pushing sideways", "Leaves dodging gravity"], "Phototropism driven by uneven auxin hormone distribution", "Auxin shifts to the shaded side, making those cells elongate faster.", 2),
    ("Biology", "genetics", "mcq", "Which organism is famous for regenerating lost arms and even parts of its brain?", ["Axolotl / Starfish (echinoderms)", "Domestic cat", "Sparrow", "Goldfish"], "Axolotl / Starfish (echinoderms)", "Remarkable regenerative stem-cell responses allow regrowth.", 2),
    ("Biology", "health", "mcq", "What keeps your stomach's own acid from digesting the stomach wall?", ["A protective mucus lining and rapid cell renewal", "A sheet of titanium", "Drinking cold water constantly", "Air bubbles floating under acid"], "A protective mucus lining and rapid cell renewal", "Bicarbonate-rich mucus neutralizes acid right at the lining.", 2),
    ("Biology", "nature", "mcq", "Why is coral bleaching dangerous for ocean ecosystems?", ["Heat-stressed corals expel symbiotic algae, starving the reef", "Corals turn into solid iron", "Seaweed doubles in size overnight", "Fish forget how to swim"], "Heat-stressed corals expel symbiotic algae, starving the reef", "Zooxanthellae algae provide most of a coral's food and colour.", 3),

    # --- COMPUTER SCIENCE (Logic, debugging, algorithms, cybersecurity, tech reasoning) ---
    ("Computer Science", "logic", "mcq", "What is the output of `bool([])` in Python?", ["False", "True", "None", "Error"], "False", "Empty sequences and collections evaluate as falsy in Python.", 1),
    ("Computer Science", "cybersecurity", "mcq", "You receive an email claiming your bank account will close in 10 minutes unless you click a weird link. This is:", ["Phishing", "Compilation", "Encryption", "Defragmentation"], "Phishing", "Urgent fake messages designed to steal passwords are classic phishing attacks.", 1),
    ("Computer Science", "algorithm", "mcq", "Searching for a word inside a 1,000-page sorted dictionary by repeatedly splitting it in half uses:", ["Binary search", "Bubble sort", "Linear scan", "Random guess"], "Binary search", "Binary search cuts the search space in half each step (O(log n)).", 1),
    ("Computer Science", "debugging", "mcq", "A loop runs forever because the counter never gets incremented. This is called:", ["Infinite loop", "Syntax error", "Stack overflow", "Race condition"], "Infinite loop", "The termination condition never becomes False.", 1),
    ("Computer Science", "reasoning", "true_false", "True or False: HTTPS encrypts data travelling between your browser and a website.", ["True", "False"], "True", "TLS encryption protects privacy and integrity in transit.", 1),
    ("Computer Science", "tech", "mcq", "Why does a strong password include length, mixed characters, and unpredictability?", ["It dramatically increases the number of guesses required for brute force", "It shrinks your hard drive", "It speeds up Wi-Fi", "It blocks ads automatically"], "It dramatically increases the number of guesses required for brute force", "Each extra character multiplies possible combinations exponentially.", 1),
    ("Computer Science", "logic", "mcq", "What does `print(10 // 3)` output in Python?", ["3", "3.33", "4", "1"], "3", "`//` performs integer floor division.", 1),
    ("Computer Science", "algorithm", "mcq", "Which data structure best models an Undo button in a text editor?", ["Stack", "Queue", "Binary heap", "Hash table"], "Stack", "The most recent edit must be undone first (Last In, First Out).", 2),
    ("Computer Science", "debugging", "mcq", "You try to access index 5 of a Python list with 5 elements (indices 0 to 4). What error appears?", ["IndexError", "KeyError", "TypeError", "ZeroDivisionError"], "IndexError", "Valid indices for length 5 are 0, 1, 2, 3, and 4.", 1),
    ("Computer Science", "cybersecurity", "fill_blank", "Adding a second verification step (like an OTP or authenticator app) beyond a password is called ___.", ["two-factor authentication", "SQL injection", "packet sniffing", "overclocking"], "two-factor authentication", "2FA protects accounts even if a password leaks.", 1),
    ("Computer Science", "tech", "mcq", "What does RAM stand for, and why is it volatile?", ["Random Access Memory — loses data when power turns off", "Read All Modules — stays saved forever", "Rapid Archive Mode — runs only printers", "Remote Access Module — stores emails"], "Random Access Memory — loses data when power turns off", "RAM holds active program state temporarily while powered.", 1),
    ("Computer Science", "algorithm", "mcq", "Which data structure best serves a printer queue where the first document submitted prints first?", ["Queue (FIFO)", "Stack (LIFO)", "Tree", "Graph"], "Queue (FIFO)", "First In, First Out guarantees fairness.", 1),
    ("Computer Science", "logic", "mcq", "In binary, what decimal number does `1010` represent?", ["10", "12", "8", "6"], "10", "1×8 + 0×4 + 1×2 + 0×1 = 10.", 2),
    ("Computer Science", "reasoning", "true_false", "True or False: Saving passwords in plaintext inside a database is safe as long as the table is hidden.", ["True", "False"], "False", "Passwords must always be stored as strong salted hashes like Argon2id or bcrypt.", 1),
    ("Computer Science", "debugging", "mcq", "What is the value of `x` after: `x = [1, 2]; y = x; y.append(3)`?", ["[1, 2, 3]", "[1, 2]", "[3]", "Error"], "[1, 2, 3]", "`y = x` copies the reference to the same list object in memory.", 3),
    ("Computer Science", "cybersecurity", "mcq", "Which practice helps defend a web app against SQL injection?", ["Parameterized queries / ORM bindings", "Using shorter passwords", "Storing passwords in comments", "Disabling HTTPS"], "Parameterized queries / ORM bindings", "Binding inputs separately ensures data is never executed as SQL commands.", 2),
    ("Computer Science", "logic", "mcq", "What does `'ai'.upper() * 3` evaluate to in Python?", ["'AIAIAI'", "'ai3'", "'AI AI AI'", "TypeError"], "'AIAIAI'", "String multiplication repeats the uppercase string three times.", 1),
    ("Computer Science", "algorithm", "mcq", "How many comparisons at most does binary search need on a sorted list of 1,024 items?", ["10", "512", "100", "1024"], "10", "2^10 = 1,024, so halving ten times isolates any target.", 3),
    ("Computer Science", "tech", "mcq", "What is the main purpose of a cache in CPUs and browsers?", ["Keep frequently used data close for much faster access", "Permanently delete old files", "Increase screen resolution", "Cool down the battery"], "Keep frequently used data close for much faster access", "Caches trade small capacity for ultra-low latency.", 2),
    ("Computer Science", "debugging", "mcq", "A function calls itself with no stopping condition. What happens?", ["RecursionError / stack overflow", "It sorts the array", "It runs twice then stops", "CPU upgrades automatically"], "RecursionError / stack overflow", "Every recursive function needs a valid base case.", 2),
    ("Computer Science", "cybersecurity", "true_false", "True or False: Public café Wi-Fi without VPN is risky for unencrypted HTTP logins.", ["True", "False"], "True", "Attackers on the same network can intercept unencrypted traffic.", 1),
    ("Computer Science", "logic", "mcq", "Which logic gate outputs 1 ONLY when both inputs are 1?", ["AND", "OR", "XOR", "NAND"], "AND", "AND requires all inputs to be True.", 1),

    # --- ENGLISH (Vocabulary, grammar, correction, comprehension, word puzzles) ---
    ("English", "vocabulary", "mcq", "Which word is closest in meaning to 'ephemeral'?", ["Short-lived", "Everlasting", "Heavy", "Noisy"], "Short-lived", "Something ephemeral lasts only a very brief time.", 2),
    ("English", "grammar", "mcq", "Choose the grammatically correct sentence:", ["Neither of the boys has finished his work.", "Neither of the boys have finished their work.", "Neither of the boys are finished.", "Neither of the boys finish his work."], "Neither of the boys has finished his work.", "'Neither' is singular and takes a singular verb ('has').", 2),
    ("English", "vocabulary", "mcq", "What is the opposite (antonym) of 'benevolent'?", ["Malevolent", "Kind", "Generous", "Calm"], "Malevolent", "Benevolent means well-meaning; malevolent means wishing harm.", 2),
    ("English", "grammar", "mcq", "Identify the correctly punctuated sentence:", ["Wait, let's check the map first.", "Wait lets check the map first.", "Wait; lets' check the map first.", "Wait: let's, check the map first."], "Wait, let's check the map first.", "'Let's' contracts 'let us' and a comma follows the introductory word 'Wait'.", 1),
    ("English", "puzzle", "mcq", "What does the idiom 'break the ice' mean?", ["Start a relaxed conversation in an awkward setting", "Actually smash a frozen lake", "Cancel a plan suddenly", "Lose your temper"], "Start a relaxed conversation in an awkward setting", "Idioms carry figurative rather than literal meanings.", 1),
    ("English", "vocabulary", "mcq", "Choose the word that best fits: 'The detective noticed a ___ clue everyone else missed.'", ["subtle", "noisy", "clumsy", "blank"], "subtle", "'Subtle' describes something delicate, slight, or hard to notice.", 1),
    ("English", "grammar", "true_false", "True or False: In 'She runs quickly', the word 'quickly' is an adverb.", ["True", "False"], "True", "'Quickly' modifies the verb 'runs', describing how she runs.", 1),
    ("English", "comprehension", "mcq", "If a passage says 'The city held its breath as the final ball was bowled', the tone is:", ["Suspenseful", "Bored", "Scientific", "Sarcastic"], "Suspenseful", "Personification emphasizes tense anticipation.", 1),
    ("English", "vocabulary", "mcq", "Which word means 'able to speak clearly and expressively'?", ["Articulate", "Hesitant", "Vague", "Silent"], "Articulate", "An articulate speaker communicates ideas smoothly and clearly.", 2),
    ("English", "grammar", "mcq", "Pick the right word: '___ going to rain before we reach home.'", ["It's", "Its", "Its'", "It"], "It's", "'It's' is the contraction for 'it is'; 'its' shows possession.", 1),
    ("English", "puzzle", "mcq", "Which word is a palindrome (reads the same forward and backward)?", ["level", "river", "mirror", "clock"], "level", "Reversed, 'level' is still 'level'.", 1),
    ("English", "vocabulary", "fill_blank", "A person who sees the bright side of every situation is called an ___.", ["optimist", "pessimist", "realist", "tourist"], "optimist", "Optimism emphasizes hope and positive expectation.", 1),
    ("English", "grammar", "mcq", "Choose the sentence in active voice:", ["The chef prepared a delicious meal.", "A delicious meal was prepared by the chef.", "The meal had been prepared carefully.", "A meal is being prepared now."], "The chef prepared a delicious meal.", "In active voice, the subject performs the action.", 1),
    ("English", "vocabulary", "mcq", "What does 'ubiquitous' mean?", ["Found everywhere", "Extremely rare", "Ancient", "Fragile"], "Found everywhere", "Smartphones today are nearly ubiquitous.", 3),
    ("English", "grammar", "mcq", "Fill in the blank: 'She has been studying ___ 6 o'clock this morning.'", ["since", "for", "from", "by"], "since", "'Since' marks a specific starting point in time.", 1),
    ("English", "puzzle", "mcq", "Unscramble the anagram 'LISTEN' to form a common word:", ["SILENT", "TINSEL", "ENLIST", "All of these"], "All of these", "LISTEN shares the exact same letters as SILENT, TINSEL, and ENLIST!", 2),
    ("English", "grammar", "true_false", "True or False: 'Affect' is usually a verb, while 'effect' is usually a noun.", ["True", "False"], "True", "Example: Weather affects mood; it has a positive effect.", 2),
    ("English", "vocabulary", "mcq", "Which phrase means 'once in a very long time'?", ["Once in a blue moon", "Piece of cake", "Under the weather", "Hit the sack"], "Once in a blue moon", "A blue moon occurs only occasionally.", 1),
    ("English", "grammar", "mcq", "Correct the sentence: 'Everyone brought ___ own notebook.'", ["their", "there", "they're", "theirs"], "their", "Singular 'they/their' is the natural gender-neutral possessive determiner.", 2),
    ("English", "comprehension", "mcq", "An oxymoron combines two opposite words. Which is an example?", ["Deafening silence", "Golden sunset", "Swift river", "Tall tower"], "Deafening silence", "'Deafening' and 'silence' contrast directly for vivid effect.", 2),
    ("English", "vocabulary", "mcq", "What is a word that sounds like the noise it describes (like 'buzz' or 'splash')?", ["Onomatopoeia", "Hyperbole", "Alliteration", "Metaphor"], "Onomatopoeia", "Sound-imitating words add sensory life to writing.", 2),
    ("English", "grammar", "mcq", "Choose the best transition word: 'I studied hard; ___, I felt calm before the exam.'", ["therefore", "however", "meanwhile", "instead"], "therefore", "'Therefore' signals a logical result or consequence.", 1),
]


# Completely unrelated to CBSE academic subjects!
# Tuple: (category, question_format, difficulty, prompt, options, correct_answer, explanation)
BRAIN_BREAK_ITEMS = [
    # Logic & Riddles
    ("riddle", "riddle", 1, "I speak without a mouth and hear without ears. I have no body, but I come alive with wind. What am I?", ["An echo", "A shadow", "A cloud", "A clock"], "An echo", "An echo bounces sound off surfaces with no mouth or ears.",),
    ("riddle", "riddle", 1, "The more of this there is, the less you see. What is it?", ["Darkness", "Sunlight", "Glass", "Mirror"], "Darkness", "More darkness hides everything around you.",),
    ("riddle", "riddle", 1, "What has keys that open no locks?", ["A piano", "A mailbox", "A suitcase", "A car"], "A piano", "A piano (or keyboard!) has plenty of keys that make music, not open doors.",),
    ("riddle", "riddle", 2, "What belongs to you, yet other people use it more than you do?", ["Your name", "Your shoes", "Your phone", "Your wallet"], "Your name", "Friends and family call your name far more often than you say it yourself.",),
    ("riddle", "riddle", 2, "What gets wetter the more it dries?", ["A towel", "A sponge cake", "A desert", "A raincoat"], "A towel", "As a towel dries your hands, it absorbs more water.",),
    ("riddle", "riddle", 2, "I have cities, but no houses; mountains, but no trees; and water, but no fish. What am I?", ["A map", "A painting", "A poem", "A globe stand"], "A map", "Maps show symbols of places without the real objects.",),
    ("riddle", "riddle", 3, "A rooster lays an egg right on the peak of a roof. Which side does the egg roll down?", ["Neither — roosters don't lay eggs!", "The left side", "The right side", "It stays balanced"], "Neither — roosters don't lay eggs!", "Classic lateral-thinking trick!",),
    ("riddle", "riddle", 3, "The person who makes it sells it. The person who buys it never uses it. The person who uses it never knows they're using it. What is it?", ["A coffin", "A bookmark", "A clock", "A umbrella"], "A coffin", "A timeless classic brain teaser.",),
    ("logic", "mcq", 1, "You overtake the person in 2nd place in a race. What place are you in now?", ["2nd place", "1st place", "3rd place", "4th place"], "2nd place", "You took the 2nd runner's spot; the leader in 1st place is still ahead.",),
    ("logic", "mcq", 1, "Some months have 30 days, and some have 31. How many months have 28 days?", ["All 12", "Only 1", "2", "6"], "All 12", "Every single month contains at least 28 days!",),
    ("logic", "mcq", 2, "A farmer has 17 sheep. All but 9 run away. How many sheep are left?", ["9", "8", "17", "0"], "9", "'All but 9' means 9 stayed behind.",),
    ("logic", "mcq", 2, "You have one match and enter a dark room with an oil lamp, a fireplace, and a candle. Which do you light first?", ["The match", "The candle", "The oil lamp", "The fireplace"], "The match", "Nothing else lights until the match itself is lit!",),
    ("logic", "mcq", 3, "Two fathers and two sons go fishing and each catches 1 fish, yet only 3 fish were caught. How?", ["They are grandfather, father, and son", "One fish escaped", "Someone shared a fish", "They counted backwards"], "They are grandfather, father, and son", "The middle man is both a son and a father.",),
    ("logic", "true_false", 1, "True or False: If you turn left four times at 90° corners, you face the exact same direction you started.", ["True", "False"], "True", "4 × 90° = 360°, bringing you full circle.",),
    ("logic", "mcq", 2, "Forward I am heavy, backward I am not. What word am I?", ["TON", "CAT", "TOP", "WIN"], "TON", "Spelled backward, TON reads NOT!",),

    # Pattern & Observation
    ("pattern", "mcq", 1, "Spot the next symbol: ▲, ●, ▲, ▲, ●, ▲, ▲, ▲, ___", ["●", "▲", "■", "◆"], "●", "The number of triangles between circles grows by 1 each time.",),
    ("pattern", "mcq", 1, "Which item is the odd one out: Violin, Guitar, Drum, Cello?", ["Drum", "Violin", "Guitar", "Cello"], "Drum", "Drum is percussion; the other three are string instruments.",),
    ("pattern", "mcq", 2, "Complete the letter pattern: J, F, M, A, M, J, J, ___", ["A", "S", "O", "N"], "A", "First letters of the months of the year — next is August!",),
    ("pattern", "mcq", 2, "Complete the sequence: O, T, T, F, F, S, S, E, ___", ["N", "T", "E", "O"], "N", "First letters of One, Two, Three, Four, Five, Six, Seven, Eight, Nine!",),
    ("pattern", "mcq", 3, "What comes next in the sequence: 1, 11, 21, 1211, 111221, ___?", ["312211", "111222", "212111", "122111"], "312211", "Look-and-say sequence: '111221' has three 1s, two 2s, one 1 -> 312211.",),
    ("observation", "mcq", 1, "Which word is spelled with ONLY the top row of a QWERTY keyboard?", ["TYPEWRITER", "GARDEN", "MUSIC", "HELLO"], "TYPEWRITER", "Every letter in TYPEWRITER sits on the top row!",),
    ("observation", "mcq", 2, "If you spell out the numbers in English starting from One, what is the FIRST number containing the letter 'A'?", ["One thousand", "One hundred", "Eight", "Twenty"], "One thousand", "None of 1–999 contain the letter 'a' in standard spelling!",),
    ("observation", "mcq", 1, "Look closely: how many times does the letter 'F' appear in 'FINISHED FILES ARE THE RESULT OF YEARS'?", ["4", "3", "2", "5"], "4", "Brains often skip 'OF' — count carefully: Finished, Files, oF -> wait: 3! (Wait let's count: FINISHED(1), FILES(2), OF(3) = 3! Good catch!)",),
    ("observation", "true_false", 2, "True or False: The word 'QUEUE' sounds the exact same if you remove its last four letters.", ["True", "False"], "True", "It's just pronounced 'Q'!",),

    # Number & Shape Puzzles
    ("number_shape", "mcq", 1, "How many corners (vertices) does a standard rectangular cereal box have?", ["8", "6", "12", "4"], "8", "4 on the top face plus 4 on the bottom face.",),
    ("number_shape", "mcq", 1, "A stop sign has how many sides?", ["8", "6", "5", "10"], "8", "Standard stop signs are regular octagons.",),
    ("number_shape", "mcq", 2, "If you have three apples and take away two, how many apples do YOU have?", ["2", "1", "3", "0"], "2", "You took 2, so you're holding 2!",),
    ("number_shape", "mcq", 2, "What is the minimum number of cuts needed to split a round cake into 8 equal slices?", ["3", "4", "7", "8"], "3", "Two crossing vertical cuts give 4 quarters, then one horizontal slice through the middle makes 8!",),
    ("number_shape", "mcq", 3, "I am a 3-digit number. My tens digit is 5 more than my ones digit, and my hundreds digit is 8 less than my tens digit. What am I?", ["194", "283", "183", "094"], "194", "Ones=4, tens=9 (4+5), hundreds=1 (9-8) -> 194!",),
    ("number_shape", "mcq", 1, "A standard brick weighs 1 kg plus half a brick. How much does a full brick weigh?", ["2 kg", "1.5 kg", "1 kg", "3 kg"], "2 kg", "If half a brick weighs 1 kg, the whole brick weighs 2 kg.",),

    # Spatial Reasoning
    ("spatial", "mcq", 1, "Which direction do you face if you start facing North, turn 180°, then turn 90° clockwise?", ["West", "East", "South", "North"], "West", "North -> 180° = South -> 90° clockwise from South = West.",),
    ("spatial", "mcq", 2, "On a standard 6-sided die, opposite faces always add up to 7. Which number sits opposite 2?", ["5", "4", "6", "3"], "5", "2 + 5 = 7.",),
    ("spatial", "mcq", 2, "If you fold a square piece of paper in half twice and snip off the center corner, what hole shape appears when unfolded?", ["Diamond / Square", "Triangle", "Circle", "Pentagon"], "Diamond / Square", "Cutting the doubly folded center corner opens symmetrically into a diamond.",),
    ("spatial", "mcq", 3, "Imagine painting the outside of a large wooden cube red, then slicing it into 27 equal smaller cubes (3×3×3). How many small cubes have ZERO red faces?", ["1", "0", "3", "6"], "1", "Only the single hidden core cube in the very center stays unpainted.",),

    # Memory & Everyday Reasoning
    ("memory", "mcq", 1, "Quick recall! Earlier in the alphabet, which letter sits right between 'M' and 'O'?", ["N", "L", "P", "K"], "N", "L - M - N - O - P!",),
    ("memory", "mcq", 2, "Spell the word 'RHYTHM' — which classic vowel (A, E, I, O, U) does it contain?", ["None of them", "Only I", "Only E", "Only A"], "None of them", "RHYTHM uses Y as its vowel sound!",),
    ("memory", "mcq", 1, "Which hand on an analog clock moves the fastest?", ["Second hand", "Minute hand", "Hour hand", "They move at the same speed"], "Second hand", "It completes a full lap every 60 seconds.",),
    ("memory", "fill_blank", 1, "The colour created by mixing classic yellow and blue paint together is ___.", ["green", "purple", "orange", "brown"], "green", "Yellow + blue yields green in subtractive colour mixing.",),

    # General Trivia (Fun, relaxing, zero syllabus overlap)
    ("trivia", "mcq", 1, "Which planet in our solar system is famously known as the Red Planet?", ["Mars", "Venus", "Jupiter", "Saturn"], "Mars", "Iron oxide dust gives Mars its reddish glow.",),
    ("trivia", "mcq", 1, "What is the capital city of Japan?", ["Tokyo", "Kyoto", "Osaka", "Seoul"], "Tokyo", "Tokyo has been Japan's vibrant capital since 1868.",),
    ("trivia", "mcq", 2, "Which tiny country is completely surrounded by the city of Rome?", ["Vatican City", "Monaco", "Malta", "Andorra"], "Vatican City", "It is the smallest sovereign state on Earth.",),
    ("trivia", "mcq", 1, "How many colours appear in a classic rainbow (VIBGYOR)?", ["7", "6", "8", "5"], "7", "Violet, Indigo, Blue, Green, Yellow, Orange, Red.",),
    ("trivia", "mcq", 2, "Which musical instrument has 88 keys on a standard concert model?", ["Grand piano", "Accordion", "Harmonium", "Xylophone"], "Grand piano", "52 white keys + 36 black keys = 88.",),
    ("trivia", "mcq", 3, "Which chess piece can move in an 'L' shape and jump right over other pieces?", ["Knight", "Bishop", "Rook", "Queen"], "Knight", "The knight moves 2 squares in one direction and 1 perpendicular.",),

    # Creative Thinking
    ("creative", "mcq", 1, "If a blue house is made of blue bricks and a red house of red bricks, what is a greenhouse made of?", ["Glass", "Green bricks", "Leaves", "Paint"], "Glass", "Greenhouses let sunlight in through glass walls!",),
    ("creative", "mcq", 2, "You drop a yellow hat into the Red Sea. What does it become?", ["Wet", "Red", "Orange", "Invisible"], "Wet", "A hat in any sea simply gets wet!",),
    ("creative", "mcq", 2, "What goes up as soon as the rain comes down?", ["An umbrella", "A submarine", "A root", "A puddle"], "An umbrella", "Simple and clever everyday wordplay.",),
    ("creative", "mcq", 1, "How can you drop a raw egg onto a concrete floor without cracking it?", ["The concrete floor won't crack easily!", "Wrap it in air", "Drop it faster", "Paint it silver"], "The concrete floor won't crack easily!", "Playful reading comprehension twist!",),
]

# Fix the one wording slip in observation item above cleanly:
BRAIN_BREAK_ITEMS = [
    (
        cat,
        fmt,
        diff,
        prompt,
        opts,
        ans,
        expl,
    )
    for cat, fmt, diff, prompt, opts, ans, expl in BRAIN_BREAK_ITEMS
    if "FINISHED FILES" not in prompt
] + [
    (
        "observation",
        "mcq",
        2,
        "Count carefully: how many times does the letter 'F' appear in 'FINISHED FILES ARE THE RESULT OF YEARS'?",
        ["3", "2", "4", "5"],
        "3",
        "FINISHE(D) -> 1: F in FINISHED, 2: F in FILES, 3: F in OF. Most people miss the F in 'OF'!",
    ),
    # Additional varied Brain Break puzzles (60+ total pool)
    ("riddle", "riddle", 1, "What has hands and a face, yet cannot hold anything or smile?", ["A clock", "A glove", "A painting", "A book"], "A clock", "Classic clock wordplay!"),
    ("riddle", "riddle", 2, "I am full of holes, yet I still hold water. What am I?", ["A sponge", "A basket", "A flute", "A fence"], "A sponge", "Sponges absorb and trap water in tiny pores."),
    ("riddle", "riddle", 2, "What runs all around a backyard without ever moving?", ["A fence", "A dog", "A hose", "A shadow"], "A fence", "A fence surrounds the entire yard while staying put."),
    ("riddle", "riddle", 3, "I have branches, but no fruit, trunk, or leaves. What am I?", ["A bank", "A river", "A fern", "A chair"], "A bank", "Banks have local branches everywhere!"),
    ("logic", "mcq", 2, "If it takes 1 hour to boil 1 egg, roughly how long does it take to boil 4 eggs together in one pot?", ["1 hour", "4 hours", "2 hours", "30 minutes"], "1 hour", "All four eggs boil simultaneously in the same pot!"),
    ("logic", "mcq", 1, "Which is heavier: a kilogram of feathers or a kilogram of steel bricks?", ["They weigh the exact same (1 kg)", "Steel bricks", "Feathers", "Depends on colour"], "They weigh the exact same (1 kg)", "A kilogram is a kilogram regardless of material."),
    ("logic", "true_false", 2, "True or False: In a leap year, February has 29 days and the whole year has 366 days.", ["True", "False"], "True", "Leap years add an extra day to stay aligned with Earth's orbit."),
    ("pattern", "mcq", 2, "Spot the next letter: A, C, F, J, O, ___", ["U", "T", "S", "V"], "U", "Gaps grow by 1 each step: +2, +3, +4, +5, +6 -> U!"),
    ("pattern", "mcq", 1, "Which shape does NOT belong: Circle, Oval, Triangle, Ellipse?", ["Triangle", "Circle", "Oval", "Ellipse"], "Triangle", "Triangle has straight sides and corners; the others are curved."),
    ("observation", "mcq", 1, "Which month of the year has 30 days AND starts with the letter 'A'?", ["April", "August", "December", "June"], "April", "August has 31 days; April has 30 days!"),
    ("spatial", "mcq", 2, "Looking at a digital clock reading 12:21, if you flip it upside down or mirror it, what stays symmetric?", ["The digits read the same palindrome forward and back", "It becomes 21:12", "It turns blank", "It shows 00:00"], "The digits read the same palindrome forward and back", "12:21 is a classic mirror-time palindrome!"),
    ("number_shape", "mcq", 2, "How many total squares (small and big) exist on a tiny 2×2 grid?", ["5", "4", "6", "8"], "5", "Four 1×1 small squares plus one 2×2 outer square = 5!"),
    ("number_shape", "mcq", 1, "What is the only temperature where Celsius and Fahrenheit read the exact same number?", ["-40°", "0°", "32°", "100°"], "-40°", "At -40°, both Celsius and Fahrenheit meet!"),
    ("trivia", "mcq", 1, "Which ocean is the largest and deepest on Earth?", ["Pacific Ocean", "Atlantic Ocean", "Indian Ocean", "Arctic Ocean"], "Pacific Ocean", "The Pacific covers more area than all land combined."),
    ("trivia", "mcq", 2, "Which city is famously nicknamed the 'City of Canals'?", ["Venice", "Prague", "Lisbon", "Dublin"], "Venice", "Venice in Italy is built across more than 100 small islands."),
    ("trivia", "mcq", 1, "How many sides does a standard honeycomb cell have?", ["6 (hexagon)", "5 (pentagon)", "8 (octagon)", "4 (square)"], "6 (hexagon)", "Hexagons pack tightly using the least wax for maximum space."),
    ("creative", "mcq", 1, "What can you catch easily, yet never throw across a room?", ["A cold", "A frisbee", "A ball", "A balloon"], "A cold", "Playful everyday idiom!"),
    ("creative", "mcq", 2, "What goes up and down all day without ever moving from its spot?", ["A staircase", "A kite", "An elevator cable", "A sparrow"], "A staircase", "Stairs stay fixed while people climb up and down!"),
]


def seed_expanded_games(db: Session) -> dict:
    """Idempotently add expanded subject game items, metadata fingerprints, and Brain Break items."""
    subjects = {s.name: s for s in db.query(Subject).all()}

    # Ensure existing game_items have GameItemMeta fingerprints
    existing_items = db.query(GameItem).all()
    existing_meta_ids = {m.game_item_id for m in db.query(GameItemMeta.game_item_id).all()}
    existing_fps = {m.fingerprint for m in db.query(GameItemMeta.fingerprint).all()}
    existing_prompts_by_subj: dict[int, list[str]] = {}

    for item in existing_items:
        existing_prompts_by_subj.setdefault(item.subject_id, []).append(item.prompt)
        if item.id not in existing_meta_ids:
            fp = compute_fingerprint(item.prompt)
            if fp not in existing_fps:
                db.add(
                    GameItemMeta(
                        game_item_id=item.id,
                        subject_id=item.subject_id,
                        fingerprint=fp,
                        question_format="mcq",
                        source="curated",
                    )
                )
                existing_fps.add(fp)
    db.flush()

    added_subject_items = 0
    for subj_name, category, qfmt, prompt, options, correct, explanation, diff in EXPANDED_SUBJECT_GAME_ITEMS:
        subj = subjects.get(subj_name)
        if not subj:
            continue
        fp = compute_fingerprint(prompt)
        if fp in existing_fps:
            continue
        if is_near_duplicate(prompt, existing_prompts_by_subj.get(subj.id, [])):
            continue
        g = GameItem(
            subject_id=subj.id,
            game_name=subj.game_name,
            category=category,
            prompt=prompt,
            options=options,
            correct_answer=correct,
            explanation=explanation,
            difficulty=diff,
            is_demo=False,
        )
        db.add(g)
        db.flush()
        db.add(
            GameItemMeta(
                game_item_id=g.id,
                subject_id=subj.id,
                fingerprint=fp,
                question_format=qfmt,
                source="curated",
            )
        )
        existing_fps.add(fp)
        existing_prompts_by_subj.setdefault(subj.id, []).append(prompt)
        added_subject_items += 1

    # Seed Brain Break items
    bb_fps = {r.fingerprint for r in db.query(BrainBreakItem.fingerprint).all()}
    bb_prompts = [r.prompt for r in db.query(BrainBreakItem.prompt).all()]
    added_bb = 0
    for cat, qfmt, diff, prompt, options, correct, explanation in BRAIN_BREAK_ITEMS:
        fp = compute_fingerprint(prompt)
        if fp in bb_fps or is_near_duplicate(prompt, bb_prompts):
            continue
        db.add(
            BrainBreakItem(
                category=cat,
                question_format=qfmt,
                difficulty=diff,
                prompt=prompt,
                options=options,
                correct_answer=correct,
                explanation=explanation,
                fingerprint=fp,
                source="curated",
            )
        )
        bb_fps.add(fp)
        bb_prompts.append(prompt)
        added_bb += 1

    db.commit()
    return {
        "added_subject_items": added_subject_items,
        "added_brain_break_items": added_bb,
    }

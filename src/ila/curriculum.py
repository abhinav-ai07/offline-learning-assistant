"""NCERT curriculum alignment for Classes 8, 9 and 10.

The project targets students following the NCERT/CBSE syllabus in India. This
module is deliberately small and dependency-free: it stores the chapter map for
the six courses we care about (Science and Mathematics for each class) and
matches a transcript to the most likely chapters using titles, key terms and
explicit "chapter N" mentions.

The match is used in two places:

* the notes prompt, as a *terminology* hint -- never as a source of facts;
* the dashboard and Markdown export, as a "Syllabus alignment" section.

Grounding is unchanged: the verifier still checks every generated line against
the transcript, so a chapter hint can only influence wording, not invent content.
"""

from __future__ import annotations

import math
import re
from collections.abc import Iterable
from dataclasses import dataclass

CLASS_LEVELS = (8, 9, 10)
SUBJECTS = ("science", "maths")
SUBJECT_LABELS = {"science": "Science", "maths": "Mathematics"}

_SUBJECT_ALIASES = {
    "science": "science",
    "maths": "maths",
    "math": "maths",
    "mathematics": "maths",
    "maths.": "maths",
}

_WORD = re.compile(r"[a-z0-9][a-z0-9'\-]*")
_CHAPTER_MENTION = re.compile(r"\bchapter\s+(\d{1,2})\b", re.IGNORECASE)

#: Words that add no signal when matching a chapter title.
_TITLE_NOISE = frozenset(
    """
    a an and are as at based chapter class for from in into introduction is it its of on or our
    reaching related some the their then there this to understanding unit using what why with
    """.split()  # noqa: SIM905 - a word list reads better than a long literal
)

_STOPWORDS = frozenset(
    """
    a about above after again against all also am an and any are as at be because been before
    being below between both but by can could did do does doing down during each few for from
    further had has have having he her here him his how i if in into is it its itself just me
    more most my no nor not of off on once only or other our out over own same she should so
    some such than that the their them then there these they this those through to too under
    until up very was we were what when where which while who whom why will with would you your
    """.split()  # noqa: SIM905 - a word list reads better than a long literal
)


@dataclass(frozen=True, slots=True)
class Chapter:
    number: int
    title: str
    keywords: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, object]:
        return {"number": self.number, "title": self.title}


@dataclass(frozen=True, slots=True)
class Course:
    class_level: int
    subject: str
    chapters: tuple[Chapter, ...]

    @property
    def label(self) -> str:
        return f"Class {self.class_level} {SUBJECT_LABELS[self.subject]}"

    def chapter(self, number: int) -> Chapter | None:
        return next((item for item in self.chapters if item.number == number), None)

    def to_dict(self) -> dict[str, object]:
        return {
            "class_level": self.class_level,
            "subject": self.subject,
            "label": self.label,
            "chapters": [chapter.to_dict() for chapter in self.chapters],
        }


def _course(class_level: int, subject: str, chapters: Iterable[Chapter]) -> Course:
    return Course(class_level=class_level, subject=subject, chapters=tuple(chapters))


SCIENCE_8 = _course(
    8,
    "science",
    [
        Chapter(1, "Crop Production and Management", (
            "crop", "kharif", "rabi", "ploughing", "manure", "fertiliser", "fertilizer",
            "irrigation", "weeds", "weeding", "harvesting", "threshing", "storage of grains",
        )),
        Chapter(2, "Microorganisms: Friend and Foe", (
            "microorganism", "microbe", "bacteria", "fungi", "protozoa", "algae", "virus",
            "fermentation", "antibiotic", "vaccine", "food preservation", "nitrogen fixation",
        )),
        Chapter(3, "Coal and Petroleum", (
            "coal", "petroleum", "fossil fuel", "refining", "natural gas", "exhaustible",
            "inexhaustible", "carbonisation", "destructive distillation",
        )),
        Chapter(4, "Combustion and Flame", (
            "combustion", "fuel", "flame", "ignition temperature", "inflammable",
            "calorific value", "fire extinguisher", "global warming",
        )),
        Chapter(5, "Conservation of Plants and Animals", (
            "conservation", "deforestation", "wildlife sanctuary", "national park",
            "biosphere reserve", "endangered", "extinct", "ecosystem", "biodiversity",
        )),
        Chapter(6, "Reproduction in Animals", (
            "reproduction", "fertilisation", "fertilization", "zygote", "embryo",
            "metamorphosis", "tadpole", "viviparous", "oviparous", "cloning",
        )),
        Chapter(7, "Reaching the Age of Adolescence", (
            "adolescence", "puberty", "hormone", "thyroxine", "insulin", "adrenaline",
            "secondary sexual characteristics", "menstruation", "reproductive health",
        )),
        Chapter(8, "Force and Pressure", (
            "force", "pressure", "magnetic force", "electrostatic force", "gravitational force",
            "atmospheric pressure", "liquid pressure", "contact force",
        )),
        Chapter(9, "Friction", (
            "friction", "static friction", "sliding friction", "rolling friction", "lubricant",
            "ball bearing", "drag", "fluid friction",
        )),
        Chapter(10, "Sound", (
            "sound", "vibration", "amplitude", "frequency", "pitch", "loudness", "audible range",
            "noise pollution", "eardrum",
        )),
        Chapter(11, "Chemical Effects of Electric Current", (
            "electric current", "electrolyte", "electrolysis", "electrode", "anode", "cathode",
            "electroplating", "conducting solution",
        )),
        Chapter(12, "Some Natural Phenomena", (
            "lightning", "earthquake", "electric charge", "static electricity", "seismograph",
            "thunder", "earthing", "lightning conductor",
        )),
        Chapter(13, "Light", (
            "light", "reflection", "refraction", "mirror", "lens", "dispersion", "spectrum",
            "image", "periscope", "kaleidoscope",
        )),
    ],
)

MATHS_8 = _course(
    8,
    "maths",
    [
        Chapter(1, "Rational Numbers", (
            "rational number", "numerator", "denominator", "additive inverse",
            "multiplicative inverse", "number line", "equivalent rational numbers",
        )),
        Chapter(2, "Linear Equations in One Variable", (
            "linear equation", "variable", "transpose", "solution", "both sides",
        )),
        Chapter(3, "Understanding Quadrilaterals", (
            "quadrilateral", "parallelogram", "rectangle", "square", "rhombus", "trapezium",
            "kite", "angle sum", "diagonals",
        )),
        Chapter(4, "Data Handling", (
            "data", "bar graph", "histogram", "pie chart", "probability", "frequency",
            "tally marks", "random experiment",
        )),
        Chapter(5, "Squares and Square Roots", (
            "square", "perfect square", "square root", "prime factorisation",
            "prime factorization", "long division", "radical", "repeated subtraction",
        )),
        Chapter(6, "Cubes and Cube Roots", (
            "cube", "perfect cube", "cube root", "prime factorisation", "estimation",
        )),
        Chapter(7, "Comparing Quantities", (
            "ratio", "percentage", "profit", "loss", "discount", "simple interest",
            "compound interest", "sales tax", "cost price", "selling price",
        )),
        Chapter(8, "Algebraic Expressions and Identities", (
            "algebraic expression", "term", "coefficient", "monomial", "binomial",
            "polynomial", "identity", "factorisation",
        )),
        Chapter(9, "Mensuration", (
            "area", "perimeter", "trapezium", "rhombus", "surface area", "volume", "cube",
            "cuboid", "cylinder",
        )),
        Chapter(10, "Exponents and Powers", (
            "exponent", "power", "base", "laws of exponents", "negative exponent",
            "standard form",
        )),
        Chapter(11, "Direct and Inverse Proportions", (
            "direct proportion", "inverse proportion", "variation", "constant", "ratio",
        )),
        Chapter(12, "Factorisation", (
            "factorisation", "common factor", "regrouping", "identity", "algebraic expression",
            "division",
        )),
        Chapter(13, "Introduction to Graphs", (
            "graph", "bar graph", "pie chart", "histogram", "line graph", "linear graph",
            "coordinates", "x-axis", "y-axis",
        )),
    ],
)

SCIENCE_9 = _course(
    9,
    "science",
    [
        Chapter(1, "Matter in Our Surroundings", (
            "matter", "solid", "liquid", "gas", "evaporation", "condensation", "sublimation",
            "latent heat", "diffusion", "temperature", "pressure",
        )),
        Chapter(2, "Is Matter Around Us Pure", (
            "mixture", "solution", "suspension", "colloid", "separation", "distillation",
            "crystallisation", "chromatography", "pure substance", "compound",
        )),
        Chapter(3, "Atoms and Molecules", (
            "atom", "molecule", "ion", "chemical formula", "mole", "molar mass", "avogadro",
            "law of conservation of mass", "valency",
        )),
        Chapter(4, "Structure of the Atom", (
            "electron", "proton", "neutron", "nucleus", "atomic number", "mass number",
            "valency", "isotope", "isobar", "bohr model", "rutherford",
        )),
        Chapter(5, "The Fundamental Unit of Life", (
            "cell", "plasma membrane", "nucleus", "cytoplasm", "organelle", "mitochondria",
            "chloroplast", "vacuole", "osmosis", "cell wall", "prokaryotic", "eukaryotic",
        )),
        Chapter(6, "Tissues", (
            "tissue", "meristematic", "parenchyma", "collenchyma", "sclerenchyma", "xylem",
            "phloem", "epithelial", "connective", "muscular", "nervous", "neuron",
        )),
        Chapter(7, "Motion", (
            "motion", "distance", "displacement", "speed", "velocity", "acceleration",
            "uniform motion", "non-uniform motion", "distance-time graph",
            "velocity-time graph", "equations of motion",
        )),
        Chapter(8, "Force and Laws of Motion", (
            "force", "inertia", "mass", "momentum", "newton", "action", "reaction",
            "conservation of momentum", "balanced force", "unbalanced force",
        )),
        Chapter(9, "Gravitation", (
            "gravitation", "gravity", "free fall", "acceleration due to gravity", "mass",
            "weight", "thrust", "pressure", "buoyancy", "archimedes", "relative density",
        )),
        Chapter(10, "Work and Energy", (
            "work", "energy", "kinetic energy", "potential energy", "power", "joule", "watt",
            "conservation of energy", "commercial unit of energy",
        )),
        Chapter(11, "Sound", (
            "sound", "wave", "longitudinal wave", "compression", "rarefaction", "frequency",
            "amplitude", "wavelength", "speed of sound", "echo", "reverberation",
            "audible range", "ultrasound",
        )),
        Chapter(12, "Improvement in Food Resources", (
            "food resources", "crop production", "manure", "fertiliser", "irrigation",
            "cropping pattern", "mixed farming", "poultry", "fish farming", "bee keeping",
            "animal husbandry",
        )),
    ],
)

MATHS_9 = _course(
    9,
    "maths",
    [
        Chapter(1, "Number Systems", (
            "number system", "natural number", "whole number", "integer", "rational number",
            "irrational number", "real number", "number line", "decimal expansion",
            "rationalisation", "exponent",
        )),
        Chapter(2, "Polynomials", (
            "polynomial", "degree", "coefficient", "zero of a polynomial", "remainder theorem",
            "factor theorem", "algebraic identity", "factorisation",
        )),
        Chapter(3, "Coordinate Geometry", (
            "coordinate geometry", "cartesian plane", "x-axis", "y-axis", "origin", "quadrant",
            "abscissa", "ordinate", "coordinates",
        )),
        Chapter(4, "Linear Equations in Two Variables", (
            "linear equation", "two variables", "solution", "graph", "straight line",
            "consistent", "inconsistent",
        )),
        Chapter(5, "Introduction to Euclid's Geometry", (
            "euclid", "axiom", "postulate", "theorem", "point", "line", "plane", "incidence",
        )),
        Chapter(6, "Lines and Angles", (
            "line", "angle", "acute", "obtuse", "right angle", "complementary", "supplementary",
            "linear pair", "vertically opposite", "parallel lines", "transversal",
            "corresponding angles", "alternate angles",
        )),
        Chapter(7, "Triangles", (
            "triangle", "congruent", "congruence", "sss", "sas", "asa", "rhs", "isosceles",
            "equilateral", "angle sum", "exterior angle",
        )),
        Chapter(8, "Quadrilaterals", (
            "quadrilateral", "parallelogram", "rectangle", "square", "rhombus", "trapezium",
            "kite", "diagonals", "midpoint theorem",
        )),
        Chapter(9, "Circles", (
            "circle", "radius", "diameter", "chord", "arc", "segment", "sector",
            "cyclic quadrilateral", "tangent", "secant", "angle subtended",
        )),
        Chapter(10, "Heron's Formula", (
            "heron", "semi-perimeter", "triangle", "area", "side", "equilateral triangle",
        )),
        Chapter(11, "Surface Areas and Volumes", (
            "surface area", "volume", "cube", "cuboid", "cylinder", "cone", "sphere",
            "hemisphere", "capacity", "lateral surface area",
        )),
        Chapter(12, "Statistics", (
            "statistics", "data", "frequency", "class interval", "mean", "median", "mode",
            "bar graph", "histogram", "frequency polygon",
        )),
    ],
)

SCIENCE_10 = _course(
    10,
    "science",
    [
        Chapter(1, "Chemical Reactions and Equations", (
            "chemical reaction", "equation", "reactant", "product", "balanced equation",
            "combination", "decomposition", "displacement", "double displacement", "oxidation",
            "reduction", "corrosion", "rancidity",
        )),
        Chapter(2, "Acids, Bases and Salts", (
            "acid", "base", "salt", "indicator", "litmus", "ph", "neutralisation",
            "neutralization", "sodium hydroxide", "hydrochloric acid", "baking soda",
            "washing soda", "bleaching powder", "plaster of paris",
        )),
        Chapter(3, "Metals and Non-metals", (
            "metal", "non-metal", "metallurgy", "ore", "mineral", "reactivity series",
            "ionic compound", "corrosion", "alloy", "amphoteric oxide",
        )),
        Chapter(4, "Carbon and its Compounds", (
            "carbon", "covalent bond", "hydrocarbon", "alkane", "alkene", "alkyne",
            "functional group", "alcohol", "carboxylic acid", "esterification", "soap",
            "detergent", "isomer",
        )),
        Chapter(5, "Life Processes", (
            "life process", "nutrition", "respiration", "digestion", "transport", "excretion",
            "photosynthesis", "stomata", "xylem", "phloem", "blood", "nephron", "autotrophic",
            "heterotrophic",
        )),
        Chapter(6, "Control and Coordination", (
            "control", "coordination", "nervous system", "neuron", "brain", "spinal cord",
            "reflex action", "hormone", "pituitary", "thyroid", "insulin", "adrenaline",
            "tropism",
        )),
        Chapter(7, "How do Organisms Reproduce?", (
            "reproduction", "asexual", "sexual", "binary fission", "budding", "fragmentation",
            "pollination", "fertilisation", "fertilization", "placenta", "menstrual cycle",
            "contraceptive",
        )),
        Chapter(8, "Heredity", (
            "heredity", "inheritance", "gene", "chromosome", "dna", "dominant", "recessive",
            "genotype", "phenotype", "mendel", "sex determination", "evolution",
        )),
        Chapter(9, "Light - Reflection and Refraction", (
            "light", "reflection", "refraction", "mirror", "lens", "focal length",
            "principal focus", "concave", "convex", "refractive index", "incident ray",
            "reflected ray", "real image", "virtual image", "magnification",
        )),
        Chapter(10, "The Human Eye and the Colourful World", (
            "human eye", "cornea", "iris", "pupil", "retina", "lens", "accommodation",
            "myopia", "hypermetropia", "presbyopia", "cataract", "dispersion", "spectrum",
            "rainbow", "scattering",
        )),
        Chapter(11, "Electricity", (
            "electricity", "electric current", "charge", "potential difference", "voltage",
            "resistance", "resistivity", "ohm", "ohm's law", "resistor", "series", "parallel",
            "electric power", "heating effect", "joule", "ampere", "volt", "watt", "fuse", "circuit",
        )),
        Chapter(12, "Magnetic Effects of Electric Current", (
            "magnetic field", "magnet", "solenoid", "electromagnet", "electric motor",
            "generator", "fleming", "electromagnetic induction", "alternating current",
            "direct current",
        )),
        Chapter(13, "Our Environment", (
            "environment", "ecosystem", "food chain", "food web", "trophic level", "producer",
            "consumer", "decomposer", "biodegradable", "non-biodegradable", "ozone",
            "waste management",
        )),
    ],
)

MATHS_10 = _course(
    10,
    "maths",
    [
        Chapter(1, "Real Numbers", (
            "real number", "euclid's division lemma", "fundamental theorem of arithmetic",
            "hcf", "lcm", "prime factorisation", "rational number", "irrational number",
            "decimal expansion",
        )),
        Chapter(2, "Polynomials", (
            "polynomial", "degree", "zero", "coefficient", "quadratic polynomial",
            "relationship between zeros", "division algorithm",
        )),
        Chapter(3, "Pair of Linear Equations in Two Variables", (
            "linear equation", "two variables", "pair", "graph", "substitution", "elimination",
            "cross multiplication", "consistent", "inconsistent", "dependent",
        )),
        Chapter(4, "Quadratic Equations", (
            "quadratic equation", "root", "factorisation", "completing the square",
            "quadratic formula", "discriminant", "real roots", "equal roots", "sum of roots",
            "product of roots",
        )),
        Chapter(5, "Arithmetic Progressions", (
            "arithmetic progression", "common difference", "nth term",
            "sum of first n terms", "sequence", "series",
        )),
        Chapter(6, "Triangles", (
            "triangle", "similarity", "similar triangles", "basic proportionality theorem",
            "thales", "congruent", "ratio of areas", "pythagoras theorem",
        )),
        Chapter(7, "Coordinate Geometry", (
            "coordinate geometry", "distance formula", "section formula", "midpoint",
            "coordinates", "x-axis", "y-axis", "origin",
        )),
        Chapter(8, "Introduction to Trigonometry", (
            "trigonometry", "trigonometric ratio", "sine", "cosine", "tangent", "cosecant",
            "secant", "cotangent", "right triangle", "angle", "hypotenuse", "opposite",
            "adjacent",
        )),
        Chapter(9, "Some Applications of Trigonometry", (
            "height", "distance", "angle of elevation", "angle of depression", "line of sight",
            "trigonometry", "tower", "building",
        )),
        Chapter(10, "Circles", (
            "circle", "tangent", "secant", "chord", "radius", "diameter", "number of tangents",
            "length of tangent",
        )),
        Chapter(11, "Areas Related to Circles", (
            "area", "circle", "sector", "segment", "circumference", "arc", "radius", "diameter",
            "minor sector", "major sector",
        )),
        Chapter(12, "Surface Areas and Volumes", (
            "surface area", "volume", "cube", "cuboid", "cylinder", "cone", "sphere",
            "hemisphere", "frustum", "capacity",
        )),
        Chapter(13, "Statistics", (
            "statistics", "mean", "median", "mode", "grouped data", "class interval",
            "cumulative frequency", "ogive", "frequency distribution",
        )),
        Chapter(14, "Probability", (
            "probability", "outcome", "event", "sample space", "equally likely",
            "random experiment", "dice", "coin", "deck of cards", "impossible event",
            "sure event",
        )),
    ],
)

ENGLISH_8 = _course(
    8,
    "english",
    [
        Chapter(1, "Unit 1: Wit and Wisdom", (
            "wit and wisdom", "wit that won hearts", "tenali rama", "krishnadeva raya", "concrete example",
            "wisdom paves the way", "king", "queen", "palace", "court", "camel", "merchant", "clause",
        )),
        Chapter(2, "Unit 2: Values and Dispositions", (
            "values and dispositions", "major somnath sharma", "battle of badgam", "param vir chakra",
            "somebody's mother", "verghese kurien", "i too had a dream", "amul", "sacrifice", "bravery", "srinagar",
        )),
        Chapter(3, "Unit 3: Mystery and Magic", (
            "mystery and magic", "case of the fifth word", "magic brush of dreams", "spectacular wonders",
            "encyclopedia brown", "leroy", "gopi", "paint", "brush", "zamindar", "mystery",
        )),
        Chapter(4, "Unit 4: Environment", (
            "environment", "cherry tree", "rakesh", "grandfather", "harvest hymn", "waiting for the rain",
            "velu", "seed", "rain", "soil", "harvest", "tree", "monsoon", "nature",
        )),
        Chapter(5, "Unit 5: Science and Curiosity", (
            "science and curiosity", "feathered friend", "claribel", "arthur c clarke", "magnifying glass",
            "walter de la mare", "bibha chowdhuri", "cosmic rays", "meson", "space station", "women in science",
        )),
    ],
)

SOCIAL_8 = _course(
    8,
    "social",
    [
        Chapter(1, "Natural Resources and Their Use", (
            "natural resources", "renewable", "non-renewable", "soil", "groundwater", "ecosystem",
            "extraction", "restoration", "solar", "coal", "fossil fuel", "sustainability",
        )),
        Chapter(2, "Reshaping India's Political Map", (
            "political map", "delhi sultanate", "mughal empire", "akbar", "babur", "aurangzeb",
            "vijayanagara", "mewar", "ahom", "sultanate", "krishnadevaraya", "guru",
        )),
        Chapter(3, "The Rise of the Marathas", (
            "marathas", "chhatrapati shivaji", "shivaji", "sambhaji", "peshwa", "ashtapradhan",
            "swarajya", "maratha navy", "thanjavur", "mahadji scindia", "ahilyabai",
        )),
        Chapter(4, "The Colonial Era in India", (
            "colonial era", "british east india company", "colonialism", "sepoys", "rebellion of 1857",
            "plassey", "famine", "drain of wealth", "indigo", "french", "dutch", "european trading",
        )),
        Chapter(5, "Universal Franchise and India's Electoral System", (
            "universal franchise", "electoral system", "election commission", "voting", "voter",
            "lok sabha", "rajya sabha", "constituency", "evm", "universal adult franchise", "democracy",
        )),
        Chapter(6, "The Parliamentary System: Legislature and Executive", (
            "parliamentary system", "legislature", "executive", "parliament", "lok sabha", "rajya sabha",
            "president", "prime minister", "council of ministers", "bill", "act", "judiciary",
        )),
        Chapter(7, "Factors of Production", (
            "factors of production", "land", "labour", "capital", "entrepreneur", "entrepreneurship",
            "human capital", "technology", "supply chain", "production",
        )),
        Chapter(8, "World Geography: Some Glimpses", (
            "world geography", "landforms", "mountains", "plains", "plateaus", "oceans", "atlantic",
            "amazon", "deserts", "coral reef", "climate", "biomes",
        )),
        Chapter(9, "India's Long Road to Independence", (
            "indian national movement", "independence", "swadeshi", "tilak", "gandhi", "subhas chandra bose",
            "congress", "vande mataram", "partition", "quit india", "freedom struggle",
        )),
        Chapter(10, "A Journey Through Indian Architecture", (
            "indian architecture", "stupa", "sanchi", "temple architecture", "ellora", "nagara",
            "dravida", "arches", "domes", "stepwells", "terracotta", "taj mahal", "monuments",
        )),
        Chapter(11, "The Role of the Judiciary in Our Society", (
            "judiciary", "supreme court", "high court", "subordinate court", "jurisdiction",
            "judicial review", "fundamental rights", "writ", "mediation", "justice",
        )),
        Chapter(12, "Citizenship: Rights and Duties", (
            "citizenship", "fundamental rights", "fundamental duties", "equality", "freedom",
            "constitution", "discrimination", "dignity", "inclusion", "citizen",
        )),
        Chapter(13, "Dynamics of Population", (
            "population", "demography", "fertility rate", "birth rate", "mortality rate",
            "population pyramid", "life expectancy", "demographic dividend", "ageing", "census",
        )),
        Chapter(14, "India's Urban Landscape", (
            "urban landscape", "urbanisation", "urban planning", "cities", "rural", "density",
            "housing", "public transport", "slums", "municipal", "smart cities",
        )),
        Chapter(15, "Cultural Currents: 13th to 17th Centuries", (
            "cultural currents", "bhakti movement", "sufi", "mirabai", "kabir", "guru nanak",
            "classical music", "miniature painting", "literature", "persian", "architecture",
        )),
    ],
)

ENGLISH_9 = _course(
    9,
    "english",
    [
        Chapter(1, "How I Taught My Grandmother to Read & Bharat Our Land", (
            "how i taught my grandmother to read", "sudha murty", "avva", "kashi yatre", "triveni",
            "kannada", "literacy", "bharat our land", "subramania bharati", "grandmother",
        )),
        Chapter(2, "The Pot Maker & Gifts of Grace: Honouring Our Vocations", (
            "the pot maker", "temsula ao", "sentila", "arenla", "mesoba", "pottery", "clay",
            "gifts of grace", "vocations", "quality", "gessler", "craftsmanship",
        )),
        Chapter(3, "Winds of Change & Canvas of Soil", (
            "winds of change", "hand fan", "pankha", "canvas of soil", "o henry", "the last leaf",
            "johnsy", "behrman", "masterpiece", "handicraft",
        )),
        Chapter(4, "Vitamin-M & I Cannot Remember My Mother", (
            "vitamin m", "asha nehemiah", "ravi", "grandpa", "i cannot remember my mother",
            "rabindranath tagore", "childhood", "memories", "mother", "elderly",
        )),
        Chapter(5, "The World of Limitless Possibilities & Nine Gold Medals", (
            "world of limitless possibilities", "sheetal devi", "paralympics", "para archery",
            "arjuna award", "nine gold medals", "david roth", "special olympics", "empathy", "sportsmanship",
        )),
        Chapter(6, "Twin Melodies & A Friend Found in Music", (
            "twin melodies", "mitra phukan", "shruti", "nabin", "friend found in music",
            "classical music", "fusion", "concert", "musical instruments",
        )),
        Chapter(7, "Carrier of Words & Words", (
            "carrier of words", "khetaram", "gramin dak sevak", "postal service", "desert",
            "letter", "words", "charles swain", "communication",
        )),
        Chapter(8, "Follow That Dream & Believe in Yourself", (
            "follow that dream", "irene chua", "ming", "believe in yourself", "robert langley",
            "apj abdul kalam", "ambition", "perseverance", "rhetorical", "dream",
        )),
    ],
)

SOCIAL_9 = _course(
    9,
    "social",
    [
        Chapter(1, "Understanding Social Science", (
            "social science", "disciplines", "history", "geography", "political science", "economics",
            "human society", "evidence", "perspectives", "interdisciplinary",
        )),
        Chapter(2, "Shaping of the Earth's Surface", (
            "earth's surface", "crust", "mantle", "tectonic plates", "plate tectonics", "earthquakes",
            "volcanoes", "weathering", "erosion", "landforms", "glacial", "sand dunes", "rivers",
        )),
        Chapter(3, "Atmosphere and Climate", (
            "atmosphere", "troposphere", "stratosphere", "climate", "weather", "monsoon", "rainfall",
            "temperature", "air pressure", "wind", "seasons", "altitude", "greenhouse",
        )),
        Chapter(4, "Early Humans and Beginning of Civilisation", (
            "early humans", "palaeolithic", "neolithic", "bronze age", "harappan", "indus valley",
            "mesopotamia", "egyptian", "chinese civilisation", "script", "agriculture", "tools",
        )),
        Chapter(5, "State and Society up to 1000 CE", (
            "janapadas", "mahajanapadas", "mauryan", "ashoka", "gupta", "cholas", "pandyas",
            "cheras", "sangam", "vedic", "guilds", "state and society",
        )),
        Chapter(6, "Democracy", (
            "democracy", "constitution", "rule of law", "citizens", "accountability", "gram sabha",
            "panchayat", "fundamental rights", "equality", "representation", "institutions",
        )),
        Chapter(7, "Elections", (
            "elections", "election commission", "political party", "voters", "constituency",
            "universal adult franchise", "vidhan sabha", "lok sabha", "ballot", "campaign",
        )),
        Chapter(8, "Building Blocks in Economics: The Problem of Choice", (
            "problem of choice", "scarcity", "opportunity cost", "unlimited wants", "scarce resources",
            "economic problem", "mixed economy", "market economy", "production", "wants",
        )),
        Chapter(9, "The Price Puzzle: What Drives the Market", (
            "demand", "supply", "market equilibrium", "price", "quantity demanded", "quantity supplied",
            "law of demand", "sellers", "buyers", "demand curve", "market",
        )),
        Chapter(10, "Oceans and Life", (
            "oceans", "ocean relief", "tides", "neap tide", "spring tide", "ocean currents",
            "waves", "tsunami", "marine life", "coral", "maritime",
        )),
        Chapter(11, "Life on Earth", (
            "biosphere", "biomes", "tundra", "tropical forest", "biodiversity", "ecosystems",
            "flora", "fauna", "conservation", "ecotourism", "deforestation",
        )),
        Chapter(12, "Resistance and Resilience (1000-1700 CE)", (
            "resistance and resilience", "delhi sultanate", "mughal empire", "vijayanagara",
            "mewar", "marathas", "rajput", "bhakti", "ahoms", "regional kingdoms",
        )),
        Chapter(13, "Governance and Public Policy", (
            "governance", "public policy", "policy implementation", "niti aayog", "stakeholders",
            "feedback", "welfare schemes", "public service", "administration",
        )),
        Chapter(14, "Managing Your Personal Finances", (
            "personal finance", "budget", "income", "expenses", "savings", "investment",
            "compound interest", "insurance", "risk and return", "financial literacy",
        )),
        Chapter(15, "From Ideas to Startups", (
            "entrepreneurship", "startup", "business idea", "profit", "revenue", "customers",
            "marketing", "innovation", "business plan", "enterprise",
        )),
    ],
)

ENGLISH_10 = _course(
    10,
    "english",
    [
        Chapter(1, "A Letter to God / Dust of Snow / Fire and Ice", (
            "letter to god", "lencho", "hailstones", "postmaster", "faith", "pesos",
            "dust of snow", "robert frost", "crow", "hemlock tree", "fire and ice", "desire", "hatred",
        )),
        Chapter(2, "Nelson Mandela: Long Walk to Freedom / A Tiger in the Zoo", (
            "nelson mandela", "long walk to freedom", "apartheid", "south africa", "inauguration",
            "twin obligations", "oppressor", "tiger in the zoo", "leslie norris", "cage",
        )),
        Chapter(3, "Two Stories about Flying / How to Tell Wild Animals / The Ball Poem", (
            "his first flight", "young seagull", "black aeroplane", "dakota", "clouds",
            "how to tell wild animals", "carolyn wells", "ball poem", "john berryman", "epistemology of loss",
        )),
        Chapter(4, "From the Diary of Anne Frank / Amanda!", (
            "diary of anne frank", "kitty", "mr keesing", "margot", "amsterdam",
            "amanda", "robin klein", "rapunzel", "orphan", "nagging",
        )),
        Chapter(5, "Glimpses of India / The Trees", (
            "glimpses of india", "baker from goa", "pader", "coorg", "kodavu", "kaveri",
            "tea from assam", "rajvir", "pranjol", "the trees", "adrienne rich",
        )),
        Chapter(6, "Mijbil the Otter / Fog", (
            "mijbil the otter", "gavin maxwell", "camusfearna", "basra", "tigris marshes",
            "otter", "fog", "carl sandburg", "little cat feet",
        )),
        Chapter(7, "Madam Rides the Bus / The Tale of Custard the Dragon", (
            "madam rides the bus", "valli", "valliammai", "conductor", "thirty paise",
            "custard the dragon", "belinda", "ogden nash", "pirate", "ballad",
        )),
        Chapter(8, "The Sermon at Benares / For Anne Gregory", (
            "sermon at benares", "gautama buddha", "kisa gotami", "mustard seed", "grief", "death",
            "for anne gregory", "william butler yeats", "yellow hair",
        )),
        Chapter(9, "The Proposal", (
            "the proposal", "anton chekhov", "lomov", "natalya", "chubukov",
            "oxen meadows", "guess", "squeezer", "marriage proposal", "farce",
        )),
        Chapter(10, "A Triumph of Surgery", (
            "triumph of surgery", "tricki", "mrs pumphrey", "dr herriot", "veterinary", "convalescing",
        )),
        Chapter(11, "The Thief's Story", (
            "thief's story", "hari singh", "anil", "ruskin bond", "rupees", "trust", "education",
        )),
        Chapter(12, "The Midnight Visitor", (
            "midnight visitor", "ausable", "fowler", "max", "balcony", "secret agent", "missile report",
        )),
        Chapter(13, "A Question of Trust", (
            "question of trust", "horace danby", "shotover grange", "safe", "jewels", "hay fever",
        )),
        Chapter(14, "Footprints without Feet", (
            "footprints without feet", "griffin", "invisible scientist", "hg wells", "iping", "jaffers",
        )),
        Chapter(15, "The Making of a Scientist", (
            "making of a scientist", "richard ebright", "monarch butterflies", "dna", "cell",
            "dr urquhart", "travels of monarch x", "science fair",
        )),
        Chapter(16, "The Necklace", (
            "the necklace", "matilda loisel", "madame forestier", "guy de maupassant",
            "diamond necklace", "francs", "ball", "irony",
        )),
        Chapter(17, "Bholi", (
            "bholi", "sulekha", "ramlal", "bishamber", "stammer", "village school", "teacher", "dowry",
        )),
        Chapter(18, "The Book That Saved the Earth", (
            "book that saved the earth", "think-tank", "noodle", "omega", "iota", "oop",
            "mars", "mother goose", "nursery rhymes", "sandwich",
        )),
    ],
)

SOCIAL_10 = _course(
    10,
    "social",
    [
        Chapter(1, "Resources and Development", (
            "resources and development", "soil erosion", "alluvial soil", "black soil", "laterite",
            "arid soil", "land degradation", "sustainable development", "rio de janeiro", "agenda 21",
        )),
        Chapter(2, "Forest and Wildlife Resources", (
            "forest and wildlife", "biodiversity", "project tiger", "reserved forests", "protected forests",
            "unclassed forests", "chipko movement", "beej bachao", "community conservation", "endangered species",
        )),
        Chapter(3, "Water Resources", (
            "water resources", "water scarcity", "multi-purpose river projects", "dams", "bhakra nangal",
            "hirakud", "rainwater harvesting", "tankas", "johads", "bamboo drip irrigation", "atal bhujal",
        )),
        Chapter(4, "Agriculture", (
            "agriculture", "kharif", "rabi", "zaid", "primitive subsistence", "intensive subsistence",
            "commercial farming", "plantation", "rice", "wheat", "millets", "pulses", "green revolution", "bhoodan",
        )),
        Chapter(5, "Minerals and Energy Resources", (
            "minerals", "energy resources", "ferrous", "non-ferrous", "iron ore", "manganese",
            "bauxite", "mica", "coal", "petroleum", "natural gas", "conventional", "non-conventional", "solar",
        )),
        Chapter(6, "Manufacturing Industries", (
            "manufacturing industries", "agro-based", "mineral-based", "textile", "cotton", "jute",
            "sugar", "iron and steel", "aluminium smelting", "fertiliser", "it industry", "industrial pollution",
        )),
        Chapter(7, "Lifelines of National Economy", (
            "lifelines of national economy", "roadways", "golden quadrilateral", "railways", "pipelines",
            "waterways", "airways", "major sea ports", "communication", "international trade", "tourism",
        )),
        Chapter(8, "Development", (
            "development", "per capita income", "world bank", "hdi", "human development index",
            "infant mortality rate", "literacy rate", "net attendance ratio", "bmi", "sustainability",
        )),
        Chapter(9, "Sectors of the Indian Economy", (
            "sectors of indian economy", "primary sector", "secondary sector", "tertiary sector",
            "gdp", "organised", "unorganised", "public sector", "private sector", "mgnrega", "underemployment",
        )),
        Chapter(10, "Money and Credit", (
            "money and credit", "double coincidence of wants", "medium of exchange", "demand deposits",
            "rbi", "reserve bank of india", "collateral", "terms of credit", "formal credit", "informal credit", "shg", "self-help group",
        )),
        Chapter(11, "Globalisation and the Indian Economy", (
            "globalisation", "mnc", "multinational corporations", "foreign investment", "foreign trade",
            "trade barrier", "liberalisation", "wto", "world trade organisation", "sez", "special economic zones",
        )),
        Chapter(12, "Consumer Rights", (
            "consumer rights", "copra", "consumer protection act", "consumer forum", "consumer court",
            "right to safety", "right to be informed", "right to redressal", "isi", "agmark", "hallmark",
        )),
        Chapter(13, "The Rise of Nationalism in Europe", (
            "nationalism in europe", "frederic sorrieu", "french revolution", "napoleonic code",
            "vienna congress", "metternich", "giuseppe mazzini", "unification of italy", "unification of germany", "bismarck", "balkans",
        )),
        Chapter(14, "Nationalism in India", (
            "nationalism in india", "satyagraha", "rowlatt act", "jallianwala bagh", "khilafat",
            "non-cooperation movement", "chauri chaura", "simon commission", "civil disobedience", "dandi march", "poonah pact",
        )),
        Chapter(15, "The Making of a Global World", (
            "making of a global world", "silk routes", "corn laws", "indentured labour",
            "great depression", "bretton woods", "imf", "world bank", "g77", "rinderpest",
        )),
        Chapter(16, "The Age of Industrialisation", (
            "age of industrialisation", "proto-industrialisation", "spinning jenny", "gomastha",
            "fly shuttle", "dwarkanath tagore", "jamsetjee tata", "manchester", "mills", "weavers",
        )),
        Chapter(17, "Print Culture and the Modern World", (
            "print culture", "gutenberg", "printing press", "martin luther", "reformation",
            "vernacular press act", "manuscripts", "chapbooks", "penny magazines", "pandita ramabai",
        )),
        Chapter(18, "Power-sharing", (
            "power-sharing", "belgium", "brussels", "sri lanka", "majoritarianism", "sinhala",
            "tamils", "accommodation", "prudential", "horizontal", "vertical", "coalition",
        )),
        Chapter(19, "Federalism", (
            "federalism", "coming together", "holding together", "union list", "state list",
            "concurrent list", "residuary powers", "linguistic states", "panchayati raj", "decentralisation",
        )),
        Chapter(20, "Gender, Religion and Caste", (
            "gender religion caste", "sexual division of labour", "feminist", "patriarchy",
            "communalism", "secular state", "caste hierarchy", "urbanisation", "vote bank",
        )),
        Chapter(21, "Political Parties", (
            "political parties", "partisan", "one-party system", "two-party system", "multiparty system",
            "national party", "state party", "election commission", "defection", "affidavit", "opposition",
        )),
        Chapter(22, "Outcomes of Democracy", (
            "outcomes of democracy", "accountable", "responsive", "legitimate government",
            "transparency", "economic growth", "inequality", "poverty", "dignity and freedom",
        )),
    ],
)

COURSES: dict[tuple[int, str], Course] = {
    (8, "science"): SCIENCE_8,
    (8, "maths"): MATHS_8,
    (8, "english"): ENGLISH_8,
    (8, "social"): SOCIAL_8,
    (9, "science"): SCIENCE_9,
    (9, "maths"): MATHS_9,
    (9, "english"): ENGLISH_9,
    (9, "social"): SOCIAL_9,
    (10, "science"): SCIENCE_10,
    (10, "maths"): MATHS_10,
    (10, "english"): ENGLISH_10,
    (10, "social"): SOCIAL_10,
}


# Classroom-only subjects also carry broad NCERT topic outlines for general Q&A.
_BROAD_COURSE_CHAPTERS: dict[str, tuple[Chapter, ...]] = {
    "social": (
        Chapter(1, "History: Nationalism, Industrialisation & Modern World", (
            "history", "nationalism", "french revolution", "industrial revolution", "colonialism",
            "non-cooperation", "civil disobedience", "gandhi", "treaty", "empire", "print culture",
        )),
        Chapter(2, "Geography: Resources, Agriculture & Manufacturing", (
            "geography", "resources", "soil", "forest", "wildlife", "water resources", "agriculture",
            "cropping", "minerals", "energy", "manufacturing", "climate", "monsoon", "drainage",
        )),
        Chapter(3, "Political Science: Democracy, Federalism & Rights", (
            "civics", "democracy", "constitution", "power sharing", "federalism", "political party",
            "parliament", "judiciary", "fundamental rights", "election", "secularism", "governance",
        )),
        Chapter(4, "Economics: Development, Sectors, Money & Globalisation", (
            "economics", "development", "gdp", "per capita income", "primary sector", "secondary",
            "tertiary", "money", "credit", "banking", "globalisation", "consumer rights",
        )),
    ),
    "english": (
        Chapter(1, "Grammar & Sentence Structure", (
            "grammar", "tense", "active voice", "passive voice", "reported speech", "direct speech",
            "indirect speech", "modals", "determiners", "clauses", "subject-verb agreement", "preposition",
        )),
        Chapter(2, "Writing Skills & Composition", (
            "formal letter", "analytical paragraph", "essay", "notice", "report writing",
            "article", "summary", "thesis", "cohesion",
        )),
        Chapter(3, "Literature, Prose & Poetic Devices", (
            "poetry", "prose", "metaphor", "simile", "alliteration", "personification", "irony",
            "imagery", "rhyme scheme", "theme", "character", "narrator",
        )),
    ),
    "physics": (
        Chapter(1, "Mechanics: Kinematics, Laws of Motion, Work & Rotational Dynamics", (
            "kinematics", "projectile", "newton's laws", "momentum", "friction", "work", "energy",
            "power", "torque", "angular momentum", "gravitation", "kepler", "fluid", "bernoulli",
        )),
        Chapter(2, "Thermodynamics, Oscillations & Waves", (
            "thermodynamics", "heat", "entropy", "carnot", "boyle", "ideal gas", "shm",
            "simple harmonic motion", "wave", "doppler effect", "standing wave",
        )),
        Chapter(3, "Electricity, Magnetism, Optics & Modern Physics", (
            "coulomb", "electric field", "gauss law", "capacitance", "current", "resistance",
            "kirchhoff", "magnetic field", "ampere", "faraday", "inductance", "ac circuit",
            "optics", "diffraction", "interference", "photoelectric effect", "semiconductor",
        )),
    ),
    "chemistry": (
        Chapter(1, "Physical Chemistry: Atomic Structure, Bonding & Equilibrium", (
            "mole concept", "quantum number", "orbital", "periodic table", "ionisation", "vsepr",
            "hybridisation", "thermodynamics", "enthalpy", "equilibrium", "le chatelier", "kinetics",
            "electrochemistry", "nernst", "ph", "buffer",
        )),
        Chapter(2, "Inorganic Chemistry: s, p, d, f Block & Coordination Compounds", (
            "alkali metal", "halogen", "noble gas", "transition metal", "coordination compound",
            "ligand", "oxidation state", "redox", "metallurgy",
        )),
        Chapter(3, "Organic Chemistry: Hydrocarbons, Functional Groups & Biomolecules", (
            "iupac", "isomerism", "inductive effect", "resonance", "alkane", "alkene", "alkyne",
            "benzene", "alcohol", "aldehyde", "ketone", "carboxylic acid", "amine", "polymer", "biomolecule",
        )),
    ),
    "biology": (
        Chapter(1, "Cell Biology, Biomolecules & Genetics", (
            "cell", "mitosis", "meiosis", "dna", "rna", "replication", "transcription", "translation",
            "protein", "enzyme", "carbohydrate", "mendelian genetics", "inheritance", "mutation",
        )),
        Chapter(2, "Plant & Human Physiology", (
            "photosynthesis", "respiration", "glycolysis", "krebs cycle", "transpiration", "xylem",
            "digestion", "circulation", "heart", "nephron", "excretion", "neuron", "synapse", "hormone",
        )),
        Chapter(3, "Evolution, Biotechnology & Ecology", (
            "evolution", "natural selection", "biotechnology", "pcr", "recombinant dna", "ecosystem",
            "biodiversity", "population", "food chain", "immunity", "antibody",
        )),
    ),
    "science": (
        Chapter(1, "Physics Foundations: Motion, Force, Optics, Electricity & Magnetism", (
            "motion", "force", "gravitation", "light", "reflection", "refraction", "electricity",
            "electric charge", "electric force", "like charges", "unlike charges",
            "current", "voltage", "resistance", "ohm", "magnetism", "energy", "sound",
        )),
        Chapter(2, "Chemistry Foundations: Matter, Atoms, Reactions, Acids & Carbon", (
            "matter", "atom", "molecule", "chemical reaction", "acid", "base", "salt", "ph",
            "metal", "non-metal", "carbon", "covalent", "periodic",
        )),
        Chapter(3, "Biology Foundations: Cells, Life Processes, Heredity & Environment", (
            "cell", "tissue", "nutrition", "photosynthesis", "respiration", "reproduction",
            "heredity", "nervous system", "hormone", "ecosystem",
        )),
    ),
    "maths": (
        Chapter(1, "Algebra, Geometry, Trigonometry, Calculus & Statistics", (
            "algebra", "polynomial", "quadratic", "equation", "sets", "function", "calculus",
            "derivative", "integral", "matrix", "determinant", "vector", "probability", "statistics",
            "trigonometry", "coordinate geometry", "circle", "triangle",
        )),
    ),
}

SUBJECT_BROAD_TOPICS: dict[str, tuple[str, ...]] = {
    "science": (
        "physics", "chemistry", "biology", "motion", "velocity", "acceleration", "force", "momentum",
        "inertia", "gravity", "gravitation", "pressure", "buoyancy", "work", "energy", "power",
        "heat", "temperature", "light", "reflection", "refraction", "mirror", "lens", "optics",
        "electricity", "current", "voltage", "potential", "resistance", "resistivity", "ohm",
        "circuit", "resistor", "ampere", "volt", "watt", "joule", "charge", "electron", "magnet",
        "magnetic", "electromagnet", "solenoid", "motor", "generator", "sound", "wave", "frequency",
        "atom", "molecule", "element", "compound", "mixture", "solution", "acid", "base", "salt",
        "ph", "metal", "non-metal", "reaction", "equation", "oxidation", "reduction", "carbon",
        "covalent", "ionic", "hydrocarbon", "isomer", "periodic", "cell", "nucleus", "mitochondria",
        "tissue", "xylem", "phloem", "photosynthesis", "respiration", "digestion", "blood", "heart",
        "kidney", "nephron", "neuron", "brain", "hormone", "reproduction", "gene", "dna", "heredity",
        "mendel", "ecosystem", "food chain", "ozone",
    ),
    "maths": (
        "number", "integer", "rational", "irrational", "real", "prime", "hcf", "lcm", "exponent",
        "power", "logarithm", "algebra", "polynomial", "zero", "root", "factor", "linear",
        "quadratic", "discriminant", "sequence", "series", "progression", "geometry", "angle",
        "triangle", "similar", "congruent", "pythagoras", "thales", "circle", "tangent", "chord",
        "sector", "segment", "area", "perimeter", "volume", "surface", "cylinder", "cone", "sphere",
        "coordinate", "distance", "midpoint", "slope", "trigonometry", "sine", "cosine", "tangent",
        "matrix", "determinant", "calculus", "limit", "derivative", "integral", "set", "relation",
        "function", "vector", "statistics", "mean", "median", "mode", "variance", "probability",
    ),
    "physics": (
        "motion", "kinematics", "velocity", "acceleration", "force", "newton", "momentum",
        "torque", "angular", "gravitation", "pressure", "fluid", "bernoulli", "thermodynamics",
        "heat", "entropy", "wave", "oscillation", "shm", "sound", "light", "optics", "mirror",
        "lens", "interference", "diffraction", "electricity", "charge", "coulomb", "electric",
        "current", "voltage", "potential", "capacitance", "resistance", "resistivity", "ohm",
        "kirchhoff", "circuit", "magnetism", "faraday", "inductance", "transformer", "semiconductor",
        "quantum", "photoelectric", "photon", "atom", "nucleus",
    ),
    "chemistry": (
        "atom", "molecule", "mole", "molar", "orbital", "quantum", "periodic", "valency",
        "bond", "ionic", "covalent", "hybridisation", "vsepr", "enthalpy", "entropy", "gibbs",
        "equilibrium", "kinetics", "rate", "catalyst", "electrochemistry", "nernst", "ph", "acid",
        "base", "salt", "redox", "oxidation", "reduction", "hydrocarbon", "alkane", "alkene",
        "alkyne", "alcohol", "aldehyde", "ketone", "carboxylic", "amine", "isomer", "polymer",
        "coordination", "ligand", "solution", "colligative",
    ),
    "biology": (
        "cell", "organelle", "membrane", "mitosis", "meiosis", "dna", "rna", "gene", "chromosome",
        "protein", "enzyme", "carbohydrate", "lipid", "photosynthesis", "respiration", "atp",
        "glycolysis", "xylem", "phloem", "transpiration", "digestion", "circulation", "heart",
        "blood", "respiratory", "kidney", "nephron", "neuron", "synapse", "hormone", "endocrine",
        "reproduction", "fertilisation", "genetics", "mendel", "evolution", "immunity", "antibody",
        "biotechnology", "pcr", "ecosystem", "biodiversity",
    ),
    "english": (
        "grammar", "noun", "pronoun", "verb", "adjective", "adverb", "preposition", "conjunction",
        "tense", "clause", "phrase", "voice", "active", "passive", "speech", "reported", "modal",
        "determiner", "article", "punctuation", "essay", "letter", "paragraph", "summary", "notice",
        "report", "poem", "poetry", "prose", "metaphor", "simile", "alliteration", "personification",
        "irony", "imagery", "theme", "narrator", "comprehension", "vocabulary", "synonym", "antonym",
    ),
    "social": (
        "history", "revolution", "nationalism", "colonialism", "imperialism", "independence",
        "gandhi", "civilisation", "empire", "war", "treaty", "constitution", "democracy",
        "federalism", "parliament", "government", "election", "rights", "judiciary", "geography",
        "monsoon", "climate", "soil", "river", "agriculture", "resource", "mineral", "industry",
        "population", "economics", "gdp", "income", "development", "bank", "credit", "money",
        "trade", "globalisation", "sector", "market",
    ),
}

SCHOOL_SUBJECTS = {
    8: ("english", "social"),
    9: ("english", "social"),
    10: ("english", "social"),
    11: ("maths", "science", "physics", "chemistry", "biology", "english"),
    12: ("maths", "science", "physics", "chemistry", "biology", "english"),
}
_SUBJECT_ALIASES.update({
    "english": "english",
    "eng": "english",
    "social": "social",
    "social science": "social",
    "social studies": "social",
    "sst": "social",
})
for _level, _subjects in SCHOOL_SUBJECTS.items():
    for _code in _subjects:
        SUBJECT_LABELS.setdefault(_code, "Social Science" if _code == "social" else _code.title())
        _SUBJECT_ALIASES.setdefault(_code, _code)
        COURSES.setdefault((_level, _code), Course(_level, _code, _BROAD_COURSE_CHAPTERS.get(_code, ())))


def subject_topic_overview(course: Course) -> str:
    """Return a concise overview of the subject's chapter list and broad concepts."""
    parts = [f"Course: {course.label}."]
    if course.chapters:
        titles = ", ".join(f"{ch.number}. {ch.title}" for ch in course.chapters[:16])
        parts.append(f"Syllabus units/chapters: {titles}.")
    broad = SUBJECT_BROAD_TOPICS.get(course.subject, ())
    if broad:
        parts.append(f"Core subject concepts: {', '.join(broad[:30])}.")
    return " ".join(parts)


def normalize_subject(subject: str) -> str:
    key = subject.strip().lower()
    normalized = _SUBJECT_ALIASES.get(key)
    if normalized is None:
        allowed = ", ".join(SUBJECTS)
        raise ValueError(f"Unknown subject {subject!r}; choose one of: {allowed}")
    return normalized


def get_course(class_level: int, subject: str) -> Course:
    """Return the NCERT course or raise ``ValueError`` with the allowed values."""
    try:
        level = int(class_level)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid class level {class_level!r}") from exc
    normalized = normalize_subject(subject)
    course = COURSES.get((level, normalized))
    if course is None:
        allowed = ", ".join(str(level) for level in CLASS_LEVELS)
        raise ValueError(f"Unsupported class {level}; choose one of: {allowed}")
    return course


def list_courses() -> list[Course]:
    return [COURSES[(level, subject)] for level in CLASS_LEVELS for subject in SUBJECTS]


def course_catalogue() -> list[dict[str, object]]:
    return [course.to_dict() for course in list_courses()]


# ------------------------------------------------------------------ matching
def _stem(token: str) -> str:
    if len(token) > 5 and token.endswith("ies"):
        return token[:-3] + "y"
    for suffix in ("ing", "ed", "es", "s"):
        if len(token) > len(suffix) + 3 and token.endswith(suffix):
            base = token[: -len(suffix)]
            if len(base) > 3 and base[-1] == base[-2]:
                base = base[:-1]
            return base
    return token


def _tokens(text: str) -> list[str]:
    return [_stem(token) for token in _WORD.findall(text.lower())]


def _phrase_stems(phrase: str) -> tuple[str, ...]:
    stems = []
    for token in _WORD.findall(phrase.lower()):
        if len(token) < 2 or token in _TITLE_NOISE or token in _STOPWORDS:
            continue
        stems.append(_stem(token))
    return tuple(stems)


def _ngrams(tokens: list[str], *, max_n: int = 4) -> set[tuple[str, ...]]:
    found: set[tuple[str, ...]] = set()
    for size in range(1, max_n + 1):
        for start in range(0, len(tokens) - size + 1):
            found.add(tuple(tokens[start : start + size]))
    return found


def _candidate_phrases(chapter: Chapter) -> list[str]:
    candidates = [
        token
        for token in _WORD.findall(chapter.title.lower())
        if len(token) > 2 and token not in _TITLE_NOISE
    ]
    candidates.extend(chapter.keywords)
    # Preserve order while removing duplicates.
    cleaned = (candidate.strip().lower() for candidate in candidates)
    return list(dict.fromkeys(candidate for candidate in cleaned if candidate))


@dataclass(frozen=True, slots=True)
class ChapterMatch:
    chapter: Chapter
    score: float
    matched_terms: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "number": self.chapter.number,
            "title": self.chapter.title,
            "score": round(self.score, 2),
            "matched_terms": list(self.matched_terms),
        }


def match_chapters(
    text: str,
    course: Course,
    *,
    limit: int = 3,
    min_score: float = 2.0,
) -> list[ChapterMatch]:
    """Rank the course chapters most likely covered by ``text``.

    A single incidental word is not enough: a chapter needs at least two
    supporting terms (or an explicit "chapter N" mention). Scores favour
    multi-word phrases because they are much less ambiguous than single words.
    """
    tokens = _tokens(text)
    stem_set = set(tokens)
    ngrams = _ngrams(tokens)
    text_words = " ".join(_WORD.findall(text.lower()))
    mentioned_numbers = {
        int(number) for number in _CHAPTER_MENTION.findall(text)
    }

    matches: list[ChapterMatch] = []
    for chapter in course.chapters:
        score = 0.0
        terms: list[str] = []

        if chapter.number in mentioned_numbers:
            score += 3.0
            terms.append(f"chapter {chapter.number}")

        title_words = " ".join(_WORD.findall(chapter.title.lower()))
        if title_words and f" {title_words} " in f" {text_words} ":
            score += 2.0
            terms.append(chapter.title)

        seen: set[tuple[str, ...]] = set()
        for phrase in _candidate_phrases(chapter):
            stems = _phrase_stems(phrase)
            if not stems or stems in seen:
                continue
            seen.add(stems)
            if len(stems) == 1:
                if stems[0] in stem_set:
                    score += 1.0
                    terms.append(phrase)
            elif stems in ngrams:
                score += 1.0 + 0.75 * (len(stems) - 1)
                terms.append(phrase)

        unique_terms = tuple(dict.fromkeys(terms))
        enough_evidence = len(unique_terms) >= 2 or chapter.number in mentioned_numbers
        if score >= min_score and enough_evidence:
            matches.append(
                ChapterMatch(chapter=chapter, score=score, matched_terms=unique_terms[:10])
            )

    matches.sort(key=lambda match: (-match.score, match.chapter.number))
    return matches[:limit]


@dataclass(frozen=True, slots=True)
class SyllabusContext:
    course: Course
    matches: tuple[ChapterMatch, ...]

    @property
    def class_level(self) -> int:
        return self.course.class_level

    @property
    def subject(self) -> str:
        return self.course.subject

    def to_dict(self) -> dict[str, object]:
        return {
            "class_level": self.class_level,
            "subject": self.subject,
            "subject_label": SUBJECT_LABELS[self.subject],
            "course": self.course.label,
            "matches": [match.to_dict() for match in self.matches],
        }

    def prompt(self) -> str:
        lines = [f"Syllabus alignment: {self.course.label} (NCERT)."]
        if self.matches:
            lines.append("This lecture most likely covers:")
            for match in self.matches:
                terms = ", ".join(match.matched_terms[:8])
                suffix = f" (transcript mentions: {terms})" if terms else ""
                lines.append(f"- Chapter {match.chapter.number}: {match.chapter.title}{suffix}.")
            lines.append(
                "When the transcript uses these ideas, prefer the standard NCERT wording and "
                "spelling for the terms."
            )
        else:
            lines.append("No specific chapter matched confidently; do not guess a chapter.")
        lines.append(
            "The syllabus is only a terminology hint. Do not add facts, formulas, examples, "
            "or definitions that the transcript does not contain."
        )
        return "\n".join(lines)


def build_syllabus_context(
    text: str,
    class_level: int,
    subject: str,
    *,
    limit: int = 3,
) -> SyllabusContext:
    course = get_course(class_level, subject)
    return SyllabusContext(course=course, matches=tuple(match_chapters(text, course, limit=limit)))


def estimate_syllabus_confidence(context: SyllabusContext) -> float:
    """A 0-1 score for UI badges; not used by the verifier."""
    if not context.matches:
        return 0.0
    top = context.matches[0].score
    return round(min(1.0, math.log1p(top) / math.log1p(8.0)), 2)

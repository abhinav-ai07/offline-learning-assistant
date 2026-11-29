"""Curated and parameterized NCERT Science & Mathematics problem generators.

Generates authentic NCERT-aligned numerical, equation-balancing, sign-convention,
conceptual, and scenario-based problems across Classes 8, 9, and 10 with
mathematically derived, non-obvious distractors and step-by-step explanations.
"""

from __future__ import annotations

import hashlib
import math
import random
from dataclasses import dataclass

from ila.curriculum import get_course


@dataclass(frozen=True, slots=True)
class NcertProblem:
    class_level: int
    subject: str
    chapter_number: int
    chapter_title: str
    kind: str  # "mcq" | "short"
    prompt: str
    answer: str
    difficulty: int  # 1, 2, 3
    explanation: str
    options: tuple[str, ...] = ()
    answer_index: int | None = None
    keywords: tuple[str, ...] = ()
    source: str = "ncert"

    @property
    def id(self) -> str:
        raw = (
            f"{self.class_level}:{self.subject}:{self.chapter_number}:"
            f"{self.kind}:{self.prompt}:{self.answer}"
        ).encode("utf-8")
        return hashlib.sha1(raw).hexdigest()[:14]

    @property
    def topic(self) -> str:
        return f"Ch {self.chapter_number}: {self.chapter_title}"

    def to_dict(self) -> dict[str, object]:
        return {
            "id": self.id,
            "class_level": self.class_level,
            "subject": self.subject,
            "chapter_number": self.chapter_number,
            "chapter_title": self.chapter_title,
            "kind": self.kind,
            "prompt": self.prompt,
            "answer": self.answer,
            "topic": self.topic,
            "difficulty": self.difficulty,
            "explanation": self.explanation,
            "source": self.source,
            "options": list(self.options),
            "answer_index": self.answer_index,
            "keywords": list(self.keywords),
        }


def _shuffle_options(
    correct: str,
    distractors: list[str],
    *,
    seed_key: str,
) -> tuple[tuple[str, ...], int]:
    """Deduplicate, balance, and deterministically shuffle 4 MCQ options."""
    pool: list[str] = [correct.strip()]
    seen = {correct.strip().lower()}
    for d in distractors:
        cleaned = d.strip()
        if cleaned and cleaned.lower() not in seen:
            pool.append(cleaned)
            seen.add(cleaned.lower())
        if len(pool) == 4:
            break
    if len(pool) < 4:
        raise ValueError(f"Need 3 distinct distractors for {seed_key!r}; got {pool}")
    rng = random.Random(hashlib.sha1(seed_key.encode("utf-8")).hexdigest())
    rng.shuffle(pool)
    return tuple(pool), pool.index(correct.strip())


def _mk(
    class_level: int,
    subject: str,
    chapter_number: int,
    prompt: str,
    correct: str,
    distractors: list[str],
    difficulty: int,
    explanation: str,
    *,
    kind: str = "mcq",
    keywords: tuple[str, ...] = (),
) -> NcertProblem:
    course = get_course(class_level, subject)
    ch = course.chapter(chapter_number) if course else None
    chapter_title = ch.title if ch else f"Chapter {chapter_number}"
    options, idx = _shuffle_options(
        correct,
        distractors,
        seed_key=f"{class_level}:{subject}:{chapter_number}:{prompt}",
    )
    return NcertProblem(
        class_level=class_level,
        subject=subject,
        chapter_number=chapter_number,
        chapter_title=chapter_title,
        kind=kind,
        prompt=prompt,
        answer=correct.strip(),
        difficulty=difficulty,
        explanation=explanation.strip(),
        options=options if kind == "mcq" else (),
        answer_index=idx if kind == "mcq" else None,
        keywords=keywords,
    )


def _fmt_num(val: float) -> str:
    if abs(val - round(val)) < 1e-6:
        return str(int(round(val)))
    rounded = round(val, 2)
    return f"{rounded:.2f}".rstrip("0").rstrip(".")


def _unique_num_distractors(
    correct_val: float,
    candidates: list[float],
    unit: str = "",
    *,
    allow_negative: bool = True,
) -> tuple[str, list[str]]:
    def fmt(v: float) -> str:
        s = _fmt_num(v)
        return f"{s} {unit}".strip() if unit else s

    correct_str = fmt(correct_val)
    out: list[str] = []
    seen = {correct_str}
    for cand in candidates:
        if not allow_negative and cand <= 0:
            continue
        s = fmt(cand)
        if s not in seen:
            out.append(s)
            seen.add(s)
    step = max(1.0, abs(correct_val) * 0.25)
    offset = 1
    while len(out) < 3:
        for mult in (offset, -offset):
            cand = correct_val + mult * step
            if not allow_negative and cand <= 0:
                cand = correct_val + abs(mult) * step + 2
            s = fmt(round(cand, 2))
            if s not in seen:
                out.append(s)
                seen.add(s)
            if len(out) == 3:
                break
        offset += 1
    return correct_str, out[:3]


# =============================================================================
# CLASS 10 SCIENCE PROBLEMS (NCERT Chapters 1-13)
# =============================================================================

def _science_10_problems() -> list[NcertProblem]:
    p: list[NcertProblem] = []
    add = lambda ch, pr, co, di, df, ex: p.append(_mk(10, "science", ch, pr, co, di, df, ex))

    # --- Ch 1: Chemical Reactions and Equations ---
    ch1_static = [
        ("In the balanced equation $a\\,\\text{Fe} + b\\,\\text{H}_2\\text{O} \\to c\\,\\text{Fe}_3\\text{O}_4 + d\\,\\text{H}_2$, what are the stoichiometric coefficients $(a, b, c, d)$?",
         "$(3, 4, 1, 4)$", ["$(3, 2, 1, 2)$", "$(2, 4, 1, 4)$", "$(3, 4, 2, 4)$"], 2,
         "3 Fe atoms give $c=1$ for $\\text{Fe}_3\\text{O}_4$ and $a=3$; 4 O atoms require $b=4$ $\\text{H}_2\\text{O}$, yielding $d=4$ $\\text{H}_2$."),
        ("When lead nitrate is heated strongly, $2\\text{Pb(NO}_3)_2(s) \\to 2\\text{PbO}(s) + x\\,\\text{NO}_2(g) + y\\,\\text{O}_2(g)$. What are $x$ and $y$, and what colour fumes appear?",
         "$x = 4, y = 1$; brown fumes of $\\text{NO}_2$", ["$x = 2, y = 1$; brown fumes of $\\text{NO}_2$", "$x = 4, y = 2$; colourless fumes of $\\text{NO}_2$", "$x = 2, y = 2$; white fumes of $\\text{PbO}$"], 2,
         "Each $\\text{Pb(NO}_3)_2$ has 2 N atoms, so $2$ moles release $4$ moles of reddish-brown $\\text{NO}_2$ gas and $1$ mole of $\\text{O}_2$."),
        ("In the reaction $\\text{CuO} + \\text{H}_2 \\xrightarrow{\\Delta} \\text{Cu} + \\text{H}_2\\text{O}$, which substance is reduced and which acts as the reducing agent?",
         "$\\text{CuO}$ is reduced; $\\text{H}_2$ is the reducing agent", ["$\\text{H}_2$ is reduced; $\\text{CuO}$ is the reducing agent", "$\\text{Cu}$ is reduced; $\\text{H}_2\\text{O}$ is the reducing agent", "$\\text{CuO}$ is oxidised; $\\text{H}_2$ is the oxidising agent"], 1,
         "$\\text{CuO}$ loses oxygen to form $\\text{Cu}$ (so $\\text{CuO}$ is reduced), while $\\text{H}_2$ removes that oxygen and is oxidised (acting as the reducing agent)."),
        ("In $\\text{MnO}_2 + 4\\text{HCl} \\to \\text{MnCl}_2 + 2\\text{H}_2\\text{O} + \\text{Cl}_2$, which species is the oxidising agent and which is oxidised?",
         "$\\text{MnO}_2$ is the oxidising agent; $\\text{HCl}$ is oxidised", ["$\\text{HCl}$ is the oxidising agent; $\\text{MnO}_2$ is oxidised", "$\\text{MnCl}_2$ is the oxidising agent; $\\text{Cl}_2$ is oxidised", "$\\text{MnO}_2$ is the reducing agent; $\\text{H}_2\\text{O}$ is oxidised"], 2,
         "$\\text{Mn}$ drops from $+4$ in $\\text{MnO}_2$ to $+2$ in $\\text{MnCl}_2$ (reduced, so $\\text{MnO}_2$ oxidises $\\text{Cl}^-$ to $\\text{Cl}_2$)."),
        ("During electrolysis of water, gas $X$ at the cathode and gas $Y$ at the anode are collected in what volume ratio?",
         "2 volumes of $\\text{H}_2$ at cathode to 1 volume of $\\text{O}_2$ at anode", ["1 volume of $\\text{H}_2$ at cathode to 2 volumes of $\\text{O}_2$ at anode", "2 volumes of $\\text{O}_2$ at cathode to 1 volume of $\\text{H}_2$ at anode", "Equal volumes of $\\text{H}_2$ and $\\text{O}_2$ at both electrodes"], 1,
         "From $2\\text{H}_2\\text{O}(l) \\to 2\\text{H}_2(g) + \\text{O}_2(g)$, hydrogen is liberated at the cathode in double the molar volume of oxygen at the anode."),
        ("Mixing aqueous $\\text{Na}_2\\text{SO}_4$ and $\\text{BaCl}_2$ forms a white precipitate. Which equation correctly identifies the precipitate and reaction type?",
         "$\\text{BaSO}_4$ precipitate; double displacement", ["$\\text{NaCl}$ precipitate; double displacement", "$\\text{BaSO}_4$ precipitate; thermal decomposition", "$\\text{BaS}$ precipitate; single displacement"], 1,
         "Exchange of ions gives insoluble white barium sulphate ($\\text{BaSO}_4 \\downarrow$) and soluble $2\\text{NaCl}$ — a precipitation double displacement reaction."),
        ("Why is silver chloride stored in dark-coloured bottles in school laboratories?",
         "Sunlight decomposes $\\text{AgCl}$ photochemically into grey silver and chlorine gas", ["Dark glass prevents $\\text{AgCl}$ from absorbing moisture and forming $\\text{AgOH}$", "Light catalyses oxidation of $\\text{AgCl}$ into black $\\text{Ag}_2\\text{O}$", "Thermal energy from light melts $\\text{AgCl}$ crystals into aqueous ions"], 1,
         "$2\\text{AgCl}(s) \\xrightarrow{\\text{sunlight}} 2\\text{Ag}(s) + \\text{Cl}_2(g)$ is a photolytic decomposition reaction used in black-and-white photography."),
        ("When quicklime ($\\text{CaO}$) reacts vigorously with water, what is formed and how does the container temperature change?",
         "Slaked lime ($\\text{Ca(OH)}_2$); container becomes hot (exothermic)", ["Slaked lime ($\\text{Ca(OH)}_2$); container becomes cold (endothermic)", "Limestone ($\\text{CaCO}_3$); container becomes hot (exothermic)", "Calcium hydride ($\\text{CaH}_2$); container stays at room temperature"], 1,
         "$\\text{CaO}(s) + \\text{H}_2\\text{O}(l) \\to \\text{Ca(OH)}_2(aq) + \\text{Heat}$ is an exothermic combination reaction."),
        ("Respiration is classified as an exothermic process because:",
         "Glucose combines with oxygen in cells to release usable energy along with $\\text{CO}_2$ and $\\text{H}_2\\text{O}$", ["Glucose decomposes without oxygen by absorbing body heat from blood", "Lungs absorb external thermal energy to convert $\\text{CO}_2$ back into starch", "Water vapour condenses inside alveoli and heats the diaphragm"], 2,
         "$\\text{C}_6\\text{H}_{12}\\text{O}_6(aq) + 6\\text{O}_2(aq) \\to 6\\text{CO}_2(aq) + 6\\text{H}_2\\text{O}(l) + \\text{energy}$ releases energy continuously."),
        ("Balance: $x\\,\\text{NH}_3 + y\\,\\text{O}_2 \\to z\\,\\text{NO} + w\\,\\text{H}_2\\text{O}$. Find $(x, y, z, w)$ in lowest whole numbers.",
         "$(4, 5, 4, 6)$", ["$(2, 3, 2, 3)$", "$(4, 3, 4, 6)$", "$(2, 5, 2, 3)$"], 3,
         "Starting with $x=4$ gives $4\\text{NO}$ and $6\\text{H}_2\\text{O}$, needing $4 + 6 = 10$ O atoms, so $y = 5$ $\\text{O}_2$."),
        ("What causes the black coating on silver articles and green coating on copper vessels over time?",
         "Formation of silver sulphide ($\\text{Ag}_2\\text{S}$) and basic copper carbonate ($\\text{CuCO}_3\\cdot\\text{Cu(OH)}_2$)", ["Formation of silver oxide ($\\text{Ag}_2\\text{O}$) and anhydrous copper sulphate ($\\text{CuSO}_4$)", "Deposition of carbon soot on silver and pure zinc oxide on copper", "Photolytic breakdown of copper atoms in moist sunlight"], 2,
         "Silver reacts with atmospheric $\\text{H}_2\\text{S}$ to form black $\\text{Ag}_2\\text{S}$; copper reacts with moist $\\text{CO}_2$ to form green basic copper carbonate."),
        ("In the thermite reaction $\\text{Fe}_2\\text{O}_3(s) + 2\\text{Al}(s) \\to 2\\text{Fe}(l) + \\text{Al}_2\\text{O}_3(s)$, why is molten iron produced?",
         "The displacement reaction is highly exothermic, melting the displaced iron", ["Aluminium lowers the melting point of $\\text{Fe}_2\\text{O}_3$ by $1000\\text{ K}$ without releasing heat", "External electric sparks keep both iron and alumina molten", "$\\text{Fe}_2\\text{O}_3$ undergoes endothermic decomposition above $500^\\circ\\text{C}$"], 2,
         "Aluminium is more reactive than iron; displacing iron releases so much heat that $\\text{Fe}$ melts and can weld cracked railway tracks."),
        ("When ferrous sulphate crystals ($\\text{FeSO}_4\\cdot 7\\text{H}_2\\text{O}$) are heated, green crystals turn white and then reddish-brown with a burning-sulphur smell due to:",
         "Formation of $\\text{Fe}_2\\text{O}_3(s)$, $\\text{SO}_2(g)$, and $\\text{SO}_3(g)$", ["Formation of $\\text{FeO}(s)$, $\\text{H}_2\\text{S}(g)$, and $\\text{O}_2(g)$", "Sublimation of $\\text{FeSO}_4$ into green fumes and pure sulphur", "Neutralisation into $\\text{Fe(OH)}_3$ and aqueous $\\text{H}_2\\text{SO}_4$"], 2,
         "$2\\text{FeSO}_4(s) \\xrightarrow{\\Delta} \\text{Fe}_2\\text{O}_3(s) + \\text{SO}_2(g) + \\text{SO}_3(g)$; $\\text{SO}_2$ and $\\text{SO}_3$ smell like burning sulphur."),
        ("Why are packets of potato chips flushed with nitrogen gas instead of air?",
         "Nitrogen is unreactive and prevents oxidation (rancidity) of fats and oils", ["Nitrogen reacts with oil to solidify it into a protective wax", "Nitrogen increases packet moisture to keep potato starch soft", "Nitrogen is denser than $\\text{CO}_2$ and kills anaerobic spores only"], 1,
         "Nitrogen displaces $\\text{O}_2$ inside packaging, preventing aerial oxidation that makes oils rancid."),
        ("Which observation confirms a chemical reaction when zinc granules react with dilute $\\text{H}_2\\text{SO}_4$?",
         "Effervescence of a colourless gas that burns with a pop sound and warming of the flask", ["Formation of a blue precipitate of $\\text{ZnSO}_4$ and cooling of the flask", "Evolution of brown $\\text{SO}_2$ fumes without any temperature change", "Dissolution of zinc turning the solution dark green with no gas"], 1,
         "$\\text{Zn} + \\text{H}_2\\text{SO}_4 \\to \\text{ZnSO}_4 + \\text{H}_2 \\uparrow + \\text{Heat}$; $\\text{H}_2$ burns with a pop sound."),
        ("Find coefficients $(a,b,c,d)$ to balance $a\\,\\text{BaCl}_2 + b\\,\\text{Al}_2(\\text{SO}_4)_3 \\to c\\,\\text{BaSO}_4 + d\\,\\text{AlCl}_3$.",
         "$(3, 1, 3, 2)$", ["$(2, 1, 2, 3)$", "$(3, 2, 3, 4)$", "$(1, 1, 1, 2)$"], 3,
         "1 mole of $\\text{Al}_2(\\text{SO}_4)_3$ supplies 2 Al and 3 $\\text{SO}_4^{2-}$ ions, needing $3\\text{BaCl}_2$ to make $3\\text{BaSO}_4 + 2\\text{AlCl}_3$."),
    ]
    for item in ch1_static:
        add(1, *item)

    # --- Ch 2: Acids, Bases and Salts ---
    ch2_static = [
        ("Four solutions A, B, C, and D have pH values 4, 1, 11, and 9 respectively. Which arrangement gives decreasing $[\text{H}^+(aq)]$ ion concentration?",
         "$B > A > D > C$", ["$C > D > A > B$", "$A > B > C > D$", "$B > D > A > C$"], 2,
         "Lower pH corresponds to exponentially higher $\\text{H}^+$ concentration ($[\\text{H}^+] = 10^{-\\text{pH}}$): $\\text{pH } 1 > 4 > 9 > 11$."),
        ("If $10\\text{ mL}$ of an $\\text{NaOH}$ solution is completely neutralised by $8\\text{ mL}$ of a given $\\text{HCl}$ solution, how much of the same $\\text{HCl}$ will neutralise $20\\text{ mL}$ of the $\\text{NaOH}$ solution?",
         "$16\\text{ mL}$", ["$4\\text{ mL}$", "$12\\text{ mL}$", "$20\\text{ mL}$"], 2,
         "Doubling the volume of base ($10\\text{ mL} \\to 20\\text{ mL}$) doubles the required acid volume: $8\\text{ mL} \\times 2 = 16\\text{ mL}$."),
        ("During preparation of $\\text{HCl}$ gas on a humid day, why is the gas passed through a guard tube containing anhydrous calcium chloride?",
         "To absorb moisture so dry $\\text{HCl}$ gas does not form hydronium ions prematurely", ["To react with $\\text{HCl}$ gas and release pure chlorine for bleaching", "To lower the temperature of $\\text{HCl}$ gas below its boiling point", "To neutralise excess $\\text{H}_2\\text{SO}_4$ carried over as mist"], 2,
         "$\\text{CaCl}_2$ is a drying agent that removes water vapour; dry $\\text{HCl}$ lacks $\\text{H}_3\\text{O}^+$ ions and does not change dry litmus."),
        ("Why must concentrated sulphuric acid always be added slowly to water with constant stirring, rather than water to acid?",
         "Diluting acid is highly exothermic; adding water to acid can splash hot concentrated acid", ["Water freezes on contact with $\\text{H}_2\\text{SO}_4$ and cracks the glass beaker", "Acid evaporates into toxic $\\text{SO}_3$ gas only when water is added on top", "Concentrated acid is lighter than water and floats while boiling"], 1,
         "In excess water, the large heat of dilution is absorbed safely; splashing happens when small drops of water boil violently on concentrated acid."),
        ("What is the formula and common use of Plaster of Paris obtained by heating gypsum at $373\\text{ K}$?",
         "$\\text{CaSO}_4\\cdot\\frac{1}{2}\\text{H}_2\\text{O}$; setting fractured bones and making casts", ["$\\text{CaSO}_4\\cdot 2\\text{H}_2\\text{O}$; removing permanent hardness of water", "$\\text{CaOCl}_2$; disinfecting drinking water supplies", "$\\text{Na}_2\\text{CO}_3\\cdot 10\\text{H}_2\\text{O}$; baking spongy cakes"], 1,
         "Heating gypsum ($\\text{CaSO}_4\\cdot 2\\text{H}_2\\text{O}$) at $373\\text{ K}$ removes $1.5\\text{ H}_2\\text{O}$ to leave calcium sulphate hemihydrate."),
        ("A student adds baking soda ($\text{NaHCO}_3$) to dilute $\\text{HCl}$ and passes the evolved gas into fresh lime water, turning it milky. Excess gas clears the milkiness because:",
         "Insoluble $\\text{CaCO}_3$ converts into water-soluble calcium hydrogencarbonate $\\text{Ca(HCO}_3)_2$", ["Insoluble $\\text{Ca(OH)}_2$ dissolves completely to form clear $\\text{CaCl}_2$", "$\\text{CO}_2$ decomposes back into $\\text{O}_2$ and dissolves the suspension", "Excess acid neutralises lime water before any carbonate forms"], 3,
         "$\\text{CaCO}_3(s) + \\text{H}_2\\text{O}(l) + \\text{CO}_2(g) \\to \\text{Ca(HCO}_3)_2(aq)$, which dissolves in water."),
        ("In the chlor-alkali process using brine ($\\text{NaCl}(aq)$), which product forms at the anode, at the cathode, and near the cathode?",
         "$\\text{Cl}_2$ at anode, $\\text{H}_2$ at cathode, and $\\text{NaOH}$ solution near cathode", ["$\\text{H}_2$ at anode, $\\text{Cl}_2$ at cathode, and $\\text{NaHCO}_3$ near anode", "$\\text{O}_2$ at anode, $\\text{Na}$ metal at cathode, and $\\text{HCl}$ near cathode", "$\\text{Cl}_2$ at cathode, $\\text{O}_2$ at anode, and $\\text{Na}_2\\text{CO}_3$ at bottom"], 2,
         "$2\\text{NaCl}(aq) + 2\\text{H}_2\\text{O}(l) \\to 2\\text{NaOH}(aq) + \\text{Cl}_2(g) + \\text{H}_2(g)$; $\\text{Cl}_2$ evolves at anode (+) and $\\text{H}_2$ at cathode ($-$)."),
        ("An aqueous solution of a salt has pH $5.2$. Which parent acid and parent base formed this salt?",
         "Strong acid ($\\text{HCl}$) and weak base ($\\text{NH}_4\\text{OH}$)", ["Weak acid ($\\text{CH}_3\\text{COOH}$) and strong base ($\\text{NaOH}$)", "Strong acid ($\\text{H}_2\\text{SO}_4$) and strong base ($\\text{KOH}$)", "Weak acid ($\\text{H}_2\\text{CO}_3$) and weak base ($\\text{NH}_4\\text{OH}$)"], 2,
         "Salts of a strong acid and weak base are acidic in water ($\\text{pH} < 7$), e.g. $\\text{NH}_4\\text{Cl}$."),
        ("Nettle sting injects acid $X$ causing burning pain; rubbing leaves of dock plant provides relief because:",
         "$X$ is methanoic acid; dock leaves secrete a mild base that neutralises it", ["$X$ is ethanoic acid; dock leaves cool the skin by evaporation only", "$X$ is citric acid; dock leaves coat the skin with acidic wax", "$X$ is lactic acid; dock leaves supply concentrated $\\text{H}_2\\text{SO}_4$"], 1,
         "Nettle hair injects methanoic acid ($\\text{HCOOH}$), which is neutralised by basic sap in nearby dock leaves."),
        ("How many water molecules of crystallisation are present per formula unit of blue copper sulphate crystals and washing soda respectively?",
         "$5$ in $\\text{CuSO}_4\\cdot 5\\text{H}_2\\text{O}$ and $10$ in $\\text{Na}_2\\text{CO}_3\\cdot 10\\text{H}_2\\text{O}$", ["$2$ in $\\text{CuSO}_4\\cdot 2\\text{H}_2\\text{O}$ and $5$ in $\\text{Na}_2\\text{CO}_3\\cdot 5\\text{H}_2\\text{O}$", "$7$ in $\\text{CuSO}_4\\cdot 7\\text{H}_2\\text{O}$ and $10$ in $\\text{Na}_2\\text{CO}_3\\cdot 10\\text{H}_2\\text{O}$", "$5$ in $\\text{CuSO}_4\\cdot 5\\text{H}_2\\text{O}$ and $2$ in $\\text{Na}_2\\text{CO}_3\\cdot 2\\text{H}_2\\text{O}$"], 1,
         "Hydrated copper sulphate is $\\text{CuSO}_4\\cdot 5\\text{H}_2\\text{O}$ (blue) and washing soda is $\\text{Na}_2\\text{CO}_3\\cdot 10\\text{H}_2\\text{O}$."),
        ("Why does a milkman add a tiny pinch of baking soda ($\text{NaHCO}_3$) to fresh milk in summer?",
         "It shifts milk slightly alkaline so lactic acid formed by bacteria takes longer to curdle it", ["It turns milk strongly acidic to kill all Lactobacillus bacteria instantly", "It removes water of crystallisation from lactose sugars", "It precipitates calcium ions so milk remains solid when boiled"], 2,
         "Milk is slightly acidic ($\\text{pH} \\approx 6$); small $\\text{NaHCO}_3$ buffers acidity and delays reaching the curdling pH."),
        ("Which synthetic indicator turns pink in basic medium ($\text{NaOH}$) and stays colourless in acidic medium ($\\text{HCl}$)?",
         "Phenolphthalein", ["Methyl orange", "Red litmus", "Turmeric paste"], 1,
         "Phenolphthalein is colourless in acids and neutral solutions, turning magenta/pink in bases; methyl orange turns red in acid and yellow in base."),
        ("At what pH in the mouth does tooth enamel ($\text{Ca}_{10}(\\text{PO}_4)_6(\\text{OH})_2$, calcium hydroxyapatite) begin to corrode?",
         "Below pH $5.5$", ["Above pH $8.5$", "Exactly at pH $7.0$", "Between pH $7.5$ and $9.0$"], 1,
         "Bacteria ferment sugars into acids; once mouth pH falls below $5.5$, basic calcium hydroxyapatite begins dissolving."),
        ("Baking powder differs from baking soda because baking powder is a mixture of:",
         "Baking soda ($\\text{NaHCO}_3$) and a mild edible acid like tartaric acid", ["Washing soda ($\\text{Na}_2\\text{CO}_3$) and sodium hydroxide", "Calcium hypochlorite ($\\text{CaOCl}_2$) and sodium chloride", "Baking soda ($\\text{NaHCO}_3$) and concentrated hydrochloric acid"], 2,
         "Tartaric acid neutralises bitter $\\text{Na}_2\\text{CO}_3$ formed on heating $\\text{NaHCO}_3$, producing $\\text{CO}_2$ and pleasant sodium tartrate."),
    ]
    for item in ch2_static:
        add(2, *item)

    # --- Ch 3: Metals and Non-metals ---
    ch3_static = [
        ("Metals $P, Q, R, S$ are tested with salt solutions: $P$ displaces $Q$ and $R$; $S$ displaces $P$; $Q$ displaces $R$. Arrange them in decreasing reactivity.",
         "$S > P > Q > R$", ["$P > S > Q > R$", "$S > Q > P > R$", "$R > Q > P > S$"], 2,
         "$S$ displaces $P$ ($S>P$), $P$ displaces $Q$ ($P>Q$), and $Q$ displaces $R$ ($Q>R$), giving $S > P > Q > R$."),
        ("Element $X$ (atomic number 12) reacts with element $Y$ (atomic number 17). What is the formula and bond type of the compound formed?",
         "$XY_2$, ionic bond formed by transfer of 2 electrons from $X$ to two $Y$ atoms", ["$X_2Y$, covalent bond formed by sharing 2 electron pairs", "$XY$, ionic bond formed by transfer of 1 electron", "$XY_2$, covalent bond formed by sharing electrons between two metals"], 2,
         "$X$ ($2,8,2$, $\\text{Mg}$) loses 2 valence electrons to form $X^{2+}$, while each $Y$ ($2,8,7$, $\\text{Cl}$) gains 1 electron to form $Y^-$ -> $XY_2$."),
        ("Why are ionic compounds like $\\text{NaCl}$ solid and brittle with high melting points, conducting electricity only when molten or dissolved?",
         "Strong electrostatic attraction between fixed ions breaks only when ions become free to move", ["Covalent molecules slide freely in solid state but trap electrons when melted", "Water reacts with $\\text{NaCl}$ to release metallic sodium ions that repel heat", "Weak van der Waals forces hold neutral atoms together in the crystal"], 2,
         "Opposite ions lock in a rigid 3D lattice with high lattice energy; only molten or aqueous states have mobile ions."),
        ("An oxide $M_2\\text{O}_3$ reacts with BOTH $\\text{HCl}$ and $\\text{NaOH}$ to form salt and water. Identify $M$ and the oxide class.",
         "Aluminium ($\\text{Al}_2\\text{O}_3$); amphoteric oxide", ["Magnesium ($\\text{MgO}$); basic oxide", "Carbon ($\\text{CO}_2$); acidic oxide", "Iron ($\\text{Fe}_2\\text{O}_3$); neutral oxide"], 1,
         "Amphoteric oxides such as $\\text{Al}_2\\text{O}_3$ and $\\text{ZnO}$ exhibit both acidic and basic behaviour."),
        ("How do calcination and roasting differ when extracting zinc from $\\text{ZnCO}_3$ and $\\text{ZnS}$ ores?",
         "Calcination heats $\\text{ZnCO}_3$ in limited air; roasting heats $\\text{ZnS}$ strongly in excess air", ["Roasting heats $\\text{ZnCO}_3$ in vacuum; calcination heats $\\text{ZnS}$ in excess oxygen", "Both processes require bubbling chlorine gas through molten zinc", "Calcination reduces oxide ores using sodium; roasting melts pure metal at cathode"], 2,
         "Carbonate ores undergo calcination ($\\text{ZnCO}_3 \\to \\text{ZnO} + \\text{CO}_2$); sulphide ores undergo roasting ($2\\text{ZnS} + 3\\text{O}_2 \\to 2\\text{ZnO} + 2\\text{SO}_2$)."),
        ("In electrolytic refining of impure copper using $\\text{CuSO}_4(aq)$ electrolyte, which electrodes are impure copper, pure copper, and where does anode mud settle?",
         "Impure Cu = anode, pure thin strip = cathode, insoluble impurities = anode mud below anode", ["Pure Cu = anode, impure Cu = cathode, insoluble impurities = float on electrolyte", "Impure Cu = cathode, graphite = anode, copper sulphate precipitates at cathode", "Pure Cu = anode, iron = cathode, gold dissolves permanently in $\\text{CuSO}_4$"], 2,
         "$\\text{Cu}^{2+}$ dissolves from the impure anode and deposits pure Cu onto the cathode; unreactive metals (Au, Ag) drop below the anode as anode mud."),
        ("Which reagent freshly mixed in a $3:1$ volume ratio dissolves noble metals like gold and platinum?",
         "Aqua regia: 3 parts conc. $\\text{HCl}$ and 1 part conc. $\\text{HNO}_3$", ["Aqua regia: 3 parts conc. $\\text{HNO}_3$ and 1 part conc. $\\text{H}_2\\text{SO}_4$", "Brine solution: 3 parts $\\text{NaCl}$ and 1 part $\\text{NaOH}$", "Acidified water: 3 parts $\\text{H}_2\\text{SO}_4$ and 1 part $\\text{CH}_3\\text{COOH}$"], 1,
         "Aqua regia (royal water) combines concentrated $\\text{HCl}$ and concentrated $\\text{HNO}_3$ in a $3:1$ ratio."),
        ("Which pair correctly matches an alloy with its constituent metals and why solder is used for welding electrical wires?",
         "Solder is $\\text{Pb} + \\text{Sn}$ (low melting point); Bronze is $\\text{Cu} + \\text{Sn}$", ["Solder is $\\text{Cu} + \\text{Zn}$ (high melting point); Brass is $\\text{Cu} + \\text{Sn}$", "Solder is $\\text{Fe} + \\text{C}$ (highest tensile strength); Bronze is $\\text{Al} + \\text{Mg}$", "Solder is $\\text{Pb} + \\text{Hg}$ (liquid at room temp); Brass is $\\text{Zn} + \\text{Sn}$"], 2,
         "Brass = $\\text{Cu} + \\text{Zn}$, Bronze = $\\text{Cu} + \\text{Sn}$, and Solder = $\\text{Pb} + \\text{Sn}$, whose lower melting point eases soldering."),
        ("Why are sodium and potassium immersed in kerosene oil whereas iron does not catch fire in cold water?",
         "$\\text{Na}$ and $\\text{K}$ react vigorously with cold water and moist air; $\\text{Fe}$ reacts only with steam", ["$\\text{Na}$ dissolves in water endothermically whereas kerosene freezes it", "$\\text{Fe}$ reacts faster than $\\text{K}$ in cold water to form protective $\\text{Fe(OH)}_3$", "Kerosene chemically bonds with $\\text{Na}$ to turn it into an unreactive alloy"], 1,
         "In the reactivity series $\\text{K} > \\text{Na} > \\text{Ca} > \\text{Mg} > \\text{Al} > \\text{Zn} > \\text{Fe}$; very reactive $\\text{Na/K}$ ignite $\\text{H}_2$ in cold water."),
        ("Cinnabar ($\\text{HgS}$) is an ore of mercury. What two-step thermal treatment yields pure mercury?",
         "Heat $\\text{HgS}$ in air to $\\text{HgO}$, then heat $\\text{HgO}$ further to $\\text{Hg}(l) + \\text{O}_2(g)$", ["Mix $\\text{HgS}$ with carbon coke in a blast furnace at $300\\text{ K}$", "Electrolyse solid $\\text{HgS}$ directly using platinum electrodes", "Dissolve $\\text{HgS}$ in water and displace $\\text{Hg}$ using copper wire"], 2,
         "Low-reactivity metals like $\\text{Hg}$ are obtained just by heating their sulphides to oxides and reducing the oxide thermally."),
        ("What happens when calcium metal is dropped into cold water?",
         "Bubbles of $\\text{H}_2$ stick to calcium surface causing it to float, without catching fire", ["It explodes violently with a lilac flame and sinks immediately", "No reaction occurs even with boiling steam", "It turns water bright blue and deposits copper crystals"], 1,
         "$\\text{Ca} + 2\\text{H}_2\\text{O} \\to \\text{Ca(OH)}_2 + \\text{H}_2$; the heat evolved is insufficient to ignite $\\text{H}_2$, and bubbles lift $\\text{Ca}$."),
        ("Why is carbon unable to reduce oxides of highly reactive metals like $\\text{Na}_2\\text{O}$, $\\text{MgO}$, and $\\text{Al}_2\\text{O}_3$?",
         "These metals have greater affinity for oxygen than carbon does; electrolytic reduction is needed", ["Carbon only melts above $5000^\\circ\\text{C}$ so it never touches molten $\\text{MgO}$", "Oxides of sodium and aluminium repel graphite electrodes magnetically", "Carbon forms explosive ionic hydrides instead of $\\text{CO}_2$"], 2,
         "Metals high in the activity series hold oxygen more tightly than carbon, so molten chlorides/oxides must be electrolysed."),
        ("Which method protects an iron sheet by coating it with a thin protective layer of zinc?",
         "Galvanisation (which keeps protecting even if zinc is scratched)", ["Anodising (thickening aluminium oxide using dilute $\\text{H}_2\\text{SO}_4$)", "Vulcanisation (heating rubber with sulphur)", "Amalgamation (alloying iron with liquid mercury)"], 1,
         "Galvanisation coats steel/iron with zinc; zinc corrodes preferentially if scratched."),
    ]
    for item in ch3_static:
        add(3, *item)

    # --- Ch 4: Carbon and its Compounds ---
    ch4_static = [
        ("How many single covalent bonds are present in a molecule of ethane ($\\text{C}_2\\text{H}_6$) and propane ($\\text{C}_3\\text{H}_8$) respectively?",
         "$7$ in ethane and $10$ in propane", ["$6$ in ethane and $8$ in propane", "$8$ in ethane and $11$ in propane", "$5$ in ethane and $9$ in propane"], 2,
         "An alkane $\\text{C}_n\\text{H}_{2n+2}$ has $(n-1)$ C–C bonds plus $(2n+2)$ C–H bonds = $3n+1$: $3(2)+1=7$, $3(3)+1=10$."),
        ("In a homologous series of alcohols ($\\text{CH}_3\\text{OH}, \\text{C}_2\\text{H}_5\\text{OH}, \\text{C}_3\\text{H}_7\\text{OH}$), successive members differ in formula and molecular mass by:",
         "$-\\text{CH}_2-$ unit and $14\\text{ u}$", ["$-\\text{CH}_3$ unit and $15\\text{ u}$", "$-\\text{CH}_2-$ unit and $12\\text{ u}$", "$-\\text{OH}$ unit and $17\\text{ u}$"], 1,
         "One C ($12\\text{ u}$) + two H ($2 \\times 1\\text{ u}$) gives a constant $-\\text{CH}_2-$ step of $14\\text{ u}$."),
        ("How many structural isomers can be drawn for pentane ($\\text{C}_5\\text{H}_{12}$)?",
         "$3$ isomers (n-pentane, isopentane, neopentane)", ["$2$ isomers", "$4$ isomers", "$5$ isomers"], 2,
         "$\\text{C}_5\\text{H}_{12}$ has 3 structural isomers: straight 5-C chain, 4-C chain with 1 methyl, and 3-C chain with 2 methyls."),
        ("Which functional groups are present in propanone ($\text{CH}_3\\text{COCH}_3$) and propanal ($\text{CH}_3\\text{CH}_2\\text{CHO}$) respectively?",
         "Ketone ($>\\text{C=O}$) and aldehyde ($-\\text{CHO}$)", ["Carboxylic acid ($-\\text{COOH}$) and alcohol ($-\\text{OH}$)", "Aldehyde ($-\\text{CHO}$) and ketone ($>\\text{C=O}$)", "Ester ($-\\text{COO}-$) and alkene ($>\\text{C=C}<$)"], 1,
         "Suffix `-one` indicates ketone ($>\\text{C=O}$ inside the chain) and `-al` indicates terminal aldehyde ($-\\text{CHO}$)."),
        ("When ethanol is heated at $443\\text{ K}$ with excess concentrated sulphuric acid, what are the product and the role of conc. $\\text{H}_2\\text{SO}_4$?",
         "Ethene ($\\text{CH}_2=\\text{CH}_2$) and water; conc. $\\text{H}_2\\text{SO}_4$ acts as a dehydrating agent", ["Ethanoic acid ($\\text{CH}_3\\text{COOH}$); conc. $\\text{H}_2\\text{SO}_4$ acts as a reducing agent", "Ethane ($\\text{C}_2\\text{H}_6$); conc. $\\text{H}_2\\text{SO}_4$ acts as a hydrogenating catalyst", "Methane ($\\text{CH}_4$); conc. $\\text{H}_2\\text{SO}_4$ acts as an alkali"], 2,
         "$\\text{CH}_3\\text{CH}_2\\text{OH} \\xrightarrow{\\text{Hot conc. }\\text{H}_2\\text{SO}_4} \\text{CH}_2=\\text{CH}_2 + \\text{H}_2\\text{O}$ removes a water molecule."),
        ("Ethanol reacts with ethanoic acid in the presence of an acid catalyst to form a sweet-smelling substance $X$. On treating $X$ with $\\text{NaOH}$ (saponification), what is formed?",
         "$X$ is ethyl ethanoate ($\\text{CH}_3\\text{COOC}_2\\text{H}_5$); $\\text{NaOH}$ regenerates ethanol and sodium ethanoate", ["$X$ is diethyl ether; $\\text{NaOH}$ forms pure ethene gas", "$X$ is ethanal; $\\text{NaOH}$ forms sodium carbonate and methane", "$X$ is ethyl ethanoate; $\\text{NaOH}$ forms pure acetic acid precipitate"], 3,
         "Esterification yields $\\text{CH}_3\\text{COOC}_2\\text{H}_5$; alkaline hydrolysis gives $\\text{C}_2\\text{H}_5\\text{OH} + \\text{CH}_3\\text{COONa}$."),
        ("Which compound turns alkaline $\\text{KMnO}_4$ colour from purple to colourless and converts to ethanoic acid upon oxidation?",
         "Ethanol ($\\text{CH}_3\\text{CH}_2\\text{OH}$)", ["Ethane ($\\text{C}_2\\text{H}_6$)", "Sodium ethanoate ($\\text{CH}_3\\text{COONa}$)", "Methane ($\\text{CH}_4$)"], 2,
         "Alkaline $\\text{KMnO}_4$ or acidified $\\text{K}_2\\text{Cr}_2\\text{O}_7$ supplies oxygen to oxidise ethanol into ethanoic acid."),
        ("Which hydrocarbon undergoes an addition reaction with $\\text{H}_2$ in the presence of nickel/palladium catalyst?",
         "$\\text{C}_3\\text{H}_6$ (propene) and $\\text{C}_2\\text{H}_2$ (ethyne)", ["$\\text{C}_2\\text{H}_6$ (ethane) and $\\text{CH}_4$ (methane)", "$\\text{C}_3\\text{H}_8$ (propane) and $\\text{C}_4\\text{H}_{10}$ (butane)", "$\\text{C}_5\\text{H}_{12}$ (pentane) and $\\text{C}_6\\text{H}_{14}$ (hexane)"], 1,
         "Only unsaturated hydrocarbons (alkenes $\\text{C}_n\\text{H}_{2n}$ and alkynes $\\text{C}_n\\text{H}_{2n-2}$) undergo catalytic hydrogenation."),
        ("Why do soaps fail to lather easily in hard water and instead form curdy white scum, while detergents remain effective?",
         "Soap reacts with $\\text{Ca}^{2+}$ and $\\text{Mg}^{2+}$ ions in hard water to form insoluble salts; detergents have soluble sulphonate salts", ["Hard water contains excess $\\text{HCl}$ that freezes long hydrocarbon chains in soap", "Detergents release $\\text{NaOH}$ to evaporate calcium ions out of water", "Soap micelles reverse charge only in distilled soft water"], 2,
         "Long-chain carboxylic sodium salts precipitate with $\\text{Ca}^{2+}/\\text{Mg}^{2+}$; sulphonate/ammonium ends of detergents stay soluble."),
        ("In a soap micelle cleaning oily dirt in water, how are the two ends of a soap molecule oriented?",
         "Hydrophobic hydrocarbon tail points inward toward oil; hydrophilic ionic head points outward toward water", ["Hydrophilic ionic head points inward into oil; hydrophobic tail faces outward into water", "Both ends bind water molecules while oil floats independently above foam", "Ionic heads form covalent rings around glass fibers leaving oil untouched"], 1,
         "Like dissolves like: non-polar tails dissolve in oil/grease droplets while polar $-\\text{COO}^-\\text{Na}^+$ heads interact with water."),
        ("What gas is evolved with brisk effervescence when ethanoic acid reacts with $\\text{NaHCO}_3$, and how is it confirmed?",
         "$\\text{CO}_2$, which turns clear lime water milky", ["$\\text{H}_2$, which burns with a loud pop sound", "$\\text{O}_2$, which rekindles a glowing wooden splinter", "$\\text{CH}_4$, which burns with a yellow sooty flame"], 1,
         "$\\text{CH}_3\\text{COOH} + \\text{NaHCO}_3 \\to \\text{CH}_3\\text{COONa} + \\text{H}_2\\text{O} + \\text{CO}_2 \\uparrow$."),
        ("Why does carbon form strong covalent bonds with itself (catenation) and other elements rather than $\\text{C}^{4+}$ or $\\text{C}^{4-}$ ions?",
         "Small atomic size lets the nucleus hold shared electrons strongly; gaining/losing 4 electrons is energetically prohibitive", ["Carbon has $8$ valence electrons already and zero electronegativity", "Carbon has a huge atomic radius that repels ionic lattices immediately", "Carbon atoms share protons rather than electrons in covalent bonds"], 2,
         "Removing 4 electrons or forcing 6 protons to hold 10 electrons takes too much energy; carbon shares 4 valence electrons instead."),
        ("Which allotrope of carbon conducts electricity despite being a non-metal, and why?",
         "Graphite, because each carbon bonds to only 3 others in hexagonal sheets leaving one delocalised free electron", ["Diamond, because its rigid 3D tetrahedral network conducts heat and electricity equally", "Buckminsterfullerene, because its football cage melts at room temperature", "Charcoal, because it contains dissolved $\\text{NaCl}$ crystals"], 2,
         "In graphite's layered hexagonal sheets, the 4th valence electron per carbon is free to move and conduct current."),
    ]
    for item in ch4_static:
        add(4, *item)

    # --- Ch 5: Life Processes ---
    ch5_static = [
        ("How do desert plants like cacti perform photosynthesis when their stomata stay closed during the hot day to conserve water?",
         "They absorb $\\text{CO}_2$ at night, store it as an intermediate acid, and reduce it using daytime sunlight", ["They absorb $\\text{CO}_2$ directly through thick cuticular roots instead of stomata", "They generate ATP only from soil minerals without chlorophyll", "They split water molecules using moonlight inside vacuoles"], 2,
         "NCERT Ch 5: Desert plants take up $\\text{CO}_2$ at night and convert the intermediate using energy absorbed by chlorophyll during the day."),
        ("Follow the three pathways of pyruvate ($3$-carbon molecule) breakdown in respiration. Which matches yeast fermentation vs human muscle cramp?",
         "Yeast: ethanol + $\\text{CO}_2$ + 2 ATP (anaerobic); Muscle lack of $\\text{O}_2$: lactic acid + energy", ["Yeast: lactic acid + $\\text{H}_2\\text{O}$; Muscle lack of $\\text{O}_2$: ethanol + $\\text{CO}_2$", "Yeast: $\\text{CO}_2$ + $\\text{H}_2\\text{O}$ (38 ATP); Muscle: glucose + $\\text{O}_2$", "Both yeast and stressed human muscle produce methanol and pure oxygen"], 2,
         "Pyruvate converts in yeast cytoplasm (no $\\text{O}_2$) to ethanol + $\\text{CO}_2$, in hypoxic muscle to 3-C lactic acid, and in mitochondria ($\\text{O}_2$) to $\\text{CO}_2 + \\text{H}_2\\text{O}$."),
        ("Which blood vessel carries deoxygenated blood from the right ventricle to the lungs, and why do ventricles have thicker muscular walls than atria?",
         "Pulmonary artery; ventricles pump blood at high pressure to lungs and distant body organs", ["Pulmonary vein; ventricles merely store incoming venous blood briefly", "Aorta; ventricles absorb oxygen directly through capillary valves", "Vena cava; ventricles pump blood only to the nearby oesophagus"], 2,
         "Pulmonary artery carries deoxygenated blood to lungs; thick ventricular myocardium generates high systolic pressure."),
        ("Match the human digestive enzyme with its substrate, gland, and active medium: Pepsin, Trypsin, and Lipase.",
         "Pepsin digests protein in acidic stomach; Trypsin digests protein in alkaline duodenum; Lipase digests emulsified fats", ["Pepsin digests starch in alkaline mouth; Lipase breaks down cellulose in large intestine", "Trypsin digests lipids in acidic stomach; Bile contains hydrochloric lipase", "Pepsin and salivary amylase both require concentrated bile salts to work"], 2,
         "Stomach HCl activates pepsin for proteins; bile alkalinises chyme and emulsifies fats so pancreatic trypsin and lipase act."),
        ("What is the structural and functional unit of the human kidney, and which substances are selectively reabsorbed along its coiled tubule?",
         "Nephron; glucose, amino acids, salts, and a major fraction of water", ["Alveolus; urea, haemoglobin, and red blood cells", "Nephron; urea and creatinine are concentrated back into blood", "Glomerulus; platelets and plasma proteins are excreted directly into bladder"], 1,
         "Nephrons filter blood at Bowman's capsule and selectively reabsorb useful glucose, amino acids, salts, and water."),
        ("How does transport of water in xylem differ from translocation of sugars in phloem?",
         "Xylem relies on root pressure and physical transpiration pull; phloem requires ATP energy to create osmotic loading pressure", ["Xylem uses ATP to pump water downward only; phloem transports water upward from soil", "Both xylem and phloem consist solely of dead lignified tracheids", "Phloem transports mineral salts exclusively via capillary evaporation"], 2,
         "Transpiration creates suction in dead xylem vessels/tracheids; companion cells load sucrose into live sieve tubes using ATP."),
        ("Why do aquatic organisms like fishes breathe much faster than terrestrial animals?",
         "Amount of dissolved oxygen in water is much lower than the oxygen concentration in air", ["Water molecules block gill lamellae unless pumped at $100\\text{ Hz}$", "Fishes lack haemoglobin and must excrete nitrogen through operculum continuously", "Carbon dioxide cannot diffuse out of gills during slow breathing"], 1,
         "Low $\\text{O}_2$ solubility in water forces fishes to pass water rapidly across vascular gill filaments."),
        ("Which sequence correctly traces blood flow in human double circulation starting from body tissues?",
         "Vena cava $\\to$ Right atrium $\\to$ Right ventricle $\\to$ Pulmonary artery $\\to$ Lungs $\\to$ Pulmonary vein $\\to$ Left atrium $\\to$ Left ventricle $\\to$ Aorta", ["Aorta $\\to$ Left atrium $\\to$ Right ventricle $\\to$ Vena cava $\\to$ Lungs $\\to$ Pulmonary artery", "Vena cava $\\to$ Left atrium $\\to$ Left ventricle $\\to$ Pulmonary vein $\\to$ Lungs $\\to$ Right atrium", "Pulmonary vein $\\to$ Right atrium $\\to$ Left ventricle $\\to$ Vena cava $\\to$ Aorta"], 2,
         "Deoxygenated blood returns via vena cava to right heart -> lungs -> oxygenated blood returns via pulmonary veins to left heart -> aorta."),
        ("Why is the small intestine significantly longer in herbivores (like cows) than in carnivores (like tigers)?",
         "Herbivores eat cellulose-rich plant food that takes longer to digest", ["Carnivores lack pancreatic enzymes so short intestines conserve energy", "Herbivores absorb nitrogen gas directly through intestinal villi", "Meat digests slower than cellulose and needs more villi"], 1,
         "Plant cell walls contain cellulose, requiring longer transit and symbiotic digestion."),
        ("What prevents backflow of blood inside the heart and prevents collapse of the human trachea during breathing?",
         "Heart valves prevent backflow; C-shaped cartilaginous rings support the trachea", ["Tendons close the aorta; muscular sphincter closes lungs permanently", "Sphincter muscles in veins; bony ribs inside the trachea lumen", "Pericardial fluid; vocal cords"], 1,
         "Atrioventricular and semilunar valves ensure unidirectional blood flow; rings of cartilage prevent tracheal collapse when air pressure drops."),
        ("During daytime stomata opening, what drives guard cells to swell and curve outward?",
         "Water enters guard cells osmotically, making them turgid", ["Glucose crystallises inside the stomatal pore pushing walls apart", "Chloroplasts shrink guard cells by pumping potassium ions outward", "Xylem vessels inject air bubbles into the epidermis"], 1,
         "Endosmosis makes guard cells turgid so the thin outer wall bulges outward, opening the stomatal pore."),
    ]
    for item in ch5_static:
        add(5, *item)

    # --- Ch 6: Control and Coordination ---
    ch6_static = [
        ("How is an electrical impulse converted and transmitted across the synaptic gap between two neurons?",
         "Axon terminals release chemical neurotransmitters that diffuse across the synapse and trigger a fresh electrical impulse in the next dendrite", ["Myelin sheath sparks directly across empty space without chemicals", "Dendrites release electrical protons back into the cell body", "Blood plasma conducts the nerve current around the axon terminal"], 2,
         "At the synapse, the electrical signal triggers neurotransmitter release into the cleft, binding receptors on the next neuron's dendrite."),
        ("Which part of the human brain maintains posture and balance during walking or riding a bicycle, and which controls involuntary vomiting and blood pressure?",
         "Cerebellum (posture/balance) and Medulla oblongata (involuntary vital reflexes)", ["Cerebrum (posture/balance) and Olfactory lobe (blood pressure)", "Pons (voluntary speech) and Pituitary (posture/balance)", "Spinal cord (posture) and Cerebellum (swallowing only)"], 1,
         "Cerebellum coordinates precise voluntary movement and balance; medulla (hindbrain) regulates involuntary BP, salivation, and vomiting."),
        ("A potted plant kept near a window bends toward sunlight. Explain the hormonal mechanism behind positive phototropism.",
         "Auxin diffuses toward the shaded side of the shoot tip, stimulating cells there to elongate faster", ["Auxin accumulates on the illuminated side and stops growth completely", "Abscisic acid pulls the stem mechanically toward blue wavelengths", "Cytokinin evaporates from the sunny side causing cells to shrink"], 2,
         "Auxin synthesised at shoot tip migrates to the shady side, promoting uneven cell elongation that bends the shoot toward light."),
        ("Why are reflex arcs evolved to connect sensory neurons to motor neurons inside the spinal cord rather than waiting for conscious thought in the brain?",
         "To enable rapid protective responses before tissue damage occurs, while still sending information onward to the brain", ["Because spinal cord neurons lack synapses and transmit chemically faster than light", "Because the brain cannot receive sensory impulses from skin pain receptors", "To prevent muscles from tiring by bypassing ATP consumption"], 2,
         "Spinal reflex arcs minimise path delay during emergencies (like touching a hot plate), with thinking input relayed simultaneously to the brain."),
        ("What feedback mechanism regulates blood sugar levels after a heavy carbohydrate meal?",
         "Elevated blood glucose triggers pancreatic cells to secrete more insulin, promoting cellular glucose uptake until levels normalise", ["Low blood glucose increases thyroxine secretion to digest starch", "Pituitary gland secretes adrenaline to raise blood glucose further", "Insulin breaks down muscle protein directly into glycogen inside the stomach"], 2,
         "Negative feedback: high blood sugar -> increased insulin -> lower sugar -> reduced insulin secretion."),
        ("Match the plant hormone to its primary role: Gibberellins, Cytokinins, and Abscisic acid.",
         "Gibberellins: stem growth; Cytokinins: rapid cell division in fruits/seeds; Abscisic acid: growth inhibition and leaf wilting", ["Gibberellins: leaf fall; Abscisic acid: stem elongation; Cytokinins: phototropism", "Auxin: dormancy; Cytokinins: wilting; Gibberellins: root gravitropism only", "Abscisic acid: cell division; Gibberellins: stomatal opening; Cytokinins: wilting"], 2,
         "Auxin, gibberellins, and cytokinins promote growth; abscisic acid (ABA) acts as a stress/growth inhibitor."),
        ("Why is iodised salt recommended in the diet, and what deficiency disease does lack of iodine cause?",
         "Iodine is needed by the thyroid gland to make thyroxine hormone; deficiency causes goitre", ["Iodine is needed by the pancreas to make insulin; deficiency causes dwarfism", "Iodine strengthens bone calcium directly; deficiency causes rickets", "Iodine activates adrenaline; deficiency causes night blindness"], 1,
         "Thyroxine regulates carbohydrate, protein, and fat metabolism; insufficient iodine enlarges the thyroid gland (goitre)."),
        ("Which endocrine gland is called the 'master gland' for secreting growth hormone and regulating other endocrine glands, and where is it located?",
         "Pituitary gland, located just below the brain (hypothalamus)", ["Adrenal gland, located atop the kidneys", "Thyroid gland, located in the neck", "Parathyroid gland, located inside the thymus"], 1,
         "Hypothalamus/pituitary axis secretes growth hormone (whose deficiency leads to dwarfism, excess to gigantism) and trophic hormones."),
        ("How do leaves of *Mimosa pudica* (touch-me-not) fold rapidly upon touching without using muscle tissue?",
         "Plant cells rapidly change shape by pumping water in or out, altering cellular turgor pressure", ["Auxin instantly digests cellulose cell walls at the leaf base", "Electrical sparks contract actin-myosin muscle fibers inside petioles", "Stomata explode to release nitrogen gas bubbles"], 2,
         "Nastic movement occurs via electrical-chemical signalling that drives rapid water efflux from pulvinus cells, reducing turgor."),
        ("Hydrotropism vs Chemotropism: Which of the following is a classic NCERT example of chemotropism?",
         "Growth of the pollen tube toward the ovule guided by chemical secretions", ["Downward bending of primary roots toward moisture in soil", "Coiling of pea tendrils around a bamboo support", "Opening of sunflower petals at sunrise"], 2,
         "Pollen tubes grow toward the ovary/ovule along a chemical gradient (chemotropism); tendrils show thigmotropism."),
    ]
    for item in ch6_static:
        add(6, *item)

    # --- Ch 7: How do Organisms Reproduce? ---
    ch7_static = [
        ("Match the asexual reproduction mode to the correct organism: (1) Multiple fission, (2) Longitudinal binary fission, (3) Fragmentation, (4) Spore formation.",
         "(1) *Plasmodium*, (2) *Leishmania*, (3) *Spirogyra*, (4) *Rhizopus*", ["(1) *Hydra*, (2) *Amoeba*, (3) *Rhizopus*, (4) *Planaria*", "(1) *Spirogyra*, (2) *Plasmodium*, (3) *Bryophyllum*, (4) *Amoeba*", "(1) *Yeast*, (2) *Rhizopus*, (3) *Leishmania*, (4) *Plasmodium*"], 2,
         "*Plasmodium* (malarial parasite) undergoes multiple fission, *Leishmania* divides along a fixed whip-like plane, *Spirogyra* fragments, and *Rhizopus* bread mould forms spores in sporangia."),
        ("Why is *Planaria* regeneration NOT strictly identical to normal reproduction?",
         "Many organisms do not normally get cut into pieces to reproduce, though specialised regenerative cells proliferate to form lost parts", ["*Planaria* regeneration produces haploid gametes instead of adult worms", "Only plants show regeneration whereas flatworms reproduce solely by budding", "Regenerated *Planaria* lack DNA inside newly formed cells"], 2,
         "Regeneration depends on being cut/injured and uses specialised cells forming a cell mass that differentiates into tissues."),
        ("Why does variation introduced during DNA copying become essential for long-term species survival even though individual organisms might be harmed?",
         "If an environmental niche shifts drastically (temperature, water, disease), pre-existing variants may survive and keep the species alive", ["Variations ensure every offspring is genetically identical clones of one parent", "Inaccurate DNA copying increases chromosome number every generation without limit", "Variations stop natural selection from occurring in ecosystems"], 2,
         "NCERT Ch 7: DNA copying has biochemical inaccuracies; a few variants in a population tolerate sudden ecological shifts."),
        ("If a flowering plant has $2n = 24$ chromosomes in its leaf cells, how many chromosomes are present in its pollen grain male gamete, egg cell, and fertilised zygote?",
         "$12$ in pollen male gamete, $12$ in egg cell, and $24$ in zygote", ["$24$ in pollen male gamete, $24$ in egg cell, and $48$ in zygote", "$6$ in pollen male gamete, $12$ in egg cell, and $18$ in zygote", "$24$ in pollen male gamete, $12$ in egg cell, and $36$ in zygote"], 2,
         "Meiosis halves chromosome count to $n=12$ in gametes so fusion restores the species $2n=24$ count in the zygote."),
        ("After successful fertilisation in an angiosperm flower, what do the ovule, ovary, and fertilised zygote develop into?",
         "Ovule $\\to$ seed; Ovary $\\to$ fruit; Zygote $\\to$ embryo (plumule = future shoot, radicle = future root)", ["Ovary $\\to$ seed; Ovule $\\to$ petal; Endosperm $\\to$ stamen", "Ovule $\\to$ fruit; Stigma $\\to$ radicle; Anther $\\to$ cotyledon", "Sepal $\\to$ seed coat; Style $\\to$ embryo; Ovary $\\to$ pollen grain"], 1,
         "Post-fertilisation, the ovule forms a tough seed coat and seed while the ovary ripens into a fruit."),
        ("What is the specific role of the placenta in human embryonic development?",
         "Disc-shaped tissue embedded in uterine wall providing nutrients and $\\text{O}_2$ from mother's blood to embryo while removing wastes", ["Hormone-free bone wall storing amniotic milk for postnatal feeding", "Tube connecting ovaries directly to fallopian cilia for fertilisation", "Site where sperm matures before reaching the epididymis"], 1,
         "Placental villi maximise surface area for glucose, oxygen, and waste exchange between maternal blood spaces and fetal blood."),
        ("Why are testes located outside the abdominal cavity inside the scrotum?",
         "Sperm formation requires a temperature $1$–$3^\\circ\\text{C}$ lower than normal internal body temperature", ["To allow direct exposure to UV sunlight during mitosis", "Because the prostate gland occupies the lower abdominal cavity completely", "To reduce gravitational pull on testosterone molecules"], 1,
         "Spermatogenesis works optimally slightly below $37^\\circ\\text{C}$; the scrotum provides cooler thermal regulation."),
        ("Which contraceptive method also protects against sexually transmitted bacterial/viral infections (STDs) like syphilis, gonorrhoea, and HIV-AIDS?",
         "Barrier methods such as condoms", ["Copper-T intra-uterine device (IUCD)", "Oral hormonal pills", "Surgical tubectomy or vasectomy"], 1,
         "Mechanical barriers (condoms) prevent direct mucosal fluid contact, uniquely lowering STD transmission alongside pregnancy prevention."),
        ("Compare self-pollination and cross-pollination in plants bearing unisexual flowers like papaya and watermelon.",
         "Unisexual flowers cannot undergo autogamy within one flower and rely on cross-pollination agents (wind, water, insects)", ["All unisexual flowers self-pollinate inside closed petals without agents", "Hibiscus and mustard have only male flowers and require wind pollination", "Cross-pollination decreases genetic variation compared to vegetative propagation"], 2,
         "Papaya and watermelon have separate male and female flowers; stamens transfer pollen via external agents to stigmas."),
        ("How do oral contraceptive pills prevent pregnancy, and what are surgical methods for males vs females?",
         "Pills alter hormonal balance to prevent egg release; Vasectomy blocks vas deferens, Tubectomy blocks fallopian tubes", ["Pills kill sperm inside bladder; Vasectomy removes kidneys, Tubectomy removes uterus", "Pills thicken uterine lining for implantation; Copper-T releases testosterone", "Pills destroy zygote DNA; Tubectomy blocks urethra"], 2,
         "Hormonal pills suppress ovulation; surgical ligation cuts/blocks gamete transport ducts safely."),
    ]
    for item in ch7_static:
        add(7, *item)

    # --- Ch 8: Heredity (with real Genetics numerical problems!) ---
    for total, mult in [(800, 200), (400, 100), (1200, 300), (1600, 400)]:
        add(8,
            f"In Mendel's monohybrid cross between pure tall ($TT$) and pure dwarf ($tt$) pea plants, $F_1$ plants are self-pollinated to raise {total} $F_2$ progeny. How many $F_2$ plants are expected to be tall ($TT$ + $Tt$), heterozygous tall ($Tt$), and pure dwarf ($tt$)?",
            f"{3*mult} tall, {2*mult} heterozygous tall ($Tt$), and {mult} dwarf ($tt$)",
            [f"{2*mult} tall, {mult} heterozygous tall ($Tt$), and {2*mult} dwarf ($tt$)",
             f"{total} tall, {2*mult} heterozygous tall ($Tt$), and 0 dwarf ($tt$)",
             f"{3*mult} tall, {mult} heterozygous tall ($Tt$), and {mult} dwarf ($tt$)"],
            2,
            f"Genotypic ratio in $F_2$ is $1\\,TT : 2\\,Tt : 1\\,tt$. Out of {total}, $TT={mult}$, $Tt={2*mult}$ (total tall $= {3*mult}$), and $tt={mult}$.")

    for total, unit in [(1600, 100), (3200, 200), (640, 40), (800, 50)]:
        add(8,
            f"Mendel crossed pure round-yellow ($RRYY$) and wrinkled-green ($rryy$) pea plants and selfed $F_1$ to get {total} $F_2$ seeds. How many seeds will show recombinant phenotypes (round-green + wrinkled-yellow)?",
            f"{6*unit} recombinant seeds ({3*unit} round-green + {3*unit} wrinkled-yellow)",
            [f"{9*unit} recombinant seeds",
             f"{10*unit} recombinant seeds ({9*unit} round-yellow + {unit} wrinkled-green)",
             f"{2*unit} recombinant seeds ({unit} round-green + {unit} wrinkled-yellow)"],
            3,
            f"Dihybrid $F_2$ ratio is $9:3:3:1$ ($16$ parts). The new combinations are $3+3=6$ parts out of $16$: $\\frac{{6}}{{16}}\\times {total} = {6*unit}$ seeds.")

    ch8_static = [
        ("A man with blood group A (genotype $I^A i$) marries a woman with blood group O ($ii$). Their first child has blood group O. What does this tell about dominance?",
         "Neither observation disproves dominance because $I^A$ is dominant over $i$ and the child inherited $i$ from both parents ($ii$)", ["Blood group O is dominant over blood group A in males", "Human ABO blood groups follow blending inheritance without discrete genes", "Only mothers pass blood group alleles to daughters"], 3,
         "In $I^A i \\times ii$, 50% offspring receive $I^A i$ (Group A) and 50% receive $ii$ (Group O)."),
        ("A couple already has three daughters. What is the percentage probability that their fourth child will be a boy, and which parent determines biological sex?",
         "50% probability; the father (sperm carries either $X$ or $Y$)", ["75% probability; the mother (ovum carries $X$ or $Y$)", "25% probability because three previous $X$ eggs reduce $Y$ probability", "100% probability due to environmental egg incubation temperature"], 1,
         "Human females are $XX$ (all ova carry $X$) and males are $XY$ (50% sperm carry $X$, 50% $Y$); every conception is independent with 50% chance."),
        ("Why did Mendel choose *Pisum sativum* (garden pea) for inheritance experiments, and why were no medium-height plants seen in $F_1$ of $TT \\times tt$?",
         "Peas have contrasting visible traits, short life cycle, and self/cross pollination; $T$ is completely dominant over $t$ in $Tt$", ["Peas reproduce only asexually so $Tt$ duplicates tall mothers identically", "Tall and dwarf genes blend into medium plants only in $F_2$", "Environmental soil pH suppresses $T$ expression in $F_1$"], 1,
         "In $F_1$ ($Tt$), a single copy of dominant allele $T$ makes enough functional plant hormone for full tallness."),
        ("How do reptiles like turtles and crocodiles differ from humans in sex determination?",
         "In some reptiles, the incubation temperature of fertilised eggs determines whether offspring develop as male or female", ["Reptiles carry $XX/XY$ chromosomes exactly like humans while snakes use soil moisture", "Reptiles lack DNA chromosomes and switch sex randomly in adulthood", "Female reptiles carry $XY$ and determine sex via egg shell thickness"], 2,
         "NCERT Ch 8 contrasts genetic sex determination (humans: $XX/XY$) with environmental cues like incubation temperature in certain reptiles."),
        ("Do acquired traits like learning swimming or reduced body weight from starvation get passed to offspring through gametes? Why?",
         "No; changes in non-reproductive somatic tissues do not alter the DNA of germ cells", ["Yes; muscles send protein copies directly into sperm DNA every night", "Yes; Lamarckian use and disuse rewrites germ cell chromosomes immediately", "Only if the trait occurs before puberty can it alter sperm genes"], 1,
         "Only DNA variations present in reproductive (germ) cells are inherited; somatic experiences do not modify germ DNA."),
        ("When a tall pea plant ($TT$) is crossed with a dwarf plant ($tt$), why do traits like seed shape and plant height assort independently in $F_2$?",
         "Each characteristic is inherited on independent chromosomes/genes whose segregation does not depend on the other", ["Because $R$ and $T$ alleles permanently fuse together inside pollen nuclei", "Because recessive traits vanish in $F_1$ and reappear only via mutation", "Because tall plants can never produce wrinkled green seeds"], 2,
         "Independent assortment produces $9:3:3:1$ ratios showing height/colour/shape genes segregate independently."),
        ("How do proteins control visible characteristics such as tallness in pea plants?",
         "A DNA gene segment codes for an enzyme; efficient enzyme produces abundant growth hormone, yielding a tall stem", ["Genes turn directly into cellulose cell walls without protein synthesis", "Chromosomes absorb hormones from soil water and stretch the stem physically", "Recessive genes destroy enzymes in dominant plants"], 2,
         "Gene $\\to$ enzyme protein $\\to$ efficient biochemical reaction $\\to$ higher plant hormone level $\\to$ tall phenotype."),
    ]
    for item in ch8_static:
        add(8, *item)

    # --- Ch 9: Light - Reflection and Refraction (NUMERICAL POWERHOUSE!) ---
    # 1) Concave mirror numericals: 1/v + 1/u = 1/f
    for f_mag, u_mag in [(15, 30), (15, 25), (12, 18), (10, 15), (20, 30), (20, 60)]:
        f = -float(f_mag)
        u = -float(u_mag)
        v = 1.0 / (1.0 / f - 1.0 / u)
        m = -v / u
        wrong_lens = 1.0 / (1.0 / f + 1.0 / u)
        wrong_sign = abs(v)
        wrong_sum = f - u
        ans, dist = _unique_num_distractors(v, [wrong_sign, wrong_lens, wrong_sum], "cm")
        add(9,
            f"An object is placed {u_mag} cm in front of a concave mirror of focal length {f_mag} cm. Find the image position $v$ (with Cartesian sign).",
            ans, dist, 2,
            f"Using mirror formula $\\frac{{1}}{{v}} + \\frac{{1}}{{u}} = \\frac{{1}}{{f}}$ with $f = -{f_mag}\\text{{ cm}}$ and $u = -{u_mag}\\text{{ cm}}$: $\\frac{{1}}{{v}} = \\frac{{1}}{{-{f_mag}}} - \\frac{{1}}{{-{u_mag}}} \\Rightarrow v = {_fmt_num(v)}\\text{{ cm}}$ (real image, $m = {_fmt_num(m)}$).")

    # 2) Convex mirror numericals: f > 0, u < 0
    for f_mag, u_mag in [(15, 10), (20, 30), (12, 24), (15, 30)]:
        f = float(f_mag)
        u = -float(u_mag)
        v = 1.0 / (1.0 / f - 1.0 / u)
        wrong_conc = 1.0 / (-1.0 / f - 1.0 / u)
        wrong_neg = -v
        wrong_lens = 1.0 / (1.0 / f + 1.0 / u)
        ans, dist = _unique_num_distractors(v, [wrong_neg, wrong_conc, wrong_lens], "cm")
        add(9,
            f"A convex rear-view mirror has focal length {f_mag} cm (radius of curvature {2*f_mag} cm). A bus is at {u_mag} cm in front of it. Find the image position $v$.",
            ans, dist, 2,
            f"For a convex mirror $f = +{f_mag}\\text{{ cm}}$ and $u = -{u_mag}\\text{{ cm}}$. Mirror formula $\\frac{{1}}{{v}} = \\frac{{1}}{{{f_mag}}} + \\frac{{1}}{{{u_mag}}} \\Rightarrow v = +{_fmt_num(v)}\\text{{ cm}}$ (virtual, erect, behind mirror).")

    # 3) Convex lens numericals: 1/v - 1/u = 1/f
    for f_mag, u_mag in [(10, 15), (12, 18), (15, 30), (20, 30), (10, 20), (15, 25)]:
        f = float(f_mag)
        u = -float(u_mag)
        v = 1.0 / (1.0 / f + 1.0 / u)
        wrong_mir = 1.0 / (1.0 / f - 1.0 / u)
        wrong_neg = -v
        wrong_div = 1.0 / (-1.0 / f + 1.0 / u)
        ans, dist = _unique_num_distractors(v, [wrong_mir, wrong_neg, wrong_div], "cm")
        add(9,
            f"An object is kept {u_mag} cm in front of a convex lens of focal length {f_mag} cm. At what distance $v$ is the real image formed?",
            ans, dist, 2,
            f"Using lens formula $\\frac{{1}}{{v}} - \\frac{{1}}{{u}} = \\frac{{1}}{{f}}$ with $f = +{f_mag}\\text{{ cm}}$, $u = -{u_mag}\\text{{ cm}}$: $\\frac{{1}}{{v}} = \\frac{{1}}{{{f_mag}}} - \\frac{{1}}{{{u_mag}}} \\Rightarrow v = +{_fmt_num(v)}\\text{{ cm}}$.")

    # 4) Concave lens numericals: f < 0, u < 0
    for f_mag, u_mag in [(15, 30), (20, 60), (10, 15)]:
        f = -float(f_mag)
        u = -float(u_mag)
        v = 1.0 / (1.0 / f + 1.0 / u)
        wrong_pos = abs(v)
        wrong_mir = 1.0 / (1.0 / f - 1.0 / u)
        wrong_conv = 1.0 / (1.0 / f_mag + 1.0 / u)
        ans, dist = _unique_num_distractors(v, [wrong_pos, wrong_mir, wrong_conv], "cm")
        add(9,
            f"A concave lens of focal length {f_mag} cm forms an image of an object placed {u_mag} cm from its optical centre. Find image distance $v$.",
            ans, dist, 3,
            f"For a concave lens $f = -{f_mag}\\text{{ cm}}, u = -{u_mag}\\text{{ cm}}$: $\\frac{{1}}{{v}} = \\frac{{1}}{{f}} + \\frac{{1}}{{u}} = -\\frac{{1}}{{{f_mag}}} - \\frac{{1}}{{{u_mag}}} \\Rightarrow v = {_fmt_num(v)}\\text{{ cm}}$.")

    # 5) Power of lens & combinations
    for f_cm, sign in [(50, 1), (25, 1), (40, -1), (20, -1)]:
        p_val = 100.0 / (sign * f_cm)
        kind_s = "convex (converging)" if sign > 0 else "concave (diverging)"
        ans, dist = _unique_num_distractors(p_val, [-p_val, p_val / 100.0, 2.0 * p_val], "D")
        add(9,
            f"Find the power $P$ of a {kind_s} lens of focal length {f_cm} cm.",
            ans, dist, 1,
            f"$f = {_fmt_num(sign * f_cm / 100.0)}\\text{{ m}}$, so $P = \\frac{{1}}{{f(\\text{{m}})}} = \\frac{{100}}{{{sign * f_cm}}} = {_fmt_num(p_val)}\\text{{ D}}$.")

    # 6) Refractive index & speed of light
    for medium, n_val in [("glass", 1.5), ("water", 1.33), ("diamond", 2.42)]:
        v_speed = 3.0 / n_val
        ans_s = f"{_fmt_num(v_speed)} x 10^8 m/s"
        d1 = f"{_fmt_num(3.0 * n_val)} x 10^8 m/s"
        d2 = f"{_fmt_num(n_val / 3.0)} x 10^8 m/s"
        d3 = f"{_fmt_num(3.0 / (n_val + 0.5))} x 10^8 m/s"
        add(9,
            f"The refractive index of {medium} is ${n_val}$ and the speed of light in vacuum is $3 \\times 10^8\\text{{ m/s}}$. Calculate the speed of light in {medium}.",
            ans_s, [d1, d2, d3], 1,
            f"Using $n = \\frac{{c}}{{v}}$, $v = \\frac{{3 \\times 10^8}}{{{n_val}}} = {_fmt_num(v_speed)} \\times 10^8\\text{{ m/s}}$.")

    # 7) Magnification + Radius of curvature
    add(9, "A spherical mirror produces a magnification of $-3$ for an object placed at $10\\text{ cm}$ in front of it. Find the image position $v$ and mirror type.",
        "$-30\\text{ cm}$; concave mirror (real inverted image)",
        ["$+30\\text{ cm}$; convex mirror (virtual erect image)", "$-3.33\\text{ cm}$; concave mirror", "$+3.33\\text{ cm}$; concave mirror"], 3,
        "Using $m = -\\frac{v}{u} \\Rightarrow -3 = -\\frac{v}{-10} \\Rightarrow v = -30\\text{ cm}$. Only a concave mirror forms a magnified real ($m<0$) image.")
    add(9, "If a concave mirror forms a real, inverted image of the exact same size as the object at $40\\text{ cm}$ in front of the pole, what is its focal length and power?",
        "$f = -20\\text{ cm}$ (object at $C = 2f$)",
        ["$f = -40\\text{ cm}$", "$f = -10\\text{ cm}$", "$f = +20\\text{ cm}$"], 2,
        "Same-sized real inverted image forms at the centre of curvature $C$, so $R = 40\\text{ cm}$ and $f = -R/2 = -20\\text{ cm}$.")
    add(9, "Two thin lenses of power $+3.5\\text{ D}$ and $-1.5\\text{ D}$ are kept in contact. Find the net power and focal length of the combination.",
        "$P = +2.0\\text{ D}$, $f = +0.5\\text{ m}$ ($+50\\text{ cm}$)",
        ["$P = +5.0\\text{ D}$, $f = +20\\text{ cm}$", "$P = +2.0\\text{ D}$, $f = -50\\text{ cm}$", "$P = -2.0\\text{ D}$, $f = -50\\text{ cm}$"], 3,
        "$P_{\\text{net}} = P_1 + P_2 = +3.5 + (-1.5) = +2.0\\text{ D}$, giving $f = 1/2.0 = +0.5\\text{ m} = +50\\text{ cm}$.")

    # --- Ch 10: Human Eye and Colourful World (NUMERICALS!) ---
    for far_cm in [80, 100, 125, 200, 250]:
        f_m = -far_cm / 100.0
        p_val = 1.0 / f_m
        ans, dist = _unique_num_distractors(p_val, [-p_val, p_val * 2, p_val / 2], "D")
        add(10,
            f"A myopic person has a far point of {far_cm} cm in front of the eye. What is the power of the corrective lens required to see distant objects clearly?",
            ans, dist, 2,
            f"To image $\\infty$ at $v = -{far_cm}\\text{{ cm}}$, $f = v = {_fmt_num(f_m)}\\text{{ m}}$. Power $P = \\frac{{1}}{{{_fmt_num(f_m)}}} = {_fmt_num(p_val)}\\text{{ D}}$ (concave lens).")

    for near_cm in [50, 75, 100]:
        # 1/f = 1/(-near) - 1/(-25)
        inv_f_cm = (-1.0 / near_cm) + (1.0 / 25.0)
        f_m = (1.0 / inv_f_cm) / 100.0
        p_val = 1.0 / f_m
        ans, dist = _unique_num_distractors(p_val, [-p_val, 100.0 / near_cm, 100.0 / 25.0], "D")
        add(10,
            f"A hypermetropic eye has a near point at {near_cm} cm. What lens power is required to read a book held at the normal $25\\text{{ cm}}$ near point?",
            ans, dist, 3,
            f"With $u = -25\\text{{ cm}}$ and $v = -{near_cm}\\text{{ cm}}$, $\\frac{{1}}{{f}} = \\frac{{1}}{{v}} - \\frac{{1}}{{u}} = -\\frac{{1}}{{{near_cm}}} + \\frac{{1}}{{25}} \\Rightarrow P = +{_fmt_num(p_val)}\\text{{ D}}$ (convex lens).")

    ch10_static = [
        ("When a beam of white light passes through a triangular glass prism, which colour deviates the most and which deviates the least?",
         "Violet deviates the most; Red deviates the least",
         ["Red deviates the most; Violet deviates the least", "Yellow deviates the most; Blue deviates the least", "Green and Red deviate identically at the base"], 1,
         "Glass has a higher refractive index (slower wave speed) for shorter-wavelength violet light than for longer-wavelength red light."),
        ("Why do stars appear to twinkle in the night sky whereas planets do not twinkle noticeably?",
         "Stars behave as point sources whose fluctuating atmospheric refraction shifts brightness; planets act as extended collections of many point sources whose variations average to zero",
         ["Stars burn hydrogen irregularly whereas planets reflect constant laser sunlight", "Planetary magnetic fields straighten incoming light rays cleanly", "Starlight is absorbed completely by ozone before reaching the retina"], 2,
         "Averaging over many point-sized sub-sources across a planet's apparent disc cancels scintillation."),
        ("By how many minutes does atmospheric refraction lengthen the visible day (advanced sunrise + delayed sunset combined)?",
         "About $4$ minutes ($2$ min earlier sunrise and $2$ min later sunset)",
         ["About $2$ minutes total", "About $8$ minutes total", "About $30$ seconds total"], 1,
         "Bending of sunlight through denser lower air lets the sun appear just above the horizon ~2 min early at sunrise and ~2 min late at sunset."),
        ("Why does the clear sky appear blue from Earth, yet pitch black to an astronaut in space?",
         "Fine atmospheric molecules scatter shorter blue wavelengths strongly via Rayleigh scattering; space has no atmosphere to scatter sunlight",
         ["Oxygen gas itself glows fluorescent blue when heated above $20^\\circ\\text{C}$", "Ocean water reflects blue light into clouds", "Astronaut helmets filter out all blue and violet photons"], 1,
         "Without air molecules in space, light travels straight without scattering into the astronaut's eyes."),
        ("Why are danger signal lights painted red across highways and railways?",
         "Red has the longest visible wavelength, so it is scattered least by fog or smoke and remains visible farthest",
         ["Red has the shortest wavelength so it refracts around curves cleanly", "Human pupil dilates widest for red colour in daylight", "Red travels faster than blue in empty air"], 1,
         "Scattering intensity $\\propto 1/\\lambda^4$; longer red wavelength penetrates mist with minimal scattering."),
        ("In the human eye, what controls the size of the pupil, where is the inverted real image formed, and what alters the eye lens's focal length?",
         "Iris controls pupil size; image forms on retina; ciliary muscles adjust lens curvature (accommodation)",
         ["Cornea controls pupil size; image forms on iris; retina adjusts focal length", "Optic nerve controls pupil; cornea bends focal length; sclera stores rods", "Vitreous humour adjusts pupil; blind spot focuses light"], 1,
         "Iris muscle regulates incoming light, ciliary muscles adjust crystalline lens thickness, and light-sensitive rods/cones sit on the retina."),
        ("Presbyopia occurs in old age because:",
         "Ciliary muscles weaken and the eye lens gradually loses flexibility, reducing accommodation power",
         ["The eyeball elongates excessively toward the optic nerve", "Dust particles block light permanently inside the vitreous fluid", "Retinal cones multiply too rapidly"], 1,
         "Loss of lens elasticity and ciliary strength degrades near-point focusing, often corrected using bifocal lenses."),
        ("Which natural optical phenomena combine in the atmosphere to produce a rainbow?",
         "Refraction, dispersion, and internal reflection of sunlight inside suspended water droplets",
         ["Diffraction, interference, and polarisation on ice crystals alone", "Only reflection off dry atmospheric dust particles", "Absorption and fluorescence by ozone molecules"], 1,
         "Sunlight enters droplets, disperses + refracts, reflects internally off the back droplet surface, and refracts again toward the observer."),
    ]
    for item in ch10_static:
        add(10, *item)

    # --- Ch 11: Electricity (NUMERICAL POWERHOUSE!) ---
    # 1) Q = I * t and electron count
    for cur, mins in [(0.5, 10), (0.4, 20), (1.5, 4), (0.25, 8)]:
        q = cur * mins * 60.0
        ans, dist = _unique_num_distractors(q, [cur * mins, q / 2.0, q * 2.0], "C", allow_negative=False)
        add(11,
            f"A steady electric current of {cur} A flows through a filament lamp for {mins} minutes. Calculate the total electric charge $Q$ that flows through the circuit.",
            ans, dist, 1,
            f"$t = {mins}\\times 60 = {mins*60}\\text{{ s}}$. Charge $Q = It = {cur}\\times {mins*60} = {_fmt_num(q)}\\text{{ C}}$.")

    # 2) Work done W = V * Q
    for volt, charge in [(12, 2), (24, 5), (6, 4), (12, 5)]:
        w = float(volt * charge)
        ans, dist = _unique_num_distractors(w, [volt / charge, volt + charge, w * 2], "J", allow_negative=False)
        add(11,
            f"How much work is done in moving a charge of {charge} C across two points having a potential difference of {volt} V?",
            ans, dist, 1,
            f"Work $W = VQ = {volt}\\text{{ V}} \\times {charge}\\text{{ C}} = {_fmt_num(w)}\\text{{ J}}$.")

    # 3) Parallel resistor equivalents + Ohm's law current
    for r1, r2, v_sup in [(6, 12, 12), (4, 12, 6), (10, 15, 12), (20, 30, 24), (8, 24, 12)]:
        r_eq = (r1 * r2) / (r1 + r2)
        i_tot = v_sup / r_eq
        ans, dist = _unique_num_distractors(r_eq, [float(r1 + r2), 1.0 / r_eq, (r1 + r2) / 2.0], "ohm", allow_negative=False)
        add(11,
            f"Two resistors of {r1} ohm and {r2} ohm are connected in parallel across a {v_sup} V battery. What is the equivalent resistance $R_p$ of the combination?",
            ans, dist, 2,
            f"$\\frac{{1}}{{R_p}} = \\frac{{1}}{{{r1}}} + \\frac{{1}}{{{r2}}} = \\frac{{{r1+r2}}}{{{r1*r2}}} \\Rightarrow R_p = {_fmt_num(r_eq)}\\text{{ ohm}}$ (drawing $I = {_fmt_num(i_tot)}\\text{{ A}}$).")

    # 4) Stretching wire volume-constant scaling R = rho L / A
    for r_orig, factor in [(4, 2), (5, 3), (6, 2), (8, 3)]:
        r_new = float(r_orig * factor * factor)
        ans, dist = _unique_num_distractors(r_new, [float(r_orig * factor), r_orig / float(factor), float(r_orig * factor**3)], "ohm", allow_negative=False)
        add(11,
            f"A cylindrical metallic wire of resistance {r_orig} ohm is stretched uniformly so its length becomes {factor} times its original length (keeping volume constant). What is its new resistance?",
            ans, dist, 3,
            f"At constant volume $A'L' = AL$, increasing length by ${factor}\\times$ shrinks cross-section $A$ to $A/{factor}$. Hence $R' = \\rho\\frac{{{factor}L}}{{A/{factor}}} = {factor**2}R = {_fmt_num(r_new)}\\text{{ ohm}}$.")

    # 5) Joule Heating H = I^2 R t
    for i_cur, r_res, t_sec in [(5, 20, 30), (2, 10, 60), (4, 15, 10), (3, 12, 20)]:
        h_val = float(i_cur * i_cur * r_res * t_sec)
        ans, dist = _unique_num_distractors(h_val, [float(i_cur * r_res * t_sec), h_val / 2.0, float(i_cur * r_res**2 * t_sec)], "J", allow_negative=False)
        add(11,
            f"An electric iron of resistance {r_res} ohm draws a steady current of {i_cur} A. Calculate the thermal energy $H$ produced in {t_sec} s.",
            ans, dist, 2,
            f"By Joule's law of heating, $H = I^2 R t = ({i_cur})^2 \\times {r_res} \\times {t_sec} = {_fmt_num(h_val)}\\text{{ J}}$.")

    # 6) Bulb power rating at reduced voltage P = V^2 / R
    for v_rated, p_rated, v_actual in [(220, 100, 110), (200, 100, 100), (220, 40, 110)]:
        r_bulb = (v_rated**2) / p_rated
        p_act = (v_actual**2) / r_bulb
        ans, dist = _unique_num_distractors(p_act, [p_rated / 2.0, float(p_rated), p_rated / 8.0], "W", allow_negative=False)
        add(11,
            f"An electric bulb is rated {v_rated} V and {p_rated} W. When it is operated on a {v_actual} V supply, how much power does it actually consume?",
            ans, dist, 3,
            f"Filament resistance $R = \\frac{{V^2}}{{P}} = \\frac{{{v_rated}^2}}{{{p_rated}}} = {_fmt_num(r_bulb)}\\text{{ ohm}}$. At {v_actual} V, $P' = \\frac{{{v_actual}^2}}{{R}} = {_fmt_num(p_act)}\\text{{ W}}$ (one-fourth power).")

    # 7) Commercial electricity bill in kWh
    for watts, hrs_day, days, rate in [(400, 8, 30, 5), (500, 6, 30, 6), (1000, 4, 30, 4)]:
        kwh = (watts * hrs_day * days) / 1000.0
        cost = kwh * rate
        ans, dist = _unique_num_distractors(cost, [cost / 10.0, kwh, cost * 2.0], "Rs", allow_negative=False)
        add(11,
            f"An electric refrigerator rated {watts} W operates {hrs_day} hours/day. Find the energy cost to operate it for {days} days at Rs {rate} per kWh.",
            ans, dist, 2,
            f"Energy $= \\frac{{{watts}\\times {hrs_day}\\times {days}}}{{1000}} = {_fmt_num(kwh)}\\text{{ kWh}}$. Cost $= {_fmt_num(kwh)}\\times {rate} = {_fmt_num(cost)}\\text{{ Rs}}$.")

    add(11, "How many electrons flow across a wire cross-section in $1\\text{ C}$ of electric charge (given $e = 1.6 \\times 10^{-19}\\text{ C}$)?",
        "$6.25 \\times 10^{18}$ electrons", ["$1.6 \\times 10^{19}$ electrons", "$6.25 \\times 10^{19}$ electrons", "$3.2 \\times 10^{18}$ electrons"], 2,
        "$n = \\frac{Q}{e} = \\frac{1}{1.6 \\times 10^{-19}} = 6.25 \\times 10^{18}$ electrons.")

    # --- Ch 12: Magnetic Effects of Electric Current ---
    ch12_static = [
        ("A positively charged alpha particle projected toward the West is deflected toward the North by a magnetic field. Using Fleming's Left-Hand Rule, what is the direction of the magnetic field?",
         "Upwards (vertically out of the plane)", ["Downwards (vertically into the plane)", "Toward South", "Toward East"], 3,
         "Current (middle finger) = West; Force (thumb) = North. Aligning left hand puts the forefinger (Magnetic field) pointing vertically upward."),
        ("An electron enters a magnetic field directed vertically downward while moving from West to East. Which way is the electron deflected?",
         "Toward South", ["Toward North", "Vertically upward", "Remains undeflected"], 3,
         "Conventional current is opposite to electron velocity, i.e. West. Field (forefinger) = downward $\\implies$ Force (thumb) points South."),
        ("How many times per second does a $50\\text{ Hz}$ domestic AC supply in India reverse its direction?",
         "$100$ times per second", ["$50$ times per second", "$25$ times per second", "$200$ times per second"], 2,
         "One complete AC cycle reverses current twice (after every half cycle $\\frac{1}{100}\\text{ s}$), giving $2 \\times 50 = 100$ reversals/s."),
        ("An electric oven of $2\\text{ kW}$ power rating is operated in a $220\\text{ V}$ domestic circuit that has a $5\\text{ A}$ current rating. What will happen and why?",
         "The $5\\text{ A}$ fuse will blow/melt because the oven draws $I = \\frac{2000}{220} \\approx 9.09\\text{ A}$",
         ["The oven runs at half temperature using $4.5\\text{ A}$ safely", "The $5\\text{ A}$ fuse will double the voltage to $440\\text{ V}$", "Only the earth wire melts while current drops to $0.11\\text{ A}$"], 2,
         "$I = \\frac{P}{V} = \\frac{2000}{220} \\approx 9.1\\text{ A} > 5\\text{ A}$, causing Joule heating to melt the fuse wire and break the circuit."),
        ("Which statement accurately describes magnetic field lines inside a long current-carrying solenoid?",
         "They are parallel straight lines, indicating a nearly uniform magnetic field at all interior points",
         ["They intersect perpendicularly at the central axis", "Field strength is zero along the central axis and infinite outside", "They always flow from South pole to North pole inside air outside the coil"], 1,
         "Uniform parallel field lines inside a solenoid resemble a bar magnet and are ideal for magnetising soft iron cores."),
        ("In Indian domestic wiring, what are the standard insulation colours of live, neutral, and earth wires respectively, and why is an earth wire needed for metallic appliances?",
         "Live = Red, Neutral = Black, Earth = Green; earth wire provides a low-resistance conducting path keeping appliance casing at earth potential",
         ["Live = Green, Neutral = Red, Earth = Black; earth wire raises voltage to $440\\text{ V}$", "Live = Blue, Neutral = Green, Earth = Red; earth wire isolates neutral current", "Live = Black, Neutral = White, Earth = Yellow; earth wire stores static energy"], 1,
         "If live wire touches a metallic body, the green earth wire conducts large current immediately to blow the fuse without electrocuting the user."),
        ("How do overloading and short-circuiting differ in household electrical circuits?",
         "Short-circuit occurs when live and neutral wires touch directly ($R \\to 0$); overloading happens when too many high-power appliances connect to one socket",
         ["Overloading means zero current flow; short-circuit drops voltage slowly over hours", "Short-circuit applies only to DC batteries; overloading happens only at $10\\text{ Hz}$", "Overloading touches earth to plastic casing; short-circuit reverses pole labels"], 1,
         "Both cause sudden current spikes; fuses (or MCBs) trip to protect wiring from fires."),
        ("What happens to the magnetic field at the centre of a circular coil if (a) current is doubled and (b) number of turns is tripled?",
         "The magnetic field becomes $6$ times stronger ($B \\propto N I$)",
         ["The magnetic field decreases to $1/6$th", "The magnetic field stays constant because radius dominates", "The magnetic field doubles only because turns cancel out"], 2,
         "Inside a circular loop $B \\propto N \\cdot I / r$, so doubling $I$ and tripling $N$ yields $2 \\times 3 = 6$ times the field."),
        ("Which rule gives the direction of the concentric magnetic field lines around a straight current-carrying conductor?",
         "Maxwell's Right-Hand Thumb Rule",
         ["Fleming's Left-Hand Rule", "Fleming's Right-Hand Rule", "Lenz's Calorimetric Law"], 1,
         "Pointing right thumb along current, curled fingers show circular magnetic field direction."),
        ("Why do no two magnetic field lines ever intersect each other?",
         "If they crossed, a compass needle at the point of intersection would have to point in two directions simultaneously, which is impossible",
         ["Because magnetic poles always repel photons at $90^\\circ$", "Because Earth's magnetic field cancels every crossing", "Because copper insulation blocks crossing lines"], 1,
         "Each point in space has a single resultant magnetic field direction."),
    ]
    for item in ch12_static:
        add(12, *item)

    # --- Ch 13: Our Environment (NUMERICALS!) ---
    for plant_j, name_chain in [
        (10000, "Grass -> Deer -> Lion"),
        (20000, "Plants -> Rabbit -> Snake -> Hawk"),
        (50000, "Phytoplankton -> Zooplankton -> Small fish"),
        (15000, "Grass -> Grasshopper -> Frog -> Snake"),
    ]:
        t3_val = plant_j * 0.01
        ans, dist = _unique_num_distractors(t3_val, [plant_j * 0.1, plant_j * 0.001, plant_j * 0.2], "J", allow_negative=False)
        add(13,
            f"In the food chain '{name_chain}', if {plant_j} J of energy is trapped at the producer level ($T_1$), how much energy is available to the third trophic level ($T_3$)?",
            ans, dist, 1,
            f"By the 10% energy transfer law, $T_2$ receives $10\\%\\text{{ of }}{plant_j} = {_fmt_num(plant_j*0.1)}\\text{{ J}}$, and $T_3$ receives $10\\%$ of that $= {_fmt_num(t3_val)}\\text{{ J}}$.")

    for top_j, levels in [(5, 4), (2, 4), (50, 3)]:
        prod_j = top_j * (10 ** (levels - 1))
        ans, dist = _unique_num_distractors(float(prod_j), [float(top_j * 10**levels), float(top_j * 10**(levels - 2)), float(prod_j * 2)], "J", allow_negative=False)
        add(13,
            f"If {top_j} J of energy is available to the top consumer at trophic level $T_{levels}$, how much energy was available at the producer level ($T_1$)?",
            ans, dist, 2,
            f"Stepping back {levels - 1} levels multiplies by $10^{{{levels - 1}}}$: ${top_j} \\times 10^{{{levels - 1}}} = {prod_j}\\text{{ J}}$.")

    add(13, "If $100,000\\text{ J}$ of solar energy falls on green plants in a terrestrial ecosystem, roughly how much solar energy do plants capture into food energy?",
        "$1000\\text{ J}$ ($1\\%$ of incident solar energy)", ["$10,000\\text{ J}$ ($10\\%$)", "$100\\text{ J}$ ($0.1\\%$)", "$50,000\\text{ J}$ ($50\\%$)"], 2,
        "NCERT Ch 13 states green plants capture only about $1\\%$ of incident sunlight ($100,000 \\times 0.01 = 1000\\text{ J}$), while subsequent levels transfer $10\\%$.")
    add(13, "Why do food chains rarely exceed 3 to 4 trophic levels?",
        "At each step about $90\\%$ of energy is lost as heat and metabolism, leaving too little usable energy after 4 levels",
        ["Top predators refuse to eat tertiary consumers", "Decomposers convert sunlight back to glucose only up to level 3", "Ozone gas blocks photosynthesis in higher consumers"], 1,
        "Because only ~10% transfers upward per link, energy dwindles rapidly by $T_4$ or $T_5$.")
    add(13, "Explain biological magnification in the food chain: Water (0.003 ppm DDT) $\\to$ Zooplankton $\\to$ Small fish $\\to$ Large fish $\\to$ Hawk. Which organism has the highest toxic concentration?",
        "Hawk (top carnivore), because non-biodegradable chemicals accumulate without breakdown at every trophic step",
        ["Water plants, because they absorb sunlight and DDT directly", "Zooplankton, because their total biomass is largest", "All organisms contain the exact same 0.003 ppm concentration"], 2,
        "Non-degradable pesticides like DDT wash into water and biomagnify progressively up the food chain, peaking in apex carnivores and humans.")
    add(13, "How is ozone ($\\text{O}_3$) formed in the upper stratosphere, and which synthetic chemical class caused its sharpest depletion?",
         "UV splits $\\text{O}_2$ into free $\\text{O}$ atoms that combine with $\\text{O}_2$ to form $\\text{O}_3$; CFCs (chlorofluorocarbons) deplete it",
         ["Thunderstorms fuse nitrogen and $\\text{CO}_2$ into $\\text{O}_3$; biogas methane destroys it", "Chlorophyll releases $\\text{O}_3$ gas; carbon monoxide freezes the ozone layer", "Oxygen freezes at $-50^\\circ\\text{C}$ into solid $\\text{O}_3$; argon destroys it"], 1,
         "$\\text{O}_2 \\xrightarrow{UV} \\text{O} + \\text{O}$; $\\text{O} + \\text{O}_2 \\to \\text{O}_3$. UNEP froze CFC production at 1986 levels in 1987 to curb UV skin cancer.")
    add(13, "Why is the flow of energy in an ecosystem strictly unidirectional while nutrient cycles are cyclic?",
        "Energy lost as heat to the environment never returns to autotrophs, whereas decomposers recycle mineral nutrients back to soil and air",
        ["Herbivores can photosynthesise minerals back into carnivores", "Decomposers turn heat waves back into glucose inside rocks", "Energy flows backwards from lion to grass during winter"], 2,
        "Captured solar energy passes from $T_1 \\to T_2 \\to T_3$ and dissipates as heat; decomposers mineralise organic waste back for plants.")

    return p


# =============================================================================
# CLASS 9 SCIENCE PROBLEMS (NCERT Chapters 1-12)
# =============================================================================

def _science_9_problems() -> list[NcertProblem]:
    p: list[NcertProblem] = []
    add = lambda ch, pr, co, di, df, ex: p.append(_mk(9, "science", ch, pr, co, di, df, ex))

    # --- Ch 1: Matter in Our Surroundings ---
    for c_temp in [25, 100, -10, 37, 78]:
        k_val = c_temp + 273
        ans, dist = _unique_num_distractors(float(k_val), [float(c_temp - 273), float(273 - c_temp), float(k_val + 100)], "K", allow_negative=False)
        add(1, f"Convert ${c_temp}^\\circ\\text{{C}}$ to the Kelvin scale (taking $0^\\circ\\text{{C}} = 273\\text{{ K}}$).",
            ans, dist, 1, f"$T(\\text{{K}}) = T(^\\circ\\text{{C}}) + 273 = {c_temp} + 273 = {k_val}\\text{{ K}}$.")
    for k_temp in [300, 573, 293]:
        c_val = k_temp - 273
        ans, dist = _unique_num_distractors(float(c_val), [float(k_temp + 273), float(273 - k_temp), float(c_val + 10)], "deg C")
        add(1, f"Convert {k_temp} K into degrees Celsius.", ans, dist, 1,
            f"$T(^\\circ\\text{{C}}) = {k_temp} - 273 = {c_val}\\text{{ deg C}}$.")
    add(1, "Why does steam at $373\\text{ K}$ ($100^\\circ\\text{C}$) produce much more severe burns than boiling water at the same temperature?",
        "Steam carries extra latent heat of vaporisation absorbed when changing state from liquid to vapour",
        ["Steam molecules have smaller mass than liquid water molecules", "Water at $100^\\circ\\text{C}$ has zero thermal conductivity", "Steam freezes on contact releasing latent heat of fusion"], 2,
        "During boiling, water absorbs latent heat of vaporisation without rising above $100^\\circ\\text{C}$, so steam stores more energy.")
    add(1, "Why do people sprinkle water on an open roof or ground on a hot sunny summer evening?",
        "Water absorbs the large latent heat of vaporisation from the hot surface as it evaporates, cooling it",
        ["Water increases air humidity to reflect infrared light back into the roof", "Cold tap water reflects sunlight due to high density", "Water forms an endothermic ionic bond with concrete"], 1,
        "Evaporation is a surface cooling phenomenon powered by taking latent heat from the surroundings.")

    # --- Ch 2: Is Matter Around Us Pure (Concentration numericals!) ---
    for solute, water in [(40, 320), (36, 100), (50, 450), (25, 225)]:
        total = solute + water
        pct = (solute / total) * 100.0
        wrong_solv = (solute / water) * 100.0
        ans, dist = _unique_num_distractors(pct, [wrong_solv, pct / 2.0, 100.0 - pct], "%", allow_negative=False)
        add(2, f"A solution contains {solute} g of common salt dissolved in {water} g of water. Calculate the concentration in terms of mass by mass percentage.",
            ans, dist, 2,
            f"Mass of solution $= {solute} + {water} = {total}\\text{{ g}}$. Concentration $= \\frac{{{solute}}}{{{total}}}\\times 100 = {_fmt_num(pct)}\\%$.")
    add(2, "Which heterogeneous mixture shows the Tyndall effect when a beam of light passes through it, yet its particles do not settle down when left undisturbed?",
        "Colloid (e.g. milk or starch solution)", ["True solution (e.g. salt in water)", "Coarse suspension (e.g. chalk powder settled in water)", "Pure distilled ethanol"], 1,
        "Colloidal particles ($1$–$1000\\text{ nm}$) scatter light visibly (Tyndall effect) and remain suspended without filtering through ordinary filter paper.")
    add(2, "How would you separate (a) acetone and water (boiling points $56^\\circ\\text{C}$ and $100^\\circ\\text{C}$) and (b) dyes in black ink?",
        "(a) Simple distillation (since $\\Delta T > 25\\text{ K}$); (b) Chromatography",
        ["(a) Separating funnel; (b) Sublimation", "(a) Centrifugation; (b) Magnetic separation", "(a) Crystallisation; (b) Filtration"], 2,
        "Miscible liquids differing by $> 25\\text{ K}$ separate cleanly by distillation; dyes with different solubilities separate by chromatography.")

    # --- Ch 3: Atoms and Molecules (Mole/Mass numericals!) ---
    mole_cases = [
        ("water ($\\text{H}_2\\text{O}$, $M = 18\\text{ g/mol}$)", 18.0, 36.0),
        ("carbon dioxide ($\\text{CO}_2$, $M = 44\\text{ g/mol}$)", 44.0, 22.0),
        ("oxygen gas ($\\text{O}_2$, $M = 32\\text{ g/mol}$)", 32.0, 64.0),
        ("calcium carbonate ($\\text{CaCO}_3$, $M = 100\\text{ g/mol}$)", 100.0, 250.0),
        ("ammonia ($\\text{NH}_3$, $M = 17\\text{ g/mol}$)", 17.0, 51.0),
    ]
    for label, molar_m, given_m in mole_cases:
        n = given_m / molar_m
        ans, dist = _unique_num_distractors(n, [molar_m / given_m, n * 2.0, n / 2.0], "mol", allow_negative=False)
        add(3, f"Calculate the number of moles present in {int(given_m)} g of {label}.",
            ans, dist, 2,
            f"Number of moles $n = \\frac{{m}}{{M}} = \\frac{{{int(given_m)}}}{{{int(molar_m)}}} = {_fmt_num(n)}\\text{{ mol}}$.")

    add(3, "If $3.0\\text{ g}$ of carbon burns completely in $8.0\\text{ g}$ of oxygen to produce $11.0\\text{ g}$ of $\\text{CO}_2$, how much $\\text{CO}_2$ forms when $3.0\\text{ g}$ of carbon burns in $50.0\\text{ g}$ of oxygen?",
        "$11.0\\text{ g}$ (with $42.0\\text{ g}$ excess oxygen left unreacted)", ["$53.0\\text{ g}$", "$22.0\\text{ g}$", "$8.0\\text{ g}$"], 2,
        "By the Law of Constant Proportions, C and O combine strictly in a $3:8$ mass ratio; excess $\\text{O}_2$ remains unused.")
    add(3, "Using criss-cross valencies, write the correct chemical formula of aluminium oxide ($\\text{Al}^{3+}, \\text{O}^{2-}$) and calcium hydroxide ($\\text{Ca}^{2+}, \\text{OH}^-$).",
        "$\\text{Al}_2\\text{O}_3$ and $\\text{Ca(OH)}_2$", ["$\\text{Al}_3\\text{O}_2$ and $\\text{CaOH}_2$", "$\\text{AlO}$ and $\\text{Ca}_2\\text{OH}$", "$\\text{Al}_2\\text{O}_3$ and $\\text{CaOH}_2$"], 1,
        "Crossing valencies balances charges: $2\\text{ Al}^{3+} = +6$ balances $3\\text{ O}^{2-} = -6$; two $\\text{OH}^-$ ions need parentheses.")

    # --- Ch 4: Structure of the Atom ---
    for z_num, a_num, elem in [(11, 23, "Sodium"), (17, 35, "Chlorine"), (13, 27, "Aluminium"), (6, 12, "Carbon")]:
        neutrons = a_num - z_num
        ans, dist = _unique_num_distractors(float(neutrons), [float(z_num), float(a_num), float(a_num + z_num)], "", allow_negative=False)
        add(4, f"An atom of {elem} has atomic number $Z = {z_num}$ and mass number $A = {a_num}$. How many neutrons are inside its nucleus?",
            ans, dist, 1, f"Number of neutrons $= A - Z = {a_num} - {z_num} = {neutrons}$.")
    add(4, "Naturally occurring chlorine has two isotopes: $^{35}_{17}\\text{Cl}$ (75%) and $^{37}_{17}\\text{Cl}$ (25%). Calculate its average atomic mass.",
        "$35.5\\text{ u}$", ["$36.0\\text{ u}$", "$35.0\\text{ u}$", "$36.5\\text{ u}$"], 2,
        "Average mass $= 35\\times\\frac{75}{100} + 37\\times\\frac{25}{100} = 26.25 + 9.25 = 35.5\\text{ u}$.")
    add(4, "What are the valencies of Silicon ($Z=14$) and Oxygen ($Z=8$) based on their Bohr shell configurations?",
        "Silicon = $4$ ($2,8,4$); Oxygen = $2$ ($2,6$)", ["Silicon = $2$; Oxygen = $6$", "Silicon = $4$; Oxygen = $6$", "Silicon = $6$; Oxygen = $2$"], 1,
        "Si shares 4 valence electrons; O needs $8 - 6 = 2$ electrons to complete its L-shell octet.")
    add(4, "In Rutherford's gold-foil alpha-scattering experiment, why did only about 1 in 12,000 $\\alpha$-particles rebound by $180^\\circ$?",
        "All positive charge and nearly all mass of the atom are concentrated in a tiny dense central nucleus",
        ["Gold electrons repelled heavy $\\alpha$-particles upward", "Nearly all space in gold was filled tightly by neutral neutrons", "Alpha particles bounced off outer K-shell orbits"], 2,
        "Since most particles passed straight through and very few bounced directly back, the nucleus occupies minuscule atomic volume.")

    # --- Ch 5 & 6: Biology (Cell & Tissues) ---
    add(5, "A peeled raw potato cup containing concentrated sugar solution is placed in a tray of pure water. What happens and why?",
        "Water enters the potato cavity osmotically through selectively permeable cell membranes, raising the liquid level",
        ["Sugar leaves rapidly into the pure water lowering the cavity level", "Boiling destroys active pores if salt is absent", "Plasmolysis shrinks potato vacuoles until air escapes"], 1,
        "Endosmosis moves water from high water concentration (pure water) across semi-permeable membranes into concentrated sugar solution.")
    add(5, "Which cell organelles possess their own circular DNA and ribosomes, and why are lysosomes called 'suicide bags'?",
        "Mitochondria and plastids contain own DNA/ribosomes; lysosomes burst to digest damaged self-cells with hydrolytic enzymes",
        ["Golgi body and SER contain DNA; vacuoles burst to digest viruses", "Ribosomes contain DNA; centrosomes destroy bacteria via osmosis", "Nucleolus and RER carry plasmids; peroxisomes freeze ATP"], 2,
        "Mitochondria & chloroplasts synthesise some of their own proteins; lysosomes release powerful digestive enzymes when cellular injury occurs.")
    add(6, "Which living plant tissue provides mechanical flexibility allowing tendrils and stems to bend easily without breaking, versus dead sclerenchyma in coconut husk?",
        "Collenchyma (irregularly thickened cell corners for flexibility); Sclerenchyma (lignified dead walls for stiffness)",
        ["Parenchyma (dead lignified fibers); Xylem (flexible cork)", "Aerenchyma (solid bone matrix); Phloem (dead stony grit)", "Epidermis (lignified wood); Parenchyma (elastic tendons)"], 1,
        "Collenchyma offers tensile elasticity in young stems; sclerenchyma forms hard protective husk and nut shells.")
    add(6, "Differentiate tendon and ligament structurally and functionally in vertebrate connective tissues.",
        "Tendon connects muscle to bone (fibrous, high strength, limited flexibility); Ligament connects bone to bone (elastic, strong)",
        ["Tendon connects bone to bone; Ligament connects muscle to skin", "Both are fluid vascular tissues transporting oxygen via plasma", "Ligament is calcified cartilage; Tendon stores adipose fat only"], 1,
        "NCERT Ch 6: Tendons anchor muscle pull onto bones; elastic ligaments stabilise joints between bones.")

    # --- Ch 7: Motion (NUMERICALS!) ---
    for r_m in [7, 14, 21]:
        dist_half = 22.0 / 7.0 * r_m
        disp_half = 2.0 * r_m
        ans = f"Distance = {_fmt_num(dist_half)} m, Displacement = {_fmt_num(disp_half)} m"
        d1 = f"Distance = {_fmt_num(disp_half)} m, Displacement = {_fmt_num(dist_half)} m"
        d2 = f"Distance = {_fmt_num(2*dist_half)} m, Displacement = 0 m"
        d3 = f"Distance = {_fmt_num(dist_half)} m, Displacement = {_fmt_num(r_m)} m"
        add(7, f"An athlete runs along a circular track of radius {r_m} m and completes exactly half a round. Find distance travelled and magnitude of displacement ($\\pi = 22/7$).",
            ans, [d1, d2, d3], 1,
            f"Half circumference $= \\pi r = \\frac{{22}}{{7}}\\times {r_m} = {_fmt_num(dist_half)}\\text{{ m}}$; shortest straight chord across diameter $= 2r = {_fmt_num(disp_half)}\\text{{ m}}$.")

    for u, a, t in [(0, 4, 5), (5, 2, 10), (10, 3, 6), (2, 5, 4)]:
        s = u * t + 0.5 * a * t * t
        v = u + a * t
        ans, dist = _unique_num_distractors(float(s), [float(v), float(u * t + a * t * t), float(0.5 * a * t)], "m", allow_negative=False)
        add(7, f"A car starts with velocity $u = {u}\\text{{ m/s}}$ and accelerates uniformly at $a = {a}\\text{{ m/s}}^2$ for {t} s. Calculate the distance $s$ covered in this time.",
            ans, dist, 2,
            f"Using $s = ut + \\frac{{1}}{{2}}at^2 = ({u})({t}) + \\frac{{1}}{{2}}({a})({t}^2) = {_fmt_num(s)}\\text{{ m}}$ (final velocity $v = {v}\\text{{ m/s}}$).")

    for v1, v2 in [(20, 30), (40, 60), (30, 60)]:
        avg = (2.0 * v1 * v2) / (v1 + v2)
        ans, dist = _unique_num_distractors(avg, [(v1 + v2) / 2.0, avg / 2.0, float(v1 + v2)], "km/h", allow_negative=False)
        add(7, f"Abdul drives to school at an average speed of {v1} km/h and returns along the exact same route at {v2} km/h. What is his overall average speed?",
            ans, dist, 3,
            f"For equal distances $d$, total time $= \\frac{{d}}{{{v1}}} + \\frac{{d}}{{{v2}}}$, so $v_{{\\text{{avg}}}} = \\frac{{2v_1 v_2}}{{v_1 + v_2}} = \\frac{{2\\times {v1}\\times {v2}}}{{{v1+v2}}} = {_fmt_num(avg)}\\text{{ km/h}}$.")

    add(7, "A train accelerates uniformly from $18\\text{ km/h}$ ($5\\text{ m/s}$) to $54\\text{ km/h}$ ($15\\text{ m/s}$) in $5\\text{ s}$. Find its acceleration and distance travelled.",
        "$a = 2\\text{ m/s}^2$, $s = 50\\text{ m}$", ["$a = 7.2\\text{ m/s}^2$, $s = 180\\text{ m}$", "$a = 3\\text{ m/s}^2$, $s = 37.5\\text{ m}$", "$a = 2\\text{ m/s}^2$, $s = 25\\text{ m}$"], 2,
        "$a = \\frac{15 - 5}{5} = 2\\text{ m/s}^2$; $s = 5(5) + \\frac{1}{2}(2)(25) = 50\\text{ m}$.")

    # --- Ch 8: Force and Laws of Motion (NUMERICALS!) ---
    for m_kg, u, v, t in [(5, 3, 7, 2), (10, 4, 8, 2), (1000, 10, 20, 5), (2, 10, 0, 4)]:
        f_val = m_kg * (v - u) / float(t)
        ans, dist = _unique_num_distractors(f_val, [m_kg * (v + u) / float(t), float(m_kg * (v - u)), f_val / 2.0], "N")
        add(8, f"A constant force acts on an object of mass {m_kg} kg for {t} s, changing its velocity from {u} m/s to {v} m/s. Find the magnitude and sign of the applied force.",
            ans, dist, 1,
            f"Using Newton's 2nd Law $F = \\frac{{m(v - u)}}{{t}} = \\frac{{{m_kg}({v} - {u})}}{{{t}}} = {_fmt_num(f_val)}\\text{{ N}}$.")

    for m_bul_g, v_bul, m_gun_kg in [(20, 150, 2), (50, 200, 5), (10, 300, 1.5)]:
        m_bul_kg = m_bul_g / 1000.0
        v_recoil = -(m_bul_kg * v_bul) / m_gun_kg
        ans, dist = _unique_num_distractors(abs(v_recoil), [abs(v_recoil) * 10.0, (m_bul_g * v_bul) / m_gun_kg, abs(v_recoil) / 2.0], "m/s", allow_negative=False)
        add(8, f"A bullet of mass {m_bul_g} g is fired horizontally at {v_bul} m/s from a pistol of mass {m_gun_kg} kg. Calculate the magnitude of recoil velocity of the pistol.",
            ans, dist, 3,
            f"By conservation of momentum, $m_1 v_1 + m_2 v_2 = 0 \\Rightarrow v_{{\\text{{recoil}}}} = \\frac{{({m_bul_g}/1000)\\times {v_bul}}}{{{m_gun_kg}}} = {_fmt_num(abs(v_recoil))}\\text{{ m/s}}$ (opposite direction).")

    add(8, "Which has greater inertia: a bicycle of mass $12\\text{ kg}$ moving at $15\\text{ m/s}$, or a parked truck of mass $3000\\text{ kg}$?",
        "The parked truck, because inertia is measured strictly by mass ($3000\\text{ kg} > 12\\text{ kg}$)",
        ["The bicycle, because moving objects have higher inertia regardless of mass", "Both have equal inertia when momentum is zero", "Inertia depends only on surface friction, not mass"], 1,
        "Mass is the quantitative measure of an object's inertia.")

    # --- Ch 9: Gravitation (NUMERICALS!) ---
    for w_earth in [60, 120, 300, 540]:
        w_moon = w_earth / 6.0
        ans, dist = _unique_num_distractors(w_moon, [float(w_earth), w_earth / 10.0, w_earth * 6.0], "N", allow_negative=False)
        add(9, f"An object weighs {w_earth} N when measured on Earth's surface ($g = 9.8\\text{{ m/s}}^2$). What will be its weight on the surface of the Moon?",
            ans, dist, 1,
            f"Moon's surface gravity is $\\frac{{1}}{{6}}$th of Earth's: $W_{{\\text{{Moon}}}} = \\frac{{{w_earth}}}{{6}} = {_fmt_num(w_moon)}\\text{{ N}}$ (while mass remains unchanged).")

    for t_fall in [2, 3, 4]:
        h_val = 0.5 * 10.0 * (t_fall**2)
        ans, dist = _unique_num_distractors(h_val, [10.0 * t_fall, 10.0 * t_fall**2, h_val / 2.0], "m", allow_negative=False)
        add(9, f"A stone falls freely from rest from a tower roof and reaches the ground in {t_fall} s (take $g = 10\\text{{ m/s}}^2$). Find the height of the tower.",
            ans, dist, 2, f"From rest $u=0$: $h = \\frac{{1}}{{2}}gt^2 = \\frac{{1}}{{2}}(10)({t_fall}^2) = {_fmt_num(h_val)}\\text{{ m}}$.")

    for force_n, area_cm2 in [(50, 20), (100, 25), (40, 8)]:
        area_m2 = area_cm2 / 10000.0
        press = force_n / area_m2
        ans, dist = _unique_num_distractors(press, [force_n / area_cm2, press / 100.0, float(force_n * area_cm2)], "Pa", allow_negative=False)
        add(9, f"A wooden block exerts a thrust of {force_n} N on a tabletop over a contact area of {area_cm2} $\\text{{cm}}^2$. Calculate the pressure exerted in Pascals.",
            ans, dist, 2,
            f"$A = {area_cm2}\\times 10^{{-4}}\\text{{ m}}^2 = {area_m2}\\text{{ m}}^2$. $P = \\frac{{F}}{{A}} = \\frac{{{force_n}}}{{{area_m2}}} = {_fmt_num(press)}\\text{{ Pa}}$.")

    for vol_cm3, mass_g in [(20, 50), (50, 350)]:
        dens = mass_g / vol_cm3
        verdict = "sinks" if dens > 1.0 else "floats"
        add(9, f"The volume of a {mass_g} g solid block is {vol_cm3} $\\text{{cm}}^3$. Given water density $1\\text{{ g/cm}}^3$, find the block's density and whether it floats or sinks.",
            f"{_fmt_num(dens)} g/cm^3; it {verdict} in water",
            [f"{_fmt_num(dens/10)} g/cm^3; it floats in water", f"{_fmt_num(vol_cm3/mass_g)} g/cm^3; it floats in water", f"{_fmt_num(dens)} g/cm^3; it floats only when submerged"],
            2,
            f"Density $= \\frac{{{mass_g}}}{{{vol_cm3}}} = {_fmt_num(dens)}\\text{{ g/cm}}^3$. Since $\\rho > 1\\text{{ g/cm}}^3$, downward weight exceeds buoyant upthrust and it sinks.")

    # --- Ch 10: Work and Energy (NUMERICALS!) ---
    for m_kg, v_ms in [(10, 4), (15, 4), (4, 5), (20, 3)]:
        ke = 0.5 * m_kg * v_ms * v_ms
        ans, dist = _unique_num_distractors(ke, [float(m_kg * v_ms * v_ms), 0.5 * m_kg * v_ms, float(m_kg * v_ms)], "J", allow_negative=False)
        add(10, f"An object of mass {m_kg} kg is moving with a uniform velocity of {v_ms} m/s. Calculate its kinetic energy.",
            ans, dist, 1, f"$KE = \\frac{{1}}{{2}}mv^2 = \\frac{{1}}{{2}}({m_kg})({v_ms}^2) = {_fmt_num(ke)}\\text{{ J}}$.")

    for m_kg, h_m, t_s in [(50, 6, 10), (40, 8, 8), (60, 5, 15)]:
        power = (m_kg * 10.0 * h_m) / t_s
        ans, dist = _unique_num_distractors(power, [float(m_kg * h_m / t_s), power * t_s, power / 10.0], "W", allow_negative=False)
        add(10, f"A student of mass {m_kg} kg runs up a staircase of total vertical height {h_m} m in {t_s} s (take $g = 10\\text{{ m/s}}^2$). Calculate the average power developed.",
            ans, dist, 2, f"Work against gravity $W = mgh = {m_kg}\\times 10\\times {h_m} = {m_kg*10*h_m}\\text{{ J}}$. Power $P = W/t = {_fmt_num(power)}\\text{{ W}}$.")

    for mass_car, u_ms, v_ms in [(1500, 10, 20), (1000, 5, 15)]:
        w_done = 0.5 * mass_car * (v_ms**2 - u_ms**2)
        ans, dist = _unique_num_distractors(w_done, [0.5 * mass_car * (v_ms - u_ms)**2, float(mass_car * (v_ms**2 - u_ms**2)), w_done / 2.0], "J", allow_negative=False)
        add(10, f"Calculate the work required to increase the velocity of a {mass_car} kg car from {u_ms} m/s to {v_ms} m/s.",
            ans, dist, 3, f"By the Work-Energy Theorem, $W = \\Delta KE = \\frac{{1}}{{2}}({mass_car})({v_ms}^2 - {u_ms}^2) = {_fmt_num(w_done)}\\text{{ J}}$.")

    add(10, "How many Joules are equivalent to $1$ commercial unit ($1\\text{ kWh}$) of electrical energy?",
        "$3.6 \\times 10^6\\text{ J}$", ["$3.6 \\times 10^3\\text{ J}$", "$1000\\text{ J}$", "$3.6 \\times 10^5\\text{ J}$"], 1,
        "$1\\text{ kWh} = 1000\\text{ J/s} \\times 3600\\text{ s} = 3.6 \\times 10^6\\text{ J}$.")

    # --- Ch 11: Sound (NUMERICALS!) ---
    for freq, wave_m in [(220, 1.5), (500, 0.68), (440, 0.78), (2000, 0.35)]:
        v_spd = freq * wave_m
        ans, dist = _unique_num_distractors(v_spd, [freq / wave_m, v_spd / 2.0, v_spd * 2.0], "m/s", allow_negative=False)
        add(11, f"A sound wave has a frequency of {freq} Hz and wavelength {wave_m} m. Calculate its speed in that medium.",
            ans, dist, 1, f"Wave speed $v = \\nu\\lambda = {freq}\\times {wave_m} = {_fmt_num(v_spd)}\\text{{ m/s}}$.")

    for t_echo, speed_s in [(3, 342), (4, 340), (2.5, 344), (5, 346)]:
        dist_cliff = (speed_s * t_echo) / 2.0
        ans, dist = _unique_num_distractors(dist_cliff, [float(speed_s * t_echo), speed_s / t_echo, dist_cliff / 2.0], "m", allow_negative=False)
        add(11, f"A person claps near a distant cliff and hears the echo after {t_echo} s. If speed of sound in air is {speed_s} m/s, how far is the cliff?",
            ans, dist, 2, f"Sound covers $2d$ to cliff and back, so $d = \\frac{{v t}}{{2}} = \\frac{{{speed_s}\\times {t_echo}}}{{2}} = {_fmt_num(dist_cliff)}\\text{{ m}}$.")

    add(11, "At $22^\\circ\\text{C}$ ($v = 344\\text{ m/s}$), why must a reflecting wall be at least $17.2\\text{ m}$ away to hear a distinct echo?",
        "Human ear persistence of sound lasts $0.1\\text{ s}$, requiring total path $v \\times 0.1 = 34.4\\text{ m}$, i.e., one-way $17.2\\text{ m}$",
        ["Because sound wavelength is always $17.2\\text{ m}$ in dry air", "Because sound drops below $20\\text{ Hz}$ within $17.2\\text{ m}$", "Because human eardrum takes $1\\text{ s}$ to vibrate once"], 2,
        "$d_{\\min} = \\frac{344\\text{ m/s} \\times 0.1\\text{ s}}{2} = 17.2\\text{ m}$.")

    # --- Ch 12: Improvement in Food Resources ---
    add(12, "How many essential nutrients do plants take from soil, air, and water, and which three soil macronutrients are commonly supplied by NPK fertilisers?",
        "$16$ essential nutrients; Nitrogen, Phosphorus, and Potassium (NPK)",
        ["$8$ essential nutrients; Iron, Zinc, and Boron", "$16$ essential nutrients; Carbon, Hydrogen, and Oxygen as NPK", "$24$ essential nutrients; Copper, Chlorine, and Manganese"], 1,
        "C, H, O come from air/water; 6 soil macronutrients (N, P, K, Ca, Mg, S) and 7 micronutrients form the 16 plant nutrients.")
    add(12, "In composite fish culture using 5–6 species inside a single pond, why do Catla, Rohu, Mrigals, and Grass Carp not compete heavily for food?",
        "They occupy different pond feeding zones: Catla at surface, Rohu in middle zone, Mrigals/Common Carp at bottom, and Grass Carp on weeds",
        ["Because fish change gills to breathe atmospheric oxygen at different hours", "Because fishermen harvest bottom species before adding surface fingerlings", "Because all carp species feed strictly on inorganic rock minerals"], 2,
        "Niche partitioning reduces interspecific competition and boosts pond yield; pituitary hormone breeding yields pure fish seed.")

    return p


# =============================================================================
# CLASS 8 SCIENCE PROBLEMS (NCERT Chapters 1-13)
# =============================================================================

def _science_8_problems() -> list[NcertProblem]:
    p: list[NcertProblem] = []
    add = lambda ch, pr, co, di, df, ex: p.append(_mk(8, "science", ch, pr, co, di, df, ex))

    # Ch 1-7 Curated scenario & NCERT problems
    add(1, "Compare Kharif and Rabi crops by sowing season and examples.",
        "Kharif: rainy June–Sept (paddy, maize, soybean); Rabi: winter Oct–Mar (wheat, gram, pea, mustard)",
        ["Kharif: winter Oct–Mar (wheat, gram); Rabi: summer Apr–June (paddy, cotton)", "Both Kharif and Rabi require standing flooded fields year-round", "Rabi crops grow exclusively in saline desert soil without irrigation"], 1,
        "Cropping patterns follow India's monsoon rainfall and temperature distribution.")
    add(1, "Why does turning and loosening soil (ploughing) improve root respiration and soil fertility?",
        "Loose soil traps air spaces for root breathing and supports earthworms and microbes that add humus",
        ["Ploughing hardens topsoil into impermeable clay to trap heat", "Loosening burns away all organic nitrogen bacteria", "Turned soil prevents water from seeping toward roots"], 1,
        "Ploughing aerates soil, brings nutrient-rich subsoil upward, and fosters beneficial microbes and earthworms.")
    add(2, "Name the nitrogen-fixing bacterium living symbiotically in root nodules of leguminous plants like peas and beans.",
        "*Rhizobium*", ["*Lactobacillus*", "*Plasmodium*", "*Penicillium*"], 1,
        "*Rhizobium* converts atmospheric $\\text{N}_2$ into soluble nitrates usable by host plants.")
    add(2, "Who discovered penicillin, and how does Louis Pasteur's pasteurisation preserve milk without boiling it dry?",
        "Alexander Fleming; heating milk to about $70^\\circ\\text{C}$ for $15$–$30\\text{ s}$ then chilling stops microbe growth",
        ["Edward Jenner; freezing milk with concentrated sodium hydroxide", "Robert Hooke; filtering milk through porous cotton alone", "Louis Pasteur; boiling milk with baking soda at $200^\\circ\\text{C}$"], 2,
        "Brief $70^\\circ\\text{C}$ heating followed by sudden cooling kills harmful microbes while keeping milk taste intact.")
    add(3, "Match petroleum refining fractions to their everyday NCERT uses: Paraffin wax, Bitumen, Kerosene.",
        "Paraffin wax: ointments/candles; Bitumen: road surfacing & paints; Kerosene: jet aircraft & stoves",
        ["Bitumen: cooking stoves; Paraffin wax: heavy diesel engines; Petrol: road tar", "Kerosene: ointments; Lubricating oil: natural gas pipelines", "Coke: jet fuel; Coal tar: CNG cylinders"], 1,
        "Fractional distillation separates crude petroleum components by boiling-point range.")
    add(3, "Why is CNG (Compressed Natural Gas) considered a cleaner fuel than petrol or coal for city buses?",
        "CNG burns nearly completely with very low unburnt carbon particles, sulphur oxides, or smoke",
        ["CNG contains zero carbon atoms and releases pure oxygen exhaust", "CNG cools the atmosphere endothermically during combustion", "CNG cannot catch fire inside cylinders even with sparks"], 1,
        "Natural gas (mainly methane) leaves negligible ash and far lower particulate pollution.")

    # Ch 4: Combustion calorific value numericals!
    for fuel_kg, kj_total, fuel_name in [(4.5, 180000, "coal-fuel"), (2.5, 112500, "kerosene"), (2.0, 110000, "LPG"), (5.0, 75000, "wood")]:
        cv = kj_total / fuel_kg
        ans, dist = _unique_num_distractors(cv, [kj_total * fuel_kg, cv / 1000.0, cv * 2.0], "kJ/kg", allow_negative=False)
        add(4, f"In an experiment, {fuel_kg} kg of a fuel was completely burnt. The heat produced measured {kj_total} kJ. Calculate the calorific value of the fuel.",
            ans, dist, 1,
            f"Calorific value $= \\frac{{\\text{{Heat produced (kJ)}}}}{{\\text{{Fuel mass (kg)}}}} = \\frac{{{kj_total}}}{{{fuel_kg}}} = {_fmt_num(cv)}\\text{{ kJ/kg}}$.")
    add(4, "Why must a matchstick strike a rough side box coated with red phosphorus before lighting, and why does water NOT extinguish petrol or electrical fires?",
        "Friction converts red phosphorus heat to ignite $\\text{KClO}_3$; water conducts electricity and sinks below lighter burning petrol",
        ["Matchsticks contain liquid nitrogen; water dissolves petrol into explosive acid", "Roughness cools the splint below $0^\\circ\\text{C}$; water freezes electrical copper", "Water converts petrol directly into $\\text{CO}_2$ explosions"], 2,
        "Water conducts current (shock hazard) and sinks under petrol while oil keeps burning on top; $\\text{CO}_2$ extinguishers smother electrical/oil fires.")

    add(5, "What distinguishes an endemic species from an endangered species inside a Biosphere Reserve like Pachmarhi?",
        "Endemic species occur naturally only in one specific geographic area (e.g. Indian giant squirrel); endangered species face extinction risk globally or regionally",
        ["Endemic species are extinct fossils; endangered species exist in every continent", "Endemic refers only to aquatic weeds; endangered refers to rocks", "Endemic animals migrate annually across oceans"], 1,
        "Endemism means restricted geographical habitat; endangered status measures shrinking population documented in the Red Data Book.")
    add(6, "Compare internal fertilisation vs external fertilisation and oviparous vs viviparous animals.",
        "Hens (internal fertilisation, oviparous lay eggs); Frogs (external fertilisation in water, oviparous); Humans (internal, viviparous give birth)",
        ["Frogs (internal fertilisation, viviparous); Hens (external fertilisation in water)", "Whales (oviparous eggs in seawater); Amoeba (internal placenta)", "All oviparous animals show external fertilisation without exception"], 1,
        "Internal fertilisation happens inside the female body (hens, mammals); oviparous lay eggs, viviparous deliver young ones.")
    add(7, "If a boy is $12$ years old and has reached $84\\%$ of his expected full adult height according to NCERT growth charts, and is currently $147\\text{ cm}$ tall, estimate his likely adult height.",
        "$175\\text{ cm}$", ["$165\\text{ cm}$", "$123.5\\text{ cm}$", "$184\\text{ cm}$"], 2,
        "Estimated full height $= \\frac{\\text{Present height}}{\\text{\\% of full height}} \\times 100 = \\frac{147}{84}\\times 100 = 175\\text{ cm}$.")
    add(7, "Why is a tadpole unable to metamorphose into an adult frog in iodine-deficient water?",
        "Metamorphosis in frogs is controlled by thyroxine hormone, which requires iodine in water for synthesis",
        ["Iodine acts as calcium carbonate for frog leg bones directly", "Without iodine, frog eggs fail to float near sunlight", "Iodine kills predatory larvae inside gills"], 2,
        "NCERT Ch 7 links metamorphosis directly to thyroxine availability powered by dissolved iodine.")

    # Ch 8: Force and Pressure numericals!
    for f1, f2 in [(15, 10), (25, 12), (40, 25), (30, 30)]:
        net = abs(f1 - f2)
        ans, dist = _unique_num_distractors(float(net), [float(f1 + f2), float(f1), float(f2)], "N")
        add(8, f"Two students push a heavy box in opposite horizontal directions with forces of {f1} N and {f2} N respectively. What is the magnitude of the net resultant force?",
            ans, dist, 1,
            f"Opposing forces subtract: $F_{{\\text{{net}}}} = |{f1} - {f2}| = {net}\\text{{ N}}$.")
    for thrust, area_m2 in [(300, 0.5), (120, 0.2), (600, 1.5), (250, 0.25)]:
        pr = thrust / area_m2
        ans, dist = _unique_num_distractors(pr, [thrust * area_m2, pr / 10.0, float(thrust)], "Pa", allow_negative=False)
        add(8, f"A box weighs {thrust} N and rests on a flat contact area of {area_m2} $\\text{{m}}^2$. What pressure does it exert on the floor?",
            ans, dist, 1, f"Pressure $P = \\frac{{F}}{{A}} = \\frac{{{thrust}}}{{{area_m2}}} = {_fmt_num(pr)}\\text{{ Pa}}$.")
    add(8, "Why do broad straps on school bags feel much more comfortable on shoulders than thin string straps carrying the same load?",
        "Wider straps spread the bag's weight over a larger contact area, decreasing pressure ($P = F/A$)",
        ["Broad straps halve the gravitational mass of textbooks inside", "Thin straps absorb electrostatic force from clothes", "Broader cloth reduces downward air pressure"], 1,
        "For fixed force $F$, larger area $A$ produces proportionally lower pressure on the shoulders.")

    # Ch 9: Friction
    add(9, "Arrange static friction ($f_s$), sliding friction ($f_k$), and rolling friction ($f_r$) for the same wooden block and floor in strictly decreasing order.",
        "$f_s > f_k > f_r$", ["$f_r > f_k > f_s$", "$f_k > f_s > f_r$", "$f_s = f_k > f_r$"], 1,
        "Interlocking irregularities bond strongest at rest ($f_s$), slip faster during sliding ($f_k$), and roll easily with minimal contact ($f_r$).")
    add(9, "Why are aeroplane fuselages and racing cars shaped with smooth curved profiles (streamlined), and why do ceiling fans use ball bearings?",
        "Streamlining reduces fluid friction (drag) in air; ball bearings replace higher sliding friction with lower rolling friction",
        ["Streamlining eliminates gravity; ball bearings increase sliding grip", "Ball bearings convert electrical resistance into static friction", "Streamlining traps air bubbles to double engine drag"], 1,
        "Rolling contact via steel balls cuts axle wear and heating; streamlined bodies part fluid smoothly.")

    # Ch 10: Sound numericals!
    for osc, secs in [(40, 4), (60, 5), (50, 2), (240, 6)]:
        hz = osc / float(secs)
        tp = 1.0 / hz
        ans = f"f = {_fmt_num(hz)} Hz, T = {_fmt_num(tp)} s"
        d1 = f"f = {_fmt_num(tp)} Hz, T = {_fmt_num(hz)} s"
        d2 = f"f = {_fmt_num(osc*secs)} Hz, T = {_fmt_num(tp)} s"
        d3 = f"f = {_fmt_num(hz)} Hz, T = {_fmt_num(hz/2)} s"
        add(10, f"A pendulum oscillates {osc} times in {secs} seconds. Find its frequency ($f$) and time period ($T$).",
            ans, [d1, d2, d3], 2,
            f"Frequency $f = \\frac{{{osc}}}{{{secs}}} = {_fmt_num(hz)}\\text{{ Hz}}$; Time period $T = \\frac{{1}}{{f}} = {_fmt_num(tp)}\\text{{ s}}$.")
    add(10, "If the amplitude of a vibrating drum membrane becomes $3$ times its original value while frequency stays unchanged, how does loudness change?",
        "Loudness increases by a factor of $9$ ($\\text{Loudness} \\propto \\text{Amplitude}^2$), while pitch stays unchanged",
        ["Loudness triples ($3\\times$) and pitch also triples", "Loudness drops to $1/9$th while frequency increases", "Loudness remains unchanged because only pitch depends on amplitude"], 2,
        "Loudness is proportional to the square of amplitude ($3^2 = 9$); pitch depends on frequency.")

    # Ch 11: Chemical Effects of Electric Current
    add(11, "When electroplating a steel iron spoon with copper using $\\text{CuSO}_4$ solution, which electrode should the spoon be connected to?",
        "Negative terminal (cathode), with a pure copper plate as anode (+)",
        ["Positive terminal (anode), with a pure copper plate as cathode ($-$)", "Either terminal interchangeably using AC mains", "Disconnected inside the beaker while graphite rods touch both leads"], 1,
        "Positively charged $\\text{Cu}^{2+}$ ions migrate toward the negative cathode and deposit cleanly onto the iron spoon.")
    add(11, "Why can a Light Emitting Diode (LED) detect weak electrical conduction in lemon juice or tap water when a normal filament bulb fails to glow?",
        "An LED lights up even with tiny microampere/milliampere currents that are too weak to heat a bulb filament red-hot",
        ["LEDs manufacture electricity chemically inside pure distilled water", "Filament bulbs work only with magnetic AC currents", "LEDs increase the battery voltage by $10\\times$"], 1,
        "Weak electrolytes conduct small currents insufficient to heat tungsten filaments, whereas LEDs respond to small forward current (longer lead = $+$).")

    # Ch 12: Some Natural Phenomena
    add(12, "An earthquake of magnitude $6$ on the Richter scale releases how much more destructive energy than an earthquake of magnitude $4$?",
        "$1000$ times more destructive energy", ["$2$ times more energy", "$1.5$ times more energy", "$100$ times more energy"], 2,
        "NCERT Ch 12 notes the Richter scale is non-linear (logarithmic): an increase of $2$ in magnitude corresponds to $1000\\times$ greater destructive energy.")
    add(12, "What causes gold/aluminium foil strips of a simple electroscope to diverge when touched by a charged glass rod, and why is a copper lightning conductor mounted atop tall buildings?",
        "Like charges transferred to both strips repel each other; a lightning conductor safely channels cloud discharge straight into deep wet earth",
        ["Opposite magnetic poles attract foil outward; lightning rod pushes clouds horizontally away", "Heat expands dry paper; lightning rod stores thunder energy inside roof tanks", "Static charge freezes glass rods; conductor insulates walls with rubber"], 1,
        "Same-sign charges repel; thick copper rod grounded deep in soil gives lightning an easy discharge path bypassing the building.")

    # Ch 13: Light (Reflection & multiple images numericals!)
    for glanc_angle in [30, 35, 25, 40]:
        i_ang = 90 - glanc_angle
        tot_ang = 2 * i_ang
        ans, dist = _unique_num_distractors(float(i_ang), [float(glanc_angle), float(tot_ang), float(90 + glanc_angle)], "deg", allow_negative=False)
        add(13, f"A ray of light strikes a plane mirror making an angle of {glanc_angle} degrees WITH THE MIRROR SURFACE. What is the angle of reflection?",
            ans, dist, 2,
            f"Angle of incidence is measured from the normal: $i = 90^\\circ - {glanc_angle}^\\circ = {i_ang}^\\circ$. By law of reflection, $r = i = {i_ang}^\\circ$ (angle between rays $= {tot_ang}^\\circ$).")

    for mirror_angle in [60, 45, 90, 30]:
        n_img = (360 // mirror_angle) - 1
        ans, dist = _unique_num_distractors(float(n_img), [float(360 // mirror_angle), float(n_img + 2), float(n_img - 1)], "images", allow_negative=False)
        add(13, f"Two plane mirrors are placed at an angle of {mirror_angle} degrees to each other (as in a kaleidoscope). How many images of a coin placed symmetrically between them are seen?",
            ans, dist, 2, f"Number of images $= \\frac{{360^\\circ}}{{{mirror_angle}^\\circ}} - 1 = {n_img}$ images.")

    add(13, "Differentiate retinal rods and cones in the human eye, and identify the spot where no vision is possible.",
        "Rods sense dim light intensity; cones sense bright light and colour; no sensory cells exist at the blind spot (optic nerve junction)",
        ["Cones sense dim darkness; rods detect primary RGB colour; iris is the blind spot", "Cornea detects dim stars; pupil perceives colours; fovea has zero vision", "Rods regulate focal length; cones open eyelids; sclera is the blind spot"], 1,
        "At the optic nerve exit point (blind spot), there are no photoreceptors.")

    return p


# =============================================================================
# CLASS 8 & CLASS 9 MATHEMATICS NUMERICAL GENERATORS
# =============================================================================

def _maths_8_problems() -> list[NcertProblem]:
    p: list[NcertProblem] = []
    add = lambda ch, pr, co, di, df, ex: p.append(_mk(8, "maths", ch, pr, co, di, df, ex))

    # Ch 1: Rational Numbers
    add(1, "Find the additive inverse and multiplicative inverse (reciprocal) of $-\\frac{5}{8}$ respectively.",
        "$+\\frac{5}{8}$ and $-\\frac{8}{5}$", ["$+\\frac{8}{5}$ and $-\\frac{5}{8}$", "$-\\frac{5}{8}$ and $+\\frac{8}{5}$", "$0$ and $+\\frac{8}{5}$"], 1,
        "Additive inverse changes sign ($+5/8$ gives sum $0$); reciprocal keeps the negative sign ($-8/5$ gives product $1$).")
    add(1, "Multiply $\\frac{6}{13}$ by the reciprocal of $-\\frac{7}{16}$.",
        "$-\\frac{96}{91}$", ["$-\\frac{42}{208}$", "$+\\frac{96}{91}$", "$-\\frac{91}{96}$"], 2,
        "$\\frac{6}{13} \\times \\left(-\\frac{16}{7}\\right) = -\\frac{96}{91}$.")
    add(1, "By what rational number should $-\\frac{33}{8}$ be divided to get $-\\frac{11}{2}$?",
        "$\\frac{3}{4}$", ["$-\\frac{3}{4}$", "$\\frac{4}{3}$", "$\\frac{121}{16}$"], 2,
        "$\\left(-\\frac{33}{8}\\right) \\div x = -\\frac{11}{2} \\Rightarrow x = \\frac{33}{8} \\times \\frac{2}{11} = \\frac{3}{4}$.")

    # Ch 2: Linear Equations in One Variable
    for a, b, c in [(2, -3, 11), (5, 7, 32), (3, -5, 16), (4, 9, 37), (7, -9, 12)]:
        x = (c - b) / a
        ans, dist = _unique_num_distractors(x, [(c + b) / a, (b - c) / a, x + 2])
        sign_b = f"+ {b}" if b >= 0 else f"- {abs(b)}"
        add(2, f"Solve the linear equation: ${a}x {sign_b} = {c}$.",
            ans, dist, 1, f"${a}x = {c - b} \\Rightarrow x = \\frac{{{c - b}}}{{{a}}} = {_fmt_num(x)}$.")
    for p_diff, n_sum in [(10, 74), (15, 95), (12, 84)]:
        smaller = (n_sum - p_diff) / 2.0
        ans, dist = _unique_num_distractors(smaller, [smaller + p_diff, n_sum / 2.0, smaller - 2])
        add(2, f"Sum of two numbers is {n_sum}. One exceeds the other by {p_diff}. What is the smaller number?",
            ans, dist, 2, f"$x + (x + {p_diff}) = {n_sum} \\Rightarrow 2x = {n_sum - p_diff} \\Rightarrow x = {_fmt_num(smaller)}$.")
    for l_p, w_p, perim in [(2, 1, 150), (3, 2, 120)]:
        unit = perim / (2 * (l_p + w_p))
        length = l_p * unit
        breadth = w_p * unit
        add(2, f"A rectangular pool has perimeter {perim} m and its length and breadth are in ratio ${l_p}:{w_p}$. Find its dimensions.",
            f"Length = {_fmt_num(length)} m, Breadth = {_fmt_num(breadth)} m",
            [f"Length = {_fmt_num(length*2)} m, Breadth = {_fmt_num(breadth*2)} m",
             f"Length = {_fmt_num(breadth)} m, Breadth = {_fmt_num(length)} m",
             f"Length = {_fmt_num(length+5)} m, Breadth = {_fmt_num(breadth+5)} m"], 2,
            f"$2({l_p}k + {w_p}k) = {perim} \\Rightarrow k = {_fmt_num(unit)}$ -> ${_fmt_num(length)}\\text{{ m}}$ by ${_fmt_num(breadth)}\\text{{ m}}$.")

    # Ch 3: Understanding Quadrilaterals
    for n_sides in [5, 6, 8, 9, 10, 12, 15]:
        ext = 360.0 / n_sides
        ans, dist = _unique_num_distractors(ext, [180.0 - ext, 180.0 / n_sides, ext * 2], "deg", allow_negative=False)
        add(3, f"Find the measure of each exterior angle of a regular polygon with {n_sides} sides.",
            ans, dist, 1, f"Sum of exterior angles is $360^\\circ$, so each $= \\frac{{360^\\circ}}{{{n_sides}}} = {_fmt_num(ext)}^\\circ$.")
    for ext_ang in [24, 30, 40, 45]:
        sides = 360 // ext_ang
        ans, dist = _unique_num_distractors(float(sides), [float(180 // ext_ang), float(sides + 2), float(sides - 2)], "sides", allow_negative=False)
        add(3, f"How many sides does a regular polygon have if each of its exterior angles measures {ext_ang} degrees?",
            ans, dist, 2, f"Number of sides $n = \\frac{{360^\\circ}}{{{ext_ang}^\\circ}} = {sides}$.")

    # Ch 4: Data Handling (Probability & Pie Chart Angles)
    for num, tot, desc in [(15, 36, "sleeping/sports slice"), (9, 36, "science club"), (12, 36, "maths club"), (6, 24, "music group")]:
        deg = (num / tot) * 360.0
        ans, dist = _unique_num_distractors(deg, [(num / tot) * 100.0, 360.0 - deg, deg / 2.0], "deg", allow_negative=False)
        add(4, f"In a survey of {tot} students, {num} preferred {desc}. What central angle does this represent on a pie chart?",
            ans, dist, 1, f"Central angle $= \\frac{{{num}}}{{{tot}}}\\times 360^\\circ = {_fmt_num(deg)}^\\circ$.")
    add(4, "A box contains $4$ red, $5$ green, and $3$ blue marbles. One marble is drawn at random. What is the probability that it is NOT green?",
        "$\\frac{7}{12}$", ["$\\frac{5}{12}$", "$\\frac{1}{3}$", "$\\frac{1}{4}$"], 2,
        "Non-green marbles $= 4 + 3 = 7$ out of $12$, so $P = \\frac{7}{12}$.")

    # Ch 5: Squares and Square Roots
    for n in [12, 18, 32, 48, 50, 72]:
        temp, mult = n, 1
        d = 2
        while d * d <= temp:
            cnt = 0
            while temp % d == 0:
                temp //= d
                cnt += 1
            if cnt % 2 == 1:
                mult *= d
            d += 1
        if temp > 1:
            mult *= temp
        sqrt_n = int(math.isqrt(n * mult))
        ans = f"Smallest multiplier = {mult}; square root = {sqrt_n}"
        add(5, f"Find the smallest natural number by which {n} must be multiplied so the product becomes a perfect square, and find its square root.",
            ans, [f"Smallest multiplier = {mult*2}; square root = {sqrt_n*2}",
                  f"Smallest multiplier = {mult}; square root = {sqrt_n+2}",
                  f"Smallest multiplier = {mult+1}; square root = {sqrt_n+1}"], 2,
            f"Prime factorise {n}; multiplying by unpaired prime factor {mult} gives ${n*mult} = {sqrt_n}^2$.")

    # Ch 6: Cubes and Cube Roots
    for root in [12, 13, 14, 15, 16, 18, 21]:
        cube = root**3
        ans, dist = _unique_num_distractors(float(root), [float(root + 2), float(root - 2), float(root + 10)], "", allow_negative=False)
        add(6, f"Find the cube root of {cube} by prime factorisation or unit-digit estimation.",
            ans, dist, 2, f"${root}^3 = {cube}$, so $\\sqrt[3]{{{cube}}} = {root}$.")
    for n, mult in [(24, 9), (72, 3), (100, 10), (135, 25)]:
        ans, dist = _unique_num_distractors(float(mult), [float(mult * 2), 3.0 if mult != 3 else 5.0, float(n)], "", allow_negative=False)
        add(6, f"Find the smallest natural number by which {n} must be multiplied to obtain a perfect cube.",
            ans, dist, 2, f"Group prime factors of {n} in triplets; multiplying by {mult} gives ${n*mult}$, a perfect cube.")

    # Ch 7: Comparing Quantities (Discount, GST, Compound Interest)
    for mp, disc_pct in [(840, 15), (1200, 20), (1500, 12), (2500, 10)]:
        sp = mp * (1.0 - disc_pct / 100.0)
        ans, dist = _unique_num_distractors(sp, [mp - disc_pct, mp * disc_pct / 100.0, mp * (1 + disc_pct / 100.0)], "Rs", allow_negative=False)
        add(7, f"An item marked at Rs {mp} is sold at a {disc_pct}% discount. Calculate its selling price.",
            ans, dist, 1, f"Discount $= {disc_pct}\\% \\times {mp} = {_fmt_num(mp*disc_pct/100)}$ Rs, so $SP = {_fmt_num(sp)}\\text{{ Rs}}$.")
    for p_amt, rate, yrs in [(10000, 10, 2), (8000, 5, 2), (12000, 10, 2)]:
        amt = p_amt * ((1.0 + rate / 100.0) ** yrs)
        ci = amt - p_amt
        si = (p_amt * rate * yrs) / 100.0
        ans, dist = _unique_num_distractors(ci, [si, amt, ci + 200], "Rs", allow_negative=False)
        add(7, f"Calculate the compound interest (compounded annually) on Rs {p_amt} for {yrs} years at {rate}% per annum.",
            ans, dist, 3, f"$A = {p_amt}(1 + {rate}/100)^{yrs} = {_fmt_num(amt)}\\text{{ Rs}}$, so $CI = A - P = {_fmt_num(ci)}\\text{{ Rs}}$.")

    # Ch 8 & Ch 12: Algebraic Expressions & Factorisation
    add(8, "Use a suitable identity to evaluate $(103)^2$ and $(99)^2$ respectively.",
        "$10609$ and $9801$", ["$10009$ and $9901$", "$10309$ and $9899$", "$10609$ and $9901$"], 1,
        "$(100+3)^2 = 10000 + 600 + 9 = 10609$; $(100-1)^2 = 10000 - 200 + 1 = 9801$.")
    for p_val, q_val in [(102, 98), (105, 95), (53, 47)]:
        mid = (p_val + q_val) // 2
        diff = (p_val - q_val) // 2
        prod = mid * mid - diff * diff
        ans, dist = _unique_num_distractors(float(prod), [float(mid * mid + diff * diff), float(prod - 10), float(prod + 20)], "", allow_negative=False)
        add(8, f"Using the identity $(a+b)(a-b) = a^2 - b^2$, find ${p_val} \\times {q_val}$.",
            ans, dist, 2, f"$({mid}+{diff})({mid}-{diff}) = {mid}^2 - {diff}^2 = {mid**2} - {diff**2} = {prod}$.")
    for r1, r2 in [(3, 5), (4, 6), (2, 7), (3, -5)]:
        b_coef = r1 + r2
        c_coef = r1 * r2
        sign_b = f"+ {b_coef}" if b_coef >= 0 else f"- {abs(b_coef)}"
        sign_c = f"+ {c_coef}" if c_coef >= 0 else f"- {abs(c_coef)}"
        f1 = f"(x {'+' if r1 >= 0 else '-'} {abs(r1)})"
        f2 = f"(x {'+' if r2 >= 0 else '-'} {abs(r2)})"
        ans_f = f"{f1}{f2}"
        d1 = f"(x {'-' if r1 >= 0 else '+'} {abs(r1)})(x {'-' if r2 >= 0 else '+'} {abs(r2)})"
        d2 = f"(x + {abs(r1+1)})(x + {abs(r2)})"
        d3 = f"(x + {abs(b_coef)})(x + 1)"
        add(12, f"Factorise the quadratic expression $x^2 {sign_b}x {sign_c}$.",
            ans_f, [d1, d2, d3], 2, f"Splitting the middle term with {r1} and {r2} gives ${ans_f}$.")

    # Ch 9: Mensuration
    for d1, d2 in [(10, 8), (12, 16), (14, 10), (7.5, 12)]:
        area = 0.5 * d1 * d2
        ans, dist = _unique_num_distractors(area, [float(d1 * d2), 2.0 * (d1 + d2), area / 2.0], "cm^2", allow_negative=False)
        add(9, f"Find the area of a rhombus whose diagonals have lengths {d1} cm and {d2} cm.",
            ans, dist, 1, f"Area $= \\frac{{1}}{{2}} d_1 d_2 = \\frac{{1}}{{2}}({d1})({d2}) = {_fmt_num(area)}\\text{{ cm}}^2$.")
    for r_cyl, h_cyl in [(7, 10), (7, 20), (14, 10)]:
        tsa = 2 * (22 / 7) * r_cyl * (r_cyl + h_cyl)
        csa = 2 * (22 / 7) * r_cyl * h_cyl
        ans, dist = _unique_num_distractors(tsa, [csa, (22 / 7) * r_cyl * r_cyl * h_cyl, tsa / 2.0], "cm^2", allow_negative=False)
        add(9, f"A closed cylindrical tank has radius {r_cyl} cm and height {h_cyl} cm. Calculate its total surface area ($\\pi = 22/7$).",
            ans, dist, 2, f"$\\text{{TSA}} = 2\\pi r(r + h) = 2\\times\\frac{{22}}{{7}}\\times {r_cyl}\\times ({r_cyl+h_cyl}) = {_fmt_num(tsa)}\\text{{ cm}}^2$.")

    # Ch 10: Exponents and Powers
    add(10, "Evaluate $(3^{-1} + 4^{-1} + 5^{-1})^0$ and express $0.0000073$ in standard scientific form.",
        "$1$ and $7.3 \\times 10^{-6}$", ["$0$ and $7.3 \\times 10^{-5}$", "$\\frac{47}{60}$ and $7.3 \\times 10^{-6}$", "$1$ and $73 \\times 10^{-6}$"], 1,
        "Any non-zero base to power $0$ equals $1$; shifting decimal $6$ places right gives $7.3 \\times 10^{-6}$.")
    for e1, e2, e3 in [(5, -3, 2), (4, -6, 3)]:
        net = e1 + e2 - e3
        add(10, f"Simplify $2^{{{e1}}} \\times 2^{{{e2}}} \\div 2^{{{e3}}}$ as a single power of $2$.",
            f"$2^{{{net}}}$", [f"$2^{{{e1 - e2 + e3}}}$", f"$2^{{{e1 + e2 + e3}}}$", f"$4^{{{net}}}$"], 2,
            f"Using $a^m \\cdot a^n / a^p = a^{{m+n-p}}$: ${e1} + ({e2}) - {e3} = {net}$, so $2^{{{net}}}$.")

    # Ch 11: Direct and Inverse Proportions
    for workers1, days1, workers2 in [(15, 48, 30), (12, 10, 15), (20, 18, 12)]:
        days2 = (workers1 * days1) / workers2
        ans, dist = _unique_num_distractors(days2, [(workers2 * days1) / workers1, days1 + (workers1 - workers2), days2 * 2.0], "days", allow_negative=False)
        add(11, f"If {workers1} workers can build a wall in {days1} days, how many days will {workers2} workers working at the same pace take (inverse proportion)?",
            ans, dist, 2, f"Inverse proportion $x_1 y_1 = x_2 y_2$: $y_2 = \\frac{{{workers1}\\times {days1}}}{{{workers2}}} = {_fmt_num(days2)}\\text{{ days}}$.")

    # Ch 13: Introduction to Graphs
    add(13, "On a Cartesian coordinate grid, a point lies at $(0, 5)$. Where is it located, and which coordinate is always $0$ for every point on the x-axis?",
        "On the positive y-axis; the y-coordinate (ordinate) is $0$ on the x-axis",
        ["On the positive x-axis; the x-coordinate is $0$ on the x-axis", "In Quadrant I; both coordinates are equal on the x-axis", "At the origin; the x-coordinate is $5$"], 1,
        "Zero x-coordinate ($x=0$) places $(0,5)$ directly on the y-axis; points along the x-axis have height $y=0$.")

    return p


# =============================================================================
# CLASS 9 MATHEMATICS NUMERICAL GENERATORS (Chapters 1-12!)
# =============================================================================

def _maths_9_problems() -> list[NcertProblem]:
    p: list[NcertProblem] = []
    add = lambda ch, pr, co, di, df, ex: p.append(_mk(9, "maths", ch, pr, co, di, df, ex))

    # Ch 1: Number Systems
    add(1, "Express $0.\\overline{6}$ ($0.6666\\dots$) as a rational fraction $\\frac{p}{q}$ in simplest form.",
        "$\\frac{2}{3}$", ["$\\frac{3}{5}$", "$\\frac{6}{10}$", "$\\frac{6}{11}$"], 1,
        "Let $x = 0.666\\dots \\Rightarrow 10x = 6.666\\dots$; subtracting gives $9x = 6 \\Rightarrow x = \\frac{6}{9} = \\frac{2}{3}$.")
    add(1, "Rationalise the denominator of $\\frac{1}{\\sqrt{7} - \\sqrt{6}}$.",
        "$\\sqrt{7} + \\sqrt{6}$", ["$\\sqrt{7} - \\sqrt{6}$", "$\\frac{\\sqrt{7} + \\sqrt{6}}{13}$", "$\\sqrt{7} + \\sqrt{6} - 1$"], 2,
        "Multiply numerator and denominator by $\\sqrt{7} + \\sqrt{6}$: denominator becomes $(\\sqrt{7})^2 - (\\sqrt{6})^2 = 7 - 6 = 1$.")
    for base, denom_exp in [(64, 2), (32, 5), (125, 3), (16, 4)]:
        root_val = round(base ** (1.0 / denom_exp))
        ans, dist = _unique_num_distractors(float(root_val), [float(base // denom_exp), float(root_val * 2), float(root_val + 1)], "", allow_negative=False)
        add(1, f"Evaluate ${base}^{{1/{denom_exp}}}$.", ans, dist, 1,
            f"${root_val}^{{{denom_exp}}} = {base}$, so $({base})^{{1/{denom_exp}}} = {root_val}$.")

    # Ch 2: Polynomials (Remainder & Factor Theorem)
    for k_root, c_const in [(1, 3), (2, 1), (-1, 4)]:
        # p(x) = x^2 - 5x + c_const -> p(k_root)
        val = k_root * k_root - 5 * k_root + c_const
        ans, dist = _unique_num_distractors(float(val), [float(-val), float(k_root * k_root + 5 * k_root + c_const), float(val + 3)])
        sign_k = f"- {k_root}" if k_root >= 0 else f"+ {abs(k_root)}"
        add(2, f"By the Remainder Theorem, find the remainder when $p(x) = x^2 - 5x + {c_const}$ is divided by $(x {sign_k})$.",
            ans, dist, 2, f"Remainder equals $p({k_root}) = ({k_root})^2 - 5({k_root}) + {c_const} = {val}$.")
    for x_num, y_num in [(105, 106), (95, 96)]:
        prod = x_num * y_num
        ans, dist = _unique_num_distractors(float(prod), [float(prod - 10), float(prod + 100), float(prod - 1)], "", allow_negative=False)
        add(2, f"Evaluate ${x_num} \\times {y_num}$ using $(x+a)(x+b) = x^2 + (a+b)x + ab$.",
            ans, dist, 1, f"Using $100$ as base gives ${prod}$.")

    # Ch 3: Coordinate Geometry
    for x_c, y_c, quad in [(-4, 3, "II"), (5, -2, "IV"), (-3, -7, "III"), (6, 4, "I")]:
        add(3, f"In which quadrant does the point $({x_c}, {y_c})$ lie, and what is its perpendicular distance from the x-axis?",
            f"Quadrant {quad}; distance from x-axis = {abs(y_c)} units",
            [f"Quadrant {quad}; distance from x-axis = {abs(x_c)} units",
             "Quadrant I; distance = 0 units",
             f"Quadrant {'III' if quad == 'II' else 'II'}; distance = {abs(y_c)} units"], 1,
            f"Sign of $({x_c}, {y_c})$ places it in Quadrant {quad}; vertical distance from x-axis equals $|y| = {abs(y_c)}$.")

    # Ch 4: Linear Equations in Two Variables
    for k_coef, x_sol, y_sol in [(1, 2, 1), (2, 1, 2), (3, 2, -1)]:
        # 2x + 3y = rhs
        rhs = 2 * x_sol + 3 * y_sol
        ans, dist = _unique_num_distractors(float(rhs), [float(rhs + 2), float(2 * y_sol + 3 * x_sol), float(rhs - 3)])
        add(4, f"If $x = {x_sol}, y = {y_sol}$ is a solution of the equation $2x + 3y = k$, find the value of $k$.",
            ans, dist, 1,
            f"Substituting $x={x_sol}, y={y_sol}$ gives $k = 2({x_sol}) + 3({y_sol}) = {rhs}$.")

    # Ch 5 & Ch 6: Euclid's Geometry & Lines and Angles
    add(5, "According to Euclid's Axioms, if equals are subtracted from equals, what is the result, and how does a line differ from a line segment?",
        "The remainders are equal; a line extends endlessly in both directions while a segment has two fixed endpoints",
        ["Remainders become double; a line has one endpoint", "Remainders are always zero; segments extend infinitely", "Axioms apply only to curved circles"], 1,
        "Euclid's Axiom 3 states subtracting equals from equals leaves equal remainders.")
    for ratio_a, ratio_b in [(2, 3), (4, 5), (1, 2), (5, 7)]:
        ang_b = 180.0 * ratio_b / (ratio_a + ratio_b)
        ang_a = 180.0 - ang_b
        ans, dist = _unique_num_distractors(ang_b, [ang_a, 90.0 * ratio_b / (ratio_a + ratio_b), 360.0 * ratio_b / (ratio_a + ratio_b)], "deg", allow_negative=False)
        add(6, f"Two supplementary angles on a straight line (linear pair) are in the ratio ${ratio_a}:{ratio_b}$. Find the larger angle.",
            ans, dist, 2, f"${ratio_a}k + {ratio_b}k = 180^\\circ \\Rightarrow k = {_fmt_num(180/(ratio_a+ratio_b))}^\\circ$, so larger $= {_fmt_num(ang_b)}^\\circ$.")
    for p_deg, q_deg in [(50, 70), (45, 65), (38, 82)]:
        ext_d = p_deg + q_deg
        ans, dist = _unique_num_distractors(float(ext_d), [float(180 - ext_d), float(q_deg), float(90 - p_deg)], "deg", allow_negative=False)
        add(6, f"In a triangle, two interior opposite angles measure {p_deg} degrees and {q_deg} degrees. Find the measure of the exterior angle at the third vertex.",
            ans, dist, 1, f"Exterior angle equals sum of interior opposite angles: ${p_deg}^\\circ + {q_deg}^\\circ = {ext_d}^\\circ$.")

    # Ch 7 & Ch 8: Triangles & Quadrilaterals
    for vertex_ang in [40, 50, 70, 80]:
        base_ang = (180 - vertex_ang) / 2.0
        ans, dist = _unique_num_distractors(base_ang, [float(180 - vertex_ang), float(vertex_ang), base_ang / 2.0], "deg", allow_negative=False)
        add(7, f"In an isosceles triangle $ABC$ with $AB = AC$, the vertex angle $\\angle A = {vertex_ang}^\\circ$. Find each equal base angle $\\angle B$ and $\\angle C$.",
            ans, dist, 1, f"$\\angle B = \\angle C = \\frac{{180^\\circ - {vertex_ang}^\\circ}}{{2}} = {_fmt_num(base_ang)}^\\circ$.")
    for a1, a2, a3, a4 in [(3, 5, 9, 13), (2, 3, 5, 8)]:
        tot = a1 + a2 + a3 + a4
        largest = 360.0 * a4 / tot
        ans, dist = _unique_num_distractors(largest, [360.0 * a3 / tot, 180.0 * a4 / tot, largest - 20], "deg", allow_negative=False)
        add(8, f"The angles of a quadrilateral are in the ratio ${a1}:{a2}:{a3}:{a4}$. Calculate the measure of its largest angle.",
            ans, dist, 2, f"Sum of interior angles $= 360^\\circ$. Largest angle $= \\frac{{{a4}}}{{{tot}}}\\times 360^\\circ = {_fmt_num(largest)}^\\circ$.")
    add(8, "In triangle $ABC$, $D$ and $E$ are midpoints of sides $AB$ and $AC$ respectively. If $BC = 14.6\\text{ cm}$, find the length of segment $DE$ using the Mid-point Theorem.",
        "$7.3\\text{ cm}$ (and $DE \\parallel BC$)", ["$29.2\\text{ cm}$", "$14.6\\text{ cm}$", "$4.8\\text{ cm}$"], 1,
        "By the Mid-point Theorem, $DE \\parallel BC$ and $DE = \\frac{1}{2} BC = 7.3\\text{ cm}$.")

    # Ch 9: Circles (Even though missing in rationalised iemh1 PDF, 100% needed for curriculum.py Ch 9!)
    for center_ang in [80, 100, 120, 140]:
        sub_ang = center_ang // 2
        ans, dist = _unique_num_distractors(float(sub_ang), [float(center_ang), float(180 - center_ang), float(center_ang * 2)], "deg", allow_negative=False)
        add(9, f"An arc $AB$ of a circle subtends an angle of {center_ang} degrees at the centre $O$. Find the angle subtended by the same arc at any point $C$ on the remaining part of the circle.",
            ans, dist, 1, f"Angle at centre is double the angle at circumference: $\\angle ACB = \\frac{{{center_ang}^\\circ}}{{2}} = {sub_ang}^\\circ$.")
    for opp_a in [72, 85, 110, 64]:
        opp_c = 180 - opp_a
        ans, dist = _unique_num_distractors(float(opp_c), [float(opp_a), float(360 - opp_a), float(90 - opp_a)], "deg", allow_negative=False)
        add(9, f"In a cyclic quadrilateral $ABCD$, $\\angle A = {opp_a}^\\circ$. Find the opposite angle $\\angle C$.",
            ans, dist, 1, f"Opposite angles of a cyclic quadrilateral are supplementary: $\\angle C = 180^\\circ - {opp_a}^\\circ = {opp_c}^\\circ$.")
    add(9, "A chord of length $8\\text{ cm}$ lies at a perpendicular distance of $3\\text{ cm}$ from the centre of a circle. Find the radius of the circle.",
        "$5\\text{ cm}$", ["$7\\text{ cm}$", "$4\\text{ cm}$", "$6\\text{ cm}$"], 2,
        "Perpendicular from centre bisects the chord into $4\\text{ cm}$. By Pythagoras: $r = \\sqrt{4^2 + 3^2} = 5\\text{ cm}$.")

    # Ch 10: Heron's Formula
    for side_a, side_b, side_c, area_ex in [(13, 14, 15, 84), (3, 4, 5, 6), (5, 12, 13, 30), (6, 8, 10, 24), (8, 15, 17, 60)]:
        s_semi = (side_a + side_b + side_c) / 2.0
        ans, dist = _unique_num_distractors(float(area_ex), [s_semi, float(side_a + side_b + side_c), float(area_ex * 2)], "cm^2", allow_negative=False)
        add(10, f"Find the area of a triangle with sides {side_a} cm, {side_b} cm, and {side_c} cm using Heron's formula.",
            ans, dist, 2, f"$s = \\frac{{{side_a}+{side_b}+{side_c}}}{{2}} = {_fmt_num(s_semi)}\\text{{ cm}}$, $\\text{{Area}} = \\sqrt{{s(s-a)(s-b)(s-c)}} = {area_ex}\\text{{ cm}}^2$.")
    for eq_side in [4, 6, 8, 10]:
        coef = (eq_side * eq_side) // 4
        add(10, f"Find the exact area of an equilateral triangle of side {eq_side} cm.",
            f"${coef}\\sqrt{{3}}\\text{{ cm}}^2$",
            [f"${eq_side*eq_side}\\sqrt{{3}}\\text{{ cm}}^2$", f"${coef*2}\\sqrt{{3}}\\text{{ cm}}^2$", f"${coef}\\sqrt{{2}}\\text{{ cm}}^2$"], 2,
            f"$\\text{{Area}} = \\frac{{\\sqrt{{3}}}}{{4}} a^2 = \\frac{{{eq_side}^2}}{{4}}\\sqrt{{3}} = {coef}\\sqrt{{3}}\\text{{ cm}}^2$.")

    # Ch 11: Surface Areas and Volumes (Cone, Sphere, Hemisphere)
    for r_c, h_c, l_c in [(7, 24, 25), (3, 4, 5), (6, 8, 10)]:
        csa = (22 / 7) * r_c * l_c
        vol = (1 / 3) * (22 / 7) * r_c * r_c * h_c
        ans, dist = _unique_num_distractors(csa, [(22 / 7) * r_c * h_c, csa * 2.0, vol], "cm^2", allow_negative=False)
        add(11, f"A right circular cone has base radius {r_c} cm and vertical height {h_c} cm (so slant height $l = {l_c}\\text{{ cm}}$). Calculate its curved surface area ($\\pi = 22/7$).",
            ans, dist, 2, f"$\text{{CSA}} = \\pi r l = \\frac{{22}}{{7}}\\times {r_c}\\times {l_c} = {_fmt_num(csa)}\\text{{ cm}}^2$.")
    for r_sph in [7, 14, 21]:
        sa = 4 * (22 / 7) * r_sph * r_sph
        ans, dist = _unique_num_distractors(sa, [2 * (22 / 7) * r_sph * r_sph, 3 * (22 / 7) * r_sph * r_sph, sa / 4.0], "cm^2", allow_negative=False)
        add(11, f"Calculate the surface area of a solid sphere of radius {r_sph} cm (use $\\pi = 22/7$).",
            ans, dist, 1, f"$\\text{{Surface area}} = 4\\pi r^2 = 4\\times\\frac{{22}}{{7}}\\times {r_sph}^2 = {_fmt_num(sa)}\\text{{ cm}}^2$.")

    # Ch 12: Statistics
    add(12, "In a grouped frequency histogram with varying class-interval widths ($10$–$15$, $15$–$25$, $25$–$45$), what must be adjusted on the vertical y-axis so bar areas stay proportional to frequency?",
        "Plot adjusted frequency density ($= \\frac{\\text{Class frequency}}{\\text{Class width}} \\times \\text{Minimum width}$)",
        ["Plot cumulative frequency squared on the x-axis", "Halve every bar width regardless of data range", "Replace bars with a scatter line ignoring frequency"], 2,
        "In a histogram, bar area represents frequency; uneven widths need proportional height adjustment.")
    add(12, "Find the class mark (midpoint) of the class interval $140$–$150$ and the range of data $\{12, 18, 9, 27, 34, 15\}$.",
        "Class mark = $145$; Range = $25$",
        ["Class mark = $10$; Range = $22$", "Class mark = $145$; Range = $34$", "Class mark = $144$; Range = $25$"], 1,
        "Class mark $= \\frac{140+150}{2} = 145$; Range $= \\max - \\min = 34 - 9 = 25$.")

    return p


def get_curated_ncert_problems(
    class_level: int | None = None,
    subject: str | None = None,
) -> list[NcertProblem]:
    """Return all curated/parameterized NCERT problems, optionally filtered."""
    all_problems = (
        _science_10_problems()
        + _science_9_problems()
        + _science_8_problems()
        + _maths_8_problems()
        + _maths_9_problems()
    )
    out: list[NcertProblem] = []
    for item in all_problems:
        if class_level is not None and item.class_level != class_level:
            continue
        if subject is not None and item.subject != subject.lower():
            continue
        out.append(item)
    return out

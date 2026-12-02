"""Language detection (English / Urdu / Roman Urdu) and LLM-based translation."""
from __future__ import annotations

import re

from . import config, llm

EN, UR, ROMAN_UR = "en", "ur", "roman_ur"
LANGUAGE_NAMES = {EN: "English", UR: "Urdu", ROMAN_UR: "Roman Urdu"}

_URDU_CHARS = re.compile(r"[؀-ۿݐ-ݿﭐ-﷿ﹰ-﻿]")

# Common Roman Urdu function words and verbs. Words that are also frequent English words
# ("main", "me", "to", "pass", "is") are deliberately left out to avoid false positives.
ROMAN_URDU_MARKERS = set("""
kya kia hai hain hay hy hoga hogi honge hota hoti hotay tha thi the thay ki ka ke kay ko se sy
mein mai mujhe mujhy mujhay mera meri mere hamara hamari humein aap ap apka aapka apki aapki apko aapko
kaise kaisay kese kesy kitni kitna kitne kitnay kab kahan kahaan kon kaun konsa kaunsa konsi kaunsi
thay
kis kisi kyun kyon kyu chahiye chahye chahiay batao btao bataen bataein bataye bataiye bata
karna krna karni krni karne krne karen kar kr karta karti sakta skta sakti skti sakte sktay sakty
aur ya nahi nahin nai liye lye wala wali walay wale milegi milega milti milta milenge lagegi lagega
lagti lagta lagein agar toh tou phir wapis wapas paise paisay rupay rupees saal mahina mahine
apna apni apne kuch sab sirf bhi abhi jab tak dena deni lena leni hun hoon ho jata jati jaye
dakhla dakhlay dakhle fees fiss imtihan wazifa taleem darkhwast
""".split()) - {"the", "ap", "jo"}   # Roman Urdu spellings that are also common English words


def detect_language(text: str) -> str:
    letters = [ch for ch in text if ch.isalpha()]
    if letters and sum(bool(_URDU_CHARS.match(ch)) for ch in letters) / len(letters) > 0.3:
        return UR
    tokens = re.findall(r"[a-z]+", text.lower())
    if not tokens:
        return EN
    hits = sum(t in ROMAN_URDU_MARKERS for t in tokens)
    # "fees" alone is common English; require two markers, or one in a very short query.
    strong_hits = sum(t in ROMAN_URDU_MARKERS and t != "fees" for t in tokens)
    if hits >= 2 and strong_hits >= 1 or (strong_hits >= 1 and len(tokens) <= 3):
        return ROMAN_UR
    return EN


# Urdu-script spellings of program/test acronyms. Replacing them before translation stops the
# model from guessing (e.g. it once turned "ایم ایس" into "IMS"). Longest entries first.
URDU_TERMS = {
    "پی ایچ ڈی": "PhD", "ایم فل": "MPhil", "ایم بی اے": "MBA", "بی بی اے": "BBA",
    "سی جی پی اے": "CGPA", "جی پی اے": "GPA", "ایف ایس سی": "FSc", "آئی سی ایس": "ICS",
    "اے لیول": "A-Level", "او لیول": "O-Level", "ایس اے ٹی": "SAT", "جی اے ٹی": "GAT",
    "ایم ایس": "MS", "بی ایس": "BS", "ایچ ای سی": "HEC",
}


def normalize_urdu_terms(text: str) -> str:
    for urdu, latin in sorted(URDU_TERMS.items(), key=lambda kv: -len(kv[0])):
        text = re.sub(rf"(?<![؀-ۿ]){urdu}(?![؀-ۿ])", f" {latin} ", text)
    return re.sub(r" {2,}", " ", text).strip()


def to_english(text: str, lang: str) -> str:
    """Translate a user question into English so retrieval runs against the English documents."""
    if lang == EN:
        return text
    if lang == UR:
        text = normalize_urdu_terms(text)
    system = (
        "You translate university admissions questions into English. "
        f"The input is written in {LANGUAGE_NAMES[lang]}. "
        "Translate the meaning faithfully into one clear English question. "
        "Keep program names (BS, MS, MBA, PhD, BBA), test names (CUT-AT, GAT, SAT), "
        "acronyms and numbers unchanged. Output only the English question, nothing else."
    )
    messages = [{"role": "system", "content": system}]
    for src, tgt in _QUERY_EXAMPLES[lang]:
        messages += [{"role": "user", "content": src}, {"role": "assistant", "content": tgt}]
    messages.append({"role": "user", "content": text})
    out = llm.chat(messages, model=config.TRANSLATE_MODEL, temperature=0.0)
    lines = [ln for ln in out.strip().strip('"').splitlines() if ln.strip()]
    return lines[0].strip() if lines else text


# Few-shot pairs: small local models translate far more reliably with worked examples.
_QUERY_EXAMPLES = {
    UR: [
        ("بی ایس سافٹ ویئر انجینئرنگ میں داخلے کی اہلیت کیا ہے؟",
         "What is the eligibility for admission to BS Software Engineering?"),
        ("کیا ہاسٹل کی سہولت موجود ہے اور اس کا کرایہ کتنا ہے؟",
         "Is a hostel facility available and how much does it cost?"),
        ("داخلہ ٹیسٹ کب ہوگا؟", "When will the admission test be held?"),
    ],
    ROMAN_UR: [
        ("BS software engineering mein admission ki eligibility kya hai?",
         "What is the eligibility for admission to BS Software Engineering?"),
        ("hostel available hai? kiraya kitna hai?",
         "Is a hostel available and how much does it cost?"),
        ("entry test kab hoga?", "When will the entry test be held?"),
    ],
}

_ANSWER_EXAMPLES = {
    UR: [
        ("- The hostel shared room costs PKR 45,000 per semester [1].\n"
         "- Applications close on July 5, 2027 [2].",
         "- ہاسٹل میں مشترکہ کمرے کا خرچ فی سمسٹر PKR 45,000 ہے [1]۔\n"
         "- درخواستیں جمع کرانے کی آخری تاریخ July 5, 2027 ہے [2]۔"),
        ("You must score at least 50% in the CUT-AT to be eligible [1].",
         "اہل ہونے کے لیے آپ کو CUT-AT میں کم از کم 50% نمبر حاصل کرنا ضروری ہیں [1]۔"),
    ],
    ROMAN_UR: [
        ("- The hostel shared room costs PKR 45,000 per semester [1].\n"
         "- Applications close on July 5, 2027 [2].",
         "- Hostel mein shared room ka kharcha PKR 45,000 per semester hai [1].\n"
         "- Applications jama karwane ki aakhri tareekh July 5, 2027 hai [2]."),
        ("You must score at least 50% in the CUT-AT to be eligible [1].",
         "Eligible hone ke liye aap ko CUT-AT mein kam az kam 50% marks lene zaroori hain [1]."),
    ],
}


_TARGET_STYLE = {
    UR: ("Urdu written in Urdu (Nastaliq / Arabic) script. Use simple, formal, "
         "grammatically correct Urdu as used in Pakistani university notices"),
    ROMAN_UR: ("Roman Urdu, i.e. Urdu language written with English (Latin) letters the way "
               "Pakistani students type on WhatsApp, e.g. 'Aap ki fee 145,000 rupay hai.' "
               "Do NOT write English sentences and do NOT use Urdu script"),
}


def from_english(text: str, lang: str) -> str:
    """Translate an English answer into the user's language, preserving facts and citations."""
    if lang == EN:
        return text
    system = (
        f"You are a professional translator. Translate the user's text into {_TARGET_STYLE[lang]}. "
        "Rules: keep every number, amount, percentage and date exactly as written (use Western "
        "digits 0-9); keep program and test names (BS Computer Science, MBA, CUT-AT, GAT, HEC, "
        "PKR) in English; keep citation markers like [1] and [2] exactly; keep the bullet-point "
        "layout. Output only the translation."
    )
    messages = [{"role": "system", "content": system}]
    for src, tgt in _ANSWER_EXAMPLES[lang]:
        messages += [{"role": "user", "content": src}, {"role": "assistant", "content": tgt}]
    messages.append({"role": "user", "content": text})
    out = llm.chat(messages, model=config.TRANSLATE_MODEL, temperature=0.0)
    if lang != ROMAN_UR or not _URDU_CHARS.search(out):
        return out
    # Small models sometimes drift into Urdu script mid-answer. Retry with a stricter prompt and
    # a little sampling; if it still mixes scripts, return the validated English answer, which a
    # Roman Urdu reader can follow, instead of unreadable mixed-script text.
    strict = messages[0]["content"] + (
        " IMPORTANT: every word must be written in English (Latin) letters a-z. Using any Urdu or "
        "Arabic letter is an error.")
    for _ in range(2):
        retry = llm.chat([{"role": "system", "content": strict}] + messages[1:],
                         model=config.TRANSLATE_MODEL, temperature=0.4)
        if not _URDU_CHARS.search(retry):
            return retry
    return text


NOT_FOUND_MESSAGES = {
    EN: ("I could not find this information in the official admissions documents. "
         "Please contact the Admissions Office (admissions@cut.example, Monday to Friday, "
         "9:00 AM to 4:00 PM)."),
    UR: ("معذرت، یہ معلومات سرکاری داخلہ دستاویزات میں موجود نہیں ہے۔ براہِ کرم ایڈمیشن آفس سے "
         "رابطہ کریں (admissions@cut.example، پیر تا جمعہ، صبح 9:00 سے شام 4:00 بجے تک)۔"),
    ROMAN_UR: ("Maazrat, yeh maloomat official admission documents mein mojood nahi hai. "
               "Barah-e-karam Admissions Office se rabta karein (admissions@cut.example, "
               "Monday se Friday, subah 9:00 se shaam 4:00 baje tak)."),
}

OUT_OF_SCOPE_MESSAGES = {
    EN: ("I am the CUT admissions assistant, so I can only answer questions about admissions: "
         "programs, eligibility, fees, scholarships, admission tests, deadlines and campus "
         "facilities."),
    UR: ("میں CUT کا داخلہ معاون ہوں، اس لیے صرف داخلوں سے متعلق سوالات کے جواب دے سکتا ہوں: "
         "پروگرامز، اہلیت، فیس، اسکالرشپس، داخلہ ٹیسٹ، آخری تاریخیں اور کیمپس سہولیات۔"),
    ROMAN_UR: ("Main CUT ka admissions assistant hoon, is liye sirf admission se mutaliq sawalon "
               "ke jawab de sakta hoon: programs, eligibility, fees, scholarships, admission test, "
               "deadlines aur campus facilities."),
}

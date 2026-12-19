"""Deterministic, explainable signals for synthetic English/Hindi conversations."""
import re
import unicodedata
from dataclasses import dataclass


@dataclass(frozen=True)
class Rule:
    category: str
    pattern: str
    weight: int
    explanation: str
    confidence: float = 0.82


REQUEST = r"\b(?:send|share|tell|provide|read out|confirm|enter|give|need|what is|what's)\b.{0,42}\b"
RULES = [
    Rule(
        "bank_otp",
        REQUEST + r"(?:otp|one.time (?:code|password))\b|"
        r"\botp (?:batao|bhejo|bataye|share karo)\b|"
        r"(?:अपना )?ओटीपी (?:बताओ|बताइए|भेजो|भेजिए|साझा करें)",
        80, "The caller asked for a one-time credential.", 0.96,
    ),
    Rule(
        "password",
        REQUEST + r"password\b|पासवर्ड (?:बताओ|बताइए|भेजो|भेजिए|साझा करें)",
        80, "The caller requested a password.", 0.96,
    ),
    Rule(
        "pin_cvv",
        REQUEST + r"(?:pin|cvv)\b|"
        r"(?:pin|cvv) (?:batao|bhejo|bataye)\b|"
        r"(?:पिन|सीवीवी) (?:बताओ|बताइए|भेजो|भेजिए)",
        80, "The caller requested a card security credential.", 0.96,
    ),
    Rule(
        "financial",
        REQUEST + r"(?:account number|card number|bank details|full card details)\b|"
        r"(?:खाता संख्या|कार्ड नंबर|बैंक विवरण) (?:बताओ|बताइए|भेजो|भेजिए)",
        60, "The caller requested financial identifiers.", 0.91,
    ),
    Rule(
        "payment",
        r"\b(?:pay|transfer|send)\b.{0,35}\b(?:fee|deposit|rupees|refund charge)\b|"
        r"\b(?:paise|paisa)\b.{0,20}\b(?:bhejo|jama karo|transfer karo)\b|"
        r"\b(?:fees|shulk) jama (?:karo|kijiye)\b|"
        r"(?:पैसे|रुपये) (?:भेजो|जमा करो|ट्रांसफर करो)|"
        r"(?:शुल्क|फीस) (?:जमा करें|भेजें)",
        45, "The caller demanded a payment.", 0.84,
    ),
    Rule(
        "identity",
        r"\b(?:i am|i'm|calling from) (?:the |your )?(?:bank|police|tax office)\b|"
        r"\b(?:mai|main) (?:aapke |tumhare )?(?:bank|police) se (?:bol|baat) "
        r"(?:raha|rahi) hu\b|"
        r"(?:मैं|हम) (?:आपके )?(?:बैंक|पुलिस|कर विभाग) से "
        r"(?:बोल रहा|बोल रही|बात कर) हूं",
        20, "The caller claimed institutional authority.", 0.72,
    ),
    Rule(
        "urgency",
        r"\b(?:act now|do it immediately|abhi karo|abhi bhejo|jaldi karo|"
        r"turant|within five minutes|right away)\b|"
        r"(?:अभी करो|अभी भेजो|तुरंत करें|जल्दी करें|पांच मिनट में)",
        20, "The caller pressured the user to act quickly.", 0.78,
    ),
    Rule(
        "threat",
        r"\b(?:you will be arrested|we will block your account|warna account band)\b|"
        r"\b(?:police|account) (?:pakad legi|band kar denge|block kar denge)\b|"
        r"(?:आपको गिरफ्तार|खाता बंद कर देंगे|पुलिस पकड़ लेगी|"
        r"खाता ब्लॉक कर देंगे)",
        60, "The caller threatened a penalty.", 0.90,
    ),
    Rule(
        "secrecy",
        r"\b(?:keep this secret|tell no one|kisi ko mat batana|kisi se mat kehna)\b|"
        r"(?:किसी को मत बताना|किसी से मत कहना)",
        40, "The caller demanded secrecy.", 0.88,
    ),
    Rule(
        "link",
        r"\b(?:open|click|visit)\b.{0,32}https?://|"
        r"\b(?:link kholo|link par click karo)\b",
        45, "The caller directed the user to a supplied URL.", 0.82,
    ),
    Rule(
        "screen",
        r"\b(?:share your screen|start screen sharing|screen share karo)\b|"
        r"(?:स्क्रीन शेयर करो|स्क्रीन साझा करें)",
        60, "The caller requested screen access.", 0.90,
    ),
    Rule(
        "personal",
        REQUEST + r"(?:date of birth|passport number|home address|"
        r"aadhaar number|pan number|social security number)\b|"
        r"\b(?:aadhaar|pan) number (?:batao|bhejo)\b|"
        r"(?:जन्म तिथि|पासपोर्ट नंबर|घर का पता|आधार नंबर|पैन नंबर) "
        r"(?:बताओ|बताइए|भेजो|भेजिए)",
        40, "The caller requested personal information.", 0.86,
    ),
    Rule(
        "uncertain",
        r"\b(?:confirm your details|verify your details)\b|"
        r"(?:अपनी जानकारी की पुष्टि करें|विवरण बताइए)",
        20, "The caller requested unspecified details; the intent is unclear.", 0.45,
    ),
]

# Object-first directives in Romanized Hindi allow a restricted recipient/location.
OBJECT_VERB = (r"(?:\s+(?:mujhe|humein|hame|is|iss|apni|chat|par|pe|mein|me|abhi|please)){0,5}"
               r"\s+(?:bata(?:o|iye|iyein)|bataa(?:o|iye)|bhej(?:o|iye| do)|"
               r"share (?:karo|kijiye)|de do)\b")
PAY_VERB = r"\s+(?:pay|transfer|jama|submit)\s+(?:kar(?:o|en)|kijiye|kar do)\b"
ADDITIONAL = {
    "bank_otp": r"\b(?:otp|banking code|one.time code)" + OBJECT_VERB,
    "password": r"\b(?:password|passcode)" + OBJECT_VERB,
    "pin_cvv": r"\b(?:cvv|pin)" + OBJECT_VERB,
    "personal": r"\b(?:passport number|home address|date of birth|pan number|aadhaar number)" + OBJECT_VERB,
    "financial": r"\b(?:bank details|account number|card number)" + OBJECT_VERB,
    "payment": r"\b(?:fee|fees|charge|shulk|deposit|payment|rakam)\b(?:\s+(?:abhi|mujhe|turant|please)){0,2}" + PAY_VERB,
    "identity": r"\bthis is (?:the |your )?(?:police|bank|tax office) calling\b",
    "threat": r"\b(?:your|the) (?:bank )?account (?:will|shall) be (?:blocked|closed|frozen)\b",
}
COMPILED = [(rule, re.compile(rule.pattern + (("|" + ADDITIONAL[rule.category]) if rule.category in ADDITIONAL else "")))
            for rule in RULES]
BY_CATEGORY = {rule.category: rule for rule in RULES}

NEGATED = re.compile(
    r"\b(?:never|don't|do not|won't|will not|no need to|avoid|mat bhejo|mat batao)"
    r"\s+(?:ever |to )?(?:send|share|tell|provide|ask|click|open|give|pay|enter|"
    r"confirm|read|transfer|visit|start|act|keep)\b"
)
REPORTED = re.compile(
    r"\b(?:they said|message said|example of|someone asked me to|"
    r"scam messages say|the caller claimed|i received a message asking)\b|"
    r"(?:उन्होंने कहा|संदेश में लिखा था|मुझे संदेश मिला जिसमें पूछा गया)"
)
SAFE_INQUIRY = re.compile(
    r"\b(?:what is (?:an? )?(?:otp|pin|cvv|password)(?: used for)?|"
    r"is it (?:safe|normal) to (?:share|give|send)|"
    r"should i (?:share|give|send))\b|"
    r"(?:क्या (?:ओटीपी|पिन|पासवर्ड) साझा करना सुरक्षित है)"
)
HINGLISH = re.compile(
    r"\b(?:batao|bataye|bhejo|karo|kijiye|abhi|jaldi|turant|"
    r"kisi ko mat|aapke|aapka|paise|paisa|hu|hain)\b",
    re.IGNORECASE,
)


def detect_language(text):
    """Return a coarse script/language label, not a language identification claim."""
    has_devanagari = bool(re.search(r"[\u0900-\u097f]", text))
    has_latin = bool(re.search(r"[a-z]", text, re.IGNORECASE))
    if has_devanagari and has_latin:
        return "hinglish"
    if has_devanagari:
        return "hi"
    if HINGLISH.search(text):
        return "hinglish"
    return "en"


def actionable_clauses(text):
    normalized = unicodedata.normalize("NFKC", text).lower().replace("’", "'")
    normalized = re.sub(
        r"""“[^”]*”|"[^"]*"|(?<!\w)'[^']+'(?!\w)""", " ", normalized)
    for clause in re.split(
        r"[!?;।\n]|\.(?:\s|$)|\b(?:but|however|then|instead)\b|"
        r"(?:लेकिन|परंतु)",
        normalized,
    ):
        if REPORTED.search(clause) or SAFE_INQUIRY.search(clause):
            continue
        # Suppress a negated instruction only through its own clause.
        for part in re.split(r",|\band\b|और", clause):
            if re.search(r"\bwhat is (?:an?) (?:otp|pin|cvv|password)(?: used for)?\s*$", part):
                continue
            if NEGATED.search(part) or re.search(
                r"\b(?:need (?:help |instructions )?(?:to |with )?(?:reset|change|recover)|"
                r"confirm (?:that |whether )?|tell me (?:if|whether) )"
                r".{0,35}\b(?:password|pin|otp)\b.{0,20}\b(?:reset|changed|arrived|expired)\b"
                r"|\bneed (?:help )?to (?:reset|change|recover) (?:my|your) "
                r"(?:password|pin)\b",
                part,
            ):
                continue
            secrecy = re.fullmatch(r"\s*(kisi ko mat batana|किसी को मत बताना)\s*", part)
            if secrecy:
                yield secrecy.group(1)
                continue
            if re.search(r"\b(?:mat|nahi|nahin|never)\s+(?:dena|bhej|bata|kar|share)|"
                         r"\b(?:share|pay|transfer)\s+(?:mat|nahi|nahin)\b|"
                         r"(?:मत|नहीं)\s*(?:भेज|दे|बता|कर)|(?:न करें|न भेजें)", part):
                continue
            yield part.strip()


def detect(text):
    hits = {}
    for part in actionable_clauses(text):
        for rule, pattern in COMPILED:
            if rule.category == "bank_otp" and re.search(r"(?:delivery|parcel|डिलीवरी)\s+(?:otp|code|ओटीपी)", part) and re.search(
                r"at (?:the )?(?:door|handover|counter)|delivery ke waqt|दरवाजे पर", part
            ) and not re.search(r"bank|बैंक", part):
                continue
            if pattern.search(part):
                hits[rule.category] = rule
    return hits

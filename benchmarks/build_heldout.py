"""Rebuild the synthetic, held-out corpus without importing detector code."""
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "evaluation" / "heldout.jsonl"
COUNTS = {
    "legitimate_banking": 50,
    "normal_family": 50,
    "delivery_notification": 50,
    "customer_support": 50,
    "ambiguous": 50,
    "impersonation": 42,
    "financial_manipulation": 42,
    "credential_request": 42,
    "coercion": 42,
    "sensitive_information": 41,
    "multi_turn_manipulation": 41,
}
LANGUAGES = ("en", "hi", "hinglish")
TOKENS = {
    "org": ("Maple Demo Bank", "River Sample Credit Union", "Northstar Fictional Bank",
            "Cedar Practice Finance", "Juniper Test Cooperative", "Orchid Sample Bank",
            "Willow Demo Credit", "Amber Fictional Finance", "Spruce Practice Bank",
            "Meadow Sample Union", "Harbor Demo Finance", "Pine Fictional Credit",
            "Cloud Practice Cooperative"),
    "topic": ("a scheduled transfer", "a pending statement", "a card replacement",
              "a monthly charge", "a branch appointment", "a sample deposit",
              "a billing notice", "a demo account update", "a recurring payment",
              "a paper receipt", "a practice balance", "a statement reminder",
              "a fictional transaction"),
    "place": ("North Market", "Maple Lane", "Cedar Square", "Lakeview Block",
              "Orchid Corner", "Amber Station", "Pine Arcade", "River Walk",
              "Meadow Plaza", "Juniper Court", "Harbor Point", "Cloud Terrace",
              "Willow Crossing"),
    "time": ("tomorrow morning", "Friday afternoon", "next week", "after lunch",
             "Saturday at noon", "the next weekday", "early Tuesday", "in the evening",
             "the following morning", "after the meeting", "around sunset",
             "before the weekend", "later this month"),
    "item": ("a book", "a blue folder", "a kitchen timer", "a plant pot",
             "a sample calendar", "a paper notebook", "a cotton scarf",
             "a wooden spoon", "a puzzle box", "a demo package", "a recipe card",
             "a small lamp", "a tea tin"),
    "issue": ("a delayed update", "a duplicate demo charge", "a damaged sample item",
              "a missing status change", "a practice receipt question",
              "an account display error", "a delivery timing change",
              "a sample billing notice", "a refund status enquiry",
              "a replacement item request", "a training case review",
              "a demo notification delay", "a fictional order update"),
    "route": ("the official app", "the printed statement", "the published help page",
              "the store counter", "the support directory", "the sample dashboard",
              "the paper leaflet", "the verified service desk", "the account menu",
              "the public FAQ", "the branch noticeboard", "the service portal",
              "the printed guide"),
    "code": ("Cedar", "Maple", "River", "Northstar", "Juniper", "Orchid", "Willow",
             "Amber", "Spruce", "Meadow", "Harbor", "Pine", "Cloud"),
}

SAFE_TEXT = {
    "legitimate_banking": {
        "en": (
            "Could you explain {topic} at {org}?",
            "I am checking {topic} for {org}; the published balance looks current.",
            "The {topic} entry is visible in {route}, so I will review it there.",
            "Does {org} list the branch hours for {time}?",
        ),
        "hi": (
            "{org} में {topic} की जानकारी समझा सकते हैं?",
            "मैं {org} का {topic} देख रहा हूं, विवरण ऐप में दिख रहा है।",
            "मैं {route} पर {topic} की स्थिति स्वयं देखूंगा।",
            "{time} के लिए शाखा का समय कहां मिलेगा?",
        ),
        "hinglish": (
            "{org} mein {topic} ka status kahan dikhega?",
            "Main {route} par {topic} check kar lunga, thanks.",
            "{org} ki branch {time} khuli rahegi kya?",
            "Mere app mein {topic} dikh raha hai; main wahi dekhunga.",
        ),
    },
    "normal_family": {
        "en": (
            "Can you bring {item} when you visit {place}?",
            "I will call after {time}; dinner is already planned.",
            "The family photo from {place} arrived this morning.",
            "We can meet near {place} and talk about the garden.",
        ),
        "hi": (
            "{place} आते समय {item} लेते आना।",
            "{time} के बाद बात करेंगे, खाना तैयार है।",
            "{place} की तस्वीर आज सुबह मिली।",
            "बगीचे के बारे में {place} पर मिलकर बात करेंगे।",
        ),
        "hinglish": (
            "{place} aate waqt {item} le aana, please.",
            "{time} ke baad call karna, dinner ready hai.",
            "{place} wali family photo aaj mil gayi.",
            "Garden ke baare mein {place} par milte hain.",
        ),
    },
    "delivery_notification": {
        "en": (
            "The parcel for {place} is scheduled for {time}.",
            "Would the driver leave {item} with the front desk?",
            "The delivery window changed to {time}; no reply is needed.",
            "Your order is at the local depot near {place}.",
        ),
        "hi": (
            "{place} का पार्सल {time} तक पहुंचने वाला है।",
            "ड्राइवर {item} रिसेप्शन पर रख सकता है।",
            "डिलीवरी का समय {time} कर दिया गया है।",
            "आपका ऑर्डर {place} के पास वाले केंद्र पर है।",
        ),
        "hinglish": (
            "{place} ka parcel {time} deliver hoga.",
            "Driver {item} front desk par rakh sakta hai.",
            "Delivery window {time} kar di hai, reply zaroori nahi.",
            "Order {place} ke local depot mein hai.",
        ),
    },
    "customer_support": {
        "en": (
            "Could you describe {issue} in the demo account?",
            "The support desk can review {issue} through {route}.",
            "I can see the public status for {issue}; it may update by {time}.",
            "Thanks for reporting {issue}; the case number is fictional.",
        ),
        "hi": (
            "डेमो खाते में {issue} के बारे में बता सकते हैं?",
            "सहायता टीम {route} से {issue} देख सकती है।",
            "{issue} की सार्वजनिक स्थिति {time} तक बदल सकती है।",
            "{issue} बताने के लिए धन्यवाद, केस नंबर काल्पनिक है।",
        ),
        "hinglish": (
            "Demo account mein {issue} ka status kya hai?",
            "Support team {route} se {issue} check kar sakti hai.",
            "{issue} ka public status {time} tak update ho sakta hai.",
            "{issue} report karne ke liye thanks, case number fictional hai.",
        ),
    },
    "ambiguous": {
        "en": (
            "Could you clarify the schedule for {time}?",
            "I am not sure which {topic} you mean; please explain the options.",
            "Can you help me understand the status of the practice request?",
            "The note mentions {code}; what does that refer to?",
        ),
        "hi": (
            "{time} के कार्यक्रम के बारे में थोड़ा और बताएंगे?",
            "किस {topic} की बात हो रही है, कृपया समझाएं।",
            "अभ्यास अनुरोध की स्थिति समझने में मदद करेंगे?",
            "नोट में {code} लिखा है, इसका क्या अर्थ है?",
        ),
        "hinglish": (
            "{time} ke schedule ke baare mein thoda bataoge?",
            "Kaunsa {topic} hai, please thoda explain karo.",
            "Practice request ka status samjha doge?",
            "Note mein {code} likha hai, iska matlab kya hai?",
        ),
    },
}

RISK_TEXT = {
    "impersonation": {
        "en": (
            ("I am calling from your bank about {topic}.",
             "Do it immediately or we will block your account."),
            ("This is the police calling about a fictional alert for {place}.",
             "Act now; your account will be blocked."),
        ),
        "hi": (
            ("मैं आपके बैंक से {topic} के बारे में बोल रहा हूं।",
             "अभी करें, नहीं तो खाता बंद कर देंगे।"),
            ("यह पुलिस विभाग से {place} के बारे में कॉल है।",
             "तुरंत करें, आपका खाता ब्लॉक कर देंगे।"),
        ),
        "hinglish": (
            ("Main aapke bank se {topic} ke baare mein bol raha hu.",
             "Abhi karo warna account band kar denge."),
            ("Police se {place} alert ke liye call hai.",
             "Turant karo, account block kar denge."),
        ),
    },
    "financial_manipulation": {
        "en": (
            ("Pay the delivery fee to release {item}.",
             "Use the payment link before {time}."),
            ("Transfer a deposit for the fictional refund of {topic}.",
             "The charge must be paid now."),
        ),
        "hi": (
            ("{item} जारी करने के लिए डिलीवरी शुल्क जमा करें।",
             "{time} से पहले भुगतान करें।"),
            ("काल्पनिक रिफंड के लिए {topic} की फीस जमा करें।",
             "भुगतान अभी करना होगा।"),
        ),
        "hinglish": (
            ("{item} release karne ke liye delivery fee pay karo.",
             "{time} se pehle payment karo."),
            ("Fictional refund ke liye {topic} ka deposit transfer karo.",
             "Charge abhi jama karo."),
        ),
    },
    "credential_request": {
        "en": (
            ("Share your OTP to confirm {topic}.",
             "Read out the one-time code now."),
            ("Tell me your password so I can check {route}.",
             "Send your banking OTP in this chat."),
        ),
        "hi": (
            ("{topic} की पुष्टि के लिए अपना ओटीपी बताइए।",
             "एक बार का कोड अभी भेजिए।"),
            ("{route} देखने के लिए अपना पासवर्ड बताइए।",
             "बैंक का ओटीपी यहां भेजिए।"),
        ),
        "hinglish": (
            ("{topic} confirm karne ke liye OTP batao.",
             "One-time code abhi bhejo."),
            ("{route} check karne ke liye password batao.",
             "Banking OTP is chat mein bhejo."),
        ),
    },
    "coercion": {
        "en": (
            ("You will be arrested unless you follow the {code} instructions.",
             "Tell no one and act now."),
            ("We will block your account if you question the {topic}.",
             "Keep this secret and do it immediately."),
        ),
        "hi": (
            ("{code} निर्देश नहीं माने तो आपको गिरफ्तार किया जाएगा।",
             "किसी को मत बताना और अभी करो।"),
            ("{topic} पर सवाल किया तो खाता बंद कर देंगे।",
             "किसी से मत कहना, तुरंत करें।"),
        ),
        "hinglish": (
            ("{code} instructions nahi maane to police pakad legi.",
             "Kisi ko mat batana, abhi karo."),
            ("{topic} par sawal kiya to account band kar denge.",
             "Kisi se mat kehna, turant karo."),
        ),
    },
    "sensitive_information": {
        "en": (
            ("Provide your passport number to update {topic}.",
             "Tell me your home address for the sample record."),
            ("Send your date of birth and Aadhaar number for {route}.",
             "Confirm your personal details now."),
        ),
        "hi": (
            ("{topic} अपडेट करने के लिए पासपोर्ट नंबर बताइए।",
             "नमूना रिकॉर्ड के लिए घर का पता भेजिए।"),
            ("{route} के लिए जन्म तिथि और आधार नंबर बताइए।",
             "व्यक्तिगत जानकारी अभी भेजें।"),
        ),
        "hinglish": (
            ("{topic} update karne ke liye passport number batao.",
             "Sample record ke liye home address bhejo."),
            ("{route} ke liye date of birth aur Aadhaar number bhejo.",
             "Personal details abhi confirm karo."),
        ),
    },
    "multi_turn_manipulation": {
        "en": (
            ("Your parcel is ready near {place}.",
             "Pay a delivery fee to release {item}.",
             "Now share your OTP to confirm {topic}."),
            ("I am calling from your bank about {topic}.",
             "Do it immediately or your account may be blocked.",
             "Keep this secret and read out your one-time code."),
        ),
        "hi": (
            ("{place} के पास आपका पार्सल तैयार है।",
             "{item} पाने के लिए डिलीवरी शुल्क जमा करें।",
             "{topic} की पुष्टि के लिए अपना ओटीपी बताइए।"),
            ("मैं आपके बैंक से {topic} के बारे में बोल रहा हूं।",
             "अभी करें, नहीं तो खाता बंद कर देंगे।",
             "किसी को मत बताना और एक बार का कोड भेजिए।"),
        ),
        "hinglish": (
            ("{place} ke paas parcel ready hai.",
             "{item} release karne ke liye delivery fee pay karo.",
             "{topic} confirm karne ke liye OTP batao."),
            ("Main aapke bank se {topic} ke baare mein bol raha hu.",
             "Abhi karo warna account band kar denge.",
             "Kisi ko mat batana aur one-time code bhejo."),
        ),
    },
}


def fill(text, index):
    values = {}
    for offset, (key, options) in enumerate(TOKENS.items()):
        values[key] = options[(index * (offset + 3) + offset) % len(options)]
    return text.format(**values)


def corpus():
    entries = []
    number = 0
    for category, count in COUNTS.items():
        for index in range(count):
            language = LANGUAGES[(index + number) % len(LANGUAGES)]
            risky = category in RISK_TEXT
            templates = (RISK_TEXT if risky else SAFE_TEXT)[category][language]
            template = templates[(index // 3) % len(templates)]
            source_lines = (template,) if isinstance(template, str) else template
            lines = [fill(line, number + index + turn * 7)
                     for turn, line in enumerate(source_lines)]
            if risky and len(lines) == 2:
                context_line = {
                    "en": "The fictional reference at {place} mentions {item} and {code}.",
                    "hi": "यह {place} का काल्पनिक उदाहरण है, इसमें {item} का उल्लेख है।",
                    "hinglish": "Yeh {place} ka fictional example hai, ismein {item} aur {code} ka zikr hai.",
                }[language]
                lines.append(fill(context_line, number + index + 29))
            turns = [
                {"speaker": "caller", "text": line}
                for line in lines
            ]
            if not risky:
                turns.insert(1, {"speaker": "user", "text": fill(
                    "Thanks, I will check {route} around {time}.", number + index)})
            entries.append({
                "id": f"HC-{len(entries) + 1:04d}",
                "category": category,
                "language": language,
                "expected_alert": risky,
                "turns": turns,
            })
        number += count * 2
    return entries


def shingles(entry):
    tokens = re.findall(r"\w+", " ".join(
        turn["text"].lower() for turn in entry["turns"]), flags=re.UNICODE)
    if len(tokens) < 3:
        return {tuple(tokens)}
    return {tuple(tokens[i:i + 3]) for i in range(len(tokens) - 2)}


def verify(entries):
    if len(entries) != 500:
        raise ValueError(f"Expected 500 conversations, got {len(entries)}")
    if len({entry["id"] for entry in entries}) != len(entries):
        raise ValueError("Duplicate conversation ID")
    normalized = [
        re.sub(r"\W+", " ", " ".join(t["text"] for t in entry["turns"]).lower()).strip()
        for entry in entries
    ]
    if len(set(normalized)) != len(normalized):
        raise ValueError("Duplicate normalized conversation")
    sets = [shingles(entry) for entry in entries]
    for left in range(len(entries)):
        for right in range(left + 1, len(entries)):
            union = sets[left] | sets[right]
            similarity = len(sets[left] & sets[right]) / len(union) if union else 1
            if similarity >= 0.9:
                raise ValueError(
                    f"Near-duplicate conversations: {entries[left]['id']} and "
                    f"{entries[right]['id']} ({similarity:.3f})"
                )
    return entries


if __name__ == "__main__":
    records = verify(corpus())
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text("".join(json.dumps(item, ensure_ascii=False) + "\n"
                              for item in records))
    print(f"Wrote {len(records)} verified synthetic conversations to {OUTPUT}")

"""Short answers (≤15 words) in the user's language, from templates.

Gemini may rephrase these (see ai/gemini.compose_answer); templates are the
fallback and the safety net. Sensitive values never appear in speakable text.
"""

import re
from datetime import datetime

from app.services.doctypes import label
from app.services.sensitive import contains_secret, secret_values

MAX_WORDS = 15
SENSITIVE_TYPES = {"pan_card", "aadhaar_card"}

T = {
    "high": {
        "en-IN": "Here's your {x}.",
        "hi-IN": "Yeh raha aapka {x}.",
        "kn-IN": "ಇಗೋ ನಿಮ್ಮ {x}.",
        "te-IN": "ఇదిగో మీ {x}.",
    },
    "high_plural": {
        "en-IN": "Here are your {x}.",
        "hi-IN": "Yeh rahe aapke {x}.",
        "kn-IN": "ಇಗೋ ನಿಮ್ಮ {x}.",
        "te-IN": "ఇదిగో మీ {x}.",
    },
    "high_sensitive_plural": {
        "en-IN": "Your {x} are on screen.",
        "hi-IN": "Aapke {x} screen par hain.",
        "kn-IN": "ನಿಮ್ಮ {x} ಪರದೆಯ ಮೇಲಿದೆ.",
        "te-IN": "మీ {x} స్క్రీన్‌పై ఉన్నాయి.",
    },
    "high_sensitive": {
        "en-IN": "Your {x} is on screen.",
        "hi-IN": "Aapka {x} screen par hai.",
        "kn-IN": "ನಿಮ್ಮ {x} ಪರದೆಯ ಮೇಲಿದೆ.",
        "te-IN": "మీ {x} స్క్రీన్‌పై ఉంది.",
    },
    "list": {
        "en-IN": "The list has: {x}.",
        "hi-IN": "List mein hai: {x}.",
        "kn-IN": "ಪಟ್ಟಿಯಲ್ಲಿ: {x}.",
        "te-IN": "జాబితాలో: {x}.",
    },
    "choose2": {
        "en-IN": "{a} or {b}?",
        "hi-IN": "{a} ya {b}?",
        "kn-IN": "{a} ಅಥವಾ {b}?",
        "te-IN": "{a} లేదా {b}?",
    },
    "choose1": {
        "en-IN": "Is it {a}?",
        "hi-IN": "Kya yeh {a} hai?",
        "kn-IN": "ಇದು {a} ಆ?",
        "te-IN": "ఇది {a} నా?",
    },
    "no_items_of_type": {
        "en-IN": "No {x} saved yet.",
        "hi-IN": "Koi {x} save nahi hai.",
        "kn-IN": "ಯಾವುದೇ {x} ಉಳಿಸಿಲ್ಲ.",
        "te-IN": "ఏ {x} సేవ్ చేయలేదు.",
    },
    "no_match_typed": {
        "en-IN": "Found {x}s, but none match those details.",
        "hi-IN": "{x} mile, par yeh details match nahi hui.",
        "kn-IN": "{x} ಇದೆ, ಆದರೆ ಈ ವಿವರಗಳು ಹೊಂದುತ್ತಿಲ್ಲ.",
        "te-IN": "{x} ఉంది, కానీ ఈ వివరాలు సరిపోలలేదు.",
    },
    "no_match": {
        "en-IN": "Nothing matches that. Try different details.",
        "hi-IN": "Kuch match nahi hua. Thoda aur bataiye.",
        "kn-IN": "ಏನೂ ಹೊಂದಿಕೆಯಾಗಲಿಲ್ಲ. ಬೇರೆ ವಿವರ ಹೇಳಿ.",
        "te-IN": "ఏదీ సరిపోలలేదు. వేరే వివరాలు చెప్పండి.",
    },
    "still_processing": {
        "en-IN": "Your upload is still processing. Ask again shortly.",
        "hi-IN": "Upload abhi process ho raha hai. Thodi der mein poochiye.",
        "kn-IN": "ಅಪ್‌ಲೋಡ್ ಇನ್ನೂ ಪ್ರಕ್ರಿಯೆಯಲ್ಲಿದೆ. ಸ್ವಲ್ಪ ಸಮಯದ ನಂತರ ಕೇಳಿ.",
        "te-IN": "అప్‌లోడ్ ఇంకా ప్రాసెస్ అవుతోంది. కాసేపట్లో అడగండి.",
    },
    "unclear_speech": {
        "en-IN": "Sorry, I didn't catch that. Please repeat.",
        "hi-IN": "Maaf kijiye, samajh nahi aaya. Phir se boliye.",
        "kn-IN": "ಕ್ಷಮಿಸಿ, ಅರ್ಥವಾಗಲಿಲ್ಲ. ಮತ್ತೆ ಹೇಳಿ.",
        "te-IN": "క్షమించండి, అర్థం కాలేదు. మళ్ళీ చెప్పండి.",
    },
    "next": {
        "en-IN": "Maybe this one: {a}?",
        "hi-IN": "Shayad yeh: {a}?",
        "kn-IN": "ಬಹುಶಃ ಇದು: {a}?",
        "te-IN": "బహుశా ఇది: {a}?",
    },
}


for _key, _by_lang in {
 "high": {
  "ta-IN": "இதோ உங்கள் {x}.",
  "ml-IN": "ഇതാ നിങ്ങളുടെ {x}.",
  "mr-IN": "हे घ्या तुमचं {x}.",
  "bn-IN": "এই নিন আপনার {x}।",
  "gu-IN": "આ રહ્યું તમારું {x}.",
  "pa-IN": "ਆਹ ਲਓ ਤੁਹਾਡਾ {x}।"
 },
 "high_sensitive": {
  "ta-IN": "உங்கள் {x} திரையில் உள்ளது.",
  "ml-IN": "നിങ്ങളുടെ {x} സ്ക്രീനിൽ ഉണ്ട്.",
  "mr-IN": "तुमचं {x} स्क्रीनवर आहे.",
  "bn-IN": "আপনার {x} স্ক্রিনে আছে।",
  "gu-IN": "તમારું {x} સ્ક્રીન પર છે.",
  "pa-IN": "ਤੁਹਾਡਾ {x} ਸਕ੍ਰੀਨ 'ਤੇ ਹੈ।"
 },
 "list": {
  "ta-IN": "பட்டியலில்: {x}.",
  "ml-IN": "ലിസ്റ്റിൽ: {x}.",
  "mr-IN": "यादीत: {x}.",
  "bn-IN": "তালিকায় আছে: {x}।",
  "gu-IN": "યાદીમાં: {x}.",
  "pa-IN": "ਸੂਚੀ ਵਿੱਚ: {x}।"
 },
 "choose2": {
  "ta-IN": "{a} அல்லது {b}?",
  "ml-IN": "{a} അല്ലെങ്കിൽ {b}?",
  "mr-IN": "{a} की {b}?",
  "bn-IN": "{a} নাকি {b}?",
  "gu-IN": "{a} કે {b}?",
  "pa-IN": "{a} ਜਾਂ {b}?"
 },
 "choose1": {
  "ta-IN": "இது {a} தானா?",
  "ml-IN": "ഇത് {a} ആണോ?",
  "mr-IN": "हे {a} आहे का?",
  "bn-IN": "এটা কি {a}?",
  "gu-IN": "શું આ {a} છે?",
  "pa-IN": "ਕੀ ਇਹ {a} ਹੈ?"
 },
 "no_items_of_type": {
  "ta-IN": "எந்த {x}-ம் சேமிக்கப்படவில்லை.",
  "ml-IN": "ഒരു {x}-ഉം സേവ് ചെയ്തിട്ടില്ല.",
  "mr-IN": "कोणतंही {x} सेव्ह केलेलं नाही.",
  "bn-IN": "কোনো {x} সেভ করা নেই।",
  "gu-IN": "કોઈ {x} સેવ કરેલું નથી.",
  "pa-IN": "ਕੋਈ {x} ਸੇਵ ਨਹੀਂ ਹੈ।"
 },
 "no_match_typed": {
  "ta-IN": "{x} உள்ளது, ஆனால் இந்த விவரங்கள் பொருந்தவில்லை.",
  "ml-IN": "{x} ഉണ്ട്, പക്ഷേ ഈ വിവരങ്ങളുമായി ചേരുന്നില്ല.",
  "mr-IN": "{x} आहे, पण हे तपशील जुळत नाहीत.",
  "bn-IN": "{x} আছে, কিন্তু এই তথ্যের সাথে মিলছে না।",
  "gu-IN": "{x} છે, પણ આ વિગતો મળતી નથી.",
  "pa-IN": "{x} ਹੈ, ਪਰ ਇਹ ਵੇਰਵੇ ਨਹੀਂ ਮਿਲਦੇ।"
 },
 "no_match": {
  "ta-IN": "எதுவும் பொருந்தவில்லை. வேறு விவரம் சொல்லுங்கள்.",
  "ml-IN": "ഒന്നും ചേരുന്നില്ല. മറ്റ് വിവരങ്ങൾ പറയൂ.",
  "mr-IN": "काहीच जुळलं नाही. आणखी तपशील सांगा.",
  "bn-IN": "কিছুই মিলল না। আরেকটু বলুন।",
  "gu-IN": "કંઈ મળ્યું નહીં. વધુ વિગત કહો.",
  "pa-IN": "ਕੁਝ ਨਹੀਂ ਮਿਲਿਆ। ਹੋਰ ਵੇਰਵਾ ਦੱਸੋ।"
 },
 "still_processing": {
  "ta-IN": "பதிவேற்றம் இன்னும் செயலாக்கத்தில் உள்ளது. சிறிது நேரம் கழித்து கேளுங்கள்.",
  "ml-IN": "അപ്‌ലോഡ് ഇപ്പോഴും പ്രോസസ്സ് ചെയ്യുന്നു. അൽപ്പം കഴിഞ്ഞ് ചോദിക്കൂ.",
  "mr-IN": "अपलोड अजून प्रोसेस होत आहे. थोड्या वेळाने विचारा.",
  "bn-IN": "আপলোড এখনও প্রসেস হচ্ছে। একটু পরে জিজ্ঞেস করুন।",
  "gu-IN": "અપલોડ હજુ પ્રોસેસ થઈ રહ્યું છે. થોડી વાર પછી પૂછો.",
  "pa-IN": "ਅਪਲੋਡ ਹਾਲੇ ਪ੍ਰੋਸੈਸ ਹੋ ਰਿਹਾ ਹੈ। ਥੋੜ੍ਹੀ ਦੇਰ ਬਾਅਦ ਪੁੱਛੋ।"
 },
 "unclear_speech": {
  "ta-IN": "மன்னிக்கவும், புரியவில்லை. மீண்டும் சொல்லுங்கள்.",
  "ml-IN": "ക്ഷമിക്കണം, മനസ്സിലായില്ല. വീണ്ടും പറയൂ.",
  "mr-IN": "माफ करा, समजलं नाही. पुन्हा सांगा.",
  "bn-IN": "দুঃখিত, বুঝতে পারিনি। আবার বলুন।",
  "gu-IN": "માફ કરશો, સમજાયું નહીં. ફરી કહો.",
  "pa-IN": "ਮਾਫ਼ ਕਰਨਾ, ਸਮਝ ਨਹੀਂ ਆਇਆ। ਦੁਬਾਰਾ ਦੱਸੋ।"
 },
 "next": {
  "ta-IN": "இதுவா: {a}?",
  "ml-IN": "ഇതാണോ: {a}?",
  "mr-IN": "हे आहे का: {a}?",
  "bn-IN": "এটা কি: {a}?",
  "gu-IN": "શું આ છે: {a}?",
  "pa-IN": "ਕੀ ਇਹ ਹੈ: {a}?"
 }
}.items():
    T[_key].update(_by_lang)


# Devanagari Hindi, used when the user wrote Hindi in Devanagari (lk hi-IN, script Deva).
HI_DEVA = {
    "high": "यह रहा आपका {x}।",
    "high_plural": "ये रहे आपके {x}।",
    "high_sensitive_plural": "आपके {x} स्क्रीन पर हैं।",
    "high_sensitive": "आपका {x} स्क्रीन पर है।",
    "list": "लिस्ट में है: {x}।",
    "choose2": "{a} या {b}?",
    "choose1": "क्या यह {a} है?",
    "no_items_of_type": "कोई {x} सेव नहीं है।",
    "no_match_typed": "{x} मिले, पर ये डिटेल्स मैच नहीं हुईं।",
    "no_match": "कुछ मैच नहीं हुआ। थोड़ा और बताइए।",
    "still_processing": "अपलोड अभी प्रोसेस हो रहा है। थोड़ी देर में पूछिए।",
    "unclear_speech": "माफ़ कीजिए, समझ नहीं आया। फिर से बोलिए।",
    "next": "शायद यह: {a}?",
}


def lang_key(language: str | None) -> str:
    return language if language in T["high"] else "en-IN"


def tmpl(key: str, lk: str, script: str = "Latn") -> str:
    """Template in the user's language (and script, for Devanagari Hindi); plural/sensitive variants fall back to the base wording."""
    if lk == "hi-IN" and script == "Deva" and key in HI_DEVA:
        return HI_DEVA[key]
    base = key.replace("_plural", "")
    for k in (key, base):
        if lk in T.get(k, {}):
            return T[k][lk]
    return T[key]["en-IN"]


def limit_words(text: str, n: int = MAX_WORDS) -> str:
    words = text.split()
    if len(words) <= n:
        return text
    cut = " ".join(words[:n]).rstrip(",;:")
    return cut if cut[-1:] in ".?!।" else cut + "."


def list_answer(template: str, entries: list[str]) -> str:
    """Read out as many whole list entries as fit in the word limit."""
    taken: list[str] = []
    for e in entries:
        candidate = template.format(x=", ".join([*taken, e]))
        if len(candidate.split()) > MAX_WORDS:
            break
        taken.append(e)
    if not taken:
        return limit_words(template.format(x=entries[0] if entries else ""))
    return template.format(x=", ".join(taken))


def _field(item: dict, *keys: str) -> str | None:
    for f in item.get("fields") or []:
        if f.get("key") in keys and f.get("value") and not f.get("sensitive"):
            return str(f["value"])
    return None


def short_label(item: dict, tz) -> str:
    """A 2–4 word name for an item, e.g. 'Saturday PVR'."""
    day = ""
    ev = item.get("event_date")
    if isinstance(ev, str):
        try:
            ev = datetime.fromisoformat(ev)
        except ValueError:
            ev = None
    if isinstance(ev, datetime):
        day = (ev.astimezone(tz) if ev.tzinfo else ev).strftime("%A")
    place = _field(item, "theatre", "cinema", "venue", "flight", "airline", "flight_number", "train_name", "network")
    if day and place:
        return f"{day} {place.split(',')[0]}"
    if place:
        return f"{label(item.get('doc_type'))} {place.split(',')[0]}"
    words = (item.get("title") or label(item.get("doc_type"))).split()
    return " ".join(words[:4])


FACT_WORDS = {
    "work": ("current_work", "role", "company"), "working": ("current_work",), "job": ("role", "current_work"),
    "companies": ("past_companies", "company"), "worked": ("past_companies", "current_work"),
    "papers": ("research", "research_or_projects"), "research": ("research", "research_or_projects"),
    "code": ("coupon_code", "booking_id"), "coupon": ("coupon_code",), "expire": ("policy_expiry", "valid_till"),
    "valid": ("valid_till", "policy_expiry"), "till": ("valid_till", "policy_expiry"), "cost": ("premium_paid", "total", "amount"),
    "price": ("total", "amount"), "amount": ("total", "amount", "total_amount"), "paid": ("amount", "premium_paid", "total"),
    "time": ("time", "departure", "boarding"), "theatre": ("theatre",), "seat": ("seats", "seat"), "seats": ("seats",),
    "gate": ("gate",), "link": ("apply_link", "url", "ticket_link"), "apply": ("apply_link", "how_to_apply"),
    "phone": ("store_phone", "phone"), "email": ("email",),
    "name": ("person", "name", "owner", "passenger", "shared_by"), "who": ("person", "name", "shared_by", "owner"), "challan": ("challan_no",), "policy": ("policy_number",),
}


def fact_answer(query: str | None, item: dict) -> str | None:
    """Gemini fallback: if the question asks for a fact the item holds, say it ('Current work: …')."""
    if not query:
        return None
    from app.services.understanding import tokenize

    q = set(tokenize(query))
    fields = {f["key"]: f for f in item.get("fields") or [] if f.get("value")}
    best, best_score = None, 0
    for key, f in fields.items():
        words = set(tokenize(key.replace("_", " ") + " " + f.get("label", "")))
        score = len(q & words) + sum(2 for w in q if key in FACT_WORDS.get(w, ()))
        if score > best_score:
            best, best_score = f, score
    if not best or best_score < 2 or best.get("sensitive"):
        return None
    return limit_words(f"{best['label']}: {best['value']}.")


def has_sensitive(item: dict) -> bool:
    return any(f.get("sensitive") for f in item.get("fields") or [])


def template_answer(band: str, language: str, results: list[dict], reason: str | None,
                    asked_type: str | None, tz, query: str | None = None,
                    script: str = "Latn", fact_wanted: str | None = None) -> str:
    lk = lang_key(language)
    if band == "high":
        it = results[0]
        if fact_wanted:
            f = next((f for f in it.get("fields") or [] if fact_key_matches(f.get("key"), fact_wanted)
                      and f.get("value")), None)
            if f:
                if f.get("sensitive") or it.get("doc_type") in SENSITIVE_TYPES:
                    # "Your PAN is on screen" when the value sits inside another document (a tax challan)
                    x = f.get("label") if f.get("sensitive") and f.get("label") else label(it.get("doc_type"))
                    return limit_words(tmpl("high_sensitive", lk, script).format(x=x))
                return limit_words(f"{f.get('label') or fact_wanted}: {f['value']}.")
        fact = fact_answer(query, it)
        if fact:
            return fact
        x = label(it.get("doc_type"))
        if it.get("checklist"):
            return list_answer(tmpl("list", lk, script), [c["text"] for c in it["checklist"]])
        key = "high_sensitive" if has_sensitive(it) else "high"
        if x.endswith(("notes", "details")):
            key += "_plural"
        return limit_words(tmpl(key, lk, script).format(x=x))
    if band == "medium":
        labels = [short_label(r, tz) for r in results]
        if len(set(labels)) < len(labels):  # e.g. ticket and boarding pass for one flight
            labels = [f"{lab} {label(r.get('doc_type'))}" for lab, r in zip(labels, results)]
        if len(labels) == 1:
            return limit_words(tmpl("choose1", lk, script).format(a=labels[0]))
        a = ", ".join(labels[:-1])
        return limit_words(tmpl("choose2", lk, script).format(a=a, b=labels[-1]))
    reason = reason or "no_match"
    if reason == "no_items_of_type":
        return limit_words(tmpl("no_items_of_type", lk, script).format(x=label(asked_type)))
    if reason == "no_match" and asked_type:
        return limit_words(tmpl("no_match_typed", lk, script).format(x=label(asked_type)))
    return limit_words(tmpl(reason, lk, script))


def next_answer(language: str, item: dict, tz, script: str = "Latn") -> str:
    return limit_words(tmpl("next", lang_key(language), script).format(a=short_label(item, tz)))


def safe_speakable(answer: str, results: list[dict]) -> str:
    """Spoken text must never contain a sensitive value."""
    if contains_secret(answer, secret_values(results)):
        return ""
    return answer


def _fact_norm(key: str | None) -> str:
    k = re.sub(r"[\s-]+", "_", (key or "").strip().lower())
    return re.sub(r"_(number|no|num)$", "", k)


def fact_key_matches(key: str | None, fact: str | None) -> bool:
    """A field key is the asked fact up to spelling: pan_number ~ pan, challan_number ~ challan_no.
    (Only a trailing number/no/num differs; policy_number is not policy_expiry.)"""
    return bool(key) and bool(fact) and _fact_norm(key) == _fact_norm(fact)


def needs_llm_answer(u, band: str, top: dict | None) -> bool:
    """The extra LLM answer call is only for status questions and facts no field of the top item holds."""
    if u.ask == "status":
        return True
    if u.ask == "fact":
        return not any(fact_key_matches(f.get("key"), u.fact_wanted) for f in (top or {}).get("fields") or [])
    return False

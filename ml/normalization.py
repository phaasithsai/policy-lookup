"""Expand common paraphrases for retrieval only. Never change stored policy wording."""
import re
import unicodedata

PHRASES = [
    (r"(?:can t|cannot|do not|don t|no longer|unable to) (?:remember|recall) (?:my |the )?(?:login details|login credentials|password|passcode|sign in details)|(?:forgot|forgotten|lost|reset|recover) (?:my |the )?(?:passcode|login details|login credentials|passphrase|pwd)", "forgot password reset"),
    (r"(?:account|profile) (?:is |was |has been )?(?:blocked|frozen|locked)|locked (?:me )?out|too many (?:wrong|failed|unsuccessful) (?:logins|tries|attempts)", "account locked lockout"),
    (r"(?:otp|one time (?:pin|password|code)|verification (?:text|number)|security code|2fa code|sms code)", "verification code otp"),
    (r"(?:someone else|a stranger) (?:signed|logged) in|(?:hacked|compromised) account|account (?:was |got |has been )?(?:hacked|compromised)|login (?:i )?(?:don t|didn t|do not) recognize", "unauthorized login unknown device"),
    (r"(?:erase|remove|delete|close|deactivate) (?:my |the )?(?:profile|account)", "delete account"),
    (r"(?:billed|debited|paid|charged|deducted) (?:me )?(?:twice|two times|2 times)|(?:double|duplicate) (?:billing|debit|charge|transaction)|two (?:deductions|debits)", "duplicate payment charged twice"),
    (r"(?:money back|reimbursement|money returned|refund) (?:hasn t arrived|still pending|not credited)|where (?:is|s) my (?:money|refund)|still waiting for (?:my |a )?refund", "refund tracking pending refund"),
    (r"(?:call off|stop|withdraw|void|cancel) (?:my |this |the )?(?:purchase|order)", "cancel order"),
    (r"(?:delivery|order|parcel|package|food) (?:is |was |s )?(?:running )?(?:late|delayed|overdue)|still waiting for (?:my |the )?(?:food|order|delivery)", "delayed delivery"),
    (r"(?:didn t|did not|never) (?:get|receive) (?:my |the )?(?:parcel|package|delivery)|(?:parcel|package) (?:hasn t|never|didn t) (?:arrive|arrived|come)", "package not received missing delivery"),
    (r"(?:item|dish|product|drink) (?:was |is )?(?:left out|missing|omitted)|(?:left out|forgot) (?:an |one |my )?(?:item|dish|drink)|incomplete (?:parcel|order)|(?:left out|omitted) from (?:my |the )?(?:order|delivery|box|bag)", "missing items"),
    (r"(?:arrived|came|delivered) (?:in pieces|shattered|smashed|cracked|broken)|(?:shattered|smashed|defective) (?:item|product)", "damaged item broken"),
    (r"(?:send|need|request|get|download) (?:me )?(?:a |my |the )?(?:bill|receipt|invoice)", "invoice download"),
    (r"(?:print jobs? (?:won t|will not) (?:start|print)|printer (?:is )?(?:unresponsive|not responding)|can t print)", "printer offline stuck print queue"),
    (r"(?:vpn|virtual private network|remote tunnel) (?:is )?(?:down|not working|broken|disconnected|won t connect)", "vpn connection failure"),
    (r"(?:emails?|mail) (?:is |are )?(?:bouncing|stuck|not going through)|(?:cannot|can t|unable to) send (?:an )?(?:email|mail)", "email delivery failure"),
    (r"(?:install|set up) (?:a |the |new )?(?:app|program|application)|(?:need|request) (?:a |new )?software", "software installation"),
    (r"(?:restore|recover|retrieve|undelete) (?:my |a |the )?(?:document|file|folder)|(?:accidentally )?(?:erased|deleted) (?:a |my |the )?(?:document|file|folder)", "deleted file recovery"),
]
RULES = [(re.compile(r"\b(?:" + pattern + r")\b"), terms) for pattern, terms in PHRASES]


# Keep a missing object tied to the clause that describes it. A mention of
# the order elsewhere is not enough to imply that the whole shipment is lost.
NEG = r"(?:did not|didn ?t|have not|haven ?t|has not|hasn ?t|was not|wasn ?t|were not|weren ?t|never|not|no)"
ITEM = r"(?:items?|itms?|itme|products?|articles?|pieces?|units?|parts?|accessories|accessory|dishes|dish|drinks?|sides?|fries|charger|cables?|sauce|forks?|spoons?|bottles?|sandwich(?:es)?|burgers?)"
SHIP = r"(?:orders?|packages?|parcels?|delivery|shipments?)"
VERB = r"(?:get|got|gotten|receiv(?:e|ed)|reciev(?:e|ed)|arriv(?:e|ed)|come|came|show(?:ed)? up|deliver(?:ed)?|included|there|inside|in the (?:bag|box|package))"
ABSENT = NEG + r" (?:yet |still )?" + VERB
DETAIL = r"(?:confirmation|tracking (?:number|link)|discount|voucher|coupon|promo|offer code|gift card|order id|tracking id)"
def receipt_topic(text):
    if re.search(r"\b(?:nothing (?:is |was )?missing|not missing|no missing items?|no items? (?:are |is )?missing|no longer missing)\b",text):
        return "exclude"
    if re.search(r"\b(?:not|no longer) (?:a )?missing\b", text):
        return "exclude"
    if re.search(r"\b(?:not about|not reporting|not asking about) (?:a |an )?missing\b", text):
        return "exclude"
    if re.search(r"\b(?:got|received) (?:all (?:my |the )?(?:items|products)|everything)\b",text) and not re.search(
            r"\b(but|except|minus|apart from|without|other than|damaged|broken|charged|late|refund)\b",text):
        return "exclude"
    if re.search(r"\b(?:empty (?:parcel|package|box|bag)|(?:got|received|delivered) everything (?:except|apart from|but|minus)|no items? inside)\b",text):
        return "missing items"
    if re.search(rf"\b{NEG} (?:my |the |one |a |an )?{ITEM} (?:delivered|included|packed|sent|received)\b",text):
        return "missing items"
    if re.search(rf"\b(?:received|got) no {SHIP}\b",text):
        return "missing delivery"
    if re.search(r"\b(?:skipped|forgot|left out|omitted)\b",text) and re.search(r"\b(?:bag|takeaway|parcel|groceries|box)\b",text):
        return "missing items"
    counts = "zero one two three four five six seven eight nine ten eleven twelve".split()
    amount = r"(\d{1,4}|" + "|".join(counts) + r")\b"
    partial = re.search(r"\b(?:paid for|ordered|bought) "+amount+r".{1,55}?\b(?:packed|received|got|delivered|sent|shipped) (?:only |just )?"+amount,text)
    portion = re.search(r"\b(?:packed|got|received|delivered|sent|shipped) (?:just |only )?"+amount+r" (?:out )?of (?:the |my |our )?"+amount,text)
    if portion:
        supplied, ordered = [int(n) if n.isdigit() else counts.index(n) for n in portion.groups()]
        if supplied < ordered:
            return "missing items"
    if partial and not re.search(r"\b(?:hours?|minutes?|days?|weeks?|dollars?|times)\b",text):
        expected, delivered = [int(n) if n.isdigit() else counts.index(n) for n in partial.groups()]
        if delivered < expected:
            return "missing items"
    context = re.search(r"\b(?:bag|box|package|order|courier|driver|groceries|parcel|shipment|delivery|arrived|brought|delivered|packed)\b", text)
    if context and re.search(r"\b(?:minus|except for|apart from) (?:the |my |a |one )?\w+",text):
        return "missing items"
    for clause in reversed(re.split(r"\b(?:but|however|although|yet i)\b", text)):
        missing = re.search(rf"\b(?:{ABSENT}|missing|left out|omitted|forgot|without|not all|not the|short of|didn ?t send|didn ?t include|no items? in)\b",clause)
        if not missing:
            continue
        segment = clause[max(0,missing.start()-48):missing.end()+65]
        if re.search(rf"\b{DETAIL}\b",segment):
            return "exclude"
        if re.search(r"\b(?:otp|verification code|one time (?:code|pin|password)|sms code)\b",segment):
            return "verification code missing"
        if re.search(rf"\b(?:missing|omitted|left out) (?:a |an |one )?{ITEM}\b",segment):
            return "missing items"
        if re.search(r"\b(?:invoice|receipt|bill)\b",segment):
            return "invoice download"
        if re.search(r"\b(?:refund|reimbursement|money back)\b",segment) and not re.search(r"\b(?:missing|omitted) (?:an? )?items?\b",segment):
            return "refund tracking"
        if re.search(rf"\b(?:{ITEM}|one of|part of|some of)\b",segment) and not re.search(r"\b(?:wrong|different|damaged|broken|incorrect) (?:item|product)\b",segment):
            return "missing items"
        if context and re.search(r"\b(?:all of|all my|everything|one of|some of|the rest of|part of|half of)\b",segment):
            return "missing items"
        if context and re.search(r"\b(?:arrived|came|delivered|packed|received|shipped|brought|sent)\b",text) and re.search(
                rf"\b(?:without (?:the |an? |my )?\w+|{NEG} (?:there|inside|included|in the (?:bag|box|package)))\b",clause):
            return "missing items"
        if re.search(rf"\b{SHIP}\b",segment) and re.search(rf"\b{ABSENT}\b",segment):
            return "missing delivery"
    if re.search(r"\b(?:box|bag|parcel|package) (?:was |is |came |arrived )?(?:completely )?empty\b",text):
        return "missing items"
    return None


def normalize_query(text):
    folded = unicodedata.normalize("NFKC", text).casefold()
    plain = " ".join(re.findall(r"[^\W_]+", folded))
    topic = receipt_topic(plain)
    expansions = [topic] if topic and topic != "exclude" else []
    for pattern, terms in RULES:
        for match in pattern.finditer(plain):
            prefix = plain[max(0,match.start()-28):match.start()]
            if re.search(r"\b(?:do not|don t|never|not|no need to|don t want to) $", prefix):
                continue
            expansions.append(terms)
            break
    return plain, list(dict.fromkeys(expansions))

# Match transcript metadata at line boundaries only. Never strip time references in prose.
_CLOCK = r"(?:[01]?\d|2[0-3]):[0-5]\d(?::[0-5]\d(?:\.\d+)?)?(?:\s?[ap]\.?m\.?)?(?:Z|[+-]\d\d:?\d\d)?"
_DATE = r"(?:\d{1,4}[./-]\d{1,2}[./-]\d{1,4})"
_STAMP = rf"(?:{_DATE}[, T]+{_CLOCK}|{_CLOCK},?\s+{_DATE}|{_CLOCK})"
PREFIX = re.compile(rf"^(?:\[\s*{_STAMP}\s*\]|\(\s*{_STAMP}\s*\)|{_STAMP}(?=\s|$|[-|]))\s*(?:[-–—|]\s*)?", re.I)
SPEAKER = re.compile(rf"^(?:customer|client|user|agent|support|operator|bot|me|you)(?:\s+\d+)?\s*(?:\[?{_CLOCK}\]?)?\s*:\s*", re.I)
NOISE = re.compile(r"^(?:reply|forward|copy link|show original|sent from my (?:iphone|android)|chat session (?:started|ended)|[-=_]{3,}|(?:from|cc|bcc|to):.*@.*|(?:sent|date):\s*.*\d.*|on .{1,180} wrote:)$", re.I)


def clean_case(text):
    lines = []
    for raw in text.splitlines():
        line = re.sub(r"[\u200b\ufeff\u2060]", "", raw).strip().lstrip(">").strip()
        stamp = PREFIX.match(line)
        if stamp:
            line = line[stamp.end():]
            line = re.sub(r"^[\w .'-]{1,36}:\s+", "", line, count=1) if re.match(
                r"^(?:[A-Z][a-z]+(?: [A-Z][a-z]+){0,2}):\s+", line) and not re.match(
                r"^(?:Order|Policy|Delivery|Payment|Refund|Account|Password|Error|Invoice|Issue)\b", line) else line
        line = SPEAKER.sub("", line)
        line = PREFIX.sub("", line)
        line = re.sub(r"^(?:subject:\s*)?(?:(?:re|fw|fwd):\s*)*", "", line, flags=re.I).strip()
        if not line or NOISE.fullmatch(line):
            continue
        if not lines or line != lines[-1]:
            lines.append(line)
    return "\n".join(lines)

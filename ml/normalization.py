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


def normalize_query(text):
    folded = unicodedata.normalize("NFKC", text).casefold()
    plain = " ".join(re.findall(r"[^\W_]+", folded))
    expansions = []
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

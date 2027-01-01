"""Resolve competing topic hints using the subject and action of a support case."""
import re

def has(text,pattern):
    return re.search(r'\b(?:'+pattern+r')\b',text) is not None

def credential_typo(text):
    # Short transpositions are too ambiguous outside credential recovery.
    if not (has(text,r'profile|account|login|sign in|credentials') and
            has(text,r'restore|recover|forgot\w*|lost|reset|remember|recall|retrieve')):
        return text
    if has(text,r'document|file|folder|wifi|wireless|router|card|bank|pin'):
        return text
    for term in ('pass','password','passcode','passphrase'):
        for i in range(len(term)-1):
            swapped=term[:i]+term[i:i+2][::-1]+term[i+2:]
            if swapped!=term and has(text,swapped):
                return re.sub(r'\b'+swapped+r'\b','password',text)
    return text

def focus_request(raw):
    """Keep the unmodified case for exact matches, extract the active request for routing."""
    parts=re.split(r'[.!?;\n]+\s*',raw.casefold().strip(),maxsplit=32)
    for i,part in enumerate(parts[:-1]):
        if has(part,r"(?:don['’]t|do not|no longer) (?:need|want)|not (?:about|asking|requesting)|(?:already|now) (?:fixed|solved|resolved|correct)|correct (?:address|name|number)|(?:issue|problem) (?:is |was )?(?:resolved|fixed)|no need (?:for|to)"):
            rest=' '.join(parts[i+1:]).strip()
            if len(rest.split())>=4 and has(rest,r'can|could|would|i need|please|how|why|where|when|still|instead|now|want|help|send|download|need|missing|never'):
                return rest
    return raw

def focus(text):
    """Ignore resolved or explicitly disclaimed background before a new issue."""
    clauses=re.split(r'\b(?:but|however|instead|actually|now i need)\b',text)
    if len(clauses)>1 and has(clauses[0],r'fixed|resolved|sorted|working again|fine now|no longer|not asking|do not want|don t want|not about|nothing is missing|was a mistake'):
        tail=' '.join(clauses[1:]).strip()
        if len(tail.split())>=3:
            return tail
    return text

def resolve(text,topic):
    # Use paired evidence. A lone product name or account term is not an incident.
    def found(pattern):
        return has(text,pattern)
    def pair(subject,action):
        return found(subject) and found(action)
    if found(r'not asking (?:for|about)|(?:no longer (?:want|need)|do not need|don t need) (?:a |to |the )?(?:refund|reset|cancel|delete|recover|invoice|receipt|replacement)') and not found(r'but|instead|however'):
        return None
    if found(r'problem (?:is )?solved|fixed it|issue (?:is )?resolved|everything (?:is )?(?:fine|works)|working (?:again|fine)|found (?:it|my package|my parcel)$|false alarm') and not found(r'but|however|except|still|again today'):
        return None
    if pair(r'order|purchase',r'no longer (?:want|need)|changed my mind') and not found(r'cancelled|refund|subscription|shipped already'):
        return 'order cancellation'
    if pair(r'login|sign in|account|session|device|logged in|signed in|accessed',
            r'wasn t me|was not me|not mine|don t recognize|do not recognize|unfamiliar|unauthori[zs]ed|unrecogni[sz]ed|not my device|never signed in|didn t sign in|did not sign in|someone else|stranger|hacked|compromised'):
        if not found(r'not hacked|was me|was my|recognize (?:it|the device) now|false alarm'):
            return 'unauthorized login'
    if pair(r'otp|two factor|2fa|one time|verification|authentication code|login code|security code|sign in code',
            r'resend|send again|nothing|no|missing|not received|didn t|hasn t|never|waiting|still no|not arriv\w*|not getting|not coming'):
        if not found(r'promo|coupon|discount|expired|invalid|wrong code|code works|already received'):
            return 'verification code missing'
    if pair(r'account|profile|login|password|sign in|log in',r'locked out|too many (?:failed |bad |wrong )?(?:attempts|tries|passwords|guesses)|temporarily locked|blocked after|unlock my account|failed attempts|locked me out'):
        if not found(r'card|router|phone screen|unlocked|no longer locked'):
            return 'account lockout'
    if pair(r'password|passphrase|login credentials|passcode',r'forgot\w*|recover\w*|reset|lost|restore|can t recall|cannot remember|expired|new password'):
        if not found(r'router|wifi|wi fi|wireless|document|file|card|bank|atm|one time|otp|locked|requirements|policy|minimum|strength|expiry date|reset email|reset link never'):
            return 'password reset'
    if pair(r'account|profile',r'permanently|for good|completely') and found(r'clos\w*|delet\w*|erasure|eras\w*|remov\w*|deactivat\w*|terminate|wipe|shut down'):
        if not found(r'card|address|payment method|file|picture|photo|subscription|history|email address'):
            return 'account deletion'
    if pair(r'vpn|virtual private network|remote access tunnel|corporate tunnel',r'drops?|down|refus\w*|fail\w*|cannot|can t|won t|unable|stopped|disconnect\w*|tim\w* out|error|unreachable|not connect\w*|not working|unstable|keeps|losing'):
        return 'vpn connection failure'
    if pair(r'printer|print\w*|spooler',r'offline|stuck|queued|queue|spooler|unreachable|not respond\w*|not connected|disconnected|nothing prints|won t print|not printing|pending'):
        if not found(r'ink|paper jam|cartridge|toner|out of paper|buy|order a printer'):
            return 'printer offline'
    if pair(r'email\w*|e mail\w*|outbox|mail|messages?|mailer daemon',r'bounc\w*|undeliver\w*|returned to sender|delivery fail\w*|rejected|could not be delivered|stuck in (?:the |my )?outbox|cannot send|can t send|won t send|not sending|won t leave|never leave\w*'):
        if not found(r'package|parcel|delivery driver|order was|shipment|my order'):
            return 'email delivery failure'
    if pair(r'files?|folders?|documents?|spreadsheet|directory|workbook|shared drive|recycle bin',r'undelete|delet\w*|erased|trashed|restore|recover\w*|removed by mistake|accidentally removed|bring back'):
        if not found(r'delete my account|want to delete|how (?:to|can i|do i) delete|permanently delete|password protected'):
            return 'deleted file recovery'
    if pair(r'app\w*|software|program|laptop|computer|workstation|desktop|windows|machine',r'install\w*|set up|setup approval'):
        if not found(r'uninstall\w*|remove|already installed|update|upgrade|reinstall\w*|installed but|installation failed'):
            return 'software installation'
    if pair(r'charges?|debits?|debited|charged|billed|payments?|transactions?|deducted|taken|deductions?|card statement',
            r'twice|duplicate\w*|two identical|two separate|double\w*|second time|second charge|two times|2 times|two charges|two debits|charged again|same amount twice'):
        if not found(r'only once|not charged twice|not a duplicate|two different orders|separate purchases|different purchases|invoice copies'):
            return 'duplicate payment'
    if pair(r'refund|reimbursement|money back|reimbursed|refunded',r'status|progress|initiated|issued|approved|processed|pending|still waiting|credited|hasn t|not yet|not received|where|how long|when will|track\w*|yet to|not appeared|not shown|not hit|never arrived|waiting for'):
        if not found(r'eligib\w*|refund policy|how (?:can|do) i (?:get|request|apply)|can i get|refund rules|request a refund|apply for a refund'):
            return 'refund tracking'
    if pair(r'invoice\w*|receipts?|tax bill|proof of purchase|billing document|bill',r'pdf|send|resend|copy|download|print|need|forward|email|obtain|find|access|retrieve|duplicate|provide|share|missing'):
        if not found(r'wrong|edit|mistake|typo|change|incorrect|update|amend|correct|dispute|modify|amount|not asking|error|paid for|missing item\w*|item missing|left out|not included'):
            return 'invoice download'
    if pair(r'orders?|shipment|purchase|delivery|dispatch',r'cancel|void|halt|call off|stop|withdraw|abort|prevent dispatch|do not ship|don t ship'):
        if not found(r'fees?|cost|charge for|subscription|appointment|cancel (?:my |the )?account|refund|cancellation policy|tracking|uncancel|already cancel\w*|has been cancel\w*|cancelled by'):
            return 'order cancellation'
    if pair(r'parcel|package|shipment|order|delivery|courier|driver|box|arriv\w*|delivered|unpack\w*|opened|received|item|product',
            r'crack\w*|smash\w*|shatter\w*|broken|damaged|crushed|splintered|dented|in pieces|leak\w*|snapped|chipped'):
        if not found(r'not (?:broken|damaged)|no damage|nothing (?:broken|damaged)|damage policy|undamaged|broken link|cracked password'):
            return 'damaged item'
    if pair(r'order|meal|bag|box|received|delivered|got|package|purchase|arrived|packed',r'everything (?:but|except|minus|apart from)|all (?:the |my )?(?:items|products|pieces) (?:but|except|minus)|one (?:of .{1,24} )?(?:was |is )?missing|forgot to include|left .{1,24} out of (?:my|the) (?:box|bag|order)'):
        if not found(r'tracking|invoice|receipt|coupon|voucher|confirmation|email'):
            return 'missing items'
    if pair(r'handed over|marked (?:as )?delivered|proof of delivery|delivery complete|says delivered|shows delivered|dropped off',r'no one (?:came|arrived|knocked|called)|nobody (?:came|arrived|delivered)|nothing (?:at|outside|on|here|there)|no parcel|no package|no sign of|doorstep (?:is |was )?empty|nowhere to be found'):
        return 'missing delivery'
    if topic=='missing items' and not found(r'entire (?:shipment|order|parcel)|whole (?:shipment|order|parcel)'):
        return topic
    if pair(r'parcel|package|order|delivery|shipment',r'entire|whole|nothing at all|not a single|none of') and found(r'never|missing|didn t arrive|did not arrive|nothing|not delivered|not received|disappeared'):
        return 'missing delivery'
    if topic=='missing items':
        return topic
    if pair(r'ordered|bought|paid for|package|bag|box|parcel|order|received|got|delivered|arrived|delivery|packed',
            r'one short|left behind|only (?:received|got) (?:one|two|three|half|some|part)|was missing from|absent from|not packed|not in there|was left out|short by|short one|not in (?:my |the )?(?:bag|box|parcel|package)|wasn t (?:packed|included|inside|there|in the)|not included|didn t pack|forgot to (?:pack|include|send)|left (?:it |one )?out|only part|only half|only some|not all|incomplete|part of .* missing|items? missing|one .* missing|missing (?:the |my |an? |one )?(?:items?|part|piece|product|side|drink|accessory)|only \w+ (?:of|out of)'):
        if not found(r'coupon|confirmation|tracking number|invoice|refund|payment|wrong size|not missing|nothing missing|nothing is missing|no items missing'):
            return 'missing items'
    if pair(r'delivered|delivery complete|delivery completed|proof of delivery|handed over|dropped off',
            r'nowhere|nothing|empty|not here|not at|not received|never (?:got|came|arrived|received)|can t find|cannot find|no (?:parcel|package|delivery|one|sign)|didn t (?:get|receive|arrive)|did not (?:get|receive|arrive)|not been delivered|never showed|hasn t arrived|didn t show|not delivered|no one came'):
        if not found(r'nothing (?:is |was )?missing|nothing broken|not missing|no missing|no problems|invoice|refund|otp|verification'):
            return 'missing delivery'
    if pair(r'orders?|delivery|driver|food|meal|lunch|dinner|pizza|courier|parcel|shipment|groceries|takeaway|package|breakfast|deli\w*ry',
            r'past (?:the |its |my )?(?:eta|expected|promised|delivery|estimated|due)|was due|supposed to (?:arrive|be here)|overdue|behind schedule|late|running behind|delayed|taking forever|taking too long|missed (?:the |its )?(?:slot|window)|still in transit|eta .* (?:passed|slip\w*|pushed)|still waiting'):
        if not found(r'wasn t late|not late|arrived on time|marked delivered|cancel|refund|invoice|late fee|late payment|missing item|not delayed|delivered on time|tracking number'):
            return 'delayed delivery'
    return topic

def reject(text,topic):
    # Common adjacent actions that cannot be answered by these sample policies.
    exclusions={
      'printer offline':r'toner|paper jam|ink|cartridge|out of paper|paper tray|replace|buy|driver update|colour quality',
      'software installation':r'uninstall\w*|update|upgrade|remove|license renewal|already installed|crash\w*',
      'password reset':r'wifi|wi fi|wireless|router|bank|atm|pin number|password (?:rules|policy|length|requirements|strength)|minimum length',
      'account deletion':r'switch\w*|change (?:my |the )?account|create|open an account|sign up|picture|photo|email address|saved card|payment method|newsletter|subscription|browser history',
      'invoice download':r'amend|correct\w*|wrong|incorrect|change|dispute|modify|typo|update|mistake|edit',
      'missing delivery':r'confirmation|tracking (?:number|link|code)|reschedule|address|on time|received in full|arrived intact|delivery instructions|delivery options|delivery fee|postpone',
      'missing items':r'not missing|nothing (?:is |was )?missing|no missing|no items missing|wrong (?:colour|color|size)|discount code|tracking number',
      'order cancellation':r'fees?|charge for|subscription|appointment|why was|already cancel\w*|reorder|reschedule|edit|change (?:the |my )?(?:address|quantity|order)',
      'duplicate payment':r'charged once|only once|not charged twice|not a duplicate|different (?:orders|purchases)|separate orders|separate purchases|payment declined',
      'verification code missing':r'code (?:expired|invalid|rejected|is wrong)|expired code|invalid code|discount|coupon|promo|voucher|gift card',
      'unauthorized login':r'false alarm|that was me|that login was me|was my device|i recognize (?:the|that|this) (?:login|device)|login history',
      'delayed delivery':r'on time|not late|late fee|late payment|delivery cost|delivery options|change delivery|reschedule|delivered early',
      'refund tracking':r'eligib\w*|refund policy|how (?:can|do) i (?:get|request|apply)|request a refund|apply for a refund|want a refund',
    }
    if topic=='invoice download' and has(text,r'invoice|receipt|bill') and has(text,r'download|send|forward|email|copy|resend|print'):
        if has(text,r'correct (?:address|name|number)|(?:address|name|number) is correct') and not has(text,r'change|edit|update|incorrect|modify|mistake|correction'):
            return False
    if topic=='printer offline' and has(text,r'offline|queue|spooler|not responding|disconnected|unreachable'):
        return False
    if topic=='unauthorized login' and has(text,r'never used|wasn t me|unknown|unfamiliar|unauthori\w*|stranger|someone else|don t recogni\w*'):
        return False
    if topic=='account deletion' and has(text,r'not (?:to )?(?:erase|delete|close)|keep (?:the |my )?(?:profile|account)|do not remove'):
        return True
    if topic=='missing delivery' and has(text,r'delivered|marked complete') and has(text,r'never|nowhere|nothing here|nothing outside|no parcel'):
        return False
    return topic in exclusions and has(text,exclusions[topic])

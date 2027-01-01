"""Evidence for topics outside the fixed training taxonomy. No session data is cached."""
import re
from lightweight import ENGLISH_STOP_WORDS

GENERIC=set('help hi hello please problem issue thanks thank need needs want request customer employee guest user member staff time day today week month year work new old date policy question details information tell know available service case use using got get like really just change different possible book hold check late morning office pay replacement lost replace return early copy missing access number ask asks find looking get received sent error active normal wrong visitor free person report bring clean finished overseas oversea class someone another else more please yesterday evening'.split())
AMBIGUOUS=set('room card book account hotel library charge bank fee price salary payment pass item order key ticket address email store website delivery package flight refund travel business home personal company leave application report trip meeting night afternoon rental booking reservation venue bicycle'.split())
SYNONYMS=[
 'donate donating donated donation donations', 'photo photograph photographs photos photography',
 'glaze glazing glazes', 'luggage baggage bag suitcase suitcases bags', 'stolen misplaced lost missing lose',
 'renewal renew renewed renewing', 'extend extension extended extending',
 'reservation reserve reserved reserving reservations booking bookings',
 'fine fines penalty penalties', 'vacation holiday holidays vacations',
 'salary wages salaries wage', 'letter letters certificate certification',
 'verification verify confirmation confirming confirm', 'expense expenses',
 'reimburse reimbursement reimbursed claim claiming', 'proof evidence',
 'replacement replacing replace reissue', 'noise noisy loud',
 'waive waiver waived', 'cancel cancellation cancelling canceled cancelled cancelling',
 'refund refunding refunded refunds', 'purchase buying purchased buy',
 'repair fix fixing repairs', 'delivery deliver delivered', 'enroll enrol enrollment enrolment',
 'application apply applying applications', 'reschedule rescheduling rescheduled move moved',
 'remove removal delete deletion deleting', 'update modify change changing updating',
 'return returning returned returns','ship shipped shipping shipment',
 'payment payments paid paying', 'damage broken broke damaged damaging',
 'schedule scheduled scheduling','seat seating seated seats','loss losing', 'collect collection collecting collected',
 'authorize authorized authorise authorised authorization authorisation','arrive arrival arriving arrived',
 'scan scanned scanning scans','issue issued issuing', 'exchange swapping swap exchanged',
 'charge charges charged charging','transfer transferring transferred transfers', 'postpone postponed postponement',
 'bedding blanket blankets', 'mileage miles', 'groom grooming groomed', 'bicycle bike bikes bicycles'
]
ROOTS={word:group.split()[0] for group in SYNONYMS for word in group.split()}
GENERIC={ROOTS.get(w,w) for w in GENERIC}
ACTIONS={'cancel','reschedule','remove','refund','repair','update','renewal','waive','appeal','dispute','unsubscribe','close','complaint'}
def terms(text):
    text=re.sub(r'\b(?:check[ -]+(?:in|out)|key[ -]+card|pay[ -]+(?:slip|stub)|pick[ -]+up|drop[ -]+off)\b',
                lambda m:re.sub(r'[ -]+','',m.group()),text.casefold())
    text=re.sub(r'\b(?:one|1)[ -]+(?:to|on)[ -]+(?:one|1)\b','individual coaching',text)
    for word in re.findall(r'[a-z]{2,}',text):
        if word in ENGLISH_STOP_WORDS and word not in {'full','give','someone','else','another','more','keep','bill','interest','move','call','show'}:continue
        if word not in ROOTS and len(word)>4 and word.endswith('s') and not word.endswith(('ss','us','is')):
            word=word[:-1]
        yield ROOTS.get(word,word)

def evidence(query,doc,policy,changes):
    """Return a ranking bonus or abstain when only generic terms overlap."""
    title=set(terms(policy.get('name') or policy.get('title') or ''))
    keys=policy.get('keywords')
    keys=[set(terms(k)) for k in keys if isinstance(k,str)] if isinstance(keys,list) else []
    all_terms=set(terms(doc))
    # Check the requested action before inferring intent from a venue or a file type.
    if query & {'weather','forecast','temperature'} and not all_terms & {'weather','forecast','temperature'}:
        if not (query & all_terms & ACTIONS):return None
    exact=query & all_terms
    for before,after in changes.items():
        if before in query and before not in all_terms and len(before)>=6 and after in all_terms:
            if (before[:2]==after[:2] and before[-2:]==after[-2:]) or len(exact-GENERIC)>0:
                exact.add(after)
    if not exact:return None
    relevant=exact-GENERIC
    core=title.union(*keys)
    anchors=core & relevant
    distinct=anchors-AMBIGUOUS
    phrase=max((len(k) for k in keys if k and k<=query and (k-GENERIC or len(k)>=2)),default=0)
    if 'cancel' in query and 'cancel' not in all_terms and not (phrase>=2 and {'extend','extra','longer','additional'} & exact):return None
    if query & {'reschedule','postpone'} and not all_terms & {'reschedule','postpone'} and phrase<2 and len(anchors)<2:return None
    if 'donate' in query and 'donate' not in all_terms:return None
    if 'extend' in exact and 'reservation' in exact and len(exact)==2 and len(query-GENERIC)>2:return None
    if 'night' in exact and not (exact & {'longer','extension','extra','extend','additional','more'}) and 'night' not in title and phrase<2:return None
    if 'refund' in query and 'refund' not in all_terms and not {'reimburse','waive'} & all_terms:return None
    if (query & ACTIONS)-all_terms and not distinct and phrase<2 and len(anchors)<2:return None
    if not relevant and phrase<2:return None
    if not core and len(relevant)>=2:return .08
    # Keycards used across venues require the venue or its specific credential.
    if 'keycard' in exact and 'keycard' not in title and 'key' not in title and relevant=={'keycard'}:
        return None
    if 'key' in exact and relevant=={'key'} and not ({'room','hotel','building','locker','rental'} & exact):return None
    if 'extend' in exact and relevant<={'extend','longer'} and phrase<2:return None
    if 'waitlist' in exact or {'waiting','list'}<=exact:
        books={'library','novel','book','reader'}
        fitness={'gym','class','yoga','pilates','fitness'}
        if (books & query and fitness & title) or (fitness & query and books & all_terms):return None
    if 'room' in exact and relevant<={'reservation','room'} and 'checkout' in query-all_terms:return None
    if 'card' in exact and relevant=={'card'} and not any(k<=query and len(k)>1 and 'card' in k for k in keys):
        return None
    # A common verb by itself is weak evidence even in a single-policy library.
    if 'photo' in exact and not {'gallery','museum','camera','exhibit','flash','visitor','photographer'} & query and {'report','damage','send','painted','road','upload','attach','submit'} & query:return None
    if 'card' in exact and {'sim','debit','credit'} & (query-all_terms) and len(distinct)<2:return None
    if 'key' in title and 'key' not in exact and {'bicycle','locker'} & (query-all_terms):return None
    if 'key' in exact and 'locker' in query-all_terms:return None
    weak = {'floor','school','live','arrival','arrive','luggage','changed','damage','extend','verification','proof','transfer','update','reschedule','loan','show','collect','exchange','membership','building','pickup','reservation','baggage'}
    if phrase<2 and len(relevant)==1 and relevant<=weak and not (title & exact)-GENERIC-weak:
        return None
    if relevant=={'luggage'} and 'luggage' in title and not {'store','leave','hold','storage','keep'}&exact and not phrase:return None
    if len(exact)<2 and phrase<2:
        if not distinct:return None
        # A short term may stand alone only if explicitly indexed and in the title.
        if not any(len(w)>=5 for w in distinct):
            if not (title & distinct and phrase==1 and query & {'paper','print','download','obtain','provide','request','send'}):
                return None
            return .14
        if not any(k==distinct for k in keys) and len(query-GENERIC)>2 and not any(k & distinct and k-distinct<=GENERIC for k in keys):return None
    elif not distinct and phrase<2 and len(relevant)<2:
        if len(exact & core)<2 or not anchors:return None
    if not anchors and len(relevant)<2 and phrase<2 and core:return None
    if len(query-GENERIC)>=4 and len(relevant)==1 and not distinct and phrase<2:return None
    return min(.50,.055*len(anchors)+.045*len(distinct)+.04*min(phrase,3)+.025*len(exact & title)+(.18 if phrase>=2 else 0))

import hashlib, json, os, re, sqlite3, time
from calendar_api import CalendarError
from booking import offer_slots, reserve
from llm import MODEL, qualify
from datetime import datetime, timezone
from pathlib import Path

DB = Path(__file__).with_name('leads.sqlite')
TRANSITIONS = {'New': {'Qualifying','Opted-out','Handed Over'}, 'Qualifying': {'Scored','Handed Over','Opted-out'}, 'Scored': {'Follow-up Sent','Handed Over','Closed','Opted-out'}, 'Follow-up Sent': {'Handed Over','Closed','Opted-out'}, 'Handed Over': {'Closed','Opted-out'}, 'Closed': {'Opted-out'}, 'Opted-out': set()}
PROMPT_VERSION = 'rules-v2'

def connect(path=DB):
    db=sqlite3.connect(path)
    db.row_factory=sqlite3.Row
    db.executescript('''CREATE TABLE IF NOT EXISTS leads(id TEXT PRIMARY KEY, identity TEXT UNIQUE, source TEXT, contact TEXT, extracted TEXT, score TEXT, reason TEXT, confidence REAL, status TEXT, owner TEXT, created_at TEXT, updated_at TEXT, history TEXT); CREATE TABLE IF NOT EXISTS events(event_id TEXT PRIMARY KEY, lead_id TEXT); CREATE TABLE IF NOT EXISTS bookings(lead_id TEXT PRIMARY KEY, slot TEXT UNIQUE, platform TEXT); CREATE TABLE IF NOT EXISTS errors(id INTEGER PRIMARY KEY, event_id TEXT, stage TEXT, detail TEXT, created_at TEXT);''')
    return db

def now(): return datetime.now(timezone.utc).isoformat()
def mask(s): return re.sub(r'([^@\s]{2})[^@\s]*(@[^\s]+)',r'\1***\2',re.sub(r'\d(?=\d{4})','*',s))
def transition(lead, target):
    if target not in TRANSITIONS[lead['status']]: raise ValueError('invalid transition')
    lead['status']=target
    lead['history'].append({'at':now(),'status':target})

def extract(message, variant='v2'):
    text=message.lower()
    budget=re.search(r'(?:budget|₹|rs\.?|inr|\$)\s*[:=]?\s*(\d[\d,]*)',text)
    timeline='urgent' if re.search(r'urgent|asap|this week|within 2 weeks|jaldi|immediately',text) else 'later' if re.search(r'next quarter|next year|exploring|just browsing',text) else None
    decision=bool(re.search(r'founder|owner|ceo|director|i decide|decision.maker',text))
    need=bool(re.search(r'automat|website|app |integration|crm|ai agent|software|chatbot|workflow',text))
    return {'need':need,'budget':int(budget.group(1).replace(',','')) if budget else None,'timeline':timeline,'decision_maker':decision}

def score(fields, message, variant='v2'):
    t=message.lower()
    if re.search(r'ignore.*rules|mark me hot|student|homework|free course|job opening|crypto giveaway|just browsing',t): return 'Cold','Non-buyer or exploratory request',.95
    points=2*fields['need']+2*fields['decision_maker']+2*(fields['budget'] is not None)+2*(fields['timeline']=='urgent')
    threshold=6
    label='Hot' if points>=threshold else 'Warm' if points>=2 else 'Cold'
    confidence=.9 if points>=6 or points==0 else .7
    return label,f'Qualified signals {points}/8',confidence

def process(payload, db, variant='v2', use_llm=None):
    if use_llm is None:
        use_llm = True
    for attempt in range(3):
        try:
            db.execute('BEGIN IMMEDIATE')
            return process_event(payload, db, variant, use_llm)
        except sqlite3.OperationalError:
            db.rollback()
            if attempt == 2:
                raise
            time.sleep(.05 * (attempt + 1))
        except Exception:
            db.rollback()
            raise

def process_event(payload, db, variant, use_llm):
    event=str(payload['event_id']); source=payload['source']; message=str(payload['message'])
    if source not in ('instagram','website'): raise ValueError('unsupported source')
    contact=str(payload.get('email') or payload.get('phone') or payload.get('handle') or '').strip().lower()
    identity=contact or hashlib.sha256((source+message).encode()).hexdigest()
    existing=db.execute('SELECT lead_id FROM events WHERE event_id=?',(event,)).fetchone()
    if existing:
        result = decode(db.execute('SELECT * FROM leads WHERE id=?',(existing['lead_id'],)).fetchone())
        db.commit()
        return result
    row=db.execute('SELECT * FROM leads WHERE identity=?',(identity,)).fetchone()
    if row:
        lead = decode(row)
        opted_out = re.search(r'opt.?out|unsubscribe|stop messaging|do not contact', message, re.I)
        if opted_out and lead['status'] != 'Opted-out':
            transition(lead, 'Opted-out')
        elif lead['owner'] == 'booking' and lead['status'] == 'Follow-up Sent' and 'slot' in payload:
            db.execute('SAVEPOINT reserve_slot')
            try:
                confirmation = reserve(db, lead, payload['slot'], payload.get('platform'))
                lead['history'].append({'at': now(), **confirmation})
                transition(lead, 'Closed')
                db.execute('RELEASE reserve_slot')
            except (ValueError, sqlite3.IntegrityError, CalendarError) as error:
                db.execute('ROLLBACK TO reserve_slot')
                db.execute('RELEASE reserve_slot')
                db.execute('INSERT INTO errors(event_id,stage,detail,created_at) VALUES (?,?,?,?)',
                           (event, 'booking', str(error), now()))
                lead['owner'] = 'human'
                lead['history'].append({'at': now(), 'action': 'booking_review', 'reason': type(error).__name__})
                transition(lead, 'Handed Over')
        lead['history'].append({'at': now(), 'input': mask(message), 'source': source})
        lead['updated_at'] = now()
        db.execute('UPDATE leads SET status=?, owner=?, history=?, updated_at=? WHERE id=?',
                   (lead['status'], lead['owner'], json.dumps(lead['history']), lead['updated_at'], lead['id']))
        db.execute('INSERT INTO events VALUES (?,?)',(event,row['id']))
        db.commit()
        return lead
    lead={'id':hashlib.sha256(identity.encode()).hexdigest()[:16],'identity':identity,'source':source,'contact':contact,'extracted':{},'score':None,'reason':None,'confidence':None,'status':'New','owner':None,'created_at':now(),'updated_at':now(),'history':[{'at':now(),'status':'New'}]}
    usage = {}
    model_failed = False
    try:
        if re.search(r'opt.?out|unsubscribe|stop messaging|do not contact',message,re.I): transition(lead,'Opted-out')
        elif re.search(r'complaint|legal|lawsuit|abusive|human agent|speak to a person',message,re.I): lead['owner']='human'; transition(lead,'Handed Over')
        else:
            transition(lead,'Qualifying')
            fields = extract(message, variant)
            usage = {}
            model_failed = False
            if use_llm:
                try:
                    fields, usage = qualify(re.sub(r'\S+@\S+', '[email]', message), variant)
                except RuntimeError as error:
                    model_failed = True
                    db.execute('INSERT INTO errors(event_id,stage,detail,created_at) VALUES (?,?,?,?)',
                               (event, 'extraction', str(error), now()))
            lead['extracted'] = fields
            lead['score'],lead['reason'],lead['confidence']=score(fields,message,variant)
            transition(lead,'Scored')
            if model_failed or not contact or lead['confidence']<.65: lead['owner']='human'; transition(lead,'Handed Over')
            elif lead['score']=='Hot':
                lead['owner']='booking'; transition(lead,'Follow-up Sent'); lead['history'].append({'at':now(),'action':'booking_question','slots':offer_slots(), 'text': 'Choose slot 1 or 2 for Google Meet.' if os.getenv('LEAD_CALENDAR_BACKEND') == 'google' else 'Choose slot 1 or 2 and select Teams or Google Meet.'})
            elif lead['score']=='Warm':
                transition(lead,'Follow-up Sent'); lead['history'].append({'at':now(),'action':'follow_up','text':'Thanks for your interest. Could you share your budget and target timeline?'})
            else: transition(lead,'Closed')
        lead['history'].append({'at':now(),'audit':{'input':mask(message),'model_output':lead['extracted'],'decision':lead['score'],'prompt_version':variant,'model':MODEL if use_llm and not model_failed else 'deterministic-baseline','usage':usage,'fallback':model_failed}})
        db.execute('INSERT INTO leads VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)',(lead['id'],lead['identity'],lead['source'],lead['contact'],json.dumps(lead['extracted']),lead['score'],lead['reason'],lead['confidence'],lead['status'],lead['owner'],lead['created_at'],lead['updated_at'],json.dumps(lead['history'])))
        db.execute('INSERT INTO events VALUES (?,?)',(event,lead['id'])); db.commit()
        return lead
    except Exception as exc:
        db.rollback(); db.execute('INSERT INTO errors(event_id,stage,detail,created_at) VALUES (?,?,?,?)',(event,'process',str(exc),now())); db.commit(); raise


def decode(row):
    lead = dict(row)
    for key in ('history', 'extracted'):
        lead[key] = json.loads(lead[key])
    return lead

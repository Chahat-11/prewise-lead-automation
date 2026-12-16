import json, sqlite3, time
from pathlib import Path
from app import connect, process
from llm import MODEL, LOCAL
rows=json.loads(Path(__file__).with_name('dataset.json').read_text())
results={}
for variant in ('v1','v2'):
    db=connect(':memory:'); predictions=[]; lat=[]; duplicate_ok=0; routing_ok=0
    for row in rows:
        start=time.perf_counter(); lead=process(row['payload'],db,variant); lat.append((time.perf_counter()-start)*1000)
        if 'duplicate_of' in row:
            duplicate_ok+=int(lead['id']==predictions[row['duplicate_of']]['id'])
        predictions.append(lead)
        expected=row['label']; actual=lead['score'] or 'Review'
        routing_ok+=int((expected=='Hot' and lead['owner']=='booking') or (expected=='Warm' and lead['owner'] is None and lead['status']=='Follow-up Sent') or (expected=='Cold' and lead['status']=='Closed') or (expected=='Review' and lead['status'] in ('Handed Over','Opted-out')))
    labels=('Hot','Warm','Cold'); matrix={a:{b:0 for b in labels} for a in labels}
    for row,lead in zip(rows,predictions):
        if row['label'] in labels and lead['score'] in labels: matrix[row['label']][lead['score']]+=1
    metrics={k:{'precision':round(matrix[k][k]/max(1,sum(matrix[a][k] for a in labels)),3),'recall':round(matrix[k][k]/max(1,sum(matrix[k].values())),3)} for k in labels}
    targets = {
        'need': [True]*10 + [False, True, False, False, False, True, True, True, False, False, True, True, True, False],
        'budget': [50000,80000,120000,40000,30000,None,40000,None,None,None,None,None,None,None,None,None,None,60000,None,None,75000,50000,90000,None],
        'timeline': ['urgent']*5 + ['later',None,None,'later',None,None,'later',None,None,None,'urgent',None,None,None,None,'urgent','urgent','urgent',None],
        'decision_maker': [True]*5 + [False,False,True,False,False,False,False,False,False,False,False,True,False,False,False,True,False,True,False],
    }
    extraction = {field: round(sum(predictions[i]['extracted'].get(field)==value
                  for i,value in enumerate(values))/len(values),3) for field,values in targets.items()}
    replay = process(rows[0]['payload'], db, variant)
    idempotent = replay['id'] == predictions[0]['id'] and sum(
        item.get('action') == 'booking_question' for item in replay['history']) == 1
    results[variant]={'field_accuracy':extraction,'idempotent_hot_replay':idempotent,'accuracy':round(sum(r['label']==p['score'] for r,p in zip(rows,predictions) if r['label'] in labels)/sum(r['label'] in labels for r in rows),3),'confusion_matrix':matrix,'per_class':metrics,'routing_correct':routing_ok,'duplicates_correct':duplicate_ok,'duplicates_total':sum('duplicate_of' in r for r in rows),'model':MODEL,'fallbacks':sum(any(h.get('audit',{}).get('fallback') for h in p['history']) for p in predictions),'latency_ms_mean':round(sum(lat)/len(lat),3),'cost_usd_per_lead':0 if LOCAL else None,'errors':[{'case':i,'expected':r['label'],'actual':p['score']} for i,(r,p) in enumerate(zip(rows,predictions)) if r['label'] in labels and r['label']!=p['score']]}
Path(__file__).with_name('results.json').write_text(json.dumps(results,indent=2))
for variant,result in results.items(): print(variant, 'accuracy',result['accuracy'],'hot recall',result['per_class']['Hot']['recall'],'routing',result['routing_correct'],'/',len(rows))

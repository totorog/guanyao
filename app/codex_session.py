"""File handoff to the current Codex conversation, without a separate API.

This does not embed or impersonate a model in FastAPI. Codex reads a pending
packet, writes a real interpretation, then validates and imports that result.
"""
import json
import os
from .engine import calculate
from .knowledge import retrieve,CARDS,VERSION
from . import ai,storage

INPUT_FIELDS=('input_mode','lines','hexagram','moving','question','category','relationship','use_relative','datetime','month_branch','day_ganzhi','illness_phase','study_purpose','time_scope','details','coin_cast')

def prepare(data):
    safe={k:data[k] for k in INPUT_FIELDS if k in data}
    chart=calculate(safe);evidence=retrieve(safe,chart)
    missing=chart['use_context']['missing']
    record=storage.save_history(dict(input=safe,chart=chart,evidence=evidence,kb_version=VERSION,
         status='needs_input' if missing else 'awaiting_codex',model='Codex 当前会话',ai=None,references=[],
         interpretation_origin='codex_session',
         message='；'.join(missing) if missing else '卦象和原书资料已保存。请在当前Codex对话说“解释最新待解卦象”。解释完成后会保存到历史；此按钮不调用独立API。',
         retrieved_ids=[r['id'] for r in evidence['rules']]+[r['id'] for r in evidence['examples']]))
    if not missing:
        folder=storage.DATA/'codex_requests';folder.mkdir(exist_ok=True)
        path=folder/(record['id']+'.json')
        fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,'w',encoding='utf-8') as f:json.dump(record,f,ensure_ascii=False,indent=2)
    return record

def complete(identifier,result,review_note='当前Codex会话对照原PDF后的解释'):
    record=storage.get_history(identifier)
    if not record or record['status']!='awaiting_codex':raise ValueError('只接受尚待当前Codex解读的记录。')
    if record['kb_version']!=VERSION:raise ValueError('知识库已更新，请重新保存待解卦象。')
    if calculate(record['input'])!=record['chart']:raise ValueError('计算事实已更新，请重新保存待解卦象。')
    evidence=record['evidence']
    verified=ai.validate_result(json.dumps(result,ensure_ascii=False),record['chart'],evidence)
    examples={x['id']:x for x in evidence['examples']}
    refs=[dict(id=x,title=CARDS[x]['title'] if x in CARDS else '原书卦盘 '+x,
               sources=CARDS[x]['sources'] if x in CARDS else examples[x]['sources']) for x in verified['citations']]
    final=dict(record);final.pop('id');final.pop('created_at')
    final.update(status='complete',ai=verified,references=refs,request_id=identifier,source_review_note=review_note,
                 message='当前Codex会话已给出解释，卦象、取用和引用校验通过；未调用独立API。')
    saved=storage.save_history(final)
    # Keep the request trace but mark it fulfilled, linking to the completed
    # record so the web's refresh button can display the actual explanation.
    record.update(status='codex_completed',completed_record_id=saved['id'],message='当前Codex解释已完成，请查看完成记录。')
    con=storage.db()
    try:
        con.execute('UPDATE history SET status=?,data=? WHERE id=?',(record['status'],json.dumps(record,ensure_ascii=False),identifier));con.commit()
    finally:con.close()
    return saved

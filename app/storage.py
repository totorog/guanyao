import json
import os
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit
import httpx
from .runtime import resource_root, data_directory

ROOT=resource_root()
DATA=data_directory()
SETTINGS=DATA/'settings.json'
HISTORY=DATA/'history.sqlite3'

def settings_internal():
    return json.loads(SETTINGS.read_text(encoding='utf-8')) if SETTINGS.exists() else {'base_url':'https://api.openai.com/v1','model':'','api_key':''}

def settings_public():
    s=settings_internal();return dict(base_url=s['base_url'],model=s['model'],configured=bool(s['model'] and s['api_key']),has_key=bool(s['api_key']))

def chat_completions_endpoint(base_url):
    """Accept a provider base URL or a full Chat Completions endpoint.

    Never permit credentials/query secrets in URLs; the API key belongs only in
    the Authorization header. A bare host uses the conventional /v1 prefix.
    Custom base paths are preserved, including providers with /api/v1 prefixes.
    """
    if not isinstance(base_url,str) or len(base_url)>500 or any(ord(c)<32 or ord(c)==127 for c in base_url):
        raise ValueError('服务地址须为有效的HTTP(S)接口地址。')
    base=base_url.strip().rstrip('/')
    try:
        u=urlsplit(base)
        valid=(u.scheme in ('http','https') and bool(u.hostname)
               and '@' not in u.netloc and '?' not in base and '#' not in base
               and not any(c.isspace() for c in u.netloc))
        u.port  # Reject malformed/out-of-range ports before a network request.
    except ValueError:
        valid=False
    if not valid:raise ValueError('服务地址须为不含密钥、查询参数或用户密码的HTTP(S)接口地址。')
    base=u.scheme+base[len(u.scheme):]
    endpoint=base if u.path.endswith('/chat/completions') else base+('/v1' if not u.path else '')+'/chat/completions'
    try:
        return str(httpx.URL(endpoint))
    except (httpx.InvalidURL,ValueError) as exc:
        raise ValueError('服务地址须为有效的HTTP(S)接口地址。') from exc

def save_settings(data):
    old=settings_internal();base=str(data.get('base_url',old['base_url'])).strip().rstrip('/');model=str(data.get('model',old['model'])).strip()
    endpoint=chat_completions_endpoint(base)
    if len(base)>500 or len(model)>200:raise ValueError('地址或模型名称过长。')
    if not isinstance(data.get('api_key',''),str) or not isinstance(data.get('clear_key',False),bool):
        raise ValueError('请填写文本密钥或明确选择清除密钥。')
    key=data.get('api_key','').strip()
    if data.get('clear_key'):
        key=''
    elif not key and old['api_key']:
        # Compare the actual request targets, including custom paths and ports.
        if endpoint!=chat_completions_endpoint(old['base_url']):
            raise ValueError('服务接口已更改，请填写新接口的密钥或勾选清除已保存的密钥。原配置未改动。')
        key=old['api_key']
    if len(key)>4096:raise ValueError('密钥长度异常。')
    if not key.isascii() or any(not c.isprintable() for c in key):
        raise ValueError('密钥包含无效字符，请检查是否粘贴了换行或其他内容。')
    DATA.mkdir(parents=True,exist_ok=True,mode=0o700);temp=DATA/('settings-'+uuid.uuid4().hex+'.tmp')
    fd=os.open(temp,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    with os.fdopen(fd,'w',encoding='utf-8') as f:json.dump(dict(base_url=base,model=model,api_key=key),f)
    os.replace(temp,SETTINGS);os.chmod(SETTINGS,0o600)
    return settings_public()

def db():
    DATA.mkdir(parents=True,exist_ok=True,mode=0o700);c=sqlite3.connect(HISTORY)
    c.execute('CREATE TABLE IF NOT EXISTS history(id TEXT PRIMARY KEY,created_at TEXT,status TEXT,data TEXT)');os.chmod(HISTORY,0o600);return c

def save_history(record):
    record=dict(record,id=uuid.uuid4().hex,created_at=datetime.now().astimezone().isoformat())
    c=db()
    try:c.execute('INSERT INTO history VALUES(?,?,?,?)',(record['id'],record['created_at'],record['status'],json.dumps(record,ensure_ascii=False)));c.commit()
    finally:c.close()
    return record

def list_history():
    c=db()
    try:
        records=[json.loads(x[0]) for x in c.execute('SELECT data FROM history ORDER BY created_at DESC LIMIT 200')]
        return [dict(id=x['id'],created_at=x['created_at'],status=x['status'],question=x['input'].get('question',''),base=x['chart']['base']['name'],changed=x['chart']['changed']['name'],model=x.get('model'),kb_version=x['kb_version'],interpretation_origin=x.get('interpretation_origin'),completed_record_id=x.get('completed_record_id')) for x in records]
    finally:c.close()

def get_history(identifier):
    c=db()
    try:r=c.execute('SELECT data FROM history WHERE id=?',(identifier,)).fetchone();return json.loads(r[0]) if r else None
    finally:c.close()

def markdown(record):
    ch=record['chart'];out=['# 增删卜易解卦记录','',f"时间：{record['created_at']}；状态：{record['status']}；知识库：{record['kb_version']}；模型：{record.get('model') or '未调用'}",'',str(record['input'].get('question','')),'',f"本卦：{ch['base']['name']}；变卦：{ch['changed']['name']}；动爻：{ch['moving_positions']}",'']
    cast=record['input'].get('coin_cast')
    if cast:
        out+=['## 原始投掷记录','',f"面向约定：{cast['back_face']}按原书的背计算。第1次为初爻，第6次为上爻。",'', '|次序|朝上的三面|换算数值|','|---|---|---|']
        for i,result in enumerate(cast['results'],1):out.append(f"|{i}|{result}|{record['input']['lines'][i-1]}|")
        out+=['']
    out+=['## 程序计算事实','','|爻|值|六神|六亲纳甲|世应|动变|','|---|---|---|---|---|---|']
    for r in reversed(ch['lines']):out.append(f"|{r['position']}|{r['value']}|{r['spirit'] or '待日干'}|{r['relative']}{r['stem']}{r['branch']}{r['element']}|{'世' if r['shi'] else '应' if r['ying'] else ''}|{r['change']['relative']+r['change']['branch'] if r['moving'] else ''}|")
    out+=['',json.dumps(ch['calendar'],ensure_ascii=False),'','## AI 综合判断','']
    ai=record.get('ai')
    if ai:
        out += [ai['summary'],'',ai['use_reason'],'']
        for key,title in [('favorable','有利条件'),('unfavorable','不利条件'),('movement','动变'),('timing','应期'),('uncertainty','局限')]:out+=['### '+title,'',*['- '+x for x in ai[key]],'']
        out+=['### 规则条件与例外核对','']
        for check in ai.get('rule_checks',[]):out += [f"- {check['id']}：{check['application']}；例外：{check['exception_check']}"]
    else:out += [record.get('message','尚未完成AI综合解读')]
    out+=['','## 原书依据','']
    for ref in record.get('references',[]):out += [f"- {ref['id']} {ref['title']}：PDF {', '.join(str(s['pdf_page']) for s in ref['sources'])}"]
    # Display-only PDF quotations are recomputed when exporting an older record.
    # Keep its original model text and stored references intact.
    from .chart_sources import for_chart
    original=record.get('chart_sources') or for_chart(ch)
    out+=['','## 卦象对应的原书','',original['note'],'',f"原文索引版本：{original['version']}（原文展示资料，不改写AI判断）",'']
    for table in original['tables']:
        out += ['### '+' / '.join(table['roles'])+' · '+table['name'],'',table['scope'],'',
                '原文位置：'+', '.join(f"PDF {s['pdf_page']} / 书内 {s['book_page']}" for s in table['sources']),'','```text',table['raw_text'],'```','']
        if any(s['pdf_page'] not in table['row_pdf_pages'] for s in table['title_sources']):
            out += [f"跨页说明：卦名标题在PDF {', '.join(str(s['pdf_page']) for s in table['title_sources'])}，六行卦图在PDF {', '.join(map(str,table['row_pdf_pages']))}。",'']
        for note in table['editorial_notes']:out += ['- 校读说明：'+note]
        for correction in table['corrections']:out += [f"- {correction['position']}爻：原印 {correction['printed']}；正文校读 {correction['checked']}。"]
    out+=['',f"六爻阴阳与动爻完全相同的书例：{original['exact_case_count']}；展示前{len(original['examples'])}例。",'']
    if original['no_match_message']:out += [original['no_match_message'],'']
    for example in original['examples']:
        cal=example['calendar']
        out += ['### '+example['id']+' '+example['title'],'',example['scope'],'',
                f"原书日期：{cal['month_branch'] or '缺月建'}月 / {cal['day_ganzhi'] or '缺日干支'}；日期来源：{cal['provenance']}",
                '']
        for context in example.get('context_excerpts',[]):
            out += [f"近前文节选 · PDF {context['pdf_page']} / 书内 {context['book_page']}",'','```text',context['text'],'```','']
        for segment in example['excerpts']:
            out += [f"原页节选 · PDF {segment['pdf_page']} / 书内 {segment['book_page']} · 文本层第{segment['first_line']}–{segment['last_line']}行",'',
                    '```text',segment['text'],'```','']
        for followup in example.get('followups',[]):
            out += [f"原文后续占卦：{followup['id']} {followup['title']}；PDF {', '.join(str(s['pdf_page']) for s in followup['sources'])}",followup['note'],'']
    return '\n'.join(out)+'\n'

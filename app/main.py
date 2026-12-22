import json
import hashlib
from pathlib import Path
from urllib.parse import urlsplit
from fastapi import FastAPI,Request,HTTPException
from fastapi.responses import FileResponse,JSONResponse,Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from .engine import calculate,CAT,BY_NAME
from .knowledge import search,retrieve,CARDS,CASE_CARDS,VERSION
from . import storage,ai,codex_session,chart_sources
from .runtime import resource_root, instance_root

ROOT=resource_root()
APP_VERSION=(ROOT/'VERSION').read_text(encoding='utf-8').strip()
INSTANCE_ID=hashlib.sha256(str(instance_root().resolve()).encode()).hexdigest()[:16]
app=FastAPI(title='增删卜易 · 本机解卦',docs_url=None,redoc_url=None)
app.add_middleware(TrustedHostMiddleware,allowed_hosts=['127.0.0.1','localhost','[::1]'])

@app.middleware('http')
async def local_request(request,call_next):
    origin=request.headers.get('origin')
    if origin:
        u=urlsplit(origin)
        if u.scheme!='http' or u.netloc!=request.headers.get('host'):return JSONResponse({'detail':'仅接受本机网页来源。'},status_code=403)
    if request.method in ('POST','PUT','PATCH','DELETE') and request.headers.get('x-local-client')!='zsby':return JSONResponse({'detail':'本机请求标识缺失。'},status_code=403)
    response=await call_next(request)
    response.headers['X-Content-Type-Options']='nosniff'
    response.headers['Referrer-Policy']='same-origin'
    response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'self'"
    return response

@app.exception_handler(ValueError)
async def invalid(request,error):return JSONResponse({'detail':str(error)},status_code=422)

@app.get('/')
@app.get('/settings')
def index():return FileResponse(ROOT/'web/index.html',headers={'Cache-Control':'no-store'})

@app.get('/api/docs')
def interface_docs():return FileResponse(ROOT/'web/api.html')

@app.get('/api/meta')
def meta():return dict(application='zsby-local',app_version=APP_VERSION,schema_version=1,categories=list(CAT.values()),hexagrams=list(BY_NAME.values()),kb_version=VERSION,reading_pages=205,
                       instance_id=INSTANCE_ID,public_api_default=True,source_pdf_available=(ROOT/'source/增删卜易.pdf').is_file(),
                       source_images_available=all((ROOT/f'source/pages/page-{p:03d}.png').is_file() for p in range(1,206)))

@app.post('/api/chart')
def chart(data:dict):
    return calculate(validate_input(data))

@app.post('/api/chart/sources')
def original_chart_sources(data:dict):
    return chart_sources.for_chart(calculate(validate_input(data)))

def validate_input(data):
    """Validate all supplied text, then retain only active fields for this cast."""
    for field in ('input_mode','hexagram','question','category','relationship','use_relative','datetime','month_branch','day_ganzhi','illness_phase','study_purpose','time_scope','details'):
        if field in data and not isinstance(data[field],str):raise ValueError(f'{field} 须为文字字段。')
        if len(data.get(field) or '')>4000:raise ValueError('输入字段过长，请控制在4000字以内。')
    safe = {key: data[key] for key in codex_session.INPUT_FIELDS if key in data}
    if safe.get('category') != 'illness':
        safe.pop('illness_phase', None)
    if safe.get('category') != 'study':
        safe.pop('study_purpose', None)
    if safe.get('input_mode') == 'hexagram':
        safe.pop('lines', None)
    else:
        safe.pop('hexagram', None)
        safe.pop('moving', None)
    # Keep coin_cast in either mode so parse_values rejects incompatible records.
    return safe

@app.post('/api/interpret')
async def interpretation(data:dict):
    safe=validate_input(data)
    chart=calculate(safe);evidence=retrieve(safe,chart)
    record=dict(input=safe,chart=chart,kb_version=VERSION,model=storage.settings_public()['model'],ai=None,references=[])
    if chart['use_context']['missing']:record.update(status='needs_input',message='；'.join(chart['use_context']['missing']))
    else:
        try:
            result,model=await ai.interpret(safe,chart,evidence)
            example_map={r['id']:r for r in evidence['examples']}
            refs=[dict(id=x,title=CARDS[x]['title'] if x in CARDS else '卦例 '+x,sources=CARDS[x]['sources'] if x in CARDS else example_map[x]['sources']) for x in result['citations']]
            record.update(status='complete',message='已通过卦象、用神候选和引用校验。',ai=result,model=model,references=refs)
        except ai.AIError as e:record.update(status=e.status,message=e.message)
    record['retrieved_ids']=[r['id'] for r in evidence['rules']]+[r['id'] for r in evidence['examples']]
    return storage.save_history(record)

@app.post('/api/codex/prepare')
def prepare_for_codex(data:dict):
    return codex_session.prepare(validate_input(data))

@app.get('/api/knowledge')
def knowledge(q:str='',scope:str='all'):return dict(version=VERSION,entries=search(q,scope))

@app.get('/api/knowledge/{identifier}')
def card(identifier:str):
    value=CARDS.get(identifier) or CASE_CARDS.get(identifier)
    if value is None:raise HTTPException(404,'知识条目不存在。')
    return value

@app.get('/api/page/{page}')
def page(page:int):
    if page<1 or page>205:raise HTTPException(404,'页码不存在。')
    text_path=ROOT/f'source/text/page-{page:03d}.txt'
    if not text_path.is_file():raise HTTPException(404,'此分享包未包含该页正文文本。')
    return dict(pdf_page=page,book_page=page-1 if page>1 else None,text=text_path.read_text(encoding='utf-8'),image=f'/source/page/{page}.png',pdf=f'/source/book.pdf#page={page}',
                image_available=(ROOT/f'source/pages/page-{page:03d}.png').is_file(),pdf_available=(ROOT/'source/增删卜易.pdf').is_file())

@app.get('/source/page/{page}.png')
def page_image(page:int):
    if page<1 or page>205:raise HTTPException(404,'页码不存在。')
    path=ROOT/f'source/pages/page-{page:03d}.png'
    if not path.is_file():raise HTTPException(404,'此分享包未包含原页图片，可查看对应页正文文本。')
    return FileResponse(path)

@app.get('/source/book.pdf')
def book():
    path=ROOT/'source/增删卜易.pdf'
    if not path.is_file():raise HTTPException(404,'此分享包未包含原PDF，可在知识库中查看逐页正文文本。')
    return FileResponse(path,media_type='application/pdf')

@app.get('/api/settings')
def settings():return storage.settings_public()

@app.post('/api/settings')
def update_settings(data:dict):return storage.save_settings(data)

@app.post('/api/settings/test')
async def test_model_settings():return await ai.test_connection()

@app.get('/api/history')
def histories():return storage.list_history()

@app.get('/api/history/{identifier}')
def history(identifier:str):
    r=storage.get_history(identifier)
    if not r:raise HTTPException(404,'记录不存在。')
    return chart_sources.attach(r)

@app.get('/api/history/{identifier}/export/{format}')
def export(identifier:str,format:str):
    r=history(identifier)
    if format=='json':body=json.dumps(r,ensure_ascii=False,indent=2);mime='application/json'
    elif format=='md':body=storage.markdown(r);mime='text/markdown'
    else:raise HTTPException(400,'支持md或json。')
    return Response(body,media_type=mime,headers={'Content-Disposition':f'attachment; filename="zsby-{identifier}.{format}"'})

app.mount('/static',StaticFiles(directory=ROOT/'web'),name='static')

'use strict';
const $=id=>document.getElementById(id);let meta,currentRecord,lastInput,busy=false,knowledgeRequest=0,sourceRequest=0;
let coinResults=Array(6).fill(null),coinEdit=null,castStep=1;
const statusNames={superseded:'已有修订解释',awaiting_codex:'等待当前 Codex',codex_completed:'当前 Codex 已完成',needs_input:'待补齐背景',model_not_configured:'模型尚未配置',model_connection_failed:'模型连接失败',model_response_invalid:'模型响应格式错误',citation_validation_failed:'解读未通过依据校验',complete:'已完成综合解读'};
const statusName=s=>statusNames[s]||s;
function node(tag,text,cls){const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;}
async function api(url,data){const r=await fetch(url,data?{method:'POST',headers:{'Content-Type':'application/json','X-Local-Client':'zsby'},body:JSON.stringify(data)}:{});let value;try{value=await r.json();}catch{throw Error('本机服务返回格式异常。');}if(!r.ok)throw Error(typeof value.detail==='string'?value.detail:JSON.stringify(value.detail));return value;}
let screenVersion=0,settingsVersion=0,historyVersion=0;
const modeDrafts=new Map();
function show(view,refresh=true){
  screenVersion++;
  if(view!=='knowledge')knowledgeRequest++;
  if(view!=='history')historyVersion++;
  if(meta)$('boot-error').hidden=true;
  if(view!=='settings'&&!$('settings').hidden){settingsVersion++;resetSecret();}
  document.querySelectorAll('.view').forEach(s=>s.hidden=s.id!==view);
  document.querySelectorAll('nav button').forEach(b=>b.classList.toggle('active',b.dataset.view===view));
  if(refresh&&view==='knowledge')loadKnowledge();
  if(refresh&&view==='history')loadHistory();
  if(refresh&&view==='settings')loadSettings();
  const address=new URL(window.location.href);
  address.pathname=view==='settings'?'/settings':'/';
  if(currentRecord&&['settings','result'].includes(view))address.searchParams.set('record',currentRecord.id);
  else address.searchParams.delete('record');
  window.history.replaceState(null,'',address);document.body.dataset.view=view;
  document.dispatchEvent(new CustomEvent('guanyao:view',{detail:{view}}));
  window.scrollTo({top:0,behavior:'instant'});
}
function clearDrafts(){
  modeDrafts.clear();
  delete $('tosses').dataset.mode;
  $('toss-entry').value='';
  $('toss-entry').dispatchEvent(new Event('input'));
}
function buildTosses(){
  const mode=$('input-mode').value,area=$('tosses');
  if(['lines','coins'].includes(area.dataset.mode)){
    modeDrafts.set(area.dataset.mode,Array.from(area.querySelectorAll('select'),s=>s.value));
  }
  area.dataset.mode=mode;area.replaceChildren();$('cast-step-error').textContent='';
  for(let i=1;i<=6;i++){
    const label=node('label',`第 ${i} 次 · ${i===1?'初爻':i===6?'上爻':i+'爻'}`),select=node('select');
    select.id='toss-'+i;select.setAttribute('aria-label',`第${i}次摇卦`);select.add(new Option('请选择',''));
    const choices=mode==='coins'?[[1,'1 背 → 7'],[2,'2 背 → 8'],[3,'3 背 → 9'],[0,'0 背 → 6']]:[[7,'7 少阳'],[8,'8 少阴'],[9,'9 老阳'],[6,'6 老阴']];
    choices.forEach(([v,t])=>select.add(new Option(t,v)));select.value=modeDrafts.get(mode)?.[i-1]??'';select.onchange=updateCastNext;label.append(select);area.append(label);
  }
  $('toss-help').textContent=mode==='coins'?'按原书背面数记录六次：0背老阴6，1背少阳7，2背少阴8，3背老阳9。第1次为初爻，第6次为上爻。':'填写已有的六次6/7/8/9数值；第1次为初爻，第6次为上爻。';
  $('face-input').hidden=mode!=='faces';$('hex-input').hidden=mode!=='hexagram';$('line-input').hidden=!['lines','coins'].includes(mode);
  renderFaceRecorder();updateCastNext();
}
function valuesFromForm(){
  const mode=$('input-mode').value;
  if(mode==='faces'){if(coinEdit!==null)throw Error('请先保存正在修改的那一次结果。');return CoinCast.sixValues(coinResults,$('back-face').value);}
  if(mode==='hexagram'){if(!$('hexagram').value)throw Error('请选择本卦。');return [];}
  const raw=Array.from({length:6},(_,i)=>$('toss-'+(i+1)).value);
  if(raw.some(v=>v===''))throw Error('请填齐六次投掷结果，再进入下一步。');
  return raw.map(v=>mode==='coins'?6+Number(v):Number(v));
}
function inputData(){
  const mode=$('input-mode').value;
  const d={input_mode:mode==='hexagram'?'hexagram':'lines',lines:valuesFromForm(),question:$('question').value.trim(),category:$('category').value,relationship:$('relationship').value,use_relative:$('use').value,datetime:$('datetime').value,month_branch:$('month').value,day_ganzhi:$('day').value.trim(),time_scope:$('time-scope').value,details:$('details').value,};
  if(mode==='hexagram'){
    delete d.lines;d.hexagram=$('hexagram').value;
    d.moving=Array.from(document.querySelectorAll('#moving input:checked'),x=>Number(x.value));
  }
  if(d.category==='study')d.study_purpose=$('study-purpose').value;
  if(d.category==='illness')d.illness_phase=$('illness-phase').value;
  if(mode==='faces')d.coin_cast={results:[...coinResults],back_face:$('back-face').value};
  return d;
}
function fillInput(d){
  clearDrafts();
  const raw=d.coin_cast;
  coinResults=raw?[...raw.results]:Array(6).fill(null);coinEdit=null;$('toss-entry').value='';$('back-face').value=raw?.back_face||'反';
  $('input-mode').value=raw?'faces':d.input_mode==='hexagram'?'hexagram':'lines';buildTosses();
  if($('input-mode').value==='lines')(d.lines||[]).forEach((v,i)=>$('toss-'+(i+1)).value=v);
  $('hexagram').value=d.hexagram||'';document.querySelectorAll('#moving input').forEach(x=>x.checked=(d.moving||[]).includes(Number(x.value)));
  for(const [id,key] of [['question','question'],['category','category'],['relationship','relationship'],['use','use_relative'],['datetime','datetime'],['month','month_branch'],['day','day_ganzhi'],['time-scope','time_scope'],['details','details'],['illness-phase','illness_phase'],['study-purpose','study_purpose']])$(id).value=d[key]||'';
  categoryHint();updateCastNext();goCastStep(3);
}
function shanghaiNow(){return new Intl.DateTimeFormat('sv-SE',{timeZone:'Asia/Shanghai',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',second:'2-digit',hour12:false}).format(new Date()).replace(' ','T');}
function goCastStep(step){
  if(step===3){try{valuesFromForm();renderCastReview();}catch(e){$('cast-step-error').textContent=e.message;return;}}
  if(step!==castStep)screenVersion++;
  castStep=step;$('input').dataset.step=step;document.body.dataset.castStep=step;document.dispatchEvent(new CustomEvent('guanyao:step',{detail:{step}}));document.querySelectorAll('.cast-page').forEach((page,i)=>page.hidden=i+1!==step);
  document.querySelectorAll('.cast-steps li').forEach(li=>{const active=Number(li.dataset.step)===step;li.classList.toggle('active',active);if(active)li.setAttribute('aria-current','step');else li.removeAttribute('aria-current');});
  $('cast-title').textContent=['起卦方法','逐次记录朝上的三面','核对记录，说明这次所问'][step-1];
  $('cast-subtitle').textContent=['把所问之事想清楚。每次抛出三枚硬币，按朝上的正反面记录，六次成卦。','抛一次记一次，共六次。按顺序填写，输错可以修改。','核对实际起卦时间与问题，随后由你配置的 AI 对照原书解读。'][step-1];
  if(step===2)renderFaceRecorder();
  if(step!==1)$('cast-title').focus({preventScroll:true});
  window.scrollTo({top:0,behavior:'instant'});
}
function currentPreview(){
  let lines=valuesFromForm();
  if($('input-mode').value==='hexagram'){
    const base=meta.hexagrams.find(h=>h.name===$('hexagram').value);
    const moves=Array.from(document.querySelectorAll('#moving input'),el=>el.checked);
    lines=base.bits.map((bit,i)=>moves[i]?(bit?9:6):(bit?7:8));
  }
  return CoinCast.preview(lines,meta.hexagrams);
}
function pairText(pair){
  return pair.moving.length?pair.base.name+' → '+pair.changed.name:pair.base.name+' · 静卦';
}
function renderPair(pair,root){
  root.replaceChildren();
  const charts=pair.moving.length?[pair.base,pair.changed]:[pair.base];
  charts.forEach((chart,j)=>{
    if(j)root.append(node('span','→','pair-arrow'));
    const group=node('div',undefined,'pair-hex');
    group.append(node('span',j?'变卦':charts.length===1?'静卦':'本卦'));
    const diagram=node('div',undefined,'pair-lines');
    diagram.setAttribute('aria-hidden','true');
    [...chart.bits].reverse().forEach((bit,i)=>{
      const line=node('i',undefined,bit?'solid':'split');
      if(pair.moving.includes(6-i))line.classList.add('is-moving');
      diagram.append(line);
    });
    group.append(diagram,node('strong',chart.name));root.append(group);
  });
}
function updateCastNext(){
  let ready=true;try{valuesFromForm();}catch{ready=false;}
  $('cast-next').disabled=!ready;const finalStep=document.querySelector('[data-cast-step="3"]');if(finalStep)finalStep.disabled=!ready;
  const mode=$('input-mode').value;
  $('cast-record-label').textContent=mode==='hexagram'?'录入卦象':'记录六次';
  $('cast-record-note').textContent=mode==='hexagram'?'选择本卦与动爻':'由初爻到上爻';
  if(castStep===2){
    const headings={faces:['逐次记录朝上的三面','抛一次记一次，共六次。按顺序填写，输错可以修改。'],hexagram:['输入已有本卦与动爻','选择本卦，再勾选发动的爻。没有动爻时，留空即可。'],lines:['填写六次摇卦数值','按初爻到上爻填写 6、7、8、9，下一步核对卦象。'],coins:['填写六次铜钱背数','每次填写 0 至 3 个背面，先确认正反约定，六次保持一致。']};
    const [title,subtitle]=headings[mode];$('cast-title').textContent=title;$('cast-subtitle').textContent=subtitle;
  }
  const pair=ready?currentPreview():null;
  const count=mode==='faces'?coinResults.filter(Boolean).length:[...$('tosses').querySelectorAll('select')].filter(s=>s.value!=='').length;
  const live=$('live-reading');
  live.classList.toggle('is-complete',!!pair);
  live.textContent=pair?pairText(pair)+(pair.moving.length?'　动爻 '+pair.moving.join('、'):''):
    mode==='hexagram'?'选好本卦后，可预览变卦':coinEdit!==null&&mode==='faces'?'正在修改第 '+(coinEdit+1)+' 次':'已记 '+count+' / 6';
  if(mode==='faces'&&pair){
    renderPair(pair,$('cast-pair'));
    const positions=pair.moving.map(p=>['初爻','二爻','三爻','四爻','五爻','上爻'][p-1]);
    $('pair-summary').textContent=positions.length?positions.join('、')+'发动。朱色标记动爻，变卦中对应的阴阳互换。':'六爻皆静，本卦没有变化。';
  }
  $('cast-step-2').dataset.ready=String(ready);
  $('review-edit').textContent=mode==='hexagram'?'修改本卦与动爻':'修改六次记录';
  $('back-to-record').textContent=mode==='hexagram'?'返回录入卦象':'返回六次记录';
  $('recording-status').textContent=mode==='faces'&&coinEdit!==null?`请先保存正在修改的第${coinEdit+1}次结果。`:ready?'已记录完整，可以进入下一步核对。':mode==='faces'?`已记录 ${coinResults.filter(Boolean).length} / 6 次；填齐后可进入下一步。`:mode==='hexagram'?'请选择本卦，动爻可留空。':'请填齐六次结果。';
}
function showFaceFeedback(){
  const text=$('toss-entry').value;$('toss-error').textContent='';
  if(!text.trim()){$('toss-feedback').textContent='';$('record-toss').disabled=true;return;}
  try{const v=CoinCast.valueOf(text,$('back-face').value);$('record-toss').disabled=$('toss-entry').disabled;$('toss-feedback').textContent=`本次：${CoinCast.normalize(text)} · ${['老阴（动爻）','少阳（静爻）','少阴（静爻）','老阳（动爻）'][v-6]}`;}
  catch{$('record-toss').disabled=true;$('toss-feedback').textContent='请填三个正 / 反。';}
}
function renderFaceRecorder(){
  const count=coinResults.filter(Boolean).length,index=coinEdit!==null?coinEdit:coinResults.findIndex(v=>!v),finished=index<0;
  $('toss-progress').textContent=`${count} / 6`;$('record-progress-fill').style.width=`${count/6*100}%`;$('toss-counter').textContent=finished?'六次均已记录':`${coinEdit!==null?'正在修改第':'第'} ${index+1} 次 · 共 6 次`;
  $('toss-title').textContent=finished?'六掷成卦':'三枚硬币朝上是什么？';
  $('coin-controls').hidden=finished;
  $('completed-cast').hidden=!finished;
  $('face-convention').textContent=`本次约定：“${$('back-face').value}”按原书的背计算，六次保持一致。`;
  $('toss-entry').disabled=$('record-toss').disabled=finished;document.querySelectorAll('#face-options button').forEach(b=>b.disabled=finished);
  $('record-toss').textContent=coinEdit!==null?'保存这次修改':'记录本次';$('undo-toss').disabled=$('clear-tosses').disabled=count===0;
  $('clear-confirmation').hidden=true;const rows=$('face-records');rows.replaceChildren();
  for(let i=0;i<6;i++){
    const row=node('div',undefined,'face-record');
    const result=coinResults[i],v=result?CoinCast.valueOf(result,$('back-face').value):null;
    const position=['初爻','二爻','三爻','四爻','五爻','上爻'][i];
    row.classList.toggle('is-pending',!result);row.classList.toggle('is-current',i===index);
    row.append(node('span','第'+(i+1)+'次 · '+position,'help'));
    if(result){
      const changing=v===6||v===9;
      const line=node('span',undefined,'line-info');
      const bar=node('i',undefined,v%2?'solid':'split');
      bar.setAttribute('aria-hidden','true');
      line.classList.toggle('is-moving',changing);
      line.append(bar,node('span',['老阴','少阳','少阴','老阳'][v-6]+(changing?' · 动':'')));
      row.append(node('strong',result),line);
      const button=node('button','修改','secondary small');
      button.type='button';button.setAttribute('aria-label','修改第'+(i+1)+'次结果');
      button.onclick=()=>{
        coinEdit=i;$('toss-entry').value=result;renderFaceRecorder();
        $('coin-recorder').scrollIntoView({block:'nearest'});$('toss-entry').focus({preventScroll:true});
      };
      row.append(button);
    }else row.append(node('strong',i===index?'等待本次投掷':'待记录'));
    rows.append(row);
  }
  $('toss-entry').dispatchEvent(new Event('guanyao:recorder'));
  showFaceFeedback();updateCastNext();
}
function recordFace(){
  const index=coinEdit!==null?coinEdit:coinResults.findIndex(v=>!v);if(index<0)return;
  try{coinResults[index]=CoinCast.normalize($('toss-entry').value);coinEdit=null;$('toss-entry').value='';renderFaceRecorder();if(coinResults.some(v=>!v)){if($('toss-entry').dataset.inputSource==='coins')document.querySelector('.oracle-coin[data-coin="0"]').focus({preventScroll:true});else $('toss-entry').focus();}else{$('cast-next').focus({preventScroll:true});$('coin-recorder').scrollIntoView({block:'start'});}}
  catch(e){$('toss-error').textContent=e.message;$('toss-entry').focus();}
}
function renderCastReview(){
  const root=$('cast-review');root.replaceChildren();const mode=$('input-mode').value;
  const pair=currentPreview();
  if(pair)root.append(node('strong',pairText(pair),'review-name'));
  if(mode==='faces'){
    root.append(node('p',`原始结果（第1次 → 第6次）：${coinResults.join(' · ')}`),node('p',`面向约定：“${$('back-face').value}”算背。六次已按这个约定换算。`,'help'));
    const details=node('details');details.append(node('summary','查看自动换算的六爻数值'),node('p',valuesFromForm().join('、')));root.append(details);
  }else if(mode==='hexagram')root.append(node('p',`${$('hexagram').value} · 动爻 ${Array.from(document.querySelectorAll('#moving input:checked'),x=>x.value).join('、')||'无'}`));
  else root.append(node('p','第1次 → 第6次：'+valuesFromForm().join('、')));
}
function performFromForm(preview,route='api'){
  try{perform(inputData(),preview,route);}catch(e){show('input');goCastStep(2);$('cast-step-error').textContent=e.message;}
}
function startNewCast(){
  clearDrafts();$('result-content').replaceChildren();$('cast-review').replaceChildren();
  $('cast-pair').replaceChildren();$('back-face').value='反';
  $('cast-form').querySelectorAll('details').forEach(d=>d.open=false);
  coinResults=Array(6).fill(null);coinEdit=null;$('toss-entry').value='';$('input-mode').value='faces';
  for(const id of ['question','relationship','use','datetime','month','day','time-scope','details','illness-phase','study-purpose'])$(id).value='';
  $('category').value='general';$('hexagram').value='';document.querySelectorAll('#moving input').forEach(x=>x.checked=false);
  $('input-status').textContent=$('cast-step-error').textContent=$('toss-error').textContent='';
  currentRecord=null;lastInput=null;buildTosses();categoryHint();show('input',false);goCastStep(1);
}
function rawCoinPanel(input){
  if(!input?.coin_cast)return null;
  const c=input.coin_cast,panel=node('div',undefined,'panel');panel.append(node('h2','你记录的原始投掷结果'),node('p',`“${c.back_face}”按原书的背计算；第1次为初爻，第6次为上爻。`,'help'));
  const list=node('div',undefined,'raw-coin-list');c.results.forEach((r,i)=>list.append(node('p',`第${i+1}次：${r} → ${input.lines[i]}`)));panel.append(list);return panel;
}
function categoryHint(){
  const c=meta.categories.find(c=>c.id===$('category').value);if(!c)return;
  let hint=c.default_use?'通常取'+c.default_use+'；具体背景和例外仍需核对。':'请明确目的与人物关系，必要时手工选择用神。';
  if(c.id==='travel')hint='出行通常看世爻。若专问舟行顺风，请在问题里写明舟船与顺风，按原书第 170 页取子孙。';
  if(c.id==='weather')hint='请在用神栏选择本次所问。雨取父母，晴或顺风取子孙，一般风取兄弟。';
  if(c.id==='career')hint='请明确被问者与你的关系；自身求名与代占亲属取用不同，其他代占须明确用神。';
  if(c.id==='marriage')hint='请明确所问配偶关系；自己或他人问婚恋时，须在用神栏明确妻财或官鬼并说明理由。';
  if(c.id==='study')hint='先选择学业目的，并明确被问者与你的关系；手工取用时仍需说明本次目的。';
  $('chapter-hint').textContent=`原书：${c.chapter} · PDF ${c.pdf_page} 页。${hint}`;
  $('illness-label').hidden=c.id!=='illness';$('study-label').hidden=$('study-hint').hidden=c.id!=='study';
  const descriptions={
    '儒学':'原书儒学以父母为主，兼看世与官；问具体经书时请在问题中写明，不按卦宫自动选经。',
    '百工技艺':'原书百工技艺以妻财为主，兼看子孙；请写明学习哪门技艺及本次目的。',
    '医道技艺':'原书医道技能取子孙；此项记录古书的技艺之占，与医道求官的目的分开。',
    '医道求官':'原书医道求官取官鬼，兼父母；请写明求官或收用的具体目的。',
    '延师':'为自己延师以父母为主；代子女延师以应代表师方，兼看父子与世。其他关系请手工明确用神并补充背景。'
  };
  $('study-hint').textContent=descriptions[$('study-purpose').value]||'儒学、百工、医道技艺、医道求官与延师在原书有不同取用；请选择本次目的。';
}
function refs(container,sources){sources.forEach(s=>{const b=node('button',`PDF ${s.pdf_page} / ${s.book_page===null?'封面':'书内 '+s.book_page}`,'reference');b.type='button';b.addEventListener('click',()=>openSource(s.pdf_page));container.append(b);});}
async function openSource(p){
  const request=++sourceRequest,dialog=$('source-dialog');
  $('source-status').hidden=false;$('source-status').textContent='正在读取第 '+p+' 页…';
  try{const s=await api('/api/page/'+p);if(request!==sourceRequest)return;
    $('source-title').textContent=`原书 · PDF 第 ${p} 页`;
    const image=$('source-image');image.hidden=s.image_available===false;
    if(!image.hidden){image.src=s.image;image.alt=`《增删卜易》PDF第${p}页原页图像`;}else image.removeAttribute('src');
    $('source-text').textContent=s.text;$('pdf-link').hidden=s.pdf_available===false;
    if(!$('pdf-link').hidden)$('pdf-link').href=s.pdf;else $('pdf-link').removeAttribute('href');
    $('source-availability').hidden=!image.hidden&&s.pdf_available!==false;
    $('source-availability').textContent='本分享版提供逐页原文。若需扫描图与 PDF，可按 README 导入对应版本原书。';
    const toggle=$('source-toggle'),text=$('source-transcript');
    const hasImage=!image.hidden;
    const display=asText=>{
      image.hidden=asText;text.hidden=!asText;
      toggle.textContent=asText?'看原图':'看文字';
      dialog.scrollTop=0;
    };
    toggle.hidden=!hasImage;
    toggle.onclick=()=>{toggle.preferText=!image.hidden;display(toggle.preferText);};
    display(!hasImage||(toggle.preferText??matchMedia('(max-width: 620px)').matches));
    const total=meta.reading_pages;
    $('source-status').hidden=true;
    $('source-prev').disabled=p<=1;$('source-next').disabled=p>=total;
    $('source-prev').onclick=()=>openSource(p-1);
    $('source-next').onclick=()=>openSource(p+1);
    if(!dialog.open)dialog.showModal();
    dialog.scrollTop=0;
  }catch(e){
    if(request!==sourceRequest)return;
    if(dialog.open)$('source-status').textContent='第 '+p+' 页加载失败，'+e.message;
    else alert(e.message);
  }
}
function originalSourcesContent(s){
  const content=node('div');content.append(node('h2','卦象对应的原书'),node('p',s.note,'help'));
  const grid=node('div',undefined,'original-tables');
  s.tables.forEach(t=>{const block=node('article',undefined,'original-table');block.dataset.sourceKind='table';block.append(node('span',t.roles.join(' / '),'badge'),node('h3',t.name+' · 八卦全图'),node('p',t.scope,'help'));refs(block,t.sources);const titlePages=(t.title_sources||[]).map(x=>x.pdf_page);if(titlePages.some(p=>!t.row_pdf_pages?.includes(p)))block.append(node('p',`卦名标题在 PDF ${[...new Set(titlePages)].join('、')}，六行卦图续在 PDF ${t.row_pdf_pages.join('、')}。`,'help'));block.append(node('pre',t.raw_text,'original-quote'),node('p','原图从上爻到初爻；印刷原字保留。','help'));
    if(t.editorial_notes.length){const note=node('div',undefined,'notice');note.append(node('strong','原印与正文校读有差异'));t.editorial_notes.forEach(x=>note.append(node('p',x)));t.corrections.forEach(x=>note.append(node('p',`${x.position}爻：原印 ${x.printed}；正文校读 ${x.checked}。`)));refs(note,[{pdf_page:17,book_page:16},{pdf_page:18,book_page:17}]);block.append(note);}grid.append(block);
  });content.append(grid);
  content.append(node('h3','同卦、同动爻的原书例子'));
  if(!s.examples.length)content.append(node('p',s.no_match_message,'notice'));
  else{
    content.append(node('p',`检出 ${s.exact_case_count} 例，展示 ${s.examples.length} 例。这里只按六爻阴阳和动爻匹配；判断仍须结合各自占事、日月与用神。`,'help'));
    s.examples.forEach((c,i)=>{const d=node('details',undefined,'original-case');d.dataset.sourceKind='case';d.open=false;d.append(node('summary',c.id+' · '+c.title));const cal=c.calendar;const origin={explicit_printed_date:'原文明列',explicit_same_day_or_repeat:'原文明示同日或再占，日期承接',hypothetical_no_calendar:'教学假设，无实际日期',not_explicit_missing:'日期未明确'};d.append(node('p',`${cal.month_branch?cal.month_branch+'月':'月建未列'} · ${cal.day_ganzhi?cal.day_ganzhi+'日':'日干支未列'} · ${origin[cal.provenance]||cal.provenance}`,'help'),node('p',c.same_month_day?'原书日月与本次相同；占事及其他背景仍须另行核对。':'原书日月另列，不能照搬书例结论。','notice'));refs(d,c.sources);if(c.context_before){const context=node('details');context.append(node('summary','查看卦盘近前文节选'));(c.context_excerpts||[]).forEach(e=>{context.append(node('p',`近前文 · PDF ${e.pdf_page} / 书内 ${e.book_page}`,'help'));refs(context,[e]);context.append(node('pre',e.text,'original-quote'));});d.append(context);}c.excerpts.forEach(e=>{d.append(node('h4',`原页节选 · PDF ${e.pdf_page} / 书内 ${e.book_page}`),node('pre',e.text,'original-quote'));if(e.truncated)d.append(node('p','节选至此，后文请打开对应原页阅读。','help'));});(c.followups||[]).forEach(f=>{d.append(node('h4','原文还有后续占卦：'+f.id+' · '+f.title),node('p',f.note,'help'));refs(d,f.sources);});d.append(node('p',c.scope,'help'));content.append(d);});
  }
  content.append(node('p',`原文展示索引：${s.version} · ${s.book}`,'help'));return content;
}
async function loadOriginalSources(panel,record){
  try{const source=record.chart_sources||await api('/api/chart/sources',record.input);if(panel.isConnected)panel.replaceChildren(originalSourcesContent(source));}
  catch(e){if(panel.isConnected){panel.replaceChildren(node('h2','卦象对应的原书'),node('p','原文加载失败：'+e.message,'error'));const retry=node('button','重试加载原文','secondary');retry.onclick=()=>loadOriginalSources(panel,record);panel.append(retry);}}
}
function chartPanel(ch){
  const panel=node('div',undefined,'panel');
  panel.append(node('span','程序计算事实','eyebrow'),node('h2','六爻排盘'));
  const c=ch.calendar;
  panel.append(node('p',ch.base.palace+'宫属'+ch.base.palace_element+'　世'+ch.base.shi+' 应'+ch.base.ying+'　'+(ch.moving_positions.length?'动爻 '+ch.moving_positions.join('、'):'六爻皆静')));
  panel.append(node('p','月建 '+(c.month_branch||'待补')+' · 日辰 '+(c.day_ganzhi||'待补')+' · 旬空 '+(c.void_branches.join('')||'待补日干支')+' · '+c.source,'help'));
  const wrap=node('div',undefined,'chart-wrap'),table=node('table'),head=node('tr'),body=node('tbody');
  table.setAttribute('aria-label','从上爻到初爻的六爻排盘，变爻六亲按本卦宫确定');
  const labels=['爻位','本爻','六神','六亲纳甲','世应','条件','变爻（本宫六亲）'];
  labels.forEach(t=>{const th=node('th',t);th.scope='col';head.append(th);});
  table.createTHead().append(head);table.append(body);
  [...ch.lines].reverse().forEach(r=>{
    const tr=node('tr');
    const terms=[r.moving?'明动':'静',r.void?'旬空':'',r.month_broken?'月破':'',r.season||'',r.day_clash_status||''].filter(Boolean);
    const changed=r.moving?(r.yang?'○':'×')+' → '+(r.change.yang?'━━━━━':'━━　━━')+' '+r.change.relative+r.change.stem+r.change.branch+r.change.element:'';
    const cols=[['初','二','三','四','五','上'][r.position-1]+'爻',r.yang?'━━━━━':'━━　━━',r.spirit||'待日干',r.relative+r.stem+r.branch+r.element,r.shi?'世':r.ying?'应':'',terms.join(' · '),changed];
    cols.forEach((t,i)=>{
      const cell=node('td',t,i===1?'yao':i===6&&r.moving?'moving':'');
      if(i===1)cell.setAttribute('aria-label',r.yang?'阳爻':'阴爻');
      if(i===4&&t)cell.replaceChildren(node('span',t,'relation-mark'));
      tr.append(cell);
    });
    body.append(tr);
  });
  wrap.append(table);panel.append(wrap);
  const ctx=ch.use_context;panel.append(node('h3','取用神候选'),node('p',`${ctx.use_relative||'待补'}：本卦 ${ctx.candidates.join('、')||'未现'}；伏神 ${ctx.hidden_candidates.map(x=>x.position).join('、')||'无候选'}。${ctx.reason}`));if(ctx.auxiliary_relatives?.length){const labels=ctx.auxiliary_relatives.map(relative=>{const positions=ch.lines.filter(r=>relative==='世'?r.shi:relative==='应'?r.ying:r.relative===relative).map(r=>r.position);return relative+'（本卦'+(positions.join('、')||'未现')+'）';});panel.append(node('p','辅助观察：'+labels.join('；'),'help'));}if(ctx.source_references?.length){const sourceRefs=node('div');sourceRefs.append(node('span','取用原文：'));refs(sourceRefs,ctx.source_references);panel.append(sourceRefs);} (ctx.notices||[]).forEach(t=>panel.append(node('p',t,'help')));if(ctx.missing.length)panel.append(node('div','完整解卦待补：\n'+ctx.missing.join('\n'),'notice'));panel.append(node('p',ch.calculation_note,'help'));const details=node('details');details.append(node('summary','查看日月、动变、飞伏与成局候选的完整计算'),node('pre',JSON.stringify(ch,null,2)));panel.append(details);return panel;}
async function readCompletedRecord(id){
  const visited=new Set();
  for(let step=0;step<10;step++){
    if(visited.has(id))throw Error('解释记录的修订链接异常，请重新从历史记录打开。');visited.add(id);
    const record=await api('/api/history/'+encodeURIComponent(id));
    const next=record.status==='codex_completed'?record.completed_record_id:record.status==='superseded'?record.superseded_by:null;
    if(!next)return record;id=next;
  }
  throw Error('解释记录的修订链接过长，请重新从历史记录打开。');
}
async function refreshInterpretation(id){
  if(busy)return;busy=true;
  const version=screenVersion;
  const button=$('refresh-interpretation');if(button){button.disabled=true;button.textContent='正在读取解释结果…';}
  try{const record=await readCompletedRecord(id);if(screenVersion!==version)return;renderResult(record);if(record.status==='awaiting_codex')$('result-content').prepend(node('p','当前对话还未完成这次解释。请在当前 Codex 对话说“解释最新待解卦象”，完成后再刷新。','notice'));}
  catch(e){if(version!==screenVersion)return;$('result-content').prepend(node('p',e.message,'notice error'));}
  finally{busy=false;const current=$('refresh-interpretation');if(current){current.disabled=false;current.textContent='刷新解释结果';}}
}
// Turn only verified, bracketed references into local page links.
function readingParagraph(text,cls,references){
  const paragraph=node('p',undefined,cls);
  const byId=new Map((references||[]).map(ref=>[ref.id,ref]));
  for(const part of text.split(/([【［\[][^【】［］\[\]]+[】］\]])/u)){
    const tokens=part.normalize('NFKC').slice(1,-1).split(/\s*[,、;]\s*/).map(t=>t.trim());
    if(!/^[【［\[]/u.test(part)||!tokens.every(id=>byId.get(id)?.sources?.length)){
      paragraph.append(part);continue;
    }
    for(const id of tokens){
      const ref=byId.get(id),p=ref.sources[0].pdf_page;
      const button=node('button',id+' · '+p+'页','reference inline-source');
      button.type='button';button.title=ref.title;
      button.setAttribute('aria-label',id+' '+ref.title+'，打开 PDF 第 '+p+' 页');
      button.onclick=()=>openSource(p);paragraph.append(button);
    }
  }
  return paragraph;
}
function renderResult(record,preview=false,activate=true){
  currentRecord=preview?null:record;
  lastInput=record.input;
  const root=$('result-content');root.replaceChildren();const ch=record.chart;
  root.append(node('p',record.input?.question||(preview?'排盘预览':'尚未填写所问'),'result-question'));
  const overview=node('div',undefined,'result-overview'),identity=node('div');identity.append(node('span','这一卦 · 已计算','eyebrow'),node('h2',pairText({base:ch.base,changed:ch.changed,moving:ch.moving_positions})),node('p',`${ch.base.palace}宫 · ${ch.moving_positions.length?'第 '+ch.moving_positions.join('、')+' 爻发动':'六爻皆静'} · 用神${ch.use_context.use_relative||'待补充'}`));const pair=node('div',undefined,'result-pair');pair.setAttribute('aria-hidden','true');
  renderPair({base:ch.base,changed:ch.changed,moving:ch.moving_positions},pair);
  overview.append(identity,pair,node('span',record.ai?'解读已完成':preview?'卦盘预览':statusName(record.status),'badge'));root.append(overview);
  const toc=node('div',undefined,'result-toc');for(const [id,label] of [['reading-conclusion','综合解读'],['chart-facts','六爻排盘'],['original-source-panel','原书与卦例']]){if(id==='reading-conclusion'&&!record.ai)continue;const b=node('button',label);b.type='button';b.onclick=()=>{
    const target=$(id);target.tabIndex=-1;target.focus({preventScroll:true});
    target.scrollIntoView({behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth',block:'start'});
  };toc.append(b);}root.append(toc);
  if(record.ai){
    const panel=node('div',undefined,'panel interpretation-panel');panel.id='reading-conclusion';
    panel.append(node('span',record.interpretation_origin==='codex_session'?'Codex 最终解释':'AI 综合判断','badge'),node('h2','这件事的判断'),readingParagraph(record.ai.summary,'ai-summary',record.references));
    const sections=node('div',undefined,'reading-sections');
    for(const [key,title] of [['favorable','有利的地方'],['unfavorable','主要阻碍'],['timing','何时观察与行动'],['uncertainty','解释的限度']]){
      if(!(record.ai[key]||[]).length)continue;const section=node('section',undefined,'reading-section');section.append(node('h3',title));record.ai[key].forEach(x=>section.append(readingParagraph(x,'item',record.references)));sections.append(section);
    }panel.append(sections);
    const reasoning=node('details');reasoning.append(node('summary','查看取用理由、动变分析与逐条原文核对'),node('h3','取用理由'),readingParagraph(record.ai.use_reason,'',record.references),node('h3','动变分析'));
    (record.ai.movement||[]).forEach(x=>reasoning.append(readingParagraph(x,'item',record.references)));
    (record.ai.rule_checks||[]).forEach(r=>reasoning.append(node('h3',r.id),node('p',r.application),node('p','例外核对：'+r.exception_check,'help')));
    panel.append(reasoning);root.append(panel);
  }else if(!preview&&record.status==='awaiting_codex'){
    const panel=node('div',undefined,'panel pending-codex');panel.append(node('span','已保存 · 等待当前 Codex','badge'),node('h2','卦象与原书资料已保存'),node('p','下一步在当前 Codex 对话中发送：'),node('p','解释最新待解卦象','handoff-phrase'),node('p','当前对话会读取这次卦象、对照原书并写出最终解释。完成后点击下方“刷新解释结果”。网页保存按钮只准备资料，不自动启动对话中的模型。','help'));root.append(panel);
  }else root.append(node('div',preview?(ch.use_context.missing.length?'还需补充　'+ch.use_context.missing.join('　'):'卦盘已排好。点击“开始 AI 解卦”，对照原书理解这次所问。'):record.message,'notice'));
  const actions=node('div',undefined,'actions');
  const needsInput=ch.use_context.missing.length>0;
  const reviseInput=()=>{
    const d=record.input||lastInput;
    let same=false;
    try{
      // The API serializes whitelisted fields in a different order.
      const active=inputData();
      same=Object.keys(active).length===Object.keys(d).length&&
        Object.keys(active).every(k=>JSON.stringify(active[k])===JSON.stringify(d[k]));
    }catch{ /* The draft is incomplete. Restore this record instead. */ }
    show('input');
    if(same)goCastStep(3);else fillInput(d);
    $('input-status').textContent='';
  };
  if(preview){
    const save=node('button',needsInput?'补齐背景，再解卦':'开始 AI 解卦');
    save.type='button';save.id='preview-interpret';
    save.onclick=needsInput?reviseInput:()=>perform(record.input||lastInput,false);
    actions.append(save);
    if(!needsInput){
      const viaCodex=node('button','保存后由 Codex 解释','secondary');
      viaCodex.type='button';viaCodex.onclick=()=>perform(record.input,false,'codex');actions.append(viaCodex);
    }
  }
  if(!(preview?needsInput:record.status==='needs_input')){
    const revise=node('button','修改输入','secondary');revise.onclick=reviseInput;actions.append(revise);
  }
  const fresh=node('button','起新的一卦','secondary');fresh.type='button';fresh.onclick=startNewCast;actions.append(fresh);
  if(!preview){
    if(record.status==='awaiting_codex'||record.status==='codex_completed'){
      const refresh=node('button','刷新解释结果');refresh.id='refresh-interpretation';refresh.onclick=()=>refreshInterpretation(record.id);actions.append(refresh);
      const viaApi=node('button','使用我的 API 解卦','secondary');viaApi.onclick=()=>perform(record.input,false);actions.append(viaApi);
    }else{
      if(record.status==='needs_input'){const complete=node('button','补齐背景，再解卦');complete.onclick=reviseInput;actions.prepend(complete);}
      else{const retry=node('button',record.ai?'重新解读':'重试 AI 解卦');retry.onclick=()=>perform(record.input,false);actions.prepend(retry);}
      if(!record.ai){const configure=node('button','配置我的 API','secondary');configure.onclick=()=>show('settings');actions.append(configure);}
    }
    ['md','json'].forEach(f=>{const link=node('a','导出 '+f.toUpperCase());link.href=`/api/history/${record.id}/export/${f}`;actions.append(link);});
  }
  root.append(actions);
  const facts=chartPanel(ch);facts.id='chart-facts';root.append(facts);
  const raw=rawCoinPanel(record.input);
  if(raw){
    const details=node('details',undefined,'raw-records');
    details.append(node('summary','核对六次投掷原始记录'),raw);
    facts.append(details);
  }
  const original=node('div',undefined,'panel original-sources');original.id='original-source-panel';original.append(node('h2','卦象对应的原书'),node('p','正在读取本卦、变卦原图与同盘书例…','help'));root.append(original);loadOriginalSources(original,record);
  if(record.references?.length){const panel=node('div',undefined,'panel');panel.append(node('h2','原书依据 · 已校验引用'));record.references.forEach(r=>{const line=node('div');line.append(node('strong',r.id+' '+r.title+' '));refs(line,r.sources);panel.append(line);});root.append(panel);}
  else{const panel=node('div',undefined,'panel');panel.append(node('h2','可供核对的正文依据'),node('p','下列是排盘与取用相关条目；最终解释完成后会显示实际使用的依据。','help'));(record.retrieved_ids||ch.rules).filter(id=>id.startsWith('R')).slice(0,15).forEach(id=>{const b=node('button',id,'reference');b.onclick=()=>viewCard(id);panel.append(b);});root.append(panel);}
  if(!preview)root.append(node('p',`${record.created_at} · ${record.ai&&record.interpretation_origin==='codex_session'?'当前 Codex 已完成':statusName(record.status)} · ${record.interpretation_origin==='codex_session'?'解释来源：当前 Codex 对话':`模型 ${record.model||'未调用'}`} · 知识库 ${record.kb_version}`,'help'));
  if(activate)show('result');
}
async function perform(d,preview,route='api'){
  if(busy)return;busy=true;
  const version=screenVersion;
  $('result-request-status')?.remove();
  ['preview','interpret','codex-interpret'].forEach(id=>$(id).disabled=true);$('input-status').className='';
  document.body.dataset.busy='true';$('cast-form').setAttribute('aria-busy','true');
  const pendingText=preview?'正在排盘…':route==='api'?'正在对照原书解读，请稍候，通常需要一至两分钟…':'正在检查背景并保存给当前 Codex 的资料…';$('input-status').textContent=pendingText;$('app-operation').hidden=false;$('app-operation').textContent=pendingText;
  if(!$('result').hidden){const pending=node('p',pendingText,'notice');pending.id='result-request-status';pending.setAttribute('role','status');$('result-content').prepend(pending);$('result-content').querySelectorAll('.actions button').forEach(b=>b.disabled=true);}
  try{
    const value=await api(preview?'/api/chart':route==='api'?'/api/interpret':'/api/codex/prepare',d);
    if(screenVersion!==version){
      if(!preview&&!$('history').hidden)loadHistory();
      return;
    }
    renderResult(preview?{input:d,chart:value}:value,preview);
    $('input-status').textContent='';
  }catch(e){
    if(screenVersion!==version)return;
    $('input-status').textContent=e.message;$('input-status').className='error';
    const pending=$('result-request-status');
    if(pending){pending.textContent=e.message;pending.className='notice error';}
  }
  finally{
    if(screenVersion!==version){$('result-request-status')?.remove();$('input-status').textContent='';}
    busy=false;document.body.dataset.busy='false';$('cast-form').setAttribute('aria-busy','false');$('app-operation').hidden=true;$('result-content').querySelectorAll('.actions button').forEach(b=>b.disabled=false);['preview','interpret','codex-interpret'].forEach(id=>$(id).disabled=false);}
}

function renderCard(r){
  const panel=node('div',undefined,'panel knowledge-card');
  const label=r.role==='appendix'?'附录':r.role==='rejected'?'作者反驳':r.role==='disputed'?'存在分歧':r.kind==='case'?(/[PD]/.test(r.id[0])?'印刷卦盘':'卦例语境'):r.kind==='chapter'?'章节语境':'正文采用';
  panel.append(node('span',`${r.id} · ${label} · ${r.automation}`,'badge'),node('h2',r.title),node('p',r.rule,'knowledge-text'),node('h3','适用条件'),node('p',r.conditions));
  if(r.exceptions)panel.append(node('h3','例外与限制'),node('p',r.exceptions));
  refs(panel,r.sources);
  const related=r.related_cases||[];
  if(related.length){
    panel.append(node('h3','关联卦例与卦盘'));
    const links=node('div',undefined,'inline');
    related.slice(0,16).forEach(id=>{const button=node('button',id,'reference');button.type='button';button.title='查看 '+id;button.addEventListener('click',()=>viewCard(id));links.append(button);});
    panel.append(links);
    if(related.length>16)panel.append(node('p',`当前显示前16个关联条目，共${related.length}个。更多条目可在“卦例与卦盘”中按主题检索，或输入条目ID。`,'help'));
  }
  return panel;
}
async function viewCard(id){
  const request=++knowledgeRequest;
  try{
    const r=await api('/api/knowledge/'+encodeURIComponent(id));
    if(request!==knowledgeRequest)return;
    show('knowledge',false);$('search').value=id;
    $('scope').value=r.kind==='case'?'cases':['appendix','rejected'].includes(r.role)?r.role:'main';
    $('knowledge-results').replaceChildren(renderCard(r));
    $('knowledge-results').setAttribute('aria-busy','false');
  }catch(e){if(request===knowledgeRequest)alert(e.message);}
}
async function loadKnowledge(){
  const request=++knowledgeRequest,root=$('knowledge-results');
  root.setAttribute('aria-busy','true');
  const q=$('search').value.trim(),scope=$('scope').value;
  try{
    const r=await api('/api/knowledge?q='+encodeURIComponent(q)+'&scope='+scope);
    if(request!==knowledgeRequest)return;
    root.replaceChildren(...r.entries.map(renderCard));
    if(r.entries.length){
      root.prepend(node('p','显示 '+r.entries.length+' 条'+(r.entries.length===30?' · 每次最多展示 30 条，可缩小检索范围。':''),'help'));
    }else{
      const empty=node('div',undefined,'empty');
      empty.append(node('p','当前范围内没有匹配条目。'));
      const retry=node('button',scope==='all'?'清空关键词':'在全部资料中查找','secondary');
      retry.onclick=()=>{if(scope==='all')$('search').value='';$('scope').value='all';loadKnowledge();};
      empty.append(retry);root.append(empty);
    }
  }catch(e){if(request===knowledgeRequest)root.textContent=e.message;}
  finally{if(request===knowledgeRequest)root.setAttribute('aria-busy','false');}
}
async function loadHistory(){
  const request=++historyVersion,root=$('history-results');
  try{
    const rows=await api('/api/history');
    if(request!==historyVersion)return;
    root.replaceChildren();
    if(!rows.length)root.append(node('p','卦录尚空。保存卦象或提交解读后，可在这里查看与导出。','empty'));
    const ids=new Set(rows.map(r=>r.id));
    const visible=rows.filter(r=>r.status!=='superseded'&&(r.status!=='codex_completed'||!ids.has(r.completed_record_id)));
    for(const r of visible){
      const panel=node('div',undefined,'panel list-row'),info=node('div');
      const date=r.created_at.slice(0,16).replace('T',' ');
      const title=r.base+(r.base===r.changed?' · 静卦':' → '+r.changed);
      const status=r.interpretation_origin==='codex_session'&&r.status==='complete'?'当前 Codex 已完成':statusName(r.status);
      info.append(node('h2',r.question||'未填写问题'),node('p',title+'　·　'+status+'　·　'+date,'help'));
      const b=node('button','查看与导出','secondary');
      b.onclick=async()=>{
        const version=++screenVersion;
        try{const record=await readCompletedRecord(r.id);if(screenVersion===version)renderResult(record);}
        catch(e){if(screenVersion===version)root.prepend(node('p',e.message,'error'));}
      };
      panel.append(info,b);root.append(panel);
    }
  }catch(e){if(request===historyVersion)root.textContent=e.message;}
  document.dispatchEvent(new CustomEvent('guanyao:history'));
}
function updateApiState(s){
  document.dispatchEvent(new CustomEvent('guanyao:model',{detail:s}));
  $('api-state').classList.toggle('configured',s.configured);
  $('api-state').replaceChildren(document.createTextNode(s.configured?'API 已配置':'配置我的 API'),node('span','↗'));
}
function resetSecret(){
  $('api-key').value='';$('api-key').type='password';$('clear-key').checked=false;
  $('toggle-key').textContent='显示';$('toggle-key').setAttribute('aria-pressed','false');
  $('toggle-key').setAttribute('aria-label','显示API密钥');
}
function settingsBusy(locked){
  for(const id of ['save-settings','test-connection','model','base-url','clear-key','api-key','toggle-key']){
    $(id).disabled=locked||(['api-key','toggle-key'].includes(id)&&$('clear-key').checked);
  }
  $('settings-form').setAttribute('aria-busy',String(locked));
}
function applySettings(s){
  resetSecret();
  $('base-url').value=s.base_url;$('model').value=s.model;
  $('key-state').textContent=s.has_key?'密钥已存于本机。同一接口留空可沿用。更换接口请填写新密钥，或勾选清除。':'尚未保存密钥。未配置也能排盘和查阅原书。';
  $('return-to-cast').hidden=!lastInput&&!currentRecord;updateApiState(s);
}
async function loadSettings(){
  const version=++settingsVersion;
  resetSecret();settingsBusy(true);
  $('settings-status').className='';$('settings-status').textContent='正在读取本机配置…';
  try{
    const s=await api('/api/settings');
    if(version!==settingsVersion)return;
    applySettings(s);$('settings-status').textContent='';
  }catch(e){if(version===settingsVersion){$('settings-status').className='error';$('settings-status').textContent=e.message;}}
  finally{if(version===settingsVersion)settingsBusy(false);}
}
async function saveSettings(test=false){
  if($('save-settings').disabled||!$('settings-form').reportValidity())return;
  const version=++settingsVersion,status=$('settings-status');
  const fields={base_url:$('base-url').value,model:$('model').value,api_key:$('api-key').value,clear_key:$('clear-key').checked};
  settingsBusy(true);status.className='';status.textContent='正在保存…';
  let testing=false;
  try{
    const s=await api('/api/settings',fields);
    if(version!==settingsVersion)return;
    applySettings(s);
    status.textContent=s.configured?'设置已保存。可测试连接，或返回卦象开始解读。':'设置已保存。请补齐模型名称和密钥后开始解读。';
    if(!test||!s.configured)return;
    testing=true;status.textContent='正在测试已保存的模型配置…';
    const result=await api('/api/settings/test',{});
    if(version!==settingsVersion)return;
    status.textContent=result.message;status.className=result.ok?'success':'error';
    document.dispatchEvent(new CustomEvent('guanyao:model-test',{detail:result}));
  }catch(err){
    if(version!==settingsVersion)return;
    status.textContent=err.message;status.className='error';
    if(testing)document.dispatchEvent(new CustomEvent('guanyao:model-test',{detail:{ok:false,message:err.message}}));
  }finally{if(version===settingsVersion)settingsBusy(false);}
}
function bootError(message){
  const error=$('boot-error');error.hidden=false;
  error.querySelector('span').textContent=message;
  error.querySelector('button').onclick=()=>window.location.reload();
}
async function boot(){
  const url=new URL(window.location.href);
  const requested=url.searchParams.get('record'),settingsRoute=url.pathname==='/settings';
  const version=screenVersion;
  try{
    meta=await api('/api/meta');
    $('version').textContent='v'+(meta.app_version||'0.1.0')+' · '+meta.kb_version+' · 全文 '+meta.reading_pages+' 页';
    meta.hexagrams.forEach(h=>$('hexagram').add(new Option(h.name+' · '+h.palace+'宫',h.name)));
    meta.categories.forEach(c=>$('category').add(new Option(c.label,c.id)));
    for(const b of '子丑寅卯辰巳午未申酉戌亥')$('month').add(new Option(b,b));
    for(let i=1;i<=6;i++){
      const label=node('label',i+'爻'),check=node('input');
      check.type='checkbox';check.value=i;check.setAttribute('aria-label','动爻'+i);
      label.prepend(check);$('moving').append(label);
    }
    buildTosses();categoryHint();goCastStep(1);
    $('input').inert=false;
  }catch(e){bootError('初始化失败，'+e.message);return;}
  if(screenVersion!==version)return;
  if(settingsRoute)show('settings',false);
  const initial=screenVersion;
  const loading=loadSettings();
  if(requested){
    try{
      const record=await readCompletedRecord(requested);
      if(screenVersion!==initial)return;
      if(settingsRoute){
        renderResult(record,false,false);$('return-to-cast').hidden=false;
        window.history.replaceState(null,'',url);
      }else renderResult(record);
    }catch(e){
      if(screenVersion!==initial)return;
      url.searchParams.delete('record');window.history.replaceState(null,'',url);
      bootError('无法打开这条卦录，请从往日卦录重新选择。');
    }
  }
  await loading;
}
document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>show(b.dataset.view));
$('api-state').onclick=()=>show('settings');
$('input-mode').onchange=buildTosses;
$('category').onchange=()=>{$('use').value='';categoryHint();};$('study-purpose').onchange=categoryHint;
$('now').onclick=()=>{$('datetime').value=shanghaiNow();};$('preview').onclick=()=>performFromForm(true);
$('codex-interpret').onclick=()=>performFromForm(false,'codex');
$('cast-form').addEventListener('input',e=>{
  if(busy&&e.isTrusted)screenVersion++;
});
$('cast-form').onsubmit=e=>{e.preventDefault();if(castStep!==3){if(castStep===2&&$('input-mode').value==='faces')recordFace();return;}performFromForm(false);};
$('search-form').onsubmit=e=>{e.preventDefault();loadKnowledge();};
$('settings-form').onsubmit=e=>{e.preventDefault();saveSettings();};
$('test-connection').onclick=()=>saveSettings(true);
$('clear-key').onchange=()=>{
  if($('clear-key').checked){resetSecret();$('clear-key').checked=true;}
  settingsBusy(false);
};
$('scope').onchange=loadKnowledge;
$('moving').onchange=updateCastNext;
$('return-to-cast').onclick=()=>{if(currentRecord)renderResult(currentRecord);else if(lastInput)perform(lastInput,true);else show('input');};
for(const result of ['正正正','正正反','正反正','反正正','正反反','反正反','反反正','反反反']){
  const button=node('button',result,'secondary');button.type='button';button.setAttribute('aria-label','填入'+result);button.onclick=()=>{$('toss-entry').value=result;$('toss-entry').dispatchEvent(new Event('input'));$('toss-entry').dataset.inputSource='text';};$('face-options').append(button);
}
$('record-toss').onclick=recordFace;$('toss-entry').oninput=showFaceFeedback;$('toss-entry').onkeydown=e=>{if(e.key==='Enter'&&!e.isComposing&&e.keyCode!==229){e.preventDefault();recordFace();}};
$('undo-toss').onclick=()=>{const last=coinResults.findLastIndex(Boolean);if(last>=0)coinResults[last]=null;coinEdit=null;$('toss-entry').value='';$('toss-entry').dispatchEvent(new Event('input'));renderFaceRecorder();};
$('clear-tosses').onclick=()=>{$('clear-confirmation').hidden=false;$('keep-tosses').focus();};
$('keep-tosses').onclick=()=>{$('clear-confirmation').hidden=true;};
$('confirm-clear-tosses').onclick=()=>{coinResults=Array(6).fill(null);coinEdit=null;$('toss-entry').value='';$('toss-entry').dispatchEvent(new Event('input'));renderFaceRecorder();};
$('back-face').onchange=()=>{renderFaceRecorder();$('cast-step-error').textContent='';};
function beginRecording(){
  if(!$('datetime').value&&!$('month').value&&!$('day').value)$('datetime').value=shanghaiNow();
  show('input',false);goCastStep(2);
}
$('start-cast').onclick=$('hero-start').onclick=()=>{
  $('input-mode').value='faces';buildTosses();beginRecording();
};
$('cast-next').onclick=()=>goCastStep(3);$('back-to-guide').onclick=()=>goCastStep(1);$('back-to-record').onclick=$('review-edit').onclick=()=>goCastStep(2);
$('hexagram').onchange=updateCastNext;$('guide-source').onclick=()=>openSource(8);$('guide-one-question').onclick=()=>openSource(12);
$('close-source').onclick=()=>{sourceRequest++;$('source-dialog').close();};$('source-dialog').addEventListener('cancel',()=>{sourceRequest++;});
$('input').inert=true;boot();

$('hero-guide').onclick=()=>{$('casting-guide').scrollIntoView({behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth',block:'start'});};

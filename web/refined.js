/* Workspace navigation and form affordances. No calculation or model prompts here. */
(() => {
  'use strict';
  const byId = id => document.getElementById(id);
  const names = {input:'起卦问事',result:'解卦结果',knowledge:'卜易典藏',history:'往日卦录',settings:'模型设置'};
  const workspaceTitle=byId('workspace-title');
  byId('workspace-date').textContent=new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',month:'long',day:'numeric',weekday:'short'}).format(new Date());

  function reflectView(view) {
    if(workspaceTitle)workspaceTitle.textContent=names[view]||names.input;
    document.querySelectorAll('nav button').forEach(button=>{
      if(button.dataset.view===view)button.setAttribute('aria-current','page');
      else button.removeAttribute('aria-current');
    });
    if(view==='result'&&!byId('result-content').children.length)emptyResult();
  }
  document.addEventListener('guanyao:view',event=>reflectView(event.detail.view));
  reflectView(document.body.dataset.view||(location.pathname==='/settings'?'settings':'input'));

  function emptyResult() {
    const root=byId('result-content'),card=document.createElement('div');card.className='empty';
    const tag=document.createElement('span');tag.className='eyebrow';tag.textContent='一卦，从记录开始';
    const title=document.createElement('h2');title.textContent='这一卦，还在等你';
    const text=document.createElement('p');text.textContent='记录六次投掷，或输入已有卦象，即可查看排盘与解读。';
    const button=document.createElement('button');button.type='button';button.textContent='返回起卦';button.onclick=()=>show('input');
    card.append(tag,title,text,button);root.append(card);
  }

  byId('hero-existing').onclick=()=>{
    byId('input-mode').value='hexagram';buildTosses();byId('start-cast').click();
    byId('hexagram').focus({preventScroll:true});
  };
  document.querySelectorAll('[data-cast-step]').forEach(button=>button.addEventListener('click',()=>{
    const step=Number(button.dataset.castStep);
    if(step===2)byId('start-cast').click();else goCastStep(step);
  }));
  document.addEventListener('guanyao:step',event=>{
    document.querySelectorAll('.cast-steps li').forEach(item=>item.classList.toggle('complete',Number(item.dataset.step)<event.detail.step));
  });
  byId('coin-picker').addEventListener('click',()=>{byId('toss-entry').dataset.inputSource='coins';});
  byId('toss-entry').addEventListener('input',event=>{if(event.isTrusted)byId('toss-entry').dataset.inputSource='text';});
  byId('toggle-key').onclick=()=>{
    const input=byId('api-key'),showing=input.type==='password';input.type=showing?'text':'password';
    byId('toggle-key').textContent=showing?'隐藏':'显示';byId('toggle-key').setAttribute('aria-pressed',String(showing));
    byId('toggle-key').setAttribute('aria-label',showing?'隐藏API密钥':'显示API密钥');
  };

  function modelStatus(state,title,description) {
    byId('model-status-card').dataset.state=state;byId('connection-title').textContent=title;
    byId('connection-description').textContent=description;
  }
  document.addEventListener('guanyao:model',event=>{
    const model=event.detail;
    modelStatus(model.configured?'ready':'empty',model.configured?'配置已保存 · 待测试':'尚未配置',model.configured?'模型 '+model.model+'。测试通过后，可返回卦象开始解读。':'填写自己的接口地址、模型名称与密钥。未配置时仍可排盘和检索原文。');
  });
  document.addEventListener('guanyao:model-test',event=>{
    const result=event.detail;
    modelStatus(result.ok?'tested':'error',result.ok?'连接测试通过':'连接未通过',result.message);
  });
  byId('settings-form').addEventListener('input',()=>modelStatus('editing','有未保存的修改','可以单独保存，或点击“保存并测试连接”验证当前填写的配置。'));

  document.querySelectorAll('[data-topic]').forEach(button=>button.onclick=()=>{
    byId('search').value=button.dataset.topic;byId('scope').value='main';loadKnowledge();
  });
  function filterHistory() {
    const query=byId('history-filter').value.trim().toLocaleLowerCase();
    const rows=[...byId('history-results').querySelectorAll('.list-row')];let visible=0;
    for(const row of rows){row.hidden=!!query&&!row.textContent.toLocaleLowerCase().includes(query);if(!row.hidden)visible++;}
    byId('history-filter-status').textContent=rows.length?(query?`找到 ${visible} 条，共 ${rows.length} 条记录`:`共 ${rows.length} 条记录，保存在本机`):'';
  }
  byId('history-filter').addEventListener('input',filterHistory);
  document.addEventListener('guanyao:history',filterHistory);
})();

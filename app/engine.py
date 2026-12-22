"""Deterministic chart facts. Never turn conditional classical rules into scores."""
from datetime import datetime
from itertools import combinations
from zoneinfo import ZoneInfo

BRANCHES='子丑寅卯辰巳午未申酉戌亥'
STEMS='甲乙丙丁戊己庚辛壬癸'
ELEMENTS=dict(zip(BRANCHES,'水土木木土火火土金金土水'))
GENERATES=dict(zip('木火土金水','火土金水木'))
CONTROLS=dict(zip('木土水火金','土水火金木'))
TRIGRAMS={'乾':7,'坎':2,'艮':4,'震':1,'巽':6,'离':5,'坤':0,'兑':3}
PALACE_ELEMENT=dict(zip('乾坎艮震巽离坤兑','金水土木木火土金'))
NAMES={
 '乾':'乾为天 天风姤 天山遁 天地否 风地观 山地剥 火地晋 火天大有'.split(),
 '坎':'坎为水 水泽节 水雷屯 水火既济 泽火革 雷火丰 地火明夷 地水师'.split(),
 '艮':'艮为山 山火贲 山天大畜 山泽损 火泽睽 天泽履 风泽中孚 风山渐'.split(),
 '震':'震为雷 雷地豫 雷水解 雷风恒 地风升 水风井 泽风大过 泽雷随'.split(),
 '巽':'巽为风 风天小畜 风火家人 风雷益 天雷无妄 火雷噬嗑 山雷颐 山风蛊'.split(),
 '离':'离为火 火山旅 火风鼎 火水未济 山水蒙 风水涣 天水讼 天火同人'.split(),
 '坤':'坤为地 地雷复 地泽临 地天泰 雷天大壮 泽天夬 水天需 水地比'.split(),
 '兑':'兑为泽 泽水困 泽地萃 泽山咸 水山蹇 地山谦 雷山小过 雷泽归妹'.split()}
NA_BRANCH={ '乾':('子寅辰','午申戌'),'震':('子寅辰','午申戌'),'坎':('寅辰午','申戌子'),
 '艮':('辰午申','戌子寅'),'巽':('丑亥酉','未巳卯'),'离':('卯丑亥','酉未巳'),
 '坤':('未巳卯','丑亥酉'),'兑':('巳卯丑','亥酉未')}
NA_STEM={'乾':('甲','壬'),'坤':('乙','癸'),'艮':('丙','丙'),'兑':('丁','丁'),'坎':('戊','戊'),'离':('己','己'),'震':('庚','庚'),'巽':('辛','辛')}
SPIRITS=['青龙','朱雀','勾陈','螣蛇','白虎','玄武']
SPIRIT_START=dict(zip(STEMS,[0,0,1,1,2,3,4,4,5,5]))
SEXAGENARY=[STEMS[i%10]+BRANCHES[i%12] for i in range(60)]
COMBINE=dict(zip(BRANCHES,'丑子亥戌酉申未午巳辰卯寅'))
PROGRESS={('亥','子'),('寅','卯'),('巳','午'),('申','酉'),('丑','辰'),('辰','未'),('未','戌')}
LIFE={'金':'巳酉丑寅','木':'亥卯未申','火':'寅午戌亥','水':'申子辰巳','土':'申子辰巳'}
SEASON={'寅':('木','火',''),'卯':('木','火',''),'辰':('土','金','木'),'巳':('火','土',''),'午':('火','土',''),'未':('土','金','火'),'申':('金','水',''),'酉':('金','水',''),'戌':('土','金',''),'亥':('水','木',''),'子':('水','木',''),'丑':('土','金','水')}
SIX_CLASH={'乾为天','坎为水','艮为山','震为雷','巽为风','离为火','坤为地','兑为泽','天雷无妄','雷天大壮'}
SIX_COMBINE={'天地否','水泽节','山火贲','雷地豫','火山旅','地雷复','地天泰','泽水困'}
HEX={};BY_NAME={}
for palace,trigram in TRIGRAMS.items():
    for i,mask in enumerate([0,1,3,7,15,31,23,16]):
        val=(trigram | trigram<<3)^mask
        h={'name':NAMES[palace][i],'palace':palace,'palace_element':PALACE_ELEMENT[palace],
           'shi':[6,1,2,3,4,5,4,3][i],'ying':([6,1,2,3,4,5,4,3][i]+2)%6+1,
           'generation':i,'type':'游魂' if i==6 else '归魂' if i==7 else f'{i}世' if i else '本宫',
           'bits':[(val>>n)&1 for n in range(6)]}
        HEX[val]=h;BY_NAME[h['name']]=h

CATEGORIES=[
 ('general','具体事情','各门类题头总注',48,None),('self','自身安危','身命',107,'世'),
 ('money','求财 / 借贷','求财',153,'妻财'),('business','经营 / 交易','开行开店及各项铺面',157,'妻财'),
 ('career','求职 / 考试 / 升迁','求名',135,None),('resign','辞职 / 退休','养亲、告病、辞官',151,'世'),
 ('study','学业 / 技能 / 延师','学业',132,None),('marriage','婚恋 / 夫妻','婚姻',163,None),
 ('family','亲属 / 子嗣','父母寿元、兄弟、夫妇、子嗣',125,None),('pregnancy','胎孕 / 产期','胎孕、产期',167,None),
 ('maternal','产妇安危','产妇安危',168,'妻财'),('travel','出行 / 舟行','出行',169,'世'),
 ('traveler','行人归期','行人',170,None),('weather','天气 / 雨晴 / 顺风','天时',91,None),
 ('avoid','防患 / 防讼','趋避、防非避讼',122,'子孙'),('lawsuit','诉讼 / 争竞','兴词举讼',176,'官鬼'),
 ('illness','病占（传统文本解释）','疾病',176,None),('doctor','求医（传统文本解释）','延医',184,'应'),
 ('home','房屋 / 入宅','盖造、买宅、赁宅',189,'父母'),('animal','动物 / 六畜','马房猪圈',191,'子孙'),
 ('grave','茔葬 / 地师 / 修补','茔葬',195,None),('game','博戏 / 请会','博戏',162,'妻财')]
CAT={c[0]:dict(id=c[0],label=c[1],chapter=c[2],pdf_page=c[3],default_use=c[4]) for c in CATEGORIES}
RELATIVE_USE={'父母':'父母','师长':'父母','兄弟姐妹':'兄弟','妻子':'妻财','丈夫':'官鬼','子女':'子孙','侄甥门徒':'子孙','六畜':'子孙','他人':'应','自己':'世'}
STUDY_PURPOSES=('儒学','百工技艺','医道技艺','医道求官','延师')

def element_relation(source,target):
    if source==target:return '比和'
    if GENERATES[source]==target:return '生'
    if CONTROLS[source]==target:return '克'
    if GENERATES[target]==source:return '被生'
    return '被克'

def relative(palace_element,element):
    return {'比和':'兄弟','生':'子孙','克':'妻财','被生':'父母','被克':'官鬼'}[element_relation(palace_element,element)]

def clash(a,b):return (BRANCHES.index(a)-BRANCHES.index(b))%12==6

def branch_relation(a,b):
    return {'element':element_relation(ELEMENTS[a],ELEMENTS[b]),'clash':clash(a,b),'combine':COMBINE[a]==b,'same':a==b}

def life(element,branch):
    return next((n for n,b in zip(['长生','帝旺','墓','绝'],LIFE[element]) if b==branch),None)

def chart_lines(bits,palace_element):
    inverse={v:k for k,v in TRIGRAMS.items()}; result=[]
    for side in range(2):
        t=inverse[sum(bits[side*3+i]<<i for i in range(3))]
        for n,b in enumerate(NA_BRANCH[t][side]):
            result.append(dict(position=side*3+n+1,yang=bits[side*3+n],stem=NA_STEM[t][side],branch=b,element=ELEMENTS[b],relative=relative(palace_element,ELEMENTS[b])))
    return result

def parse_values(data):
    if data.get('input_mode','lines')=='hexagram':
        if 'coin_cast' in data:raise ValueError('原始铜钱记录须使用六次投掷输入，不能附在本卦选择上。')
        name=data.get('hexagram','');h=BY_NAME.get(name)
        if not h:raise ValueError('请选择有效本卦名称。')
        moving=data.get('moving',[])
        if not isinstance(moving,list) or any(type(x)!=int or x<1 or x>6 for x in moving) or len(set(moving))!=len(moving):raise ValueError('动爻必须是1–6的不重复整数。')
        return [9 if b and i+1 in moving else 6 if not b and i+1 in moving else 7 if b else 8 for i,b in enumerate(h['bits'])]
    vals=data.get('lines')
    if not isinstance(vals,list) or len(vals)!=6 or any(type(v)!=int or v not in (6,7,8,9) for v in vals):raise ValueError('请按初爻到上爻提供六个6、7、8、9整数。')
    if 'coin_cast' in data:
        cast=data['coin_cast']
        if not isinstance(cast,dict) or set(cast)!={'results','back_face'}:raise ValueError('铜钱原始记录须只含六次结果与背面约定。')
        results=cast['results'];back=cast['back_face']
        if type(back)!=str or back not in ('正','反'):raise ValueError('背面约定须为正或反。')
        if not isinstance(results,list) or len(results)!=6 or any(type(r)!=str or len(r)!=3 or any(c not in '正反' for c in r) for r in results):raise ValueError('请完整记录六次，每次三个正或反，如正正反。')
        expected=[6+r.count(back) for r in results]
        if vals!=expected:raise ValueError('正反原始记录与六爻数值不一致，请按同一背面约定重新核对。')
    return vals

def resolve_calendar(data):
    month=data.get('month_branch');day=data.get('day_ganzhi')
    if month is not None and month!='' and (not isinstance(month,str) or len(month)!=1 or month not in BRANCHES):raise ValueError('月建须为单个地支。')
    if day is not None and day!='' and (not isinstance(day,str) or day not in SEXAGENARY):raise ValueError('日干支须为合法六十甲子。')
    month=month or None;day=day or None
    date=data.get('datetime')
    if date is not None and date!='' and not isinstance(date,str):raise ValueError('公历时间须为ISO格式字符串。')
    result={'month_branch':month,'day_ganzhi':day,'source':'手工干支' if month or day else '未提供',
            'settings':{'timezone':'Asia/Shanghai','month_boundary':'节气','day_boundary':'零点'}}
    if date:
        try:
            dt=datetime.fromisoformat(date.replace('Z','+00:00'))
            if dt.tzinfo is None:dt=dt.replace(tzinfo=ZoneInfo('Asia/Shanghai'))
            dt=dt.astimezone(ZoneInfo('Asia/Shanghai'))
            from lunar_python import Solar
            lunar=Solar.fromYmdHms(dt.year,dt.month,dt.day,dt.hour,dt.minute,dt.second).getLunar()
            converted={'month_branch':lunar.getMonthZhiExact(),'day_ganzhi':lunar.getDayInGanZhiExact2()}
            result.update(datetime=dt.isoformat(),converted=converted)
            result['month_branch']=month or converted['month_branch'];result['day_ganzhi']=day or converted['day_ganzhi']
            result['source']='手工干支优先，公历补齐' if month or day else '公历换算'
        except (ValueError,OverflowError) as e:raise ValueError('公历时间格式或范围不正确。') from e
    if result['day_ganzhi']:
        n=SEXAGENARY.index(result['day_ganzhi']);start=n//10*10
        result['void_branches']=[BRANCHES[(start+10)%12],BRANCHES[(start+11)%12]]
    else:result['void_branches']=[]
    return result

def use_context(data,chart):
    category=data.get('category','general')
    if category not in CAT:raise ValueError('占事类别无效。')
    missing=[]
    if not str(data.get('question','')).strip():missing.append('请填写本次具体所问之事。')
    if len(str(data.get('question','')))>4000:raise ValueError('问题请控制在4000字以内。')
    target=data.get('relationship') or ''
    if not isinstance(target,str):raise ValueError('人物关系须为字符串。')
    explicit_use=data.get('use_relative') or None
    if explicit_use and explicit_use not in ('世','应','父母','兄弟','子孙','妻财','官鬼'):raise ValueError('用神类型无效。')
    use=explicit_use or CAT[category]['default_use']
    reason='用户明确指定主取用神' if explicit_use else '按占类及已填写人物关系取用；两现由综合解读说明选择'
    auxiliary=[];source_refs=[];rule_ids=['R001','R006','R007','R008'];notices=[]
    if category in ('family','traveler','illness'):
        if target not in RELATIVE_USE:missing.append('请明确被问者与你的关系。')
        else:use=use or RELATIVE_USE[target]
    if category=='career':
        if target not in RELATIVE_USE:missing.append('求职/考试/升迁请明确被问者与你的关系。')
        if target=='父母':
            if not explicit_use:use='父母';reason='PDF152子占父功名：父母为用，官鬼辅助；不套自占功名的官鬼主用。'
            auxiliary=['官鬼'];source_refs=[{'pdf_page':152,'book_page':151,'chapter':'子占父功名'}];rule_ids+=['R071','C080']
        elif target=='自己':
            if not explicit_use:use='官鬼';reason='自占功名取官鬼，兼文书父母和世爻；身份与所问级别仍按问题综合。'
            auxiliary=['父母','世'];source_refs=[{'pdf_page':135,'book_page':134,'chapter':'求名'}];rule_ids+=['R046']
        elif target in RELATIVE_USE and not explicit_use:
            missing.append('代占功名不能直接套自占官鬼主用；请明确主取用神及被问者所求事项。')
    if category=='study':
        purpose=data.get('study_purpose') or ''
        if not isinstance(purpose,str) or purpose and purpose not in STUDY_PURPOSES:raise ValueError('学业目的须为儒学、百工技艺、医道技艺、医道求官或延师。')
        if not purpose:missing.append('请明确学业目的：儒学、百工技艺、医道技艺、医道求官或延师。')
        if target not in RELATIVE_USE:missing.append('学业/技能/延师请明确被问者与你的关系。')
        rule_ids+=['R045']
        if purpose:
            page=134 if purpose=='延师' else 151 if purpose in ('医道技艺','医道求官') else 133 if purpose=='百工技艺' else 132
            source_refs=[{'pdf_page':page,'book_page':page-1,'chapter':'延师' if purpose=='延师' else '僧官、道纪、医官、杂职、阴阳等官' if page==151 else '学业'}]
            automatic={'儒学':'父母','百工技艺':'妻财','医道技艺':'子孙','医道求官':'官鬼'}
            auxiliary={'儒学':['世','官鬼'],'百工技艺':['子孙','世'],'医道技艺':['世'],'医道求官':['父母','世'],'延师':['世','官鬼']}[purpose]
            if purpose=='延师':
                rule_ids+=['C058']
                if target=='子女':
                    if not explicit_use:use='应';reason='PDF134父为子延师：应为西席、世为东家；兼看父母与子孙，不能只看世应。'
                    auxiliary=['世','父母','子孙']
                elif target=='自己':
                    if not explicit_use:use='父母';reason='PDF134自问延师兼看世与父母；父母代表师长，世爻为受教者。'
                elif target in RELATIVE_USE and not explicit_use:missing.append('延师请说明自己受教还是为子女延师，或明确指定主取用神。')
            elif target=='自己':
                if not explicit_use:use=automatic[purpose];reason=f'依PDF{page}所问目的取用：{purpose}，兼看相关辅助爻。'
                rule_ids+=['C078' if page==151 else 'C056']
            elif target in RELATIVE_USE and not explicit_use:
                missing.append('代占学业/技能不能直接套自占身份；请明确主取用神及被问者的具体目的。')
            if purpose=='儒学':notices.append('若问治经，须在问题中指明具体所习经典；PDF133不采用五行固定配经。')
    if category=='marriage':
        if target not in RELATIVE_USE:missing.append('请明确被问者与你的关系。')
        if not explicit_use:
            if target=='妻子':use='妻财';reason='PDF163原书问妻取财为主，应为辅助；依已明确的配偶关系取用。'
            elif target=='丈夫':use='官鬼';reason='PDF163原书问夫取官为主，应为辅助；依已明确的配偶关系取用。'
            else:missing.append('婚姻须明确男方问妻/女方问夫或代占所求配偶，不能由自己/他人关系推定；请相应指定妻财或官鬼。')
        auxiliary=['世','应'];source_refs=[{'pdf_page':163,'book_page':162,'chapter':'婚姻'}];rule_ids+=['R055']
    if category=='pregnancy':
        if target not in RELATIVE_USE:missing.append('请明确问孕者与你的关系及本次问产期还是胎孕。')
        use=use or ('兄弟' if target=='父母' else '子孙')
    if category=='travel':
        question=''.join(str(data.get('question','')).split())
        for phrase in ('一路顺风','顺风车','不问顺风','不是问顺风'):
            question=question.replace(phrase,'')
        sailing=('船','舟行','行舟','乘舟','登舟','泛舟','水路','航海','出海','渡江','渡河','渡海')
        if '顺风' in question and any(word in question for word in sailing):
            rule_ids.append('R058')
            source_refs=[{'pdf_page':170,'book_page':169,'chapter':'舟行'}]
            if not explicit_use:
                use='子孙'
                reason='依据 PDF 第 170 页《舟行》，问舟行顺风取子孙为用。'
            elif explicit_use!='子孙':
                notices.append(f'已保留你指定的{explicit_use}。若问舟行顺风，PDF 第 170 页《舟行》取子孙为用，请核对所问。')
    if category=='weather' and not use:missing.append('请选择本次天气目的对应的用神：雨父母、晴/顺风子孙、一般风兄弟。')
    if category=='grave' and not use:missing.append('请明确寻地/得时（世）、旧冢/得方（父母）、地师（应）或修补（世）。')
    if category=='general' and not use:missing.append('具体事情请先选择用神，或选择更具体占事类别。')
    if category=='illness' and data.get('illness_phase') not in ('近病','久病'):missing.append('病占须注明近病或久病。')
    if use and use not in ('世','应','父母','兄弟','子孙','妻财','官鬼'):raise ValueError('用神类型无效。')
    if not chart['calendar']['month_branch']:missing.append('请提供起卦公历时间或月建。')
    if not chart['calendar']['day_ganzhi']:missing.append('请提供起卦公历时间或日干支。')
    candidates=[r['position'] for r in chart['lines'] if (r['shi'] if use=='世' else r['ying'] if use=='应' else r['relative']==use)]
    hidden=[r for r in chart['hidden'] if r['relative']==use] if not candidates else []
    # 旧版待解记录会严格比对整盘。保留原有空串，排除其他占类的实际内容。
    def context_field(field,owner):
        value=data.get(field)
        return value if category==owner or value=='' else None

    return dict(category=CAT[category],use_relative=use,candidates=candidates,hidden_candidates=hidden,
                reason=reason,missing=missing,auxiliary_relatives=auxiliary,source_references=source_refs,notices=notices,
                contextual_roles={'illness_phase':context_field('illness_phase','illness'),
                                  'relationship':target,'study_purpose':context_field('study_purpose','study')},
                rule_ids=list(dict.fromkeys(rule_ids)))

def calculate(data):
    values=parse_values(data);bits=[v%2 for v in values];changed=[1-b if v in (6,9) else b for b,v in zip(bits,values)]
    base=HEX[sum(b<<i for i,b in enumerate(bits))];change=HEX[sum(b<<i for i,b in enumerate(changed))]
    cal=resolve_calendar(data);month=cal['month_branch'];day=cal['day_ganzhi'];db=day[1] if day else None
    rows=chart_lines(bits,base['palace_element']); cr=chart_lines(changed,base['palace_element']);hidden=[]
    pure=chart_lines([(TRIGRAMS[base['palace']]>>(i%3))&1 for i in range(6)],base['palace_element'])
    present={r['relative'] for r in rows}
    for r in pure:
        if r['relative'] not in present:
            h=dict(r);fly=rows[r['position']-1];h['fly']=dict(fly);h['fly_relation']=branch_relation(fly['branch'],r['branch']);h['rule_ids']=['R025','R026']
            h.update(void=bool(day and r['branch'] in cal['void_branches']),
                     month_broken=bool(month and clash(month,r['branch'])),
                     month_relation=branch_relation(month,r['branch']) if month else None,
                     day_relation=branch_relation(db,r['branch']) if db else None,
                     month_life=life(r['element'],month) if month else None,
                     day_life=life(r['element'],db) if db else None,
                     release_note='飞伏与日月事实，须另核对有用/出伏条件；不表示已经出伏。')
            hidden.append(h)
    for i,r in enumerate(rows):
        r.update(value=values[i],moving=values[i] in (6,9),shi=i+1==base['shi'],ying=i+1==base['ying'],spirit=SPIRITS[(SPIRIT_START[day[0]]+i)%6] if day else None)
        r['month_relation']=branch_relation(month,r['branch']) if month else None;r['day_relation']=branch_relation(db,r['branch']) if db else None
        r['month_broken']=bool(month and clash(month,r['branch']));r['void']=bool(day and r['branch'] in cal['void_branches'])
        if month:
            w,a,q=SEASON[month];r['season']='旺' if r['element']==w else '相' if r['element']==a else '余气' if r['element']==q else '休囚范围'
        else:r['season']=None
        r['day_life']=life(r['element'],db) if db else None
        r['month_life']=life(r['element'],month) if month else None
        support=bool(month and (r['season'] in ('旺','相','余气') or element_relation(ELEMENTS[month],r['element']) in ('生','比和')) or db and element_relation(ELEMENTS[db],r['element']) in ('生','比和'))
        r['day_clash_status']=('暗动候选：日/月有生扶，仍须核对动克与根' if support else '日破候选：未见日月生扶，须核对其他救援') if db and not r['moving'] and clash(db,r['branch']) else None
        r['change']=dict(cr[i],effective=r['moving'])
        if r['moving']:
            b=cr[i]['branch'];rel=branch_relation(b,r['branch'])
            rel.update(life=life(r['element'],b),changed_month_life=life(ELEMENTS[b],month) if month else None,changed_day_life=life(ELEMENTS[b],db) if db else None,progress='进神' if (r['branch'],b) in PROGRESS else '退神' if (b,r['branch']) in PROGRESS else None,
                       void=bool(day and b in cal['void_branches']),month_broken=bool(month and clash(month,b)),month_relation=branch_relation(month,b) if month else None,day_relation=branch_relation(db,b) if db else None,
                       rule_ids=['R005','R012','R027','R028'])
            r['change']['relation_to_owner']=rel
    # PDF 33：一明一暗亦作两动。暗动候选只参与条件分析，不产生变爻。
    active_positions={r['position'] for r in rows if r['moving'] or (r['day_clash_status'] or '').startswith('暗动候选')}
    interactions=[]
    for target in rows:target['dynamic_life_candidates']=[]
    for source in rows:
        if source['position'] not in active_positions:continue
        for target in rows:
            if source['position']==target['position']:continue
            status='明动' if source['moving'] else source['day_clash_status']
            lifecycle=life(target['element'],source['branch'])
            interactions.append(dict(source=source['position'],target=target['position'],source_status=status,relation=branch_relation(source['branch'],target['branch']),life=lifecycle,conditional=True,rule_ids=['R009','R010','R011','R014']))
            if lifecycle:
                target['dynamic_life_candidates'].append(dict(source=source['position'],branch=source['branch'],life=lifecycle,source_status=status,conditional=True,rule_ids=['R023','R024'],note='动爻生旺墓绝候选，须察源爻有效及旺而论生不论墓绝等条件。'))
    triples=[]
    for group,elem in [('申子辰','水'),('巳酉丑','金'),('寅午戌','火'),('亥卯未','木')]:
        for combo in combinations(rows,3):
            if {r['branch'] for r in combo}==set(group) and sum(r['position'] in active_positions for r in combo)>=2:
                static=[r for r in combo if r['position'] not in active_positions]
                static_pending=[{'position':r['position'],'branch':r['branch'],'note':'静支须综合核对是否待该支值日月；候选不等于无条件已成局。'} for r in static if r['branch'] not in (month,db)]
                static_supplied=[{'position':r['position'],'branch':r['branch'],'by':'月建' if r['branch']==month else '日辰'} for r in static if r['branch'] in (month,db)]
                triples.append(dict(group=group,element=elem,positions=[r['position'] for r in combo],kind='两动一静或三动候选',pending=[r['position'] for r in combo if r['void'] or r['month_broken']],
                                     static_trigger_pending=static_pending,static_trigger_supplied=static_supplied,
                                     candidate_note='pending仅列空破；静支待时、合绊等条件另须综合核对，不能据候选直接断已成局。',rule_ids=['R019']))
        for pair in [(1,3),(4,6)]:
            rr=[rows[x-1] for x in pair]
            if all(r['moving'] for r in rr) and set(group).issubset({r['branch'] for r in rr}|{r['change']['branch'] for r in rr}):
                triples.append(dict(group=group,element=elem,positions=list(pair),kind='初三或四六动变候选，须核对空破',rule_ids=['R019']))
        active=[r for r in rows if r['position'] in active_positions and r['branch'] in group]
        missing=set(group)-{r['branch'] for r in active}
        if len(missing)==1 and (month in missing or db in missing):
            branch=next(iter(missing))
            triples.append(dict(group=group,element=elem,kind='两动日月补局候选',rule_ids=['R019'],
                                positions=[r['position'] for r in active],
                                supplement={'branch':branch,'by':'月建' if branch==month else '日辰'},
                                pending=[r['position'] for r in active if r['void'] or r['month_broken']],
                                candidate_note='须核对暗动是否成立及空破、入墓等条件，不能据候选直接断已成局。'))
    trigram_changes=[]
    for side in range(2):
        a=rows[side*3:side*3+3];b=cr[side*3:side*3+3]
        if bits[side*3:side*3+3]!=changed[side*3:side*3+3]:
            trigram_changes.append(dict(side='内卦' if side==0 else '外卦',type='反吟' if all(clash(x['branch'],y['branch']) for x,y in zip(a,b)) else '伏吟' if all(x['branch']==y['branch'] for x,y in zip(a,b)) else '普通动变',rule_ids=['R029']))
    result=dict(base=dict(base),changed=dict(change),lines=rows,hidden=hidden,calendar=cal,moving_positions=[r['position'] for r in rows if r['moving']],
                interactions=interactions,triple_candidates=triples,trigram_changes=trigram_changes,
                pattern={'base_six_clash':base['name'] in SIX_CLASH,'base_six_combine':base['name'] in SIX_COMBINE,'changed_six_clash':change['name'] in SIX_CLASH,'changed_six_combine':change['name'] in SIX_COMBINE},
                rules=['R002','R003','R004','R005','R012','R013','R016','R025','R027','R028','R031'],
                calculation_note='关系为计算事实；空破有效、暗动日破、合墓解阻等须按原书条件综合，不用分数断吉凶。变爻六亲从本宫，变爻仅本位有效。')
    result['use_context']=use_context(data,result)
    return result

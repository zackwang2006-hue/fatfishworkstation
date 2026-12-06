(() => {
  const node=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;};
  const button=(text,fn)=>{const n=node('button',text);n.type='button';n.onclick=fn;return n;};
  const marks=()=>({bold:false,color:null,font_size:null,href:null});
  const clone=x=>structuredClone(x);
  const safeHref=s=>{try{const u=new URL(s);return ['http:','https:'].includes(u.protocol)&&!u.username&&!u.password&&!/[\s\\\u0000-\u001f]/.test(s)?s:null;}catch{return null;}};
  const text=c=>(c?.blocks??[]).map(b=>b.type==='image'?b.alt:(b.runs??[]).map(r=>r.text).join('')).join('\n');
  function select(values,value,label){const n=node('select');n.setAttribute('aria-label',label);for(const [v,t]of values){const o=node('option',t);o.value=v;n.append(o);}n.value=value;return n;}
  function input(value,label,type='text'){const n=node('input');n.type=type;if(type==='checkbox')n.checked=value;else n.value=value??'';n.setAttribute('aria-label',label);return n;}
  function preview(content, api={}) {
    const root=node('div',undefined,'rich-preview');let counters=[],lastList=false;
    for(const b of content?.blocks??[]){
      if(b.type!=='list_item'){counters=[];lastList=false;}
      if(b.type==='image'){
        const figure=node('figure'),img=node('img');img.alt=b.alt;figure.append(img,node('figcaption',b.alt||'图片'));
        const status=node('span','图片加载中…','small');figure.append(status);
        window.whale.invoke('attachmentImage',{id:b.attachment_id}).then(r=>{if(r.ok){img.src=r.data;status.remove();}else status.textContent='图片暂未缓存，联网后可重试。';});
        figure.append(button('打开原图',()=>api.act?.('attachmentsOpen',{id:b.attachment_id})));root.append(figure);continue;
      }
      const p=node(b.type==='heading'?'h'+b.level:b.type==='quote'?'blockquote':'p');
      if(b.type==='list_item'){if(!lastList)counters=[];counters=counters.slice(0,b.indent+1);if(b.style==='ordered')counters[b.indent]=(counters[b.indent]??0)+1;else counters[b.indent]=0;lastList=true;p.style.paddingLeft=(b.indent*20)+'px';p.append(node('span',b.style==='ordered'?String(counters[b.indent])+'. ':'• '));}
      for(const run of b.runs??[]){const span=node('span',run.text);span.style.whiteSpace='pre-wrap';if(run.marks.bold)span.style.fontWeight='700';if(run.marks.color)span.style.color=run.marks.color;if(run.marks.font_size)span.style.fontSize=run.marks.font_size+'px';
        if(run.marks.href){span.className='rich-link';span.title=run.marks.href;span.setAttribute('role','link');span.tabIndex=0;span.onclick=()=>window.whale.invoke('externalLink',{url:run.marks.href});}p.append(span);}
      if(!b.runs?.length)p.append(node('br'));root.append(p);
    }return root;
  }
  function pasteHtml(html){
    const template=document.createElement('template');template.innerHTML=html;const result=[];let id=0;
    const readRuns=(parent,initial=marks())=>{const out=[];const walk=(n,m)=>{if(n.nodeType===3){out.push({text:n.textContent,marks:clone(m)});return;}if(n.nodeType!==1||['SCRIPT','STYLE','IFRAME','OBJECT','EMBED','IMG','SVG','MATH'].includes(n.tagName))return;
      const next={...m};if(['B','STRONG'].includes(n.tagName)||['bold','700'].includes(n.style.fontWeight))next.bold=true;
      const color=n.style.color.match(/^rgb\((\d+),\s*(\d+),\s*(\d+)\)$/);if(color)next.color='#'+color.slice(1).map(x=>Number(x).toString(16).padStart(2,'0')).join('');else if(/^#[0-9a-f]{6}$/i.test(n.style.color))next.color=n.style.color;
      if([12,14,16,18,20,24,32].includes(parseInt(n.style.fontSize)))next.font_size=parseInt(n.style.fontSize);
      if(n.tagName==='A')next.href=safeHref(n.getAttribute('href')??'');if(n.tagName==='BR'){out.push({text:'\n',marks:next});return;}for(const c of n.childNodes)walk(c,next);};for(const c of parent.childNodes)walk(c,initial);return out;};
    function walk(n,depth=0,list=null){if(n.nodeType===1&&['SCRIPT','STYLE','IFRAME','OBJECT','EMBED','SVG','MATH','IMG'].includes(n.tagName))return;if(n.nodeType===1&&['UL','OL'].includes(n.tagName)){for(const c of n.children)walk(c,Math.min(6,depth+(list?1:0)),n.tagName);return;}
      if(n.nodeType===1&&['P','DIV','H1','H2','H3','BLOCKQUOTE','LI'].includes(n.tagName)){
        if(n.tagName==='DIV'&&[...n.children].some(c=>['P','DIV','UL','OL'].includes(c.tagName))){for(const c of n.childNodes)walk(c,depth,list);return;}
        const b={id:'paste_'+Date.now()+'_'+id++,type:'paragraph',runs:readRuns(n)};
        if(/^H[123]$/.test(n.tagName)){b.type='heading';b.level=Number(n.tagName[1]);}else if(n.tagName==='BLOCKQUOTE')b.type='quote';else if(n.tagName==='LI'){b.type='list_item';b.style=list==='OL'?'ordered':'bullet';b.indent=depth;}
        result.push(b);return;}
      if(n.nodeType===3&&n.textContent.trim())result.push({id:'paste_'+Date.now()+'_'+id++,type:'paragraph',runs:[{text:n.textContent,marks:marks()}]});else if(n.nodeType===1){const runs=readRuns(n);if(runs.length)result.push({id:'paste_'+Date.now()+'_'+id++,type:'paragraph',runs});}}
    for(const n of template.content.childNodes)walk(n);return result;
  }
  function editor(content,onchange){
    const root=node('div',undefined,'rich-editor'),blocks=node('div'),bar=node('div',undefined,'rich-toolbar');let cards=[];
    const changed=()=>onchange?.();
    function addBlock(block={id:crypto.randomUUID(),type:'paragraph',runs:[{text:'',marks:marks()}]},fire=true){
      const data=clone(block),card=node('section',undefined,'rich-block');card.dataset.blockId=data.id;const body=node('div'),toolbar=node('div',undefined,'rich-toolbar');let runs=[];
      const type=select([['paragraph','段落'],['heading','标题'],['quote','引用'],['list_item','列表'],['image','图片']],data.type,'内容块类型');
      const level=select([['1','一级'],['2','二级'],['3','三级']],String(data.level??1),'标题级别'),style=select([['bullet','无序列表'],['ordered','有序列表']],data.style??'bullet','列表样式'),indent=select(Array.from({length:7},(_,i)=>[String(i),'缩进 '+i]),String(data.indent??0),'列表缩进');
      const hash=input(data.attachment_id??'','图片 SHA-256'),alt=input(data.alt??'','图片说明');hash.readOnly=true;
      function addRun(run={text:'',marks:marks()},fire=true){const row=node('div',undefined,'rich-run'),value=node('textarea');value.value=run.text;value.rows=3;value.maxLength=200000;value.setAttribute('aria-label','笔记文字段');if(!root.querySelector('#note-body'))value.id='note-body';
        const bold=input(run.marks.bold,'加粗','checkbox'),color=input(run.marks.color??'','文字颜色 #RRGGBB'),size=select([['','默认字号'],...[12,14,16,18,20,24,32].map(n=>[String(n),String(n)])],String(run.marks.font_size??''),'字号'),href=input(run.marks.href??'','链接 https://');
        let appliedColor=run.marks.color,appliedHref=run.marks.href;const formatMessage=node('span','','small');const applyFormat=()=>{if(color.value&&!/^#[0-9a-f]{6}$/i.test(color.value)){formatMessage.textContent='颜色需为 #RRGGBB；正文仍正常保存。';return;}if(href.value&&!safeHref(href.value)){formatMessage.textContent='链接需为完整 HTTP(S) 地址；正文仍正常保存。';return;}appliedColor=color.value||null;appliedHref=href.value||null;formatMessage.textContent='格式已应用';changed();};
        const item={row,value,bold,color,size,href,colorValue:()=>appliedColor,hrefValue:()=>appliedHref};runs.push(item);const options=node('div',undefined,'rich-toolbar');options.append(node('label','加粗'),bold,color,size,href,button('应用颜色/链接',applyFormat),formatMessage,button('移除文字段',()=>{runs=runs.filter(x=>x!==item);row.remove();changed();}));
        for(const field of [value,bold,size])field.oninput=changed;for(const field of [color,href])field.oninput=()=>{formatMessage.textContent='修改颜色/链接后点击应用；正文自动保存。';};
        value.onpaste=e=>{e.preventDefault();value.setRangeText(e.clipboardData?.getData('text/plain')??'',value.selectionStart,value.selectionEnd,'end');changed();};
        row.append(value,options);body.append(row);if(fire)changed();return item;}
      function fields(){level.hidden=type.value!=='heading';style.hidden=indent.hidden=type.value!=='list_item';hash.hidden=alt.hidden=type.value!=='image';body.hidden=type.value==='image';}
      const item={card,type,level,style,indent,hash,alt,addRun,read:()=>type.value==='image'?{id:card.dataset.blockId,type:'image',attachment_id:hash.value,alt:alt.value}:{id:card.dataset.blockId,type:type.value,...(type.value==='heading'?{level:Number(level.value)}:type.value==='list_item'?{style:style.value,indent:Number(indent.value)}:{}),runs:runs.map(r=>({text:r.value.value,marks:{bold:r.bold.checked,color:r.colorValue(),font_size:r.size.value?Number(r.size.value):null,href:r.hrefValue()}}))}};
      type.onchange=()=>{if(type.value==='image'&&!hash.value){type.value=data.type==='image'?'image':'paragraph';return;}fields();changed();};for(const field of [level,style,indent,alt])field.oninput=changed;
      toolbar.append(type,level,style,indent,button('上移',()=>{const i=cards.indexOf(item);if(i>0){cards.splice(i,1);cards.splice(i-1,0,item);blocks.insertBefore(card,cards[i].card);changed();}}),button('下移',()=>{const i=cards.indexOf(item);if(i<cards.length-1){cards.splice(i,1);cards.splice(i+1,0,item);blocks.insertBefore(card,cards[i+2]?.card??null);changed();}}),button('删除内容块',()=>{cards=cards.filter(x=>x!==item);card.remove();changed();}));
      card.append(toolbar,hash,alt,body);cards.push(item);blocks.append(card);for(const run of data.runs??[])addRun(run,false);body.append(button('＋ 文字段（可单独设置格式）',()=>addRun()));fields();if(fire)changed();return item;
    }
    function setContent(value){blocks.replaceChildren();cards=[];for(const block of value.blocks)addBlock(block,false);}
    for(const [type,label]of [['paragraph','段落'],['heading','标题'],['quote','引用'],['list_item','列表']])bar.append(button('＋ '+label,()=>addBlock({id:crypto.randomUUID(),type,...(type==='heading'?{level:1}:type==='list_item'?{style:'bullet',indent:0}:{}),runs:[{text:'',marks:marks()}]})));
    bar.append(button('导入格式化 HTML',()=>{const dialog=node('dialog'),field=node('textarea');field.rows=12;field.placeholder='粘贴 HTML 源码；仅导入允许的文字与格式，外部图片和脚本被忽略。';dialog.append(field,button('导入为新内容块',()=>{for(const b of pasteHtml(field.value))addBlock(b,false);changed();dialog.close();}),button('取消',()=>dialog.close()));document.body.append(dialog);dialog.onclose=()=>dialog.remove();dialog.showModal();}));
    bar.append(button('＋ 图片',async()=>{const r=await window.whale.invoke('stageImage');if(r.ok&&r.data){addBlock({id:crypto.randomUUID(),type:'image',attachment_id:r.data.id,alt:r.data.filename});}else if(!r.ok)alert('图片未保存：'+r.error);}));
    root.append(bar,blocks);setContent(content);return {root,read:()=>({blocks:cards.map(c=>c.read())}),setContent,addBlock,testFill(value){setContent({blocks:[]});for(const b of value.blocks){const item=addBlock(b,false);for(const field of item.card.querySelectorAll('textarea,input,select'))field.dispatchEvent(new Event('input',{bubbles:true}));}changed();}};
  }
  function fullRecord(record,api={}){const box=node('section',undefined,'record-preview');box.append(node('h3',record.title??'删除记录'));if(record.type==='note')box.append(preview(record.content,api));else box.append(node('pre',JSON.stringify(record,null,2),'complete-record'));return box;}
  async function relations(sourceId,view,api){
    const binding={scope:view.settings.baseUrl,epoch:view.epoch};const ids=[sourceId,...view.records.filter(r=>r.type==='relation'&&r.content.source_id===sourceId&&r.content.target.kind==='record').map(r=>r.content.target.id)];const response=await window.whale.invoke('searchRecords',{...binding,ids:[...new Set(ids)]});if(!response.ok){api.notify?.('资料列表暂不可读，请刷新后重试。');return;}

    const dialog=node('dialog',undefined,'relations-dialog'),sourceMap=new Map([...response.data.rows,...(view.bills??[]),...view.serverRecords,...view.records,...view.notes.map(n=>({...n,type:'note'})),...(view.life??[])].map(r=>[r.id,r]));
    const source=sourceMap.get(sourceId);dialog.append(node('h2',(source?.title??'记录')+' · 资料'),node('p','解除关联只删除这一条引用，笔记和原文件保留。','small'));
    const active=id=>{const r=sourceMap.get(id);return r&&!r.deleted&&r.type!=='relation';};
    const edges=view.records.filter(r=>r.type==='relation'&&!r.deleted&&r.content.source_id===sourceId&&active(sourceId)&&(r.content.target.kind==='attachment'||active(r.content.target.id)));
    for(const edge of edges){const target=edge.content.target,r=target.kind==='record'?sourceMap.get(target.id):view.attachments.find(f=>f.id===target.id),row=node('div',undefined,'setting-row');row.append(node('span',r?.title??r?.filename??target.id));row.append(button('打开',async()=>{if(target.kind==='attachment')api.act('attachmentsOpen',{id:target.id});else{const detail=node('dialog');const response=await window.whale.invoke('readRecord',{id:target.id,scope:view.settings.baseUrl,epoch:view.epoch});if(!response.ok||!response.data){api.notify?.('关联记录暂不可读');return;}detail.append(fullRecord(response.data,api),button('关闭',()=>detail.close()));document.body.append(detail);detail.onclose=()=>detail.remove();detail.showModal();}}),button('解除关联',()=>api.ask('解除资料关联？','只删除引用，目标资料仍然保留。',async()=>{if(await api.act('deleteRelation',{id:edge.id}))dialog.close();})));dialog.append(row);}
    if(!edges.length)dialog.append(node('p','当前没有活动资料关联。','small'));
    const search=node('input');search.placeholder='搜索关联记录标题';search.setAttribute('aria-label','搜索关联记录');const choices=select([],'','关联目标'),pager=node('div');let offset=0,generation=0;
    const load=async()=>{const token=++generation,r=await window.whale.invoke('searchRecords',{...binding,query:search.value,offset,exclude:sourceId});if(token!==generation||!dialog.isConnected)return;if(!r.ok){api.notify?.('资料查询未完成，请重新打开。');return;}offset=r.data.offset;choices.replaceChildren();for(const record of r.data.rows){const o=node('option','记录 · '+record.title);o.value='record:'+record.id;choices.append(o);}for(const file of view.attachments??[])if(file.server_scope===binding.scope&&file.epoch===binding.epoch&&file.filename.toLowerCase().includes(search.value.toLowerCase())){const o=node('option','文件 · '+file.filename);o.value='attachment:'+file.id;choices.append(o);}pager.replaceChildren(node('span',`共 ${r.data.total} 条记录 · 每页最多200条`));if(offset)pager.append(button('上一页记录',()=>{offset=Math.max(0,offset-200);void load();}));if(offset+200<r.data.total)pager.append(button('下一页记录',()=>{offset+=200;void load();}));};
    search.oninput=()=>{offset=0;void load();};dialog.append(search,choices,pager,button('添加关联',async()=>{if(!choices.value)return;const guard=await window.whale.invoke('searchRecords',{...binding,ids:[sourceId]});if(!guard.ok){api.notify?.('后台历史已变化，请重新打开。');return;}const colon=choices.value.indexOf(':');if(await api.act('saveRelation',{source_id:sourceId,target:{kind:choices.value.slice(0,colon),id:choices.value.slice(colon+1)}}))dialog.close();}),button('关闭',()=>dialog.close()));
    document.body.append(dialog);dialog.onclose=()=>dialog.remove();dialog.showModal();await load();
  }
  window.RichUI={preview,editor,text,pasteHtml,fullRecord};window.RelationsUI={open:relations};
})();

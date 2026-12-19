// 用法：在测试站「专家对话」页面（地址以 /starter 结尾的新对话）里执行这整段，
// 然后执行 window.__run(["第一句","第二句",...])；跑完 window.__done 为 true。
// 看结果：window.__g(0, 5, 800)  —— 第 0~4 句，每句截前 800 字。
// 原理：往输入框填字 → 等发送键可点 → 点发送 → 每 4 秒查一次这段对话的消息，等回答写完再发下一句。
window.__run=async(qs)=>{window.__res=[];window.__done=false;
const H={Authorization:'Bearer '+localStorage.auth_token};
const get=async()=>{const p=location.pathname.split('/');const sid=p.pop(),aid=p.pop();
 if(sid==='starter'||sid.startsWith('pending'))return [];
 const r=await fetch('https://v0.xingx.ai/api/xing/sessions/'+sid+'/recent-messages?agent_id='+aid+'&offset=0&limit=50',{headers:H}).then(r=>r.json());return r.messages||[]};
const sendBtn=()=>[...document.querySelectorAll('button')].find(b=>/发送|Send/.test(b.getAttribute('aria-label')||''));
for(const q of qs){
 const before=(await get()).filter(m=>m.role==='user').length;
 const ta=[...document.querySelectorAll('textarea')].filter(t=>t.offsetParent).pop();
 Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,'value').set.call(ta,q);
 ta.dispatchEvent(new Event('input',{bubbles:true}));
 for(let i=0;i<20&&(!sendBtn()||sendBtn().disabled);i++)await new Promise(r=>setTimeout(r,500));
 sendBtn().click();await new Promise(r=>setTimeout(r,3000));
 if(ta.isConnected&&ta.value===q&&sendBtn()&&!sendBtn().disabled)sendBtn().click(); // 第一下没发出去就再点一次
 const t0=Date.now();let rec={q,secs:null,text:'(超时)',tools:''};
 while(Date.now()-t0<300000){await new Promise(r=>setTimeout(r,4000));
  try{const ms=await get();const us=ms.filter(m=>m.role==='user').length;const a=ms[ms.length-1];
   if(us>before&&a&&a.role==='assistant'&&a.finished_at){
    rec={q,secs:Math.round((Date.now()-t0)/1000),
     tools:(a.content||[]).filter(c=>c.type==='tool_call').map(c=>c.name==='Skill'?'Skill:'+JSON.stringify(c.input||c.arguments).replace(/[^a-z\-]/g,'').replace('skill',''):c.name).join(','),
     text:(a.content||[]).filter(c=>c.type==='text').map(c=>c.text).join(' ').replace(/<!--[\s\S]*?-->/g,'')};break}}catch(e){}}
 window.__res.push(rec);await new Promise(r=>setTimeout(r,2000))}
window.__done=true};
// 看结果；会把页面不显示的私用区记号换成 ¤，把网址去掉（不然浏览器工具会拦）
window.__g=(a,b,n)=>window.__res.slice(a,b).map((r,i)=>(a+i+1)+'. '+r.q+' | '+r.secs+'s | '+r.tools.slice(0,100)+' | '+r.text.replace(/[\ue000-\uf8ff][^\ue000-\uf8ff]*[\ue000-\uf8ff]/g,'¤').replace(/https?:\/\/\S+/g,'').replace(/[=&;?]/g,' ').slice(0,n||900)).join('\n=====\n')+' n'+window.__res.length+' done '+window.__done;
// 存一份到浏览器，以后新对话里一行 eval(localStorage.__rc) 就能装上
localStorage.__rc='window.__run='+window.__run.toString()+';window.__g='+window.__g.toString();

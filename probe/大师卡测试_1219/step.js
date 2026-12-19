window.__step=async(card)=>{const sl=t=>new Promise(r=>setTimeout(r,t));const Q=JSON.parse(localStorage.t2q)[card];const v=localStorage['t2_'+card];const o=v?JSON.parse(v):{status:'run',res:[]};const res=o.res;
const ta=()=>document.querySelector('textarea');const btn=()=>document.getElementById('tour-send-button')||[...document.querySelectorAll('button')].find(b=>b.getAttribute('aria-label')=='发送');
const copies=()=>[...document.querySelectorAll('button')].filter(b=>b.getAttribute('aria-label')=='复制消息').length;const main=()=>(document.querySelector('main')||{innerText:''}).innerText;
const busy=()=>!!document.querySelector('button[aria-label="停止"],button[aria-label="停止生成"]');
const send=async q=>{for(let i=0;i<20&&!ta();i++)await sl(500);const set=Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,'value').set;for(let a=0;a<4;a++){set.call(ta(),q);ta().dispatchEvent(new Event('input',{bubbles:true}));for(let i=0;i<20&&btn()&&btn().disabled;i++)await sl(300);btn()&&btn().click();await sl(2500);if(main().includes(q))return true}return false};
for(let loop=0;loop<3;loop++){let k=res.length;if(k>=Q.length){o.status='done';localStorage['t2_'+card]=JSON.stringify(o);return card+' DONE'}
 const q=Q[k];if(!main().includes(q)){const ok=await send(q);localStorage['t2_'+card+'_t'+k]=Date.now();return card+' sent '+(k+1)+(ok?'':' FAIL')}
 let done=false;for(let i=0;i<40;i++){const t1=main();if(!busy()&&copies()>=2*(k+1)){await sl(3000);if(main()==t1&&!busy()){done=true;break}}else await sl(1000)}
 if(!done)return card+' wait '+(k+1);const txt=main();const p=txt.lastIndexOf(q);res.push({q,ans:p>=0?txt.slice(p+q.length):txt.slice(-4000),url:location.pathname.split('/').pop()});o.res=res;localStorage['t2_'+card]=JSON.stringify(o);}
return card+' looped '+res.length};'step'

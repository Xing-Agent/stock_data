window.__conv=async(card,qs)=>{const sl=t=>new Promise(r=>setTimeout(r,t));const res=[];localStorage['t2_'+card]=JSON.stringify({status:'run',res});
const ta=()=>document.querySelector('textarea');const btn=()=>document.getElementById('tour-send-button')||[...document.querySelectorAll('button')].find(b=>b.getAttribute('aria-label')=='发送');
const copies=()=>[...document.querySelectorAll('button')].filter(b=>b.getAttribute('aria-label')=='复制消息').length;
for(let k=0;k<qs.length;k++){const q=qs[k];for(let i=0;i<40&&!ta();i++)await sl(500);
 const set=Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,'value').set;let sent=false;const c0=copies();
 for(let a=0;a<5&&!sent;a++){set.call(ta(),q);ta().dispatchEvent(new Event('input',{bubbles:true}));for(let i=0;i<20&&btn()&&btn().disabled;i++)await sl(300);const t0=Date.now();btn()&&btn().click();await sl(2000);if(copies()>c0||document.querySelector('main').innerText.includes(q)){sent=true;window.__t0=t0}}
 const t0=window.__t0||Date.now();let last='',stable=0;
 for(let i=0;i<300;i++){await sl(1000);const txt=document.querySelector('main').innerText;const busy=!!document.querySelector('button[aria-label="停止"],button[aria-label="停止生成"]');if(copies()>=c0+2&&!busy&&txt==last){stable++;if(stable>=4)break}else stable=0;last=txt}
 const txt=document.querySelector('main').innerText;const p=txt.lastIndexOf(q);const ans=p>=0?txt.slice(p+q.length):txt.slice(-4000);
 res.push({q,sec:Math.round((Date.now()-t0)/1000)-4,ans,url:location.pathname.split('/').pop()});localStorage['t2_'+card]=JSON.stringify({status:k==qs.length-1?'done':'run',res});}
return 'ok'};
'loaded'

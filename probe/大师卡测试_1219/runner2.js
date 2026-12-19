window.__conv=async(card,qs)=>{const W=new Worker(URL.createObjectURL(new Blob(["onmessage=e=>setTimeout(()=>postMessage(0),e.data)"])));const sl=t=>new Promise(r=>{const h=()=>{W.removeEventListener('message',h);r()};W.addEventListener('message',h);W.postMessage(t)});
let prev=localStorage['t2_'+card]?JSON.parse(localStorage['t2_'+card]).res:[];const res=prev;
const ta=()=>document.querySelector('textarea');const btn=()=>document.getElementById('tour-send-button')||[...document.querySelectorAll('button')].find(b=>b.getAttribute('aria-label')=='发送');
const copies=()=>[...document.querySelectorAll('button')].filter(b=>b.getAttribute('aria-label')=='复制消息').length;
for(let i=0;i<40&&!document.querySelector('main');i++)await sl(500);await sl(2500);
for(let k=res.length;k<qs.length;k++){const q=qs[k];for(let i=0;i<40&&!ta();i++)await sl(500);
 const already=document.querySelector('main').innerText.includes(q);let c0=copies();if(already)c0=Math.max(0,c0-2);
 const set=Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,'value').set;let sent=already;let t0=Date.now();
 for(let a=0;a<5&&!sent;a++){set.call(ta(),q);ta().dispatchEvent(new Event('input',{bubbles:true}));for(let i=0;i<20&&btn()&&btn().disabled;i++)await sl(300);t0=Date.now();btn()&&btn().click();await sl(2000);if(copies()>c0||document.querySelector('main').innerText.includes(q))sent=true}
 let last='',stable=0;
 for(let i=0;i<300;i++){await sl(1000);const txt=document.querySelector('main').innerText;const busy=!!document.querySelector('button[aria-label="停止"],button[aria-label="停止生成"]');if(copies()>=c0+2&&!busy&&txt==last){stable++;if(stable>=4)break}else stable=0;last=txt}
 const txt=document.querySelector('main').innerText;const p=txt.lastIndexOf(q);const ans=p>=0?txt.slice(p+q.length):txt.slice(-4000);
 res.push({q,sec:Math.round((Date.now()-t0)/1000)-4,ans,url:location.pathname.split('/').pop()});localStorage['t2_'+card]=JSON.stringify({status:k==qs.length-1?'done':'run',res});}
localStorage['t2_'+card]=JSON.stringify({status:'done',res});return 'ok'};
'loaded'

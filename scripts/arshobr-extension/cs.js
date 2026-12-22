const origin=new URL(APP).origin;
if(window===top){
 if(location.href.startsWith(APP+'/'))chrome.runtime.sendMessage('hv-on');
}else if(location.ancestorOrigins?.[0]===origin){
 const send=m=>parent.postMessage(m,origin);
 const editable=e=>!!e&&(e.isContentEditable||e.matches('input:not([type=button],[type=submit],[type=checkbox],[type=radio]),textarea'));
 let last='';
 setInterval(()=>{if(location.href!==last){last=location.href;send({hv:'url',url:last})}},500);
 addEventListener('keydown',e=>{if(e.isTrusted){send({hv:'realkey',key:e.key});e.preventDefault()}},true);
 addEventListener('message',({origin:o,source,data:m})=>{
  if(o!==origin||source!==parent||!m?.hv)return;
  if(m.hv==='tap'){
   const el=document.elementFromPoint(m.x,m.y); if(!el)return;
   const link=el.closest('a'); if(link)link.target='_self';
   const at={bubbles:true,cancelable:true,composed:true,clientX:m.x,clientY:m.y};
   for(const t of ['pointerdown','mousedown','pointerup','mouseup'])el.dispatchEvent(new (t[0]==='p'?PointerEvent:MouseEvent)(t,at));
   const field=el.closest('input,textarea,[contenteditable]');
   (field||el).focus?.(); send({hv:'focus',v:editable(field)});
   el.dispatchEvent(new MouseEvent('click',at));
  }
  if(m.hv==='mute')document.querySelectorAll('video,audio').forEach(v=>v.muted=true);
  if(m.hv==='back')history.back();
  if(m.hv==='scroll'){
   let el=document.elementFromPoint(m.x,m.y);
   while(el&&el!==document.body&&!(el.scrollHeight>el.clientHeight+1&&/auto|scroll/.test(getComputedStyle(el).overflowY)))el=el.parentElement;
   (el&&el!==document.body&&el!==document.documentElement?el:window).scrollBy(0,m.dy);
  }
  if(m.hv==='key'){
   const el=document.activeElement; if(!editable(el))return;
   if(m.key==='Enter'){
    const ok=el.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',code:'Enter',keyCode:13,bubbles:true,cancelable:true}));
    if(ok)el.form?.requestSubmit();
   }else if(el.isContentEditable)document.execCommand(m.key==='Backspace'?'delete':'insertText',false,m.key);
   else{
    const set=Object.getOwnPropertyDescriptor(Object.getPrototypeOf(el),'value').set;
    set.call(el,m.key==='Backspace'?el.value.slice(0,-1):el.value+m.key);
    el.dispatchEvent(new Event('input',{bubbles:true}));
   }
  }
 });
}
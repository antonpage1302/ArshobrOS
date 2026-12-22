importScripts('config.js');
// Запреты iframe снимаются только во вкладке с нашим приложением
chrome.runtime.onMessage.addListener((m,s,reply)=>{
 if(m!=='hv-on'||!s.url.startsWith(APP+'/'))return;
 chrome.declarativeNetRequest.updateSessionRules({removeRuleIds:[s.tab.id],addRules:[{id:s.tab.id,
  condition:{tabIds:[s.tab.id],resourceTypes:['sub_frame']},
  action:{type:'modifyHeaders',responseHeaders:['x-frame-options','frame-options','content-security-policy'].map(header=>({header,operation:'remove'}))}}]}).then(()=>reply(true));
 return true;
});
const off=id=>chrome.declarativeNetRequest.updateSessionRules({removeRuleIds:[id]});
chrome.tabs.onRemoved.addListener(off);
chrome.tabs.onUpdated.addListener((id,c)=>{if(c.url&&!c.url.startsWith(APP+'/'))off(id)});
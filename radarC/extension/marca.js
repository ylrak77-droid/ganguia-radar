function marcar(){
 chrome.action.setBadgeBackgroundColor({color:'#FFBF09'});
 chrome.action.setBadgeText({text:'%'});
 if(chrome.action.setBadgeTextColor)chrome.action.setBadgeTextColor({color:'#052F50'});
}
chrome.runtime.onInstalled.addListener(marcar);
chrome.runtime.onStartup.addListener(marcar);
marcar();

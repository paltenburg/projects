(function(){
 'use strict';
 var buttons=Array.prototype.slice.call(document.querySelectorAll('[data-pwa-install]')), pending=null, installed=false;
 var ua=navigator.userAgent||'', ios=/iPad|iPhone|iPod/.test(ua)||(navigator.platform==='MacIntel'&&navigator.maxTouchPoints>1);
 var macSafari=/Macintosh/.test(ua)&&/Safari/.test(ua)&&!/Chrome|Chromium|Edg|OPR|Firefox/.test(ua);
 function standalone(){return installed||navigator.standalone===true||(window.matchMedia&&window.matchMedia('(display-mode: standalone)').matches);}
 function refresh(){buttons.forEach(function(b){b.hidden=standalone()||!(pending||ios||macSafari);});}
 function hint(b,msg){var p=b.parentNode.querySelector('[data-pwa-hint]');if(p){p.textContent=msg;p.hidden=!msg;}}
 window.addEventListener('beforeinstallprompt',function(e){e.preventDefault();pending=e;refresh();});
 window.addEventListener('appinstalled',function(){installed=true;pending=null;refresh();});
 buttons.forEach(function(b){b.addEventListener('click',function(){
  if(standalone())return;
  if(pending){
   var event=pending;pending=null;refresh();
   try{event.prompt();if(event.userChoice)event.userChoice.then(function(choice){if(choice.outcome==='accepted'){installed=true;}refresh();},refresh);}
   catch(e){hint(b,'Open het browsermenu en kies App installeren of Toevoegen aan startscherm.');}
  }else if(ios){hint(b,'Open het deelmenu van je browser en kies ‘Zet op beginscherm’. Gebruik Safari als die optie ontbreekt.');}
  else if(macSafari){hint(b,'Kies in Safari Archief → Voeg toe aan Dock.');}
 });});
 if(window.matchMedia){var mq=window.matchMedia('(display-mode: standalone)');if(mq.addEventListener)mq.addEventListener('change',refresh);else if(mq.addListener)mq.addListener(refresh);}
 refresh();
})();

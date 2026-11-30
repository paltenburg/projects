/**************************************************************************************************
* Goldfish Curtain JavaScript (works only with jQuery)
* This javascript is created by Goldfish from Fishbeam Software: http://www.fishbeam.com
* All rights reserved. © 2015 Yves Pellot
**************************************************************************************************/

//Opens the curtain
function openCurtain(htmlContent, overlayClass, callBack) {
	openOverlay(overlayClass, function(){
		$('body').append('<div id="curtainContainer" style="display:none;">'+htmlContent+'</div>');
		repositionCurtain(true);
		if(!isMobile()) {
			$(window).scroll(repositionCurtain);
			$(window).resize(repositionCurtain);
		}
		$('#curtainContainer').fadeIn('slow', callBack);
	});
}


//Close curtain and remove code
function closeCurtain(callBack) {
  $('#curtainContainer').fadeOut('slow', function(){
  	$('#curtainContainer').remove();
  	closeOverlay(callBack);
  });
}


//Reposition curtain
function repositionCurtain(always) {
	if(always===undefined || typeof always!='boolean')
		always=false;

	if($('#curtainContainer').length>0) {	
		var centerPos=getCenterPos($('#curtainContainer'));	
		if($('#curtainContainer').outerWidth()<$(window).width() || always)
			$('#curtainContainer').css({left:centerPos.left});
		if($('#curtainContainer').outerHeight()<$(window).height() || always)
			$('#curtainContainer').css({top:centerPos.top-20});
	}
}
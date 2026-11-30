/**************************************************************************************************
* Goldfish Overlay JavaScript (works only with jQuery)
* This javascript is created by Goldfish from Fishbeam Software: http://www.fishbeam.com
* All rights reserved. © 2015 Yves Pellot
**************************************************************************************************/

//Opens the overlay
function openOverlay(overlayClass, callBack) {
	$('body').append('<div id="overlay" class="'+overlayClass+'"></div>');
	repositionOverlay();
	$(window).resize(repositionOverlay);
	$(window).scroll(repositionOverlay);
	$('#overlay').fadeIn('slow', callBack);  
}


//Close overlay
function closeOverlay(callBack) {
	$('#overlay').fadeOut('slow', function(){
		$('#overlay').remove();
		if(jQuery.isFunction(callBack))
			callBack();
	});
}


//reposition overlay
function repositionOverlay() {
	$('#overlay').css({
		height:$(document).height(),
		width:$(document).width()
	});
}
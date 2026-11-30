/*************************************************************************************************** Goldfish Change Image Effects Script* This javascript is created by Goldfish from Fishbeam Software: http://www.fishbeam.com* All rights reserved. © 2016 Yves Pellot**************************************************************************************************///Connect events to pictures
$(document).ready(function(){
	connectChangeImageEvents();
});
function connectChangeImageEvents(){
	$('.changeImage').mouseover(changeImageMouseover);
	$('.changeImage').mouseout(changeImageStandard);
	$('.changeImage').mousedown(changeImageMouseDown);
	if(isMobile())
		$('.changeImage').mouseup(changeImageStandard);
	else
		$('.changeImage').mouseup(changeImageMouseover);
}function changeImageMouseover(){
	var imageBase;
	if($(this).is('a'))
		imageBase=$(this).find('img');
	else if($(this).is('img') || $(this).is('input'))
		imageBase=$(this);
	else
		imageBase=$('#'+getParamFromElement($(this), 'image'));
	if(!$(this).attr('data-src'))
		$(this).attr('data-src', $(imageBase).attr('src'));
	$(imageBase).attr('src', $(this).attr('data-mouseoversrc'));
}


function changeImageMouseDown(){
	var imageBase;
	if($(this).is('a'))
		imageBase=$(this).find('img');
	else if($(this).is('img'))
		imageBase=$(this);
	else
		imageBase=$('#'+getParamFromElement($(this), 'image'));
	if(!$(this).attr('data-src'))
		$(this).attr('data-src', $(imageBase).attr('src'));
	$(imageBase).attr('src', $(this).attr('data-mousedownsrc'));
}


function changeImageStandard(){
	var imageBase;
	if($(this).is('a'))
		imageBase=$(this).find('img');
	else if($(this).is('img'))
		imageBase=$(this);
	else
		imageBase=$('#'+getParamFromElement($(this), 'image'));
	$(imageBase).attr('src', $(this).attr('data-src'));
}
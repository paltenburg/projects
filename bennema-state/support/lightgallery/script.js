/**************************************************************************************************
* Goldfish JavaScript Picture Gallery (works only with jQuery)
* This javascript is created by Goldfish from Fishbeam Software: http://www.fishbeam.com
* All rights reserved. © 2015 Yves Pellot
**************************************************************************************************/

if(typeof pictureLink==='undefined')
	var pictureLink=new Array();
if(typeof diashowTimer==='undefined')
	var diashowTimer=new Array();
if(typeof navigationLock==='undefined')
	var navigationLock=new Array();

//Load all images in an array
$(document).ready(function(){
	$('.lightGallery').click(openGalleryLightBox);
	$('.lightGallery').each(function(){
		if(typeof pictureLink[getParamFromElement($(this), 'galleryId')]==='undefined')
			pictureLink[getParamFromElement($(this), 'galleryId')]=new Array();
		pictureLink[getParamFromElement($(this), 'galleryId')].push($(this)); 
	});
	if(!isMobile())
		$(document).mousemove(showNavigationLightBox);
});


//Starts the gallery
function openGalleryLightBox(e) {
	var iLink=$(this);
	var galleryId=getParamFromElement($(iLink), 'galleryId');
	navigationLock[galleryId]=true;
	//Prepare and open curtain
	var galleryCode='<div id="imageContainer" class="galleryId_'+getParamFromElement(iLink, 'galleryId')+'"><div id="navigation">';
	if(pictureLink[galleryId].length>1)
		galleryCode+='<img src="'+pathToSupport+'lightGallery/navigationPrev.svg" id="navigationPrev"><img src="'+pathToSupport+'lightGallery/navigationStop.svg" id="navigationStop"><img src="'+pathToSupport+'lightGallery/navigationNext.svg" id="navigationNext">';
	else
		galleryCode+='<img src="'+pathToSupport+'lightGallery/navigationStopSingle.svg" id="navigationStop">';
	galleryCode+='</div><img id="image"></div><p id="comment" class="'+getParamFromElement(iLink, 'commentClass')+'"></p>'
	openCurtain(galleryCode, getParamFromElement(iLink, 'overlayClass'), function(){
		//Navigation functions
		if(!isMobile()) {
			$('#navigationPrev').hover(function(){
		    	$('#navigationPrev').attr('src', pathToSupport+'lightGallery/navigationPrevHover.svg');
			}, function(){
				$('#navigationPrev').attr('src', pathToSupport+'lightGallery/navigationPrev.svg');  	
			});
		  	$('#navigationStop').hover(function(){
		  		if($('#navigationStop').attr('src')==pathToSupport+'lightGallery/navigationStopSingle.svg')
		    		$('#navigationStop').attr('src', pathToSupport+'lightGallery/navigationStopSingleHover.svg');
		    	else
		    		$('#navigationStop').attr('src', pathToSupport+'lightGallery/navigationStopHover.svg');
		  	}, function(){
		  		if($('#navigationStop').attr('src')==pathToSupport+'lightGallery/navigationStopSingleHover.svg')
		    		$('#navigationStop').attr('src', pathToSupport+'lightGallery/navigationStopSingle.svg');
		    	else
		    		$('#navigationStop').attr('src', pathToSupport+'lightGallery/navigationStop.svg');
		  	});
		  	$('#navigationNext').hover(function(){
		    	$('#navigationNext').attr('src', pathToSupport+'lightGallery/navigationNextHover.svg');
		  	}, function(){
		    	$('#navigationNext').attr('src', pathToSupport+'lightGallery/navigationNext.svg');  	
		  	});
		}
	  	else
	  		$('#image').click(showNavigationLightBox);
	  	$('#navigationPrev').click(previousImageLightBox);
	  	$('#navigationStop').click(closeGalleryLightBox);
	  	$('#navigationNext').click(nextImageLightBox);
		$('#overlay').click(closeGalleryLightBox);
		//Load image
		loadImageLightBox(iLink);
	});
	//Stop follow link
	e.preventDefault();
}


//Loads an image and displays it
function loadImageLightBox(iLink) {
	var galleryId=getParamFromElement($('#imageContainer'), 'galleryId');
	showSpinner(function(){
		//Craete image object to load to cache
		var imageLoader=new Image();
		imageLoader.onload=function(){
			//Hide spinner, hide previous image, display current image, reposition navigation and diaplay comment
			hideSpinner(function(){
				$('#curtainContainer').fadeOut('slow', function(){
		      		$('#image').attr('src', imageLoader.src);
		      		$('#image').css({
						width:getParamFromElement(iLink, 'displayWidth'),
						height:getParamFromElement(iLink, 'displayHeight')
					});
					
					$('#navigation').css({
						top: Math.max(75+Math.min(70, $('#image').outerHeight()+10), $('#image').outerHeight())-60-15
					});
					if(iLink.hasClass('showDescription')) {
						$('#comment').text($(iLink).find('img').attr('alt'));
					}
					repositionCurtain(true);
					$('#curtainContainer').fadeIn('slow', function(){
						navigationLock[galleryId]=false;
						if(pictureLink[galleryId].length>1 && getParamFromElement(iLink, 'diaShowSpeed')>0)
							diashowTimer[galleryId]=window.setTimeout(nextImageLightBox, getParamFromElement(iLink, 'diaShowSpeed')*1000); //Set diashow timer if diashow is enabled 	
					});
				});
			});
		};
		//loade image to cache
		imageLoader.src=$(iLink).attr('href');
	});
}


//Next image 
function nextImageLightBox() {
	var galleryId=getParamFromElement($('#imageContainer'), 'galleryId');
	navigationLock[galleryId]=true;
	window.clearTimeout(diashowTimer[galleryId]);
	//Find position
	var i;
	for(i=0; i<pictureLink[galleryId].length; i++) {
		if($(pictureLink[galleryId][i]).attr('href').substr($(pictureLink[galleryId][i]).attr('href').lastIndexOf('/'))==$('#image').attr('src').substr($('#image').attr('src').lastIndexOf('/'))) {
			break;
		}
	}
	//Load next image
	if(i<pictureLink[galleryId].length-1)
  		loadImageLightBox(pictureLink[galleryId][i+1]);
  	else
  		loadImageLightBox(pictureLink[galleryId][0]);
}


//Previous image 
function previousImageLightBox() {
	var galleryId=getParamFromElement($('#imageContainer'), 'galleryId');
	navigationLock[galleryId]=true;
	window.clearTimeout(diashowTimer[galleryId]);
	//Find position
	var i;
	for(i=0; i<pictureLink[galleryId].length; i++) {
		if($(pictureLink[galleryId][i]).attr('href').substr($(pictureLink[galleryId][i]).attr('href').lastIndexOf('/'))==$('#image').attr('src').substr($('#image').attr('src').lastIndexOf('/'))) {
			break;
		}
	}
	//Load previous image
	if(i>0)
  		loadImageLightBox(pictureLink[galleryId][i-1]);
  	else
  		loadImageLightBox(pictureLink[galleryId][pictureLink[galleryId].length-1]);
}


//Close gallery
function closeGalleryLightBox() {
	var galleryId=getParamFromElement($('#imageContainer'), 'galleryId');
	navigationLock[galleryId]=true;
	window.clearTimeout(diashowTimer[galleryId]);
	closeCurtain();
}


//Show and hide navigation by mouse move
if(typeof showNavigationTimer==='undefined')
	var showNavigationTimer=new Array();
function showNavigationLightBox() {
	if($('#navigation').length>0) {
		var galleryId=getParamFromElement($('#imageContainer'), 'galleryId');
		if(!isMobile()) {
			if(!navigationLock[galleryId]) {
				window.clearTimeout(showNavigationTimer[galleryId]);
				showNavigationTimer[galleryId]=window.setTimeout(function(){
					$('#navigation').fadeOut('slow');
					window.clearTimeout(showNavigationTimer[galleryId]);
				}, 1000);
				$('#navigation').fadeIn('slow');
			}
		}
		else {
			if($('#navigation').is(':visible'))
				$('#navigation').fadeOut('slow');
			else
				$('#navigation').fadeIn('slow');
		}
	}
}

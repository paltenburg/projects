/**************************************************************************************************
* Goldfish Dropdown Menu JavaScript (works only with jQuery)
* This javascript is created by Goldfish from Fishbeam Software: http://www.fishbeam.com
* All rights reserved. © 2015 Yves Pellot
**************************************************************************************************/var out;var openMenu=new Array();
$(document).ready(function(){
	$('.pulldownMenu').mouseover(showMenu);
	$('.pulldownMenu').mouseout(leaveMenu);
});
//Opens the menu after mouseoverfunction showMenu(){
	var menuId=$(this).parent().attr('id');	//Look if the menu is already open	var found=false;	for(var i=1; i<=openMenu.length; i++){
		if(openMenu[i]==menuId+"_1"){			found=true;			break;		}	}	//Only if it is not open close other menus, add to array and open it	if(!found){		for(var i=openMenu.length-1; i>=0; i--){			if(countFields(openMenu[i])>countFields(menuId))
				$('#'+openMenu.pop()).hide();		}		for(var i=1; i<=1000; i++){			if(document.getElementById(menuId+"_"+i)){				openMenu.push(menuId+"_"+i);
				$('#'+menuId+"_"+i).show();			}			else				break;			}		}	//Stop closing all menus	window.clearTimeout(out);}//Call menu close only if mouse is not on another menu itemfunction leaveMenu(){	out=window.setTimeout("hideMenu()",500);}


//Close all open menusfunction hideMenu(){	for(var i=openMenu.length-1; i>=0; i--)
		$('#'+openMenu.pop()).hide();}//Counts how often the seperator '_' occuresfunction countFields(text){	var i=0;	var count=0;	do{		i=text.indexOf('_', i+1);		if(i!=-1)			count++;	} while (i!=-1);	return count;}
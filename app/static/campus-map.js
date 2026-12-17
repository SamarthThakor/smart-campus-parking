/* Self-hosted OSM geometry: no tile service, location tracking or paid API. */
let campusMapStarted=false, campusGeometry=null, campusSvg=null, campusMarkers=null;
let campusLots=[], campusSelected=null, campusBusy=false, campusTimer=null, campusZoom=1, campusOffline=false;
let campusRecommended=null, mapCenterX=500, mapCenterY=425, mapDrag=null, suppressMapClick=false;
const MAP_WIDTH=1000, MAP_HEIGHT=850;
function svgElement(tag,attrs={}) {
  const node=document.createElementNS("http://www.w3.org/2000/svg",tag);
  for(const [key,value] of Object.entries(attrs)) node.setAttribute(key,String(value));
  return node;
}
function mapView(){
  const w=MAP_WIDTH/campusZoom,h=MAP_HEIGHT/campusZoom;
  mapCenterX=Math.max(w/2,Math.min(MAP_WIDTH-w/2,mapCenterX));
  mapCenterY=Math.max(h/2,Math.min(MAP_HEIGHT-h/2,mapCenterY));
  campusSvg?.setAttribute("viewBox",`${mapCenterX-w/2} ${mapCenterY-h/2} ${w} ${h}`);
  $("campus-map").classList.toggle("map-zoomed",campusZoom>1);
  $("campus-map").classList.toggle("map-label-detail",campusZoom>=1.75);
  $("map-zoom-out").disabled=campusZoom===1;
  $("map-zoom-in").disabled=campusZoom===2.5;
  $("map-reset").disabled=campusZoom===1;
}
function panMap(dx,dy){
  const scale=campusSvg?.getScreenCTM();
  if(!scale?.a||!scale.d)return false;
  const beforeX=mapCenterX,beforeY=mapCenterY;
  mapCenterX+=dx/scale.a;
  mapCenterY+=dy/scale.d;
  mapView();
  return beforeX!==mapCenterX||beforeY!==mapCenterY;
}
function enableMapPanning(){
  const viewport=$("campus-map");
  viewport.addEventListener("pointerdown",event=>{
    if(mapDrag||campusZoom===1||event.button!==0)return;
    suppressMapClick=false;
    mapDrag={id:event.pointerId,x:event.clientX,y:event.clientY,moved:false};
  });
  viewport.addEventListener("pointermove",event=>{
    if(mapDrag?.id!==event.pointerId)return;
    const dx=event.clientX-mapDrag.x,dy=event.clientY-mapDrag.y;
    if(!mapDrag.moved&&Math.hypot(dx,dy)<5)return;
    if(!mapDrag.moved){
      viewport.setPointerCapture(event.pointerId);
      mapDrag.moved=true;
    }
    panMap(-dx,-dy);
    mapDrag.x=event.clientX;
    mapDrag.y=event.clientY;
  });
  function endDrag(event){
    if(mapDrag?.id!==event.pointerId)return;
    suppressMapClick=mapDrag.moved;
    mapDrag=null;
  }
  viewport.addEventListener("pointerup",endDrag);
  viewport.addEventListener("pointercancel",endDrag);
  viewport.addEventListener("pointerleave",event=>{if(!mapDrag?.moved)endDrag(event);});
  viewport.addEventListener("click",event=>{
    if(suppressMapClick&&event.detail>0){
      suppressMapClick=false;
      event.stopPropagation();
    }
  },true);
  viewport.addEventListener("wheel",event=>{
    if(campusZoom===1||event.ctrlKey||event.metaKey)return;
    const scale=event.deltaMode===1?16:event.deltaMode===2?viewport.clientHeight:1;
    if(panMap(event.deltaX*scale,event.deltaY*scale))event.preventDefault();
  },{passive:false});
  viewport.addEventListener("keydown",event=>{
    if(event.target!==viewport||campusZoom===1)return;
    const offsets={ArrowLeft:[-50,0],ArrowRight:[50,0],ArrowUp:[0,-50],ArrowDown:[0,50]};
    if(offsets[event.key]&&panMap(...offsets[event.key]))event.preventDefault();
  });
}
const overviewBuildings = new Map([
  ["B. Davis Schwartz Library","Schwartz Library"],
  ["Humanities Hall","Humanities Hall"],
  ["Hillwood Commons","Hillwood Commons"],
  ["Kumble Hall","Kumble Hall"],
  ["Arts/Performance Building","Arts/Performance"],
  ["Pell Hall (Life Sciences)","Pell Hall"],
  ["Hoxie Hall","Hoxie Hall"],
  ["Interfaith Center","Interfaith Center"],
  ["Tilles Center for the Performing Arts","Tilles Center"],
  ["Pratt Recreational Center","Pratt Recreation Center"],
]);
function mapLabel(name,x,y,style=""){
  const label=svgElement("text",{x,y,class:"map-label "+style,"text-anchor":"middle"});
  label.textContent=name;
  return label;
}
function drawCampus(destinations){
  campusSvg=svgElement("svg",{viewBox:"0 0 1000 850",role:"img","aria-label":"LIU Post campus streets, buildings and parking lots"});
  const [west,south,east,north]=campusGeometry.bounds;
  const places=destinations.map(({name,latitude,longitude})=>({
    name,x:(longitude-west)/(east-west)*MAP_WIDTH,y:(north-latitude)/(north-south)*MAP_HEIGHT,
  }));
  for(const kind of ["green","parking","road","building"]){
    for(const f of campusGeometry.features.filter(f=>f.kind===kind)){
      const shape=svgElement(kind==="road"?"polyline":"polygon",{points:f.points.map(p=>p.join(",")).join(" "),class:"map-"+kind});
      if(f.name){
        let name=f.name;
        if(kind==="building"){
          const footprint=f.points.length>1?f.points.slice(0,-1):f.points;
          const x=footprint.reduce((sum,point)=>sum+point[0],0)/footprint.length;
          const y=footprint.reduce((sum,point)=>sum+point[1],0)/footprint.length;
          const destination=places.find(place=>Math.hypot(place.x-x,place.y-y)<1);
          if(destination)name=destination.name;
          else places.push({name,x,y});
        }
        const title=svgElement("title");title.textContent=name;shape.append(title);
      }
      campusSvg.append(shape);
    }
  }
  campusSvg.append(mapLabel("LIU POST",500,60),mapLabel("N ↑",945,60));
  for(const {name,x,y} of places){
    const primary=overviewBuildings.get(name);
    const labelX=Math.min(925,Math.max(75,x));
    const labelY=primary==="Schwartz Library"?y-12:Math.min(y+6,828);
    campusSvg.append(mapLabel(primary??name,labelX,labelY,
      primary?"map-building-label":"map-building-label map-extra-label"));
  }
  const names=[...new Set(places.map(place=>place.name))].sort((a,b)=>a.localeCompare(b));
  $("map-buildings").replaceChildren(...names.map(name=>element("li",name)));
  $("map-building-directory").hidden=names.length===0;
  campusMarkers=svgElement("g");campusSvg.append(campusMarkers);
  $("campus-map").replaceChildren(campusSvg);mapView();
}
function lotDescription(lot, stale=lot.report_stale){
  const state=lot.status==="closed"?"closed":stale?"open":lot.available_spaces===0?"full":lot.available_spaces+" reported spaces";
  return `${lot.name}: ${state} (${lot.capacity} capacity)`;
}
function mapReportTime(lot){
  return lot.has_report===false ? "No count reported yet" : "Count reported "+dateTime(lot.updated_at);
}
function updateMapDirections(){
  const id=campusSelected??campusRecommended;
  const lot=campusLots.find(item=>item.lot_id===id);
  const location=campusGeometry?.lots[String(id)];
  const link=$("map-directions");
  const url=new URL("https://www.google.com/maps/dir/");
  url.search=new URLSearchParams({
    api:"1",
    destination:lot&&location ? `${location.latitude},${location.longitude}` : "LIU Post, Brookville, NY",
    travelmode:"driving",
  }).toString();
  link.href=url.href;
  link.textContent=lot&&location ? "Directions to "+lot.name : "Directions to LIU Post";
}
function setRecommendedMapLot(id){
  campusRecommended=id;
  updateMapDirections();
}
function selectMapLot(id){
  campusSelected=id;
  const lot=campusLots.find(l=>l.lot_id===id);if(!lot)return;
  const location=campusGeometry?.lots[String(id)];
  $("map-details").replaceChildren(element("h3",lot.name),
    element("p",lotDescription(lot,campusOffline||lot.report_stale)+". Accepted permits: "+lot.accepted_permits.join(", ")+"."),
    element("p",mapReportTime(lot)+". "+(lot.report_stale&&lot.has_report!==false?"This count is outdated and excluded from recommendations. ":"")+(location?location.landmark+". Approximate mapped position.":"No mapped position available.")));
  updateMapDirections();
}
function drawMapLots(stale=false){
  campusOffline=stale;
  campusMarkers?.replaceChildren();
  const list=$("map-lot-list");
  // Update existing buttons so the 15-second refresh does not steal keyboard focus.
  for(const lot of campusLots){
    const showCount=!stale&&!lot.report_stale;
    const summary=lotDescription(lot,!showCount)+" · "+mapReportTime(lot);
    let button=document.getElementById("map-lot-"+lot.lot_id);
    if(!button){button=element("button","");button.id="map-lot-"+lot.lot_id;button.type="button";button.onclick=()=>selectMapLot(lot.lot_id);list.append(button);}
    button.textContent=(stale?"Last known: ":"")+summary;
    const p=campusGeometry?.lots[String(lot.lot_id)];if(!p||!campusMarkers)continue;
    const group=svgElement("g",{class:"map-marker",role:"button",tabindex:"0","aria-label":summary, "data-lot-id":lot.lot_id});
    const color=lot.status==="closed"||(showCount&&lot.available_spaces===0)
      ?"map-unavailable":showCount?"map-available":"map-parking-pin";
    const circle=svgElement("circle",{cx:p.x,cy:p.y,r:23,class:color});
    const text=svgElement("text",{x:p.x,y:p.y+6,"text-anchor":"middle",class:"map-count"});
    text.textContent=lot.status==="closed"?"×":showCount?String(lot.available_spaces):"P";
    if(color==="map-parking-pin")text.classList.add("map-parking-letter");
    const name=mapLabel(lot.name,p.x,p.y+43,"map-lot-label");
    const title=svgElement("title");title.textContent=summary;
    group.append(circle,text,name,title);group.onclick=()=>selectMapLot(lot.lot_id);
    group.onkeydown=e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();selectMapLot(lot.lot_id);}};
    campusMarkers.append(group);
  }
  if(campusSelected!==null)selectMapLot(campusSelected);
  else updateMapDirections();
}
async function refreshCampusMap(){
  if(campusBusy||document.hidden||$("dashboard-home").hidden)return;
  campusBusy=true;$("map-refresh").disabled=true;
  try{
    if(!campusGeometry){
      try {
        const [geometry,destinations]=await Promise.all([request("/static/campus-map.json"),request("/api/buildings")]);
        campusGeometry=geometry;
        drawCampus(destinations);
      }
      catch(error){
        campusGeometry=null;
        $("campus-map").textContent="Map drawing unavailable. Parking availability remains available below.";
      }
    }
    const data=await request("/api/map/lots");campusLots=data.lots;drawMapLots();
    $("map-status").textContent="Connected · server checked "+dateTime(data.fetched_at)+". Each lot shows when its count was reported. Counts expire after 24 hours.";
  }catch(error){
    drawMapLots(true);
    $("map-status").textContent="Availability update failed. Check the last report times below. "+error.message;
    if(error.status===401){clearInterval(campusTimer);campusTimer=null;}
  }finally{campusBusy=false;$("map-refresh").disabled=false;}
}
function startCampusMap(){
  if(campusMapStarted)return;campusMapStarted=true;
  enableMapPanning();
  $("map-refresh").onclick=refreshCampusMap;
  $("map-zoom-in").onclick=()=>{campusZoom=Math.min(2.5,campusZoom+0.25);mapView();};
  $("map-zoom-out").onclick=()=>{campusZoom=Math.max(1,campusZoom-0.25);mapView();};
  $("map-reset").onclick=()=>{campusZoom=1;mapCenterX=MAP_WIDTH/2;mapCenterY=MAP_HEIGHT/2;suppressMapClick=false;mapView();};
  document.addEventListener("visibilitychange",()=>{if(!document.hidden)refreshCampusMap();});
  refreshCampusMap();campusTimer=setInterval(refreshCampusMap,15000);
}

/* All geometry stays in metres. Only drawing and pointer events use SVG pixels. */
export default function ({parentElement: root, data, setTriggerValue}) {
  const $ = id => root.querySelector("#" + id);
  const {size: L, n, revision, background} = data;
  const dx = L / n, S = 500 / L, radius = 500 / n;
  const X = p => 63 + p[0] * S, Y = p => 518 - p[1] * S;
  const fmt = x => (+x.toFixed(2)).toString();
  const dist = (a,b) => Math.hypot(a[0]-b[0], a[1]-b[1]);
  const length = path => path.slice(1).reduce((s,p,i)=>s + dist(path[i], p), 0);
  const clip = z => Math.min(L,Math.max(0,z));
  const clone = obj => JSON.parse(JSON.stringify(obj));
  const geometry = () => clone({wells:data.wells, river:data.river, lines:data.lines, percents:data.percents});
  // Match Config.index exactly, including its east/north assignment on cell faces.
  const asCell = ([x,y]) => [Math.min(n-1,Math.floor(x/L*n+1e-10)),
                           Math.max(0,n-1-Math.floor(y/L*n+1e-10))];
  const centre = ([j,i]) => [(j+.5)*dx,L-(i+.5)*dx];
  const readout = p => fmt(p[0]) + ", " + fmt(p[1]) + " m";
  const activeRiver = data.river != null, count = data.wells.length;
  const defaultTool = activeRiver && (data.mode==="river" || !count) ? "river" : "point";
  const fresh = () => ({revision, draft:geometry(), history:[], tool:defaultTool, active:data.selected,
    started:{line:false, river:false}, grid:false, cursor:null, selected:null, sliding:false});
  // A Streamlit rerun caused by an unrelated control must not clear the draft.
  if (!root._pumping || root._pumping.revision !== revision) root._pumping=fresh();
  const state = root._pumping;
  let d = state.draft;
  const line = () => d.lines[state.active] || [];
  const pathFor = tool => tool==="river" ? (d.river||[]) : line();
  const activeName = () => "W"+(state.active+1);
  const positionOnLine = () => {
    if(line().length>=2) d.wells[state.active]=along(line(),d.percents[state.active]);
  };
  const save = () => {
    state.history.push({draft:clone(d), started:clone(state.started), active:state.active, tool:state.tool});
    if (state.history.length > 200) state.history.shift();
  };
  function along(line, percent) {
    let remaining = length(line) * percent / 100;
    for (let i=1; i<line.length; i++) {
      const a=line[i-1], b=line[i], ds=dist(a,b);
      if (ds>0 && remaining <= ds)
        return a.map((v,j)=>clip(v + (b[j]-v)*remaining/ds));
      remaining -= ds;
    }
    return line.at(-1);
  }
  function inWellCell(p,q,j,i) {
    // Clip to the well cell. Point contact alone adds no river conductance.
    const lo = [j*dx, L-(i+1)*dx], hi = [(j+1)*dx, L-i*dx];
    let a=0, b=1;
    for(let k=0;k<2;k++){
      const delta=q[k]-p[k];
      if (!delta) {
        if(p[k]<lo[k] || p[k]>hi[k]) return false;
      } else {
        const f=(lo[k]-p[k])/delta, g=(hi[k]-p[k])/delta;
        a=Math.max(a,Math.min(f,g)); b=Math.min(b,Math.max(f,g));
      }
    }
    if (b-a <= 1e-12) return false;
    const [col,row]=asCell(p.map((v,k)=>v+(q[k]-v)*(a+b)/2));
    return col===j && row===i;
  }
  function problems(){
    if (activeRiver && d.river.length<2)
      return d.river.length ? "Add a second river vertex or undo the first." : "Draw at least two river vertices.";
    if (activeRiver && d.river.some(([x])=> x<dx || x>=L-dx))
      return "Move the river outside the left and right specified-head columns.";
    for (const path of [...d.lines,d.river || []]) {
      if (path.some((p,i)=> i && dist(p,path[i-1]) <= 1e-8))
        return "Move coincident vertices apart or undo.";
    }
    const occupied = new Map();
    for(let k=0;k<count;k++){
      const tag="W"+(k+1), [j,i]=asCell(d.wells[k]), id=i*n+j;
      if(d.lines[k].length===1) return "Add a second siting vertex for "+tag+" or undo the first.";
      if(Math.min(i,j,n-1-i,n-1-j)<2)
        return "Keep at least two cells between "+tag+" and every edge.";
      if(occupied.has(id)) return occupied.get(id)+" and "+tag+" must occupy different cells.";
      occupied.set(id,tag);
      if(activeRiver && d.river.some((p,m)=> m && inWellCell(d.river[m-1],p,j,i)))
        return "Move the river or "+tag+" so they occupy different cells.";
    }
    return "";
  }

  const element = (parent,tag,attrs,text) => {
    const node=document.createElementNS("http://www.w3.org/2000/svg",tag);
    for(const [k,v] of Object.entries(attrs)) node.setAttribute(k,v);
    if(text!=null) node.textContent=text;
    parent.append(node);
    return node;
  };
  const axes=$("axes");
  axes.replaceChildren();
  const label=(x,y,text,attrs={})=>element(axes,"text",{x,y,"font-size":15,
    "text-anchor":"middle",fill:"#35516d",...attrs},text);
  for(let i=0;i<=4;i++) {
    const x=63+125*i,y=518-125*i,t=fmt(L*i/4);
    label(x,541,t); label(53,y+5,t,{"text-anchor":"end"});
    element(axes,"path",{d:"M"+x+" 518v5 M63 "+y+"h-5",stroke:"#395673"});
  }
  label(313,570,"x (m)");label(12,268,"y (m)",{transform:"rotate(-90 12 268)"});
  $("scale").hidden=!background;
  if (background) {
    $("field").setAttribute("href","data:image/png;base64,"+background.png);
    $("low").textContent=background.low; $("high").textContent=background.high;
  } else $("field").removeAttribute("href");
  $("river").hidden=$("riverLegend").hidden=!activeRiver;
  $("grid").checked=state.grid;
  $("point").disabled=$("line").disabled=!count;
  $("wellLegend").hidden=$("wellPicker").hidden=!count;
  $("otherLegend").hidden=count<2;
  $("wellPicker").replaceChildren();
  const pickers=data.wells.map((_,k)=>{
    const button=document.createElement("button");
    button.id="well"+(k+1);button.textContent="W"+(k+1);
    button.onclick=()=>{
      state.active=k;state.tool="point";state.selected=null;state.started.line=false;
      draw();
    };
    $("wellPicker").append(button);
    return button;
  });
  function drawWells(add){
    // Give each number a clear label even when several wells are close.
    const positions=d.wells.map(p=>[X(p),Y(p)]);
    const occupied=[];
    const order=positions.map((_,k)=>k).sort((a,b)=>(a===state.active?0:1)-(b===state.active?0:1));
    for (const k of order){
      const [x,y]=positions[k], selected=k===state.active;
      let best=Infinity, tx,ty;
      for(const r of [22,43,65]) for(const [a,b] of [[1,-.65],[-1,-.65],[1,.65],[-1,.65],[0,-1],[0,1]]){
        const left=Math.max(80,Math.min(546,x+a*r)),top=Math.max(30,Math.min(506,y+b*r));
        let cost=Math.hypot(left-x,top-y);
        if(positions.some(([px,py])=>Math.abs(left-px)<23 && Math.abs(top-py)<17)) cost+=200;
        if(occupied.some(([px,py])=>Math.abs(left-px)<33 && Math.abs(top-py)<18)) cost+=400;
        if(cost<best){best=cost;tx=left;ty=top}
      }
      occupied.push([tx,ty]);
      if(Math.hypot(x-tx,y-ty)>32) add("line",{x1:x,y1:y,x2:tx,y2:ty,stroke:"#4d627b"});
      add("text",{x:tx,y:ty+5,"text-anchor":"middle","font-size":15,"font-weight":700,
          "paint-order":"stroke",stroke:"white","stroke-width":4,fill:selected?"#703e10":"#243858"}).textContent="W"+(k+1);
    }
    for (const k of order.reverse()){
      const [x,y]=positions[k], selected=k===state.active;
      if(selected){
        const [j,i]=asCell(d.wells[k]);
        add("rect",{x:63+radius*j,y:18+radius*i,width:radius,height:radius,
          fill:"#f8a327","fill-opacity":.28,stroke:"#884417","stroke-width":1.2});
      }
      add("circle",{cx:x,cy:y,r:selected?9:7,fill:"white"});
      add("circle",{cx:x,cy:y,r:selected?7:5,fill:selected?"#f39d28":"#324e74",
        stroke:selected?"#674018":"#1d3858","stroke-width":selected?2:1});
    }
  }
  const tools=["point","line","river","move"];
  function draw(){
    const g=$("features");
    g.replaceChildren();
    const add=(tag,attrs)=>element(g,tag,attrs);
    pickers.forEach((b,k)=>b.setAttribute("aria-pressed",k===state.active));
    for(const x of [63,563-radius])
      add("rect",{x,y:18,width:radius,height:500,fill:"#5177a4"});
    if(state.grid) {
      let path="";
      for(let k=1;k<n;k++) path+="M"+(63+k*radius)+" 18v500 M63 "+(18+k*radius)+"h500 ";
      add("path",{d:path,stroke:"#466077","stroke-opacity":.33,"stroke-width":n>160 ? .35 : .6});
    }
    for (const k of ["river","line"]) {
      const points=pathFor(k), river=k==="river", color=river?"#0578b4":"#82426b";
      if(!points.length) continue;
      const coords=points.map(p=>X(p)+","+Y(p)).join(" ");
      if (river) add("polyline",{points:coords,fill:"none",stroke:"white","stroke-width":6});
      add("polyline",{points:coords,fill:"none",stroke:color,
        "stroke-width":river?3.5:2.5,"stroke-dasharray":river?"none":"8 5","stroke-linejoin":"round"});
      points.forEach((p,index)=>{
        const picked=state.selected?.k===k && state.selected.index===index;
        add("circle",{cx:X(p),cy:Y(p),r:picked?7:4,fill:picked?"#ffc14b":"white",stroke:color,"stroke-width":2});
      });
    }
    drawWells(add);
    if (state.cursor && $("domain").matches(":focus-visible")) {
      add("circle",{cx:X(state.cursor),cy:Y(state.cursor),r:10,fill:"none",stroke:"#24364b","stroke-dasharray":"3 2"});
    }
    $("wellCoord").hidden=$("cell").hidden=!count;
    if(count){
      const p=d.wells[state.active];
      $("wellCoord").textContent=activeName()+" · "+readout(p);
      $("cell").textContent="Cell centre · "+readout(centre(asCell(p)));
    }
    $("riverLength").textContent=activeRiver?"River · "+fmt(length(d.river))+" m":"";
    $("siteLegend").hidden=!line().length;
    $("distance").hidden=line().length<2;
    const percent=d.percents[state.active]??50;
    $("percent").value=percent;
    $("measure").textContent=fmt(percent)+"% · "+fmt(length(line())*percent/100)+" m from start";
    const tool=state.tool;
    for(const t of tools) $(t).setAttribute("aria-pressed",t===tool);
    $("move").disabled=!line().length && !d.river?.length;
    const instructions={
      point:"Click to place "+activeName()+"."+(line().length?" This removes its siting line.":""),
      line:(state.started.line?"Click to add vertices. ":"Click to start a siting line for "+activeName()+". ")+
        "Set the position by distance from the first vertex. Only the well enters the model.",
      river:(state.started.river?"Click to add vertices. ":d.river?.length?"Click to replace the river. ":"Click to start the river. ")+
        "Clicks near the upper and lower boundaries snap to the edge.",
      move:state.selected?"Click the new position of the highlighted vertex.":"Click a visible vertex, then its new location."
    };
    $("hint").textContent=instructions[tool];
    $("undo").disabled=!state.history.length;
    const error=problems(), dirty=JSON.stringify(d)!==JSON.stringify(geometry());
    $("message").textContent=error || (dirty?"Draft changes are ready to apply.":"Map matches the model inputs.");
    $("message").className=error?"error":"";
    $("apply").disabled=!!error || !dirty;
    $("reset").disabled=!dirty && !state.history.length && !state.selected;
  }
  for(const tool of tools) $(tool).onclick=()=>{
    if(state.tool!==tool){
      state.tool=tool; state.selected=null;
      if(tool==="line" || tool==="river") state.started[tool]=pathFor(tool).length===1;
      draw();
    }
  };
  $("grid").onchange=e=>{state.grid=e.target.checked;draw()};
  $("reset").onclick=()=>{
    Object.assign(state,fresh(),{grid:state.grid}); d=state.draft; draw();
  };
  $("undo").onclick=()=>{
    const old=state.history.pop(); if(!old) return;
    Object.assign(state,old,{selected:null,sliding:false}); d=state.draft;
    draw();
  };
  $("percent").oninput=e=>{
    if(!state.sliding) save();
    state.sliding=true;d.percents[state.active]=+e.target.value;
    positionOnLine();draw();
  };
  $("percent").onchange=()=>{state.sliding=false};
  $("apply").onclick=()=>{
    if(problems() || $("apply").disabled) return;
    $("apply").disabled=true;
    setTriggerValue("apply",{...clone(d),revision});
  };

  function locate(e) {
    const r=$("domain").getBoundingClientRect();
    return [clip((e.clientX-r.left)*L/r.width),clip((r.bottom-e.clientY)*L/r.height)];
  }
  function snapRiver([x,y]) {
    const tolerance=L*.022;
    return [x,y<tolerance?0:y>L-tolerance?L:y];
  }
  function mark(p) {
    const tool=state.tool;
    if(tool==="move"){
      if(!state.selected) {
        let best=L*.04;
        for(const k of ["river","line"]) pathFor(k).forEach((q,index)=>{
          const distance=dist(p,q);
          if(distance<best){best=distance; state.selected={k,index}}
        });
      }else{
        save();
        const {k,index}=state.selected;
        pathFor(k)[index]=k==="river"?snapRiver(p):p;
        if(k==="line") positionOnLine();
        state.selected=null;
      }
    }else if(tool==="point"){
      save(); d.wells[state.active]=p; d.lines[state.active]=[]; state.started.line=false;
    }else{
      const path=state.started[tool]?pathFor(tool):[], q=tool==="river"?snapRiver(p):p;
      if(path.length>=200){
        $("message").textContent="A line can contain up to 200 vertices.";return;
      }
      if(path.length && dist(q,path.at(-1))<=1e-8) return;
      save();
      if(tool==="river") d.river=path.concat([q]);
      else {d.lines[state.active]=path.concat([q]); positionOnLine()}
      state.started[tool]=true;
    }
    draw();
  }
  const domain=$("domain");
  const cursor=p=>{state.cursor=p;$("cursor").textContent="Cursor · "+readout(p)};
  domain.onpointermove=e=>cursor(locate(e));
  domain.onclick=e=>{ const p=locate(e);cursor(p);mark(p) };
  domain.onkeydown=e=>{
    const moves={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,1],ArrowDown:[0,-1]};
    if(e.key in moves) {
      const c=centre(asCell(state.cursor||d.wells[state.active]||[L/2,L/2]));
      cursor(c.map((z,k)=>Math.max(dx/2,Math.min(L-dx/2,z+moves[e.key][k]*dx))));
      draw();
    }else if(e.key==="Enter") mark(state.cursor||d.wells[state.active]||[L/2,L/2]);
    else if(e.key==="Escape") $("undo").click();
    else return;
    e.preventDefault();
  };
  draw();
}

"use strict";
const el=id=>document.getElementById(id), cn=document.documentElement.lang==="zh-CN";
const t=(en,zh)=>cn?zh:en, sample=el("csv").value, intro=el("sub").textContent, title=el("title").textContent;
const names=[...document.querySelectorAll("[data-m]")], unit=t("percentage points","个百分点");
const pp=x=>(x>=.0005?"+":"")+x.toFixed(3);
const sum=xs=>xs.reduce((a,b)=>a+b,0);
let current, mode=0, sensitivity=false, figures, table;
function analyze(csv){
  const lines=csv.trim().split(/\r?\n/), groups=new Map(), strata=new Set();
  const invalid=()=>{throw Error(t("Check labels, counts and complete, unique group–stratum pairs.","请检查组名、整数计数以及每个组和层的组合是否完整且唯一。"))};
  if(lines.shift().trim()!=="group,stratum,events,total"||lines.length>20)invalid();
  for(const line of lines){
    const cells=line.split(",").map(s=>s.trim()), [g,s,e,n]=cells;
    if(cells.length!==4||![g,s].every(x=>/^[\p{L}\p{N} ._-]{1,14}$/u.test(x))||
      ![e,n].every(x=>/^\d{1,12}$/.test(x))||+e>+n||!+n)invalid();
    if(!groups.has(g))groups.set(g,new Map());
    if(groups.get(g).has(s))invalid();
    groups.get(g).set(s,{e:+e,n:+n});
    strata.add(s);
  }
  if(groups.size!==2||strata.size<2||[...groups.values()].some(x=>x.size!==strata.size))invalid();
  const [a,b]=groups.values(), rate=m=>sum([...m.values()].map(x=>x.e))/sum([...m.values()].map(x=>x.n));
  const rows=[...strata].map(s=>{
    const x=a.get(s),y=b.get(s);
    return {s,x,y,n:x.n+y.n,d:100*(x.e/x.n-y.e/y.n)};
  });
  const avg=(rs,f)=>sum(rs.map(r=>r.d*f(r)))/sum(rs.map(f));
  const values=[100*(rate(a)-rate(b)),avg(rows,r=>r.n),avg(rows,()=>1),avg(rows,r=>r.x.n),avg(rows,r=>r.y.n)];
  for(const r of rows)r.without=avg(rows.filter(x=>x!==r),x=>x.n);
  return {csv,rows,values,groups:[...groups.keys()],total:sum(rows.map(r=>r.n))};
}
function plot(data,highlight){
  const h=data.length*42+70, lo=Math.min(0,...data.map(r=>r[1])), hi=Math.max(0,...data.map(r=>r[1]));
  const x=v=>195+374*(v-lo)/(hi-lo||1);
  let out='<svg xmlns="http://www.w3.org/2000/svg" width="680" height="'+h+'" viewBox="0 0 680 '+h+'" font-family="Arial,sans-serif" font-size="16" fill="#183840" role="img"><title>'+esc(current.groups.join(" − "))+'</title><rect width="100%" height="100%" fill="white"/>';
  data.forEach(([name,v],i)=>{
    const y=i*42+31, c=v<0?"#ae4826":"#006861";
    if(i===highlight)out+='<rect x="0" width="680" height="40" y="'+(y-20)+'" fill="#e4efed"/>';
    out+='<text x="12" y="'+(y+6)+'">'+esc(name)+'</text><path stroke="'+c+'" stroke-width="4" d="M'+x(0)+' '+y+' H'+x(v)+'"/><circle fill="'+c+'" cx="'+x(v)+'" cy="'+y+'" r="6"/><text text-anchor="end" x="664" y="'+(y+6)+'" fill="'+c+'">'+pp(v)+'</text>';
  });
  return out+'<path stroke="#728684" d="M'+x(0)+' 8 V'+(h-51)+'"/><text text-anchor="middle" x="340" y="'+(h-17)+'">'+esc(current.groups.join(" − "))+'  /  '+unit+'</text></svg>';
}
function render(){
  const {groups:[a,b],values:v,rows,total}=current, est=v[mode], pair=a+" − "+b;
  const labels=[t("Crude","粗率"),t("Pooled","共同权重"),t("Equal","等权"),a,b];
  el("mix0").textContent=a+t(" mix"," 权重");el("mix1").textContent=b+t(" mix"," 权重");
  names.forEach((btn,i)=>btn.setAttribute("aria-pressed",mode===i));
  const biggest=rows.reduce((a,b)=>Math.abs(a.without-v[1])>=Math.abs(b.without-v[1])?a:b);
  const changed=v[0]*est<0&&Math.min(Math.abs(v[0]),Math.abs(est))>=.0005;
  el("headline").textContent=pp(est)+" "+unit;
  el("claim").textContent=t("For "+total+" observations, the difference ("+pair+") was "+pp(est)+" points under “"+names[mode].textContent+"”.","共 "+total+" 条观测，按「"+names[mode].textContent+"」计算，率差（"+pair+"）为 "+pp(est)+" 个百分点。");
  el("change").textContent=(changed?t("Sign reversed relative to crude rates. ","相对粗率，差异变号。"):t("Check the target mix. ","请核对目标总体。"))+t("The crude gap was "+pp(v[0])+" points. The pooled gap changes from "+pp(v[1])+" to "+pp(biggest.without)+" without "+biggest.s+".","粗率差为 "+pp(v[0])+"。去掉 "+biggest.s+" 后，共同权重下的差从 "+pp(v[1])+" 变为 "+pp(biggest.without)+" 个百分点。");
  el("change").classList.toggle("fail",changed);
  figures=[plot(v.map((y,i)=>[labels[i],y]),mode),plot(rows.map(r=>[t("Omit ","去掉 ")+r.s,r.without]),-1)];
  el("plot").innerHTML=figures[+sensitivity];
  el("main").setAttribute("aria-pressed",!sensitivity);el("omit").setAttribute("aria-pressed",sensitivity);
  el("hint").textContent=sensitivity?t("Pooled gap after omitting each stratum, in points.","每次去掉一层，重新计算共同权重下的率差。"):t("Shading marks the selected comparison. Counts below show events / total.","底色标出当前比较。下表列出事件数 / 总数，率差单位为百分点。");
  table=[[t("Stratum","层"),a,b,t("Gap","率差"),t("Share","合计占比")],...rows.map(r=>[r.s,r.x.e+"/"+r.x.n,r.y.e+"/"+r.y.n,pp(r.d),(100*r.n/total).toFixed(2)+"%"])];
  el("rows").innerHTML=table.map((r,i)=>"<tr>"+r.map(x=>i?"<td>"+esc(x)+"</td>":"<th>"+esc(x)+"</th>").join("")+"</tr>").join("");
}
function loadData(csv){
  current=analyze(csv);mode=0;sensitivity=false;
  const demo=csv===sample;
  el("title").textContent=demo?title:t("Compare two event rates","两组事件率比较");
  el("sub").textContent=demo?intro:t("Local data. Descriptive differences only.","本地数据。仅描述差异。");
  el("note").value=demo?el("note").defaultValue:"";
  render();
}
function download(file,data,type){
  const a=document.createElement("a");
  a.href=URL.createObjectURL(data instanceof Blob?data:new Blob([data],{type}));
  a.download=file;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),30000);
}
names.forEach((btn,i)=>btn.onclick=()=>{mode=i;sensitivity=false;render()});
el("main").onclick=()=>{sensitivity=false;render()};
el("omit").onclick=()=>{sensitivity=true;render()};
el("edit").onclick=()=>{el("csv").value=current.csv;el("warning").textContent="";el("editor").showModal()};
el("cancel").onclick=()=>el("editor").close();
el("apply").onclick=()=>{try{loadData(el("csv").value);el("editor").close()}catch(err){el("warning").textContent=err.message}};
el("reset").onclick=()=>loadData(sample);
el("svg").onclick=()=>download("comparison.svg",figures[+sensitivity],"image/svg+xml");
el("json").onclick=()=>download("analysis.json",JSON.stringify({...current,methods:["crude","pooled","equal","group","control"],mode,unit:"percentage points",note:el("note").value},null,2),"application/json");
el("word").onclick=async()=>{
  try{
    const blob=await wordReport({title:el("title").textContent,claim:el("claim").textContent,method:el("change").textContent,
      note:el("note").value,table,equation:"Δ(w) = 100 Σ wₛ (p₁ₛ − p₂ₛ)",
      source:(current.csv===sample?"R datasets, UCBAdmissions (1973). ":"User data. ")+t("Descriptive only. Common-weight formula shown. Crude rates use separate mixes.","描述性比较。公式使用共同权重，粗率使用各组自己的权重。"),
      figures:[[figures[0],t("Figure 1. Rate differences by target mix.","图 1　不同权重下的率差。")],[figures[1],t("Figure 2. Pooled gap after each omission.","图 2　逐层剔除后的标化率差。")]]});
    download("rates.docx",blob);
  }catch(e){alert(e.message)}
};
loadData(sample);

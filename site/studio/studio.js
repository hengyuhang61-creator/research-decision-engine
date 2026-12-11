"use strict";
const $=id=>document.getElementById(id);
let zh=location.hash==="#zh"||document.documentElement.lang==="zh-CN",fit=false;
const t=(en,cn)=>zh?cn:en;
const demo={data:SAMPLE,cut:6.5,tol:.05,x:"Angle of attack (deg)",y:"Section lift coefficient",limit:17.5};
let state,groups,caps,s,figures,claim,loaded;
const num=x=>+x.toPrecision(6);
const note=()=>t("The sampling interval limits how precisely we can locate a crossing.","相邻测点的间距限制了我们对越界位置的判断精度。");
function save(name,content,type="text/plain"){
  const url=URL.createObjectURL(content instanceof Blob?content:new Blob([content],{type}));
  const a=document.createElement("a");a.href=url;a.download=name;a.click();
  setTimeout(()=>URL.revokeObjectURL(url),30000);
}
function init(next){
  if(typeof next.data!=="string"||next.data.length>1e6||![next.x,next.y].every(v=>typeof v==="string"&&v.trim()&&v.length<=36)||
    !Number.isFinite(next.cut)||!Number.isFinite(next.limit)||typeof next.note!=="string"||next.note.length>2500)
    throw Error("Invalid project / 项目格式无效");
  const g=parseData(next.data,next.cut), min=Math.max(...g.map(m=>m.test[0].x));
  const c=[...new Set(g.flatMap(m=>m.test.map(p=>p.x)))].filter(x=>x>=min).sort((a,b)=>a-b);
  const index=c.findLastIndex(x=>x<=next.limit);
  if(index<0) throw Error("Insufficient test range / 检验范围过小");
  score(g,c[index],next.tol);
  state={...next,limit:c[index]};
  groups=g;caps=c;
  $("limit").max=c.length-1;$("limit").value=index;$("tol").value=state.tol;
  $("note").value=next.note;
  render();
}
function render(){
  const sample=state.data===SAMPLE&&state.cut===6.5&&state.x===demo.x&&state.y===demo.y;
  const x=sample?t(demo.x,"迎角 (°)"):state.x,y=sample?t(demo.y,"升力系数"):state.y;
  const deg=sample?"°":"";
  const eps=$("tol").valueAsNumber;
  const valid=eps>0&&eps<=1e100;
  $("tol").setCustomValidity(valid?"":t("Enter a positive tolerance","请输入正容限"));
  for(const key of ["download","export","save","svg"]) $(key).disabled=!valid;
  if(!valid){$("tol").reportValidity();$("status").textContent=t("LAST VALID RESULT","上次有效结果");return}
  state.limit=caps[+$("limit").value];state.tol=eps;
  s=score(groups,state.limit,eps);
  const {first,worst,n,limit,misses}=s;
  const start=num(s.tests[0].x),end=num(limit);
  const labels={x,cut:state.cut,first:t("First miss","首次超限")};
  figures=[chart(groups,s,true,{...labels,y}),chart(groups,s,false,{...labels,y:t("Absolute error","绝对误差")+"  /  "+y})];
  $("steps").hidden=!sample;
  document.querySelectorAll("[data-cap]").forEach(b=>b.setAttribute("aria-pressed",caps.findLastIndex(v=>v<=+b.dataset.cap)===+$("limit").value));
  $("title").textContent=sample?t("Where does the lift curve stop being linear?","升力曲线的线性近似能用到几度？"):t("Testing a linear extrapolation","线性外推检验");
  $("sub").textContent=sample?t("NACA 0012  /  Fit three wind-tunnel series through 6.5°. Extend the test range and watch the conclusion change.","NACA 0012 风洞实验 · 用 6.5° 以内的三组数据分别拟合。改变检验范围，查看结论如何更新。"):
    t("One line per series. Every measurement beyond the cutoff tests the fit.","每组分别拟合直线，用拟合上限以外的测点检验。");
  $("plot").innerHTML=figures[fit?0:1];
  $("fitTab").setAttribute("aria-pressed",fit);$("errorTab").setAttribute("aria-pressed",!fit);
  $("legend").innerHTML=
    `<span>┄ ${fit?t("Linear fit","线性拟合"):t("Tolerance ","容限 ")+fmt(eps)}</span>`;
  $("rangeLabel").textContent=t("Last test point","检验至")+"  /  "+x;
  $("rangeOut").textContent=end+deg+"   ·   n = "+n;
  $("hint").textContent=t(`Fit x ≤ ${state.cut}. Shading marks the ${fit?"fit interval":"tolerance band"}. Each point is a measurement. Hover for values.`,
    `拟合范围为 x ≤ ${state.cut}。阴影表示${fit?"拟合范围":"容限带"}。悬停可读数，逐点数据见下方。`);
  $("status").className=first?"red":"";
  $("status").textContent=first?t("OUTSIDE","超限"):t("WITHIN","通过");
  $("headline").textContent=first?t(`${misses.length} of ${n} outside tolerance`,`${n} 个检验点中有 ${misses.length} 个超限`):
    t(`${n} of ${n} within tolerance`,`${n} 个检验点均在容限内`);
  const witness=first||worst;
  claim=t(`For ${start}${deg} ≤ x ≤ ${end}${deg}, the largest absolute error was ${fmt(worst.abs)} (series ${worst.name}, x = ${worst.x}${deg}). ${first?"The first miss":"At the worst point"} in series ${witness.name} at x = ${witness.x}${deg} gave ${fmt(witness.pred)} predicted and ${fmt(witness.y)} measured.`,
    `在 ${start}${deg} 至 ${end}${deg} 的检验范围内，最大绝对误差为 ${fmt(worst.abs)}（${worst.name} 组，x = ${worst.x}${deg}）。${first?"首次超限":"最大偏差"}出现在 ${witness.name} 组的 x = ${witness.x}${deg} 处，预测值为 ${fmt(witness.pred)}，实测值为 ${fmt(witness.y)}。`);
  $("claim").textContent=claim;
  const baseline=score(groups,sample?Math.min(10.5,limit):caps[0],eps);
  $("change").className=first?"fail":"";
  $("change").textContent=(first&&!baseline.first?t("Withdraw the all-within claim for this wider range. ","扩大范围后，撤回“全部达标”的结论。"):
    first?t("The selected tolerance already fails in the initial sample. ","按当前容限，起始样本已经超限。"):
    t("The claim holds only at the sampled points. ","仅对所选测点成立，不能推及未测区间。"))+
    t(`Same fit, same tolerance. Tests ${baseline.n} → ${n}, maximum error ${fmt(baseline.worst.abs)} → ${fmt(worst.abs)}.`,
      `保持拟合和容限不变，检验点 ${baseline.n} → ${n}，最大误差 ${fmt(baseline.worst.abs)} → ${fmt(worst.abs)}。`);
  $("points").innerHTML="<thead><tr>"+["Series",x,y,t("Predicted","预测"),t("Signed error","有符号误差"),"≤ "+eps].map(v=>"<th>"+esc(v)+"</th>").join("")+"</tr></thead><tbody>"+
    s.tests.map(p=>`<tr class="${p.abs>eps?'red':''}">${[p.name,p.x,p.y,num(p.pred),num(p.error),p.abs<=eps?"✓":"×"].map(v=>"<td>"+esc(v)+"</td>").join("")}</tr>`).join("")+"</tbody>";
}
function translate(){
  document.documentElement.lang=zh?"zh-CN":"en";
  $("language").textContent=zh?"English":"中文";
  document.querySelectorAll("[data-zh]").forEach(el=>{
    el.dataset.en??=el.textContent;el.textContent=zh?el.dataset.zh:el.dataset.en;
  });
}
$("language").onclick=()=>{
  const untouched=$("note").value===note();
  zh=!zh;
  if(untouched) $("note").value=note();
  translate();render();
};
$("tol").oninput=$("limit").oninput=render;
$("fitTab").onclick=()=>{fit=true;render()};
$("errorTab").onclick=()=>{fit=false;render()};
document.querySelectorAll("[data-cap]").forEach(b=>b.onclick=()=>{
  $("limit").value=caps.findLastIndex(x=>x<=+b.dataset.cap);render();
});
$("reset").onclick=()=>{fit=false;init({...demo,note:$("note").value})};
$("save").onclick=()=>save("study.json",JSON.stringify({...state,note:$("note").value},null,2),"application/json");
$("svg").onclick=()=>save(fit?"fit.svg":"errors.svg",figures[fit?0:1],"image/svg+xml");
$("export").onclick=()=>save("predictions.csv","series,x,y,predicted,error,within\n"+
  s.tests.map(p=>[p.name,p.x,p.y,p.pred,p.error,p.abs<=s.tol].join(",")).join("\n")+"\n","text/csv");
function fields(obj){
  $("csv").value=obj.data;$("cut").value=obj.cut;$("eps").value=obj.tol;
  $("xlabel").value=obj.x;$("ylabel").value=obj.y;
}
$("edit").onclick=()=>{
  loaded=null;$("load").value="";$("warning").textContent="";
  fields(state.data===SAMPLE?{...state,x:"x",y:"y"}:state);$("editor").showModal();
};
$("cancel").onclick=()=>$("editor").close();
$("load").onchange=async()=>{
  loaded=null;
  try{
    const file=$("load").files[0];if(!file)return;
    if(file.size>1000000)throw Error("1 MB maximum");
    const data=await file.text();
    if(file.name.toLowerCase().endsWith(".json")){
      const obj=JSON.parse(data);
      if(typeof obj.note!=="string"||!Number.isFinite(obj.limit))throw Error("Invalid project");
      fields(obj);loaded=obj;
    }else {$("csv").value=data;$("xlabel").value="x";$("ylabel").value="y";}
    $("warning").textContent="";
  }catch(e){$("warning").textContent=e.message}
};
$("form").onsubmit=e=>{
  e.preventDefault();
  try{
    init({data:$("csv").value,cut:$("cut").valueAsNumber,tol:$("eps").valueAsNumber,
          x:$("xlabel").value.trim(),y:$("ylabel").value.trim(),
          note:loaded?.note??($("note").value===note()?"":$("note").value),limit:loaded?.limit??Number.MAX_VALUE});
    $("warning").textContent="";$("editor").close();
  }catch(err){$("warning").textContent=err.message}
};
$("download").onclick=async()=>{
  const tol=s.tol;
  try{
    const blob=await wordReport({
      title:state.data===SAMPLE?t("NACA 0012 lift extrapolation","NACA 0012 升力外推检验"):t("Linear extrapolation","线性外推检验")+" — "+state.y,
      claim:$("headline").textContent+t(". ","。")+claim, note:[$("change").textContent,$("note").value].join("\n\n"),
      method:t(`Separate least-squares lines with intercepts. Fit ${state.x} ≤ ${state.cut}. Test above that cutoff through ${s.limit}. Absolute error tolerance ${tol}.`,
        `每组做带截距的最小二乘拟合，${state.x} ≤ ${state.cut} 的测点参与拟合，更高的测点用于检验，检验至 ${s.limit}。绝对误差容限为 ${tol}。`),
      table:[["Series","n fit","a","b","max |e|"],...groups.map(g=>[g.name,g.train.length,fmt(g.a),fmt(g.b),fmt(Math.max(...g.test.filter(p=>p.x<=s.limit).map(p=>p.abs)))])],
      source:state.data===SAMPLE?"Ladson, NASA TM 4074 (1988), Tables IX, XI, XIII. TMR CLCD_Ladson_expdata.dat. RDE Studio.":t("Source supplied by the analyst. RDE Studio.","分析者提供数据。RDE Studio。"),
      figures:[[figures[0],t("Figure 1. Measured points and fitted lines (dashes). ","图 1　测点和拟合直线（虚线）。")],
               [figures[1],t("Figure 2. Absolute errors. The dashed line marks the tolerance.","图 2　绝对误差。虚线为容限。")]]
    });
    save("RDE-report.docx",blob);
  }catch(err){alert(err.message)}
};
translate();
init({...demo,note:note()});

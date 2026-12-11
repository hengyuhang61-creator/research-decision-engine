"use strict";
const colors = ["#006c69","#b9441f","#5653a3","#8c5917","#3872ac","#ad3274"];
const fmt = x => Number(x.toPrecision(5)).toString();
const esc = x => String(x).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;");
function parseData(text,cut){
  const rows=text.trim().split(/\r?\n/), groups=new Map();
  if(rows.shift().trim()!=="series,x,y" || !rows.length || rows.length>10000)
    throw Error("Expected series,x,y and 1–10,000 rows. 需要表头 series,x,y 和 1 至 10000 行数据。");
  rows.forEach((line,i)=>{
    const cols=line.split(",").map(s=>s.trim()),[name,x,y]=cols;
    if(cols.length!==3 || !/^[\p{L}\p{N}][\p{L}\p{N} ._-]{0,31}$/u.test(name) ||
       ![x,y].every(s=>/^[+-]?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?$/i.test(s)&&Number.isFinite(+s)))
      throw Error(`Invalid data / 无效行 ${i+2}`);
    if(!groups.has(name)) groups.set(name,[]);
    groups.get(name).push({name,x:+x,y:+y});
  });
  if(groups.size>6) throw Error("Up to six series / 最多六组");
  return [...groups].map(([name,rows],i)=>{
    rows.sort((a,b)=>a.x-b.x);
    const train=rows.filter(r=>r.x<=cut), test=rows.filter(r=>r.x>cut);
    if(train.length<3||!test.length||new Set(rows.map(r=>r.x)).size!==rows.length)
      throw Error(name+" — Need unique x, ≥3 fit and ≥1 test / 每组 x 唯一，至少三个拟合点和一个检验点");
    const sum=fn=>train.reduce((s,p)=>s+fn(p),0);
    const u=sum(p=>p.x)/train.length, v=sum(p=>p.y)/train.length;
    const b=sum(p=>(p.x-u)*(p.y-v))/sum(p=>(p.x-u)**2), a=v-b*u;
    rows.forEach(p=>{
      p.pred=a+b*p.x; p.error=p.pred-p.y; p.abs=Math.abs(p.error);
      if(!Number.isFinite(p.abs)||Math.max(Math.abs(p.x),Math.abs(p.y),Math.abs(p.pred))>1e100)
        throw Error("Rescale variables / 请调整数量级");
    });
    return {name,train,test,a,b,color:colors[i]};
  });
}
function score(groups,limit,tol){
  if(!Number.isFinite(tol)||tol<=0||tol>1e100) throw Error("Invalid tolerance / 容限必须为正数");
  if(groups.some(g=>g.test[0].x>limit)) throw Error("No test points / 缺少检验点");
  const tests=groups.flatMap(g=>g.test.filter(p=>p.x<=limit)).sort((a,b)=>a.x-b.x);
  const misses=tests.filter(p=>p.abs>tol), worst=tests.reduce((a,b)=>a.abs>=b.abs?a:b);
  return {tests,misses,worst,tol,limit,n:tests.length,first:misses[0]};
}
function chart(groups,s,fit,labels){
  const w=680,h=345,x0=90,x1=653,y0=42,y1=286;
  const lines=groups.map(g=>({...g,rows:[...(fit?g.train:[]),...g.test.filter(p=>p.x<=s.limit)]}));
  const all=lines.flatMap(l=>l.rows);
  const xs=all.map(p=>p.x), ys=fit?all.flatMap(p=>[p.y,p.pred]):[0,s.tol,...all.map(p=>p.abs)];
  let lo=Math.min(...xs),hi=Math.max(...xs),low=Math.min(...ys),high=Math.max(...ys);
  if(lo===hi){lo-=.5;hi+=.5}
  if(low===high){low-=.5; high+=.5}
  const pad=(high-low)*.08;
  if(fit) low-=pad;
  high+=pad;
  const X=x=>x0+(x-lo)/(hi-lo)*(x1-x0), Y=y=>y1-(y-low)/(high-low)*(y1-y0);
  const label=(x,y,t,align="middle",color="#36545c")=>`<text x="${x}" y="${y}" text-anchor="${align}" fill="${color}">${esc(t)}</text>`;
  const axis=(a,b,c,d,color,dash="")=>`<path d="M${a} ${b} L${c} ${d}" stroke="${color}" stroke-width="1.5" stroke-dasharray="${dash||'none'}"/>`;
  let out=`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${w} ${h}" width="680" height="345" font-family="Arial, sans-serif" font-size="16" role="img"><title>${esc(labels.y)}</title><rect width="100%" height="100%" fill="#fff"/>`;
  if(!fit) out+=`<rect x="${x0}" y="${Y(s.tol)}" width="${x1-x0}" height="${y1-Y(s.tol)}" fill="#e6f3ee"/>`;
  else out+=`<rect x="${x0}" y="${y0}" width="${X(labels.cut)-x0}" height="${y1-y0}" fill="#eaf0f3"/>`;
  out+=label(x0,25,labels.y,"start")+label((x0+x1)/2,337,labels.x);
  const tick=x=>Math.abs(x)>=1e4||Math.abs(x)>0&&Math.abs(x)<.001?x.toExponential(1):Number(x.toPrecision(3));
  for(let i=0;i<=4;i++){
    const y=low+(high-low)*i/4,x=lo+(hi-lo)*i/4;
    out+=axis(x0,Y(y),x1,Y(y),"#dce5e5")+label(x0-10,Y(y)+5,tick(y),"end")+label(X(x),y1+23,tick(x));
  }
  if(!fit) out+=axis(x0,Y(s.tol),x1,Y(s.tol),"#253c42","6 4");
  for(const {rows,color,name} of lines){
    if(fit) out+=axis(X(rows[0].x),Y(rows[0].pred),X(rows.at(-1).x),Y(rows.at(-1).pred),color,"5 5");
    const pts=rows.map(p=>[X(p.x),Y(fit?p.y:p.abs)]);
    out+=`<polyline points="${pts.join(' ')}" stroke="${color}" stroke-width="2.2" fill="none"/>`;
    pts.forEach(([x,y],i)=>{
      const p=rows[i];
      out+=`<circle cx="${x}" cy="${y}" r="4.4" fill="${color}" stroke="white" stroke-width="1.1"><title>${esc(name)}  x = ${p.x}  y = ${p.y}  |e| = ${fmt(p.abs)}</title></circle>`;
    });
  }
  if(!fit && s.first){
    const x=X(s.first.x), y=Y(s.first.abs);
    out+=`<circle cx="${x}" cy="${y}" r="9" stroke="#912f17" fill="none" stroke-width="1.7"/>`;
    out+=label(x>310?x-13:x+13,y-13,labels.first+" "+fmt(s.first.x),x>310?"end":"start","#912f17");
  }
  const names=groups.map(g=>g.name);
  const multi=names.length>3||names.join("").length>30;
  const rows=multi?Math.ceil(names.length/2):1;
  groups.forEach((g,i)=>{
    const cols=multi?2:groups.length;
    const text=label((i%cols+.5)*w/cols,365+Math.floor(i/cols)*24,"● "+g.name,"middle",g.color);
    out+=g.name.length>16?text.replace("<text ",'<text textLength="275" lengthAdjust="spacingAndGlyphs" '):text;
  });
  const height=350+rows*24;
  return out.replace('height="345"','height="'+height+'"').replace('680 345','680 '+height)+"</svg>";
}

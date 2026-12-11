"use strict";
// Small store-only ZIP writer. Filenames are fixed ASCII package parts.
function officeZip(parts){
  const chunks=[],directory=[],enc=new TextEncoder();
  const u16=n=>[n&255,(n>>>8)&255],u32=n=>[...u16(n),...u16(n>>>16)];
  let offset=0;
  for(const [path,part] of Object.entries(parts)){
    const name=enc.encode(path),data=typeof part==="string"?enc.encode(part):part;
    let crc=-1;
    for(const b of data){
      crc^=b;
      for(let i=0;i<8;i++) crc=(crc>>>1)^((crc&1)?0xedb88320:0);
    }
    const shared=[...u16(20),...u16(0),...u16(0),...u16(0),...u16(33),...u32(~crc),
                  ...u32(data.length),...u32(data.length),...u16(name.length),...u16(0)];
    const header=new Uint8Array([80,75,3,4,...shared,...name]);
    chunks.push(header,data);
    directory.push(new Uint8Array([80,75,1,2,20,0,...shared,...Array(10).fill(0),...u32(offset),...name]));
    offset+=header.length+data.length;
  }
  const n=directory.length,size=directory.reduce((a,v)=>a+v.length,0);
  const end=new Uint8Array([80,75,5,6,0,0,0,0,...u16(n),...u16(n),...u32(size),...u32(offset),0,0]);
  return new Blob([...chunks,...directory,end],{type:"application/vnd.openxmlformats-officedocument.wordprocessingml.document"});
}
async function raster(svg){
  const url=URL.createObjectURL(new Blob([svg],{type:"image/svg+xml"}));
  try{
    const img=new Image();
    img.src=url;
    await img.decode();
    const c=document.createElement("canvas");
    c.width=img.naturalWidth*3;c.height=img.naturalHeight*3;
    c.getContext("2d").drawImage(img,0,0,c.width,c.height);
    const blob=await new Promise(resolve=>c.toBlob(resolve,"image/png"));
    return new Uint8Array(await blob.arrayBuffer());
  } finally {URL.revokeObjectURL(url)}
}
async function wordReport({title,claim,method,note,source,table,figures,equation="e = (a + bx) − y"}){
  const ns="http://schemas.openxmlformats.org/", rel=ns+"officeDocument/2006/relationships";
  const relations=items=>`<Relationships xmlns="${ns}package/2006/relationships">${items.map(([type,path],i)=>`<Relationship Id="rId${i+1}" Type="${rel}/${type}" Target="${path}"/>`).join("")}</Relationships>`;
  const text=(s,size=24,bold=false)=>`<w:p><w:pPr><w:spacing w:after="125"/></w:pPr><w:r><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:eastAsia="SimSun"/>${bold?"<w:b/>":""}<w:sz w:val="${size}"/></w:rPr><w:t xml:space="preserve">${esc(s).replaceAll("\n","</w:t><w:br/><w:t>")}</w:t></w:r></w:p>`;
  const plot=i=>`<w:p><w:r><w:drawing><wp:inline><wp:extent cx="5334000" cy="${Math.round(5334000*Number(figures[i-1][0].match(/height="(\d+)"/)[1])/680)}"/><wp:docPr id="${i}" name="Figure ${i}"/><a:graphic><a:graphicData uri="${ns}drawingml/2006/picture"><pic:pic><pic:nvPicPr><pic:cNvPr id="${i}" name="plot${i}.png"/><pic:cNvPicPr/></pic:nvPicPr><pic:blipFill><a:blip r:embed="rId${i}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="5334000" cy="${Math.round(5334000*Number(figures[i-1][0].match(/height="(\d+)"/)[1])/680)}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>`;
  const grid=`<w:tbl><w:tblPr><w:tblW w:w="5000" w:type="pct"/></w:tblPr><w:tblGrid>${table[0].map(()=>'<w:gridCol w:w="1800"/>').join("")}</w:tblGrid>${table.map((row,i)=>`<w:tr>${row.map(v=>`<w:tc><w:tcPr><w:shd w:fill="${i===0?'DDEBEA':i%2?'F0F5F5':'FFFFFF'}"/></w:tcPr>${text(v,21,!i)}</w:tc>`).join("")}</w:tr>`).join("")}</w:tbl>`;
  const body=text(title,36,true)+text(claim)+text(method)+
    '<w:p><m:oMath><m:r><m:t>'+esc(equation)+'</m:t></m:r></m:oMath></w:p>'+grid+text(note)+text(source,20)+
    '<w:p><w:r><w:br w:type="page"/></w:r></w:p>'+plot(1)+text(figures[0][1],21)+plot(2)+text(figures[1][1],21);
  const xml=`<w:document xmlns:w="${ns}wordprocessingml/2006/main" xmlns:m="${ns}officeDocument/2006/math" xmlns:r="${rel}" xmlns:wp="${ns}drawingml/2006/wordprocessingDrawing" xmlns:a="${ns}drawingml/2006/main" xmlns:pic="${ns}drawingml/2006/picture"><w:body>${body}<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="720" w:footer="720" w:gutter="0"/></w:sectPr></w:body></w:document>`;
  if(/[\u0000-\u0008\u000b\u000c\u000e-\u001f\ufffe\uffff]/.test(xml)) throw Error("Invalid control character");
  return officeZip({
    "[Content_Types].xml":`<Types xmlns="${ns}package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="png" ContentType="image/png"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>`,
    "_rels/.rels":relations([["officeDocument","word/document.xml"]]),
    "word/document.xml":xml,
    "word/_rels/document.xml.rels":relations([["image","media/fit.png"],["image","media/error.png"]]),
    "word/media/fit.png":await raster(figures[0][0]),
    "word/media/error.png":await raster(figures[1][0])
  });
}

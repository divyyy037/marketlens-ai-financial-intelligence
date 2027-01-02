import { jsPDF } from "jspdf";
import { date } from "./format.js";

export function makePdf(records, table) {
  const doc = new jsPDF({unit:"pt",format:"a4"});
  const navy = "#142e47", teal = "#087568";
  let y;
  function page(title) {
    if (y != null) doc.addPage();
    doc.setFillColor(navy).rect(0,0,596,90,"F");
    doc.setTextColor("#84e7cf").setFont("helvetica","bold").setFontSize(11)
      .text("MARKETLENS    /    QUARTERLY RESEARCH",40,32);
    doc.setTextColor("#ffffff").setFontSize(20).text(title,40,66,{maxWidth:510});
    doc.setTextColor(navy).setFontSize(9).text("USD    /    Estimates may differ from actual results.",40,817);
    doc.text(String(doc.getNumberOfPages()),550,817);
    y=118;
  }
  function line(text,bold=false,url) {
    doc.setFont("helvetica",bold?"bold":"normal").setFontSize(bold?12:11);
    const lines=doc.splitTextToSize(text,510);
    if(y+lines.length*15>790) page("Continued");
    doc.setTextColor(url || bold?teal:navy).text(lines,40,y);
    if(url) doc.link(40,y-12,510,lines.length*15,{url});
    y+=lines.length*15+8;
  }
  page(records.length===2?"Company comparison":records[0].company.name);
  const rows=records.map(x=>x.company.history.at(-1));
  records.forEach(({company},i)=>line(company.name+"   /   Quarter ended "+date(rows[i].period),true));
  if(rows.length===2 && rows[0].period!==rows[1].period) line("Different quarter-end dates may affect comparisons.");
  y+=12;
  [["Latest results",...records.map(x=>x.company.name)],...table].forEach((row,i)=>{
    if(i%2===0) doc.setFillColor("#edf4f7").rect(40,y-17,515,27,"F");
    doc.setTextColor(navy).setFontSize(11).setFont("helvetica",i?"normal":"bold");
    row.forEach((s,j)=>doc.text(s,[50,208,386][j],y,{maxWidth:154}));
    y+=29;
  });
  y+=15;
  line("Financial health score out of 100",true);
  rows.forEach((r,i)=>{
    line(records[i].company.name);
    if(r.health_score==null) return line("Unavailable");
    doc.setFillColor("#e1ecf1").rect(40,y-12,450,10,"F");
    doc.setFillColor(teal).rect(40,y-12,4.5*r.health_score,10,"F");
    doc.setTextColor(navy).text(r.health_score.toFixed(1),504,y-3);
    y+=24;
  });
  records.forEach(({company,headlines})=>{
    line("Screened headlines for "+company.name,true);
    headlines.forEach(a=>line(a.text,false,a.url));
  });
  records.forEach(({company,answers,sources})=>{
    page(company.name);
    sources.forEach(s=>line(s));
    y+=10;
    answers.forEach(([question,reply])=>{line(question,true);line(reply);y+=8;});
    line("The score is calculated by MarketLens. The forecast is an estimate, not a reported result.");
  });
  return doc;
}

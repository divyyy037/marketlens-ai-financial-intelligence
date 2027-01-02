import React,{useState} from "react";
import {ArrowRight,ArrowDown,Pause,Play} from "lucide-react";

export default function Prism(){
 const [paused,pause]=useState(false);
 return <section className="prism" aria-label="MarketLens introduction"><div className="prism-inner">
 <div className="prism-copy"><small>01 &nbsp; / &nbsp; COMPANY INTELLIGENCE</small>
 <h1>Read beyond<br/>the numbers.</h1>
 <p>See what companies earn, what they spend and how their financial health is changing.</p>
 <div className="hero-actions">
 <button onClick={()=>document.getElementById("workspace").scrollIntoView()}>Explore results <ArrowDown size={18}/></button>
 <a href="#research">Ask MarketLens <ArrowRight size={18}/></a></div></div>
 <div className="sculpture" data-paused={paused} onPointerMove={e=>{
 const b=e.currentTarget.getBoundingClientRect();
 e.currentTarget.style.setProperty("--turn",((e.clientX-b.left)/b.width-.5)*32+"deg");
 }} onPointerLeave={e=>e.currentTarget.style.removeProperty("--turn")}>
 <div className="prism-axis" aria-hidden="true">
 {Array.from({length:42},(_,i)=><i key={i} style={{left:i*1.82+"%",top:16-11*Math.sin(i/13)+"%",height:62+15*Math.sin(i/13)+"%","--angle":i*2.25-49+"deg","--delay":-i*.105+"s"}}/>)}
 </div>
 <button className="motion-toggle" aria-label={paused?"Play animation":"Pause animation"} onClick={()=>pause(!paused)}>{paused?<Play size={15}/>:<Pause size={15}/>}</button>
 </div></div></section>
}

export function Quarterly({row}){
 const [show,toggle]=useState(true);
 const m=row.net_margin_pct;
 if(!Number.isFinite(m))return null;
 const valid=m>=0&&m<=100;
 return <section className="quarter-story">
 <div><small>FOR EVERY $100 IN SALES</small>
 <h2>The company {m<0?"lost":"kept"} ${Math.abs(m).toFixed(2)}.</h2>
 <p>After expenses and taxes for this quarter.</p>
 {valid&&<button aria-pressed={show} onClick={()=>toggle(!show)}>{show?"Show all sales":"Show profit"} <ArrowRight size={16}/></button>}</div>
 {valid&&<><div className="units" aria-hidden="true">{Array.from({length:100},(_,i)=><i key={i} className={show&&i>=Math.round(m)?"spent":""} style={{transitionDelay:i*3+"ms"}}/>)}</div>
 <div className="unit-note"><strong>{show?Math.round(m):100}</strong><p>{show?"Dollars kept, rounded":"Dollars in sales"}</p></div></>}
 </section>
}

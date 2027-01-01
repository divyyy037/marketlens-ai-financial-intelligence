import React from "react";
import { afterEach, test, expect, vi } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import Research, { brief } from "./components/Research";

afterEach(cleanup);
const row = {fy:2025, fp:"Q2", period:"2025-06-30", filed:"2025-08-01", adsh:"abc",
  revenue:120, net_income:-12, free_cash_flow:0, health_score:0};
const company = {name:"Example", ticker:"EX", history:[
  { ...row, fy:2024, revenue:100, adsh:"old" }, {...row,fp:"Q1",revenue:300}, row
]};
test("uses the same fiscal quarter and keeps losses and zero values", () => {
  const text = brief(company,{adsh:"old",revenue:500,net_income:40}).flat().join(" ");
  expect(text).toContain("lost $12");
  expect(text).toContain("rose 20.0%");
  expect(text).toContain("$0 remained");
  expect(text).toContain("0.0 out of 100");
  expect(text).toContain("No matching");
});
test("missing results are never interpreted as zero", () => {
  expect(brief({history:[{}]}).slice(0,4).every(x => x[1].includes("unavailable"))).toBe(true);
});
test("brief stays available without news", async () => {
  const get = vi.fn(async path => {
    if (path === "news") throw Error();
    return {intelligence:{rows:[company]}};
  });
  render(<Research get={get} ticker="EX"/>);
  const link = await screen.findByText("Download brief");
  expect(decodeURIComponent(link.href)).toContain("News unavailable");
  expect(decodeURIComponent(link.href)).toContain("SEC abc");
});
test("download includes matching sources and excludes rumours and unrelated news", async () => {
  const article = {url:"https://example.org/a",title:"Sales report",tickers:["EX"],published:"2025-08-01"};
  const get = async path => path === "news" ? {articles:[article,{...article,title:"Rumour",rumour:true},
    {...article,title:"Other",tickers:["ZZ"]}]} : {intelligence:{rows:[company]},outlook:[{...row,ticker:"EX"}]};
  render(<Research get={get} ticker="EX"/>);
  const text = decodeURIComponent((await screen.findByText("Download brief")).href);
  expect(text).toContain("Sales report");
  expect(text).toContain("a loss of $12");
  expect(text).not.toMatch(/Rumour|Other/);
});

import { answer, comparison } from "./components/ResearchTools";
import { makePdf } from "./researchPdf";
import userEvent from "@testing-library/user-event";

const other = {name:"Second",ticker:"ZZ",history:[{...row,period:"2025-07-30",adsh:"xyz",net_income:60}]};
const records = [company,other].map(c=>({company:c,answers:brief(c),sources:[c.history.at(-1).adsh],headlines:[{text:"News unavailable"}]}));
test("question matching distinguishes estimates, reported losses and unsupported topics",()=>{
  expect(answer("Was it profitable?",records,[company,other])).toContain("lost $12");
  expect(answer("Next quarter profit?",records,[company,other])).toContain("No matching");
  expect(answer("Share price?",records,[company,other])).toContain("I cover");
  expect(answer("Second profit?",records,[company,other])).not.toContain("lost $12");
});
test("selecting a peer updates answers and clearing it clears stale responses",async()=>{
  const user=userEvent.setup();
  const get=async path=>path==="news"?{articles:[]}:{intelligence:{rows:[company,other]}};
  render(<Research get={get} ticker="EX"/>);
  const peer=await screen.findByLabelText("Compare with");
  await user.selectOptions(peer,"ZZ");
  expect(screen.getByText(/different dates/)).toBeTruthy();
  await user.type(screen.getByLabelText("Financial question"),"profit{Enter}");
  expect(screen.getByText(/earned \$60/)).toBeTruthy();
  await user.selectOptions(peer,"");
  expect(screen.queryByText(/earned \$60/)).toBeNull();
});
test("single and paired PDF files include source IDs and score chart",()=>{
  for(const group of [records.slice(0,1),records]){
    const doc=makePdf(group,comparison(group.map(x=>x.company)));
    const pdf=doc.output();
    expect(pdf.startsWith("%PDF-")).toBe(true);
    expect(doc.getNumberOfPages()).toBe(group.length+1);
    expect(pdf).toContain("Financial health score");
    for(const x of group) expect(pdf).toContain(x.sources[0]);
  }
});

test("monthly averages calculate from unrounded totals and explain the source",()=>{
  const apple = {name:"Apple",ticker:"AAPL",history:[{...row,revenue:114477000000}]};
  const result = answer("monthly average sales",[{company:apple}],[apple]);
  expect(result).toContain("$38.16B per month");
  expect(result).toContain("÷ 3 months");
  expect(result).not.toContain("rose");
  expect(answer("monthly sales growth",records,[company,other])).toContain("complete fiscal quarters");
});
test("averages respect the requested fiscal period and missing values",()=>{
  const c = {...company,history:[1,2,3,4].map(i=>({...row,fp:"Q"+i,revenue:i*30,net_income:i===2?null:12}))};
  const ask=q=>answer(q,[{company:c}],[c]);
  expect(ask("average monthly sales FY2025")).toContain("$25 per month");
  expect(ask("average revenue over the last 2 quarters")).toContain("$105");
  expect(ask("monthly average profit Q2 2025")).toContain("unavailable");
  expect(ask("average monthly sales last 5 quarters")).toContain("Incomplete");
  expect(ask("average monthly sales last 5 months")).toContain("multiple of three");
});

test("open questions send the selection and show the returned filing references", async()=>{
  const get=async path=>path==="news"?{articles:[]}:{intelligence:{rows:[company]}};
  const user=userEvent.setup();
  const request=vi.fn().mockResolvedValue({ok:true,json:async()=>({
    answer:"Cash flow needs review.",sources:["Example · SEC abc"],records:[]
  })});
  vi.stubGlobal("fetch",request);
  try {
    render(<Research get={get} ticker="EX"/>);
    await user.type(await screen.findByLabelText("Financial question"),"Why is cash flow weak?{Enter}");
    expect(await screen.findByText("Cash flow needs review.")).toBeTruthy();
    expect(JSON.parse(request.mock.calls[0][1].body)).toEqual({tickers:["EX"],question:"Why is cash flow weak?"});
    expect(screen.getByText("Example · SEC abc")).toBeTruthy();
    request.mockResolvedValueOnce({ok:false});
    await user.click(screen.getByText("Ask"));
    expect(await screen.findByText(/local AI is unavailable/)).toBeTruthy();
  } finally {vi.unstubAllGlobals();}
});

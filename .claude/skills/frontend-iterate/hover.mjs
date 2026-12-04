// Hover an element in headless Chrome and screenshot the tooltip it opens.
//   node .claude/skills/frontend-iterate/hover.mjs <url> <css selector> <out.png> [tooltip selector, default #tip]
// Prints the tooltip text. Uses the Chrome DevTools protocol; needs Node 22+.
import { spawn } from "node:child_process"; import { writeFileSync } from "node:fs";
const [url, sel, out, tipSel = "#tip"] = process.argv.slice(2);
const TIP = `document.querySelector(${JSON.stringify(tipSel)})`;
const chrome = spawn("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  ["--headless=new","--remote-debugging-port=9333","--window-size=1400,1400","--user-data-dir="+process.env.TMPDIR+"/cdp-prof","about:blank"],{stdio:"ignore"});
const sleep = ms => new Promise(r => setTimeout(r, ms));
let tabs; for (let i=0;i<50;i++){ try{ tabs=await (await fetch("http://127.0.0.1:9333/json")).json(); break }catch{ await sleep(200) } }
const ws = new WebSocket(tabs.find(t=>t.type==="page").webSocketDebuggerUrl); await new Promise(r=>ws.onopen=r);
let id=0; const pending={}; ws.onmessage=e=>{const m=JSON.parse(e.data); if(m.id&&pending[m.id]){pending[m.id](m);delete pending[m.id]}};
const send=(method,params={})=>new Promise(r=>{const i=++id;pending[i]=r;ws.send(JSON.stringify({id:i,method,params}))});
await send("Page.enable"); await send("Page.navigate",{url}); await sleep(2500);
const ev=async x=>(await send("Runtime.evaluate",{expression:x,returnByValue:true})).result;
const box=(await ev(`(()=>{const c=document.querySelector(${JSON.stringify(sel)});c.scrollIntoView({block:"center"});const r=c.getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]})()`)).result.value;
await sleep(300);
await send("Input.dispatchMouseEvent",{type:"mouseMoved",x:box[0],y:box[1]}); await sleep(300);
console.log((await ev(`${TIP}.innerText`)).result.value);
const tb=(await ev(`(()=>{const r=${TIP}.getBoundingClientRect();return [r.x,r.y+scrollY,r.width,r.height,${box[1]}+scrollY]})()`)).result.value;
const y0=Math.min(tb[1],tb[4])-40,y1=Math.max(tb[1]+tb[3],tb[4])+40;
const shot=await send("Page.captureScreenshot",{clip:{x:Math.max(0,tb[0]-60),y:y0,width:tb[2]+120,height:y1-y0,scale:1}});
writeFileSync(out, Buffer.from(shot.result.data,"base64")); ws.close(); chrome.kill();

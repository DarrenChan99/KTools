// Step 3: run in the folder with clip.png and wide.png. Needs Playwright. Writes clip_out.png (resources/parts/toolclip, 300 x 200
// and @2x) and wide_out.png (design/readme/parts-library.webp, 1770 x 900).
const {chromium}=require('playwright');const D=process.cwd()+'/';
(async()=>{const b=await chromium.launch();
// 1. the real panel, exactly as shipped
let p=await b.newPage({viewport:{width:340,height:600},deviceScaleFactor:2});
await p.addInitScript(()=>{setTimeout(()=>{window.adsk={fusionSendData:()=>0}},100)});
await p.goto('file://'+__dirname+'/../../../resources/parts_panel/panel.html');await p.waitForTimeout(700);
const say=(a,d)=>p.evaluate(([a,d])=>fusionJavaScriptHandler.handle(a,JSON.stringify(d)),[a,d]);
await say('theme',{name:'light'});await say('mine',{favorites:['g|5203 Series Yellow Jacket Planetary Gear Motor'],used:{},recent:[],color:true});
await p.fill('#q','312 rpm motor');await p.waitForLoadState('networkidle');await p.waitForTimeout(1500);await p.screenshot({path:D+'panel.png'});
// 2. wide picture
p=await b.newPage({viewport:{width:1180,height:600},deviceScaleFactor:2});
const html=(s)=>require('fs').writeFileSync(D+'c.html',s);
html(`<body style="margin:0;display:flex;background:#fff"><div style="width:840px;height:600px;background:url(wide.png) 50% 50%/cover"></div><img src="panel.png" style="width:339px;height:600px;border-left:1px solid #b5bec8;object-fit:cover;object-position:left">`);
await p.goto('file://'+D+'c.html');await p.waitForTimeout(400);await p.screenshot({path:D+'wide_out.png'});
// 3. hover picture
p=await b.newPage({viewport:{width:300,height:200},deviceScaleFactor:4});
html(`<body style="margin:0;width:300px;height:200px;background:url(clip.png) 0 0/cover;font:600 14px -apple-system,'Segoe UI',sans-serif;color:#22303c">
<div style="position:absolute;left:52px;top:12px;width:196px;height:28px;box-sizing:border-box;background:#fff;border:2px solid #0a78b5;border-radius:5px;display:flex;align-items:center;gap:8px;padding:0 9px">
<svg width="14" height="14" viewBox="0 0 14 14" fill="none" stroke="#22303c" stroke-width="1.8" stroke-linecap="round"><circle cx="6" cy="6" r="4.3"/><path d="M9.3 9.3 12.7 12.7"/></svg>312 rpm motor</div>`);
await p.goto('file://'+D+'c.html');await p.waitForTimeout(400);await p.screenshot({path:D+'clip_out.png'});await b.close()})();

# GTL smoke test. Run before every push:  pip install playwright && python -m playwright install chromium && python3 tests/smoke.py
# Uses a fresh browser (no saved data) at a phone size. Must print ALL PASS.
import asyncio, json, os, sys
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL='file://'+os.path.join(ROOT,'index.html')
from playwright.async_api import async_playwright

# Each check is plain JS run in the page; it returns true when the app behaves.
# setClock(iso) pins "now" so after-midnight and month rules can be tested on any day.
PRE = """window.__RD=window.__RD||Date; window.setClock=iso=>{ const RD=window.__RD, f=new RD(iso).getTime(); window.Date=class extends RD{ constructor(...a){ a.length?super(...a):super(f); } static now(){ return f; } }; };
window.clearClock=()=>{ window.Date=window.__RD; };
window.fresh=()=>{ localStorage.clear(); S=load(); S.sync={harry20261201:true,dec200:true}; S.owed=1000; S.income=[]; S.out=[]; S.off=[]; S.checks={}; S.tradeBal=[]; S.startDate=null; tab='today'; editing=null; save(); render(); };"""

CHECKS = [
 ('loads_today', """(()=>{ fresh(); return document.querySelector('h1').textContent.includes('GTL'); })()"""),
 ('harry_paid_first', """(()=>{ fresh(); setClock('2026-12-15T12:00:00'); render(); document.getElementById('inAmt').value='50'; addIncome();
    const d=computeAll().byDay[todayKey()]; clearClock(); return Math.round(d.alloc.harry)===50 && d.alloc.gas===0; })()"""),
 ('bonus_split', """(()=>{ fresh(); setClock('2026-12-15T12:00:00'); render(); document.getElementById('inAmt').value='228'; addIncome();
    const d=computeAll().byDay[todayKey()]; clearClock(); return d.bonus===100 && d.alloc.harry===65+50 && d.alloc.yours===7+50; })()"""),
 ('dta_all_to_harry', """(()=>{ fresh(); setClock('2026-12-15T12:00:00'); src='DTA'; render(); document.getElementById('inAmt').value='100'; addIncome(); src='DoorDash';
    const d=computeAll().byDay[todayKey()]; clearClock(); return d.alloc.harry===100 && d.earned===0; })()"""),
 ('after_midnight_counts_as_night_before', """(()=>{ fresh(); setClock('2026-12-16T00:30:00'); render(); document.getElementById('inAmt').value='40'; addIncome();
    const ok=S.income[0].date==='2026-12-15' && appDow()===2; clearClock(); return ok; })()"""),
 ('future_date_refused', """(()=>{ fresh(); render(); document.getElementById('inAmt').value='40'; document.getElementById('inDate').value='2099-01-01'; addIncome(); return S.income.length===0; })()"""),
 ('undo_income', """(()=>{ fresh(); render(); document.getElementById('inAmt').value='40'; addIncome(); undoEntry('income',S.income[0].id); return S.income.length===0; })()"""),
 ('harry_payment_lowers_owed_and_undo', """(()=>{ fresh(); render(); document.getElementById('outAmt').value='200'; document.getElementById('outPile').value='harry'; addOut();
    const a=S.owed===800; undoEntry('out',S.out[0].id); return a && S.owed===1000; })()"""),
 ('bad_edit_keeps_owed', """(()=>{ fresh(); render(); document.getElementById('outAmt').value='200'; document.getElementById('outPile').value='harry'; addOut();
    editing={kind:'out',id:S.out[0].id}; tab='history'; render(); document.getElementById('edAmt').value='300'; document.getElementById('edDate').value='2099-01-01'; saveEdit();
    const ok=S.owed===800 && S.out[0].amount===200; editing=null; tab='today'; render(); return ok; })()"""),
 ('edit_keeps_unknown_tag', """(()=>{ fresh(); S.out.push({id:'o1',date:todayKey(),amount:10,pile:'yours',note:'',tag:'Old tag'}); editing={kind:'out',id:'o1'}; tab='history'; render();
    saveEdit(); const ok=S.out[0].tag==='Old tag'; tab='today'; render(); return ok; })()"""),
 ('apostrophe_tag_works', """(()=>{ fresh(); S.tags=["Woody's lunch",'Gas']; render(); pickTagI(0); return outTag==="Woody's lunch"; })()"""),
 ('typed_amount_survives_redraw', """(()=>{ fresh(); document.getElementById('inAmt').value='77'; src='Spark'; render(); return document.getElementById('inAmt').value==='77'; })()"""),
 ('plan_check_lands_on_app_day', """(()=>{ fresh(); setClock('2026-12-17T01:00:00'); planDow=appDow(); tab='plan'; render(); toggleBlock(0);
    const ok=planDow===3 && (S.checks['2026-12-16']||[]).includes(0); clearClock(); tab='today'; render(); return ok; })()"""),
 ('trading_one_balance_no_fake_profit', """(()=>{ fresh(); setClock('2026-12-15T12:00:00'); tab='week'; render(); document.getElementById('tbAmt').value='500'; saveTradeBal();
    const txt=document.getElementById('app').textContent; clearClock(); tab='today'; render(); return /This month\\s*save one more balance/.test(txt); })()"""),
 ('trading_month_from_last_balance', """(()=>{ fresh(); S.tradeBal=[{date:'2026-11-28',bal:450}]; setClock('2026-12-15T12:00:00'); tab='week'; render();
    document.getElementById('tbAmt').value='500'; saveTradeBal(); const txt=document.getElementById('app').textContent; clearClock(); tab='today'; render(); return txt.includes('up $50.00'); })()"""),
 ('harry_ledger_matches_owed', """(()=>{ fresh(); S.owed=3300; S.rentAdded=['2026-12']; setClock('2027-01-05T12:00:00'); render(); addRent('2027-01');
    const L=harryLedger(), charged=L.reduce((t,x)=>t+x[2],0), paid=harryRecord().reduce((t,r)=>t+r.amount,0); clearClock(); return S.owed===4175 && r2(charged-paid)===4175; })()"""),
 ('broken_storage_kept', """(()=>{ const keep=localStorage.getItem(KEY); localStorage.removeItem(KEY+'_broken'); localStorage.setItem(KEY,'{"piles":[bad');
    load(); const ok=localStorage.getItem(KEY+'_broken')==='{"piles":[bad'; localStorage.setItem(KEY,keep); localStorage.removeItem(KEY+'_broken'); return ok; })()"""),
 ('restore_cleans_backup', """new Promise(done=>{ fresh(); const keep=JSON.stringify(S);
    const d={piles:S.piles,income:[{id:"a');x('",date:todayKey(),amount:'100',source:'Spark'},{id:'b',date:'nope',amount:5}],out:[],owed:'900',tags:['Gas'],promise:{amount:'300',start:'x',due:todayKey()}};
    const inp={files:[new File([JSON.stringify(d)],'b.json')],value:'x'}; importData(inp);
    setTimeout(()=>{ const ok=S.income.length===1 && S.income[0].id==='ax' && S.income[0].amount===100 && S.owed===900 && S.promise.amount===300 && inp.value==='';
      S=JSON.parse(keep); save(); render(); done(ok); },300); })"""),
 ('chips_work_with_keyboard', """(()=>{ fresh(); const c=document.querySelectorAll('.chip')[1]; c.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true}));
    return c.getAttribute('role')==='button' && src===SOURCES[1] && document.getElementById('toast').getAttribute('aria-live')==='polite'; })()"""),
 ('every_tab_renders', """(()=>{ fresh(); for(const t of ['plan','week','history','setup','today']){ tab=t; render(); } return true; })()"""),
 ('backup_nudge_after_10_entries_then_hides', """(()=>{ fresh(); setClock('2026-12-15T12:00:00'); S.lastBackup=null; for(let i=0;i<10;i++) S.income.push({id:'n'+i,date:'2026-12-1'+(i%5),amount:10,source:'DoorDash'}); render();
    const shown=document.getElementById('app').textContent.includes('No backup yet'); window.__sh=navigator.share; navigator.canShare=()=>true; navigator.share=()=>Promise.resolve(); exportData(); render();
    const gone=!document.getElementById('app').textContent.includes('No backup yet') && S.lastBackup==='2026-12-15'; setClock('2026-12-23T12:00:00'); render(); const back=document.getElementById('app').textContent.includes('Last backup was 8 days ago');
    clearClock(); delete navigator.canShare; navigator.share=window.__sh; return shown && gone && back; })()"""),
 ('no_backup_nudge_when_little_data', """(()=>{ fresh(); S.lastBackup=null; S.income.push({id:'a',date:todayKey(),amount:10,source:'DoorDash'}); render(); return !document.getElementById('app').textContent.includes('No backup yet'); })()"""),
 ('csv_has_every_row_and_blocks_formulas', """(()=>{ fresh(); S.income=[{id:'a',date:'2026-12-02',amount:50,source:'DoorDash'}]; S.out=[{id:'b',date:'2026-12-01',amount:12.5,pile:'gas',note:'=HYPERLINK(1)',tag:'Gas'}]; S.tradeBal=[{date:'2026-12-03',bal:400}];
    const c=csvText().split(String.fromCharCode(10)); return c.length===4 && c[0]==='"date","type","amount","source_or_pile","tag","note"' && c[1].startsWith('"2026-12-01","out","12.5"') && c[1].includes("'=HYPERLINK(1)") && c[2].includes('"in","50","DoorDash"') && c[3].includes('"trading balance","400"'); })()"""),
 ('csv_button_in_setup', """(()=>{ fresh(); tab='setup'; render(); const ok=[...document.querySelectorAll('button')].some(b=>b.textContent.includes('Save spreadsheet (CSV)')); tab='today'; render(); return ok; })()"""),
]

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox'])
        ctx = await b.new_context(viewport={'width':390,'height':844}, device_scale_factor=2)
        pg = await ctx.new_page(); errs=[]; r={}
        pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('dialog', lambda d: asyncio.ensure_future(d.accept()))
        await pg.goto(URL); await pg.wait_for_timeout(1500)
        await pg.evaluate(PRE)
        for name, js in CHECKS:
            try: r[name] = await pg.evaluate(js)
            except Exception as e: r[name] = False; errs.append(name+': '+str(e))
        r['no_sideways_scroll'] = await pg.evaluate("document.documentElement.scrollWidth<=window.innerWidth")
        r['errors'] = errs
        print(json.dumps(r, indent=1)); await b.close()
        bad = [k for k,v in r.items() if v is False]
        print('FAILED:', bad) if bad or errs else print('ALL PASS')
        sys.exit(1 if bad or errs else 0)
asyncio.run(main())

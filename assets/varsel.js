/* PowCheck-varsel: knappen ved siden av hvert sted og skjemaet for varsel på e-post. Felles for Alpene og Norge.
   API er adressen til mottakeren (varsel/server/). Er den tom, vises ingenting på sidene; legg til ?varsel=test i adressen for å
   se knappen og skjemaet uten at noe sendes. Regelen for når et varsel går, står også i varsel/server/varsel-privat/lib.php. */
const Varsel=(()=>{
  const API='https://varsel.powcheck.no/';
  const DAGER=[1,2,3,5,7,10], CM=[5,10,20,30,50], MIN_MODELLER=3;
  const test=(()=>{ try{ return new URLSearchParams(location.search).get('varsel')==='test'; }catch(e){ return false; } })();
  const on=!!API||test;
  const BELL='M8 1.6a.9.9 0 0 0-.9.9v.4A4.1 4.1 0 0 0 3.9 6.900v2.500L2.700 11.300a.6.6 0 0 0 .5.9h9.600a.6.6 0 0 0 .5-.9L12.100 9.400V6.900a4.100 4.100 0 0 0-3.200-4v-.4a.9.9 0 0 0-.9-.9ZM6.300 13.200a1.750 1.750 0 0 0 3.400 0Z';
  // Median av modellene som dekker hele perioden (minst tre), i cm. blokker: {modell:[cm per 12 timer]}
  function median(blokker,dogn){ const n=dogn*2, xs=[];
    for(const b of Object.values(blokker||{})){ if(!Array.isArray(b)||b.length<n) continue; const d=b.slice(0,n); if(d.some(v=>v==null)) continue; xs.push(d.reduce((s,v)=>s+ +v,0)); }
    if(xs.length<MIN_MODELLER) return null; xs.sort((a,b)=>a-b); const m=xs.length>>1; return xs.length%2? xs[m] : (xs[m-1]+xs[m])/2; }
  const mk=(tag,cls,txt)=>{ const e=document.createElement(tag); if(cls) e.className=cls; if(txt!=null) e.textContent=txt; return e; };
  function bell(){ const NS='http://www.w3.org/2000/svg', s=document.createElementNS(NS,'svg'), p=document.createElementNS(NS,'path'); s.setAttribute('viewBox','0 0 16 16'); s.setAttribute('aria-hidden','true'); p.setAttribute('d',BELL); s.append(p); return s; }
  // o: {key, navn, omrade:'alpene'|'norge', lang, blokker, liten}
  function knapp(o){ if(!on) return ''; const en=o.lang==='en', b=mk('button','vbtn'+(o.liten? ' mini' : '')); b.type='button'; b.append(bell());
    if(!o.liten) b.append(en? 'Alert me' : 'Varsle meg');
    b.title=en? `Email alert for new snow in ${o.navn}` : `Varsel på e-post om nysnø i ${o.navn}`; b.setAttribute('aria-label',b.title);
    b.onclick=e=>{ e.stopPropagation(); apne(o); }; return b; }
  let dlg=null;
  function apne(o){ const en=o.lang==='en', L=(no,e)=>en? e : no; if(dlg) dlg.remove(); dlg=mk('dialog','vdlg'); dlg.setAttribute('aria-labelledby','v-tittel');
    let dogn=3; const f=mk('form'), h=mk('h3',null,o.navn), x=mk('button','vx','✕'); f.noValidate=true; h.id='v-tittel'; x.type='button'; x.setAttribute('aria-label',L('Lukk','Close')); x.onclick=()=>dlg.close();
    const hd=mk('div','vh'), ht=mk('div'); ht.append(mk('div','vk','PowCheck alert'),h); hd.append(ht,x);
    const chips=(vals,txt,cur,set)=>{ const w=mk('div','vchips'); for(const v of vals){ const b=mk('button','chip',txt(v)); b.type='button'; b.dataset.v=v; b.onclick=()=>set(v); w.append(b); } w.vis=v=>{ for(const b of w.children) b.setAttribute('aria-pressed',String(+b.dataset.v===v)); }; w.vis(cur); return w; };
    const cm=mk('input'); cm.type='number'; cm.min=1; cm.max=200; cm.step=1; cm.value=20; cm.inputMode='numeric'; cm.id='v-cm';
    const cmL=mk('label',null,L('Minst så mye nysnø','At least this much new snow')); cmL.htmlFor='v-cm'; const cmW=mk('div','vcm'), cmC=chips(CM,v=>`${v} cm`,20,v=>{ cm.value=v; vis(); }); cmW.append(cm,mk('span',null,'cm'),cmC);
    const dL=mk('div','vl',L('I løpet av de neste','Within the next')), dC=chips(DAGER,v=>v===1? L('1 døgn','1 day') : L(`${v} døgn`,`${v} days`),dogn,v=>{ dogn=v; vis(); }); dC.setAttribute('role','group'); dC.setAttribute('aria-label',dL.textContent);
    const na=mk('p','vna'), ep=mk('input'); ep.type='email'; ep.id='v-epost'; ep.autocomplete='email'; ep.maxLength=190; ep.placeholder=L('din@epost.no','you@example.com'); const eL=mk('label',null,L('E-posten din','Your email')); eL.htmlFor='v-epost';
    const hp=mk('input','vhp'); hp.name='nettside'; hp.tabIndex=-1; hp.autocomplete='off'; hp.setAttribute('aria-hidden','true');
    const send=mk('button','vsend',L('Lag varsel','Create alert')); send.type='submit'; const msg=mk('p','vmsg'); msg.setAttribute('role','status');
    const pv=mk('details','vpv'); pv.append(mk('summary',null,L('Slik virker det, og slik bruker vi e-posten din','How it works, and how we use your email')),
      mk('p',null,L('Vi sjekker varselet etter hver oppdatering, kl. 07:30 og 19:05 fra november til mars, og bruker medianen av værmodellene som dekker hele perioden. Tallet kan derfor avvike litt fra kartet, som kan vise en annen kilde. Etter et varsel venter vi til perioden er over før du kan få et nytt for samme valg.','We check your alert after every update, at 07:30 and 19:05 (Oslo time) from November to March, using the median of the weather models that cover the whole period. The figure can therefore differ slightly from the map, which may show another source. After an alert we wait until the period is over before you can get a new one for the same choice.')),
      mk('p',null,L('ANOLA GEO AS (org.nr. 926 998 579) lagrer e-posten, stedet og valgene dine bare for å sende varslene, med ditt samtykke. Du kan slette alt med lenken i hver e-post. Ubekreftede varsler slettes etter to døgn og resten 1. juni. E-postene har ingen sporing, og adressen deles ikke med annonsører. Du kan klage til Datatilsynet.','ANOLA GEO AS (Norwegian org. no. 926 998 579) stores your email, the place and your choices only to send the alerts, with your consent. You can delete everything with the link in every email. Unconfirmed alerts are deleted after two days and the rest on 1 June. The emails contain no tracking, and your address is not shared with advertisers. You can complain to the Norwegian Data Protection Authority (Datatilsynet).')),(()=>{ const p=mk('p'), a=mk('a',null,L('Les mer om personvern','Read more about privacy')); a.href='/personvern/?lang='+(en? 'en' : 'no'); a.target='_blank'; a.rel='noopener'; p.append(a); return p; })());
    const vis=()=>{ cmC.vis(+cm.value); dC.vis(dogn); const v=median(o.blokker,dogn), t=v==null? null : v<.5? '0' : v<10? String(Math.round(v*2)/2) : String(Math.round(v)), p=dogn===1? L('neste døgn','next 24 hours') : L(`neste ${dogn} døgn`,`next ${dogn} days`);
      na.textContent=v==null? L('Ingen varsel for denne perioden akkurat nå.','No forecast for this period right now.') : L(`Akkurat nå er det varslet ${t.replace('.',',')} cm ${p}.`,`Right now ${t} cm is forecast for the ${p}.`)+(+cm.value>0&&v>=+cm.value? L(' Du får derfor varsel kort tid etter at du har bekreftet.',' You will therefore get an alert shortly after confirming.') : ''); };
    cm.oninput=vis; vis();
    const si=(t,feil)=>{ msg.textContent=t; msg.classList.toggle('feil',!!feil); };
    const FEIL={epost:L('Sjekk e-postadressen.','Check the email address.'),valg:L('Velg mellom 1 og 200 cm.','Choose between 1 and 200 cm.'),mange:L('For mange forsøk. Prøv igjen i morgen.','Too many attempts. Try again tomorrow.')};
    f.onsubmit=async e=>{ e.preventDefault(); const c=+cm.value; if(!(Number.isInteger(c)&&c>=1&&c<=200)){ si(FEIL.valg,true); cm.focus(); return; }
      if(!ep.value.trim()||!ep.checkValidity()){ si(FEIL.epost,true); ep.focus(); return; }
      if(!API){ si(L('Forhåndsvisning: varsler er ikke slått på ennå, og ingenting er sendt.','Preview: alerts are not switched on yet, and nothing was sent.')); return; }
      send.disabled=true; si(L('Sender …','Sending …'));
      try{ const r=await fetch(API,{method:'POST',body:new URLSearchParams({sted:o.key,omrade:o.omrade,cm:c,dogn,epost:ep.value.trim(),sprak:en? 'en' : 'no',nettside:hp.value})}), d=await r.json();
        if(d.ok){ f.replaceChildren(hd,mk('p','vok',L(`Nesten ferdig. Vi har sendt en e-post til ${ep.value.trim()}. Trykk på lenken i den for å slå på varselet. Finner du den ikke, se i søppelposten.`,`Almost done. We have sent an email to ${ep.value.trim()}. Click the link in it to switch on the alert. If you cannot find it, check your spam folder.`))); return; }
        si(FEIL[d.feil]||L('Det gikk ikke. Prøv igjen senere.','That did not work. Try again later.'),true); }
      catch(_){ si(L('Får ikke kontakt med varseltjenesten. Prøv igjen senere.','Cannot reach the alert service. Try again later.'),true); }
      send.disabled=false; };
    const row=(...e)=>{ const d=mk('div','vr'); d.append(...e); return d; };
    f.append(hd,row(cmL,cmW),row(dL,dC),na,row(eL,ep),hp,send,msg,pv); dlg.append(f); dlg.onclick=e=>{ if(e.target===dlg) dlg.close(); }; dlg.onclose=()=>{ dlg?.remove(); dlg=null; };
    document.body.append(dlg); dlg.showModal(); }
  // ?sted=nøkkel i adressen (lenkene i e-postene) åpner stedet
  const fraLenke=()=>{ try{ return new URLSearchParams(location.search).get('sted'); }catch(e){ return null; } };
  return {on,knapp,median,fraLenke};
})();

/* PowCheck: fargene for snømengde, felles for Alpene og Norge. Hvert trinn gjelder fra tallet og opp til neste trinn, og samme
   farge betyr alltid samme antall cm, uansett periode, kilde og kart. Endres filen, må ?v= økes på begge sidene. */
const Farger = (() => {
  const TRINN = [[1,[178,232,250],.62],[3,[104,203,246],.74],[5,[38,158,238],.82],[10,[20,98,214],.85],[15,[82,84,222],.88],
    [20,[142,78,222],.89],[30,[208,70,212],.91],[50,[236,52,120],.92],[75,[250,116,40],.94],[100,[255,204,40],.96]];
  const DYBDE = [5,10,25,50,75,100,150,200,250,300]; // målt snødybde: samme farger, andre tall
  // Punkter for interpolasjon: flat farge i hele trinnet og en kort, myk overgang (siste sjettedel) til neste
  const punkter = [[0,[...TRINN[0][1],0]],[.5,[...TRINN[0][1],.3]]];
  TRINN.forEach(([v,c,a],i) => { punkter.push([v,[...c,a]]); const n = TRINN[i+1]; if (n) punkter.push([n[0]-(n[0]-v)/6,[...c,a]]); });
  const trinn = (v,d) => { const T = d ? DYBDE : TRINN.map(t => t[0]); let i = -1; while (i+1 < T.length && v >= T[i+1]) i++; return i; };
  const lys = c => { const f = x => { x /= 255; return x <= .03928 ? x/12.92 : ((x+.055)/1.055)**2.4; }; return .2126*f(c[0])+.7152*f(c[1])+.0722*f(c[2]); };
  const tekst = c => { const l = lys(c); return 1.05/(l+.05) > (l+.05)/(.0075+.05) ? '#fff' : '#0c1622'; };
  return {
    punkter,
    dybde: v => { const i = Math.max(0,trinn(v,true)); return [...TRINN[i][1],TRINN[i][2]]; },
    // Farge på en tabellrute: hele trinnet, med tekstfargen som leses best oppå
    rute(td,v) { const i = trinn(v); if (v < .5) return; const c = TRINN[Math.max(0,i)][1]; td.style.background = `rgb(${c})`; td.style.color = tekst(c); },
    legende(el,en,d) { const key = `${en}|${!!d}`; if (el.dataset.k === key) return; el.dataset.k = key; el.replaceChildren();
      el.setAttribute('role','img'); el.setAttribute('aria-label', d ? (en ? 'Colour scale: snow depth in cm' : 'Fargeskala: snødybde i cm') : (en ? 'Colour scale: snow in cm' : 'Fargeskala: snø i cm'));
      const u = document.createElement('span'); u.className = 'su'; u.textContent = 'cm'; el.append(u);
      TRINN.forEach(([v,c],i) => { const b = document.createElement('span'), t = d ? DYBDE[i] : v; b.textContent = t + (i === TRINN.length-1 ? '+' : ''); b.style.background = `rgb(${c})`; b.style.color = tekst(c); el.append(b); }); }
  };
})();

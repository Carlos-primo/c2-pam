// Peças compartilhadas pelo conversor e pela prévia.
const fs = require('fs');
const path = require('path');

const FONTES_DIR = path.join(__dirname, '..', 'assets', 'fontes');
const FONTES = JSON.parse(fs.readFileSync(path.join(FONTES_DIR, 'fontes.json'), 'utf8'));
delete FONTES._comentario;

function acharChrome() {
  const c = [
    process.env.CHROME_PATH,
    'C:/Program Files/Google/Chrome/Application/chrome.exe',
    'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe',
    'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
    'C:/Program Files/Microsoft/Edge/Application/msedge.exe',
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
    '/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser',
  ].filter(Boolean);
  const achado = c.find(p => fs.existsSync(p));
  if (!achado) throw new Error('Chrome ou Edge não encontrado. Defina CHROME_PATH com o caminho do executável.');
  return achado;
}

// família + peso do CSS -> { face, bold, file } do PowerPoint (peso mais próximo disponível)
function mapearFonte(familia, peso) {
  const fam = Object.keys(FONTES).find(f => f.toLowerCase() === familia.toLowerCase());
  if (!fam) return { face: familia, bold: peso >= 600, file: null, desconhecida: true };
  const pesos = Object.keys(FONTES[fam]).map(Number);
  const p = pesos.reduce((a, b) => (Math.abs(b - peso) < Math.abs(a - peso) ? b : a));
  return { bold: false, ...FONTES[fam][String(p)] };
}

// face do PowerPoint (+ negrito) -> arquivo .ttf, para QA e prévia
function arquivoDaFace(face, bold) {
  for (const fam of Object.keys(FONTES)) {
    for (const v of Object.values(FONTES[fam])) {
      if (v.face === face && !!v.bold === !!bold) return v.file;
    }
  }
  return null;
}

// ---------- animações (p:timing) ----------
// entr: [{ id, sp, delay, dur, tipo: 'subir'|'fade', dx, dy }]  (dx/dy em fração do slide)
// loops: [{ id, delay, meio, opacidade }]  pisca com Transparência, repete até o fim do slide
function timingXml(entr, loops) {
  if (!entr.length && !loops.length) return '';
  let id = 4;
  const tgt = sp => `<p:tgtEl><p:spTgt spid="${sp}"/></p:tgtEl>`;
  const pars = [];
  let primeiro = true;
  const tipoNo = () => { const t = primeiro ? 'afterEffect' : 'withEffect'; primeiro = false; return t; };
  const bld = new Set();
  for (const e of entr) {
    if (e.sp) bld.add(e.id);
    const vis = `<p:set><p:cBhvr><p:cTn id="${++id}" dur="1" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst></p:cTn>${tgt(e.id)}<p:attrNameLst><p:attrName>style.visibility</p:attrName></p:attrNameLst></p:cBhvr><p:to><p:strVal val="visible"/></p:to></p:set>`;
    const filtro = e.tipo === 'revelar' ? `wipe(${e.dir || 'down'})` : 'fade';
    const fade = `<p:animEffect transition="in" filter="${filtro}"><p:cBhvr><p:cTn id="${++id}" dur="${Math.round(e.dur)}"/>${tgt(e.id)}</p:cBhvr></p:animEffect>`;
    let mov = '';
    let preset = 10, sub = 0;
    if (e.tipo === 'revelar') { preset = 22; sub = { down: 1, up: 4, right: 8, left: 2 }[e.dir] || 1; } // "Revelar" (Wipe)
    if (e.tipo === 'subir') {
      preset = 42; // "Flutuar para dentro"
      const eixo = (attr, off) => `<p:anim calcmode="lin" valueType="num"><p:cBhvr><p:cTn id="${++id}" dur="${Math.round(e.dur)}" decel="100000" fill="hold"/>${tgt(e.id)}<p:attrNameLst><p:attrName>${attr}</p:attrName></p:attrNameLst></p:cBhvr><p:tavLst><p:tav tm="0"><p:val><p:strVal val="#${attr}${off}"/></p:val></p:tav><p:tav tm="100000"><p:val><p:strVal val="#${attr}"/></p:val></p:tav></p:tavLst></p:anim>`;
      const fmt = v => (v ? (v > 0 ? '+' : '') + v.toFixed(4) : '');
      mov = eixo('ppt_x', fmt(e.dx)) + eixo('ppt_y', fmt(e.dy));
    }
    pars.push(`<p:par><p:cTn id="${++id}" presetID="${preset}" presetClass="entr" presetSubtype="${sub}" fill="hold" grpId="0" nodeType="${tipoNo()}"><p:stCondLst><p:cond delay="${Math.round(e.delay)}"/></p:stCondLst><p:childTnLst>${vis}${fade}${mov}</p:childTnLst></p:cTn></p:par>`);
  }
  for (const l of loops) {
    const op = l.opacidade.toFixed(2);
    pars.push(`<p:par><p:cTn id="${++id}" presetID="9" presetClass="emph" presetSubtype="0" repeatCount="indefinite" autoRev="1" fill="hold" grpId="1" nodeType="${tipoNo()}"><p:stCondLst><p:cond delay="${Math.round(l.delay)}"/></p:stCondLst><p:childTnLst>` +
      `<p:set><p:cBhvr><p:cTn id="${++id}" dur="${Math.round(l.meio)}" fill="hold"/>${tgt(l.id)}<p:attrNameLst><p:attrName>style.opacity</p:attrName></p:attrNameLst></p:cBhvr><p:to><p:strVal val="${op}"/></p:to></p:set>` +
      `<p:animEffect filter="image" prLst="opacity: ${op}"><p:cBhvr rctx="IE"><p:cTn id="${++id}" dur="${Math.round(l.meio)}" fill="hold"/>${tgt(l.id)}</p:cBhvr></p:animEffect>` +
      `</p:childTnLst></p:cTn></p:par>`);
  }
  const bldLst = bld.size ? `<p:bldLst>${[...bld].map(s => `<p:bldP spid="${s}" grpId="0" animBg="1"/>`).join('')}</p:bldLst>` : '';
  return `<p:timing><p:tnLst><p:par><p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot"><p:childTnLst>` +
    `<p:seq concurrent="1" nextAc="seek"><p:cTn id="2" dur="indefinite" nodeType="mainSeq"><p:childTnLst>` +
    `<p:par><p:cTn id="3" fill="hold"><p:stCondLst><p:cond delay="indefinite"/><p:cond evt="onBegin" delay="0"><p:tn val="2"/></p:cond></p:stCondLst><p:childTnLst>` +
    `<p:par><p:cTn id="4" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>${pars.join('')}</p:childTnLst></p:cTn></p:par>` +
    `</p:childTnLst></p:cTn></p:par>` +
    `</p:childTnLst></p:cTn><p:prevCondLst><p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst><p:nextCondLst><p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst></p:seq>` +
    `</p:childTnLst></p:cTn></p:par></p:tnLst>${bldLst}</p:timing>`;
}

module.exports = { FONTES_DIR, FONTES, acharChrome, mapearFonte, arquivoDaFace, timingXml };

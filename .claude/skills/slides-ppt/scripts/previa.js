#!/usr/bin/env node
// Prévia de conferência: redesenha o .pptx gerado no navegador (imagens + caixas de texto com as
// fontes reais e a mesma regra de linha de base do PowerPoint) e põe lado a lado com o print do HTML.
// Não substitui abrir no PowerPoint, mas pega erro de posição, quebra de linha, fonte e texto faltando.
//
// Uso: node previa.js --pptx <arquivo.pptx> --trabalho <pasta do converter> [--slides 1,3,5]
// Saída: <trabalho>/previa/comparar-NN.jpg (HTML em cima, PPT embaixo) e diferenca.json
const fs = require('fs');
const path = require('path');
const { pathToFileURL } = require('url');
const JSZip = require('jszip');
const sharp = require('sharp');
const puppeteer = require('puppeteer-core');
const { DOMParser } = require('@xmldom/xmldom');
const { FONTES_DIR, FONTES, acharChrome } = require('./comum');

const A = {};
for (let i = 2; i < process.argv.length; i++) A[process.argv[i].replace(/^--/, '')] = process.argv[++i];
if (!A.pptx || !A.trabalho) { console.error('Uso: node previa.js --pptx <arquivo> --trabalho <pasta>'); process.exit(1); }
const OUT = path.join(A.trabalho, 'previa');
fs.mkdirSync(OUT, { recursive: true });
const EMU = 9525;
const pad = n => String(n).padStart(2, '0');
const esc = s => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

const kids = (el, nome) => { const o = []; for (let c = el && el.firstChild; c; c = c.nextSibling) if (c.nodeName === nome) o.push(c); return o; };
const kid = (el, nome) => kids(el, nome)[0];
const fundo = (el, nome) => el && el.getElementsByTagName(nome)[0];

function corXml(el) { // a:srgbClr com alpha opcional -> rgba()
  const c = fundo(el, 'a:srgbClr');
  if (!c) return null;
  const h = c.getAttribute('val');
  const al = fundo(c, 'a:alpha');
  const a = al ? +al.getAttribute('val') / 100000 : 1;
  return `rgba(${parseInt(h.slice(0, 2), 16)},${parseInt(h.slice(2, 4), 16)},${parseInt(h.slice(4, 6), 16)},${a})`;
}

function fontFaces() {
  let css = '';
  for (const fam of Object.keys(FONTES)) for (const v of Object.values(FONTES[fam])) {
    css += `@font-face{font-family:"${v.face}";font-weight:${v.bold ? 700 : 400};src:url("${pathToFileURL(path.join(FONTES_DIR, v.file)).href}")}\n`;
  }
  return css;
}

(async () => {
  const zip = await JSZip.loadAsync(fs.readFileSync(A.pptx));
  const pres = new DOMParser().parseFromString(await zip.file('ppt/presentation.xml').async('string'), 'text/xml');
  const sz = fundo(pres, 'p:sldSz');
  const W = Math.round(+sz.getAttribute('cx') / EMU), H = Math.round(+sz.getAttribute('cy') / EMU);
  const total = Object.keys(zip.files).filter(f => /^ppt\/slides\/slide\d+\.xml$/.test(f)).length;
  const lista = A.slides ? A.slides.split(',').map(Number) : [...Array(total)].map((_, i) => i + 1);

  const browser = await puppeteer.launch({ executablePath: acharChrome(), headless: true, args: ['--allow-file-access-from-files', '--force-color-profile=srgb'] });
  const page = await browser.newPage();
  await page.setViewport({ width: W, height: H, deviceScaleFactor: 1 });
  const dif = [];

  for (const i of lista) {
    const xml = new DOMParser().parseFromString(await zip.file(`ppt/slides/slide${i}.xml`).async('string'), 'text/xml');
    const relsXml = await zip.file(`ppt/slides/_rels/slide${i}.xml.rels`).async('string');
    const rels = {};
    for (const m of relsXml.matchAll(/Id="([^"]+)"[^>]*Target="([^"]+)"/g)) rels[m[1]] = m[2];
    const tree = fundo(xml, 'p:spTree');
    let html = '';
    for (let el = tree.firstChild; el; el = el.nextSibling) {
      if (el.nodeName !== 'p:pic' && el.nodeName !== 'p:sp') continue;
      const off = fundo(el, 'a:off'), ext = fundo(el, 'a:ext');
      if (!off || !ext) continue;
      const x = +off.getAttribute('x') / EMU, y = +off.getAttribute('y') / EMU, w = +ext.getAttribute('cx') / EMU, h = +ext.getAttribute('cy') / EMU;
      if (el.nodeName === 'p:pic') {
        const rid = fundo(el, 'a:blip').getAttribute('r:embed');
        const alvo = path.posix.normalize(path.posix.join('ppt/slides', rels[rid]));
        const b64 = await zip.file(alvo).async('base64');
        const mime = /\.png$/i.test(alvo) ? 'image/png' : 'image/jpeg';
        html += `<img style="position:absolute;left:${x}px;top:${y}px;width:${w}px;height:${h}px" src="data:${mime};base64,${b64}">`;
        continue;
      }
      const tx = fundo(el, 'p:txBody');
      if (!tx) continue;
      let ps = '';
      for (const p of kids(tx, 'a:p')) {
        const pPr = kid(p, 'a:pPr');
        const algn = pPr && pPr.getAttribute('algn');
        const lnPts = pPr && fundo(pPr, 'a:spcPts');
        const lh = lnPts ? +lnPts.getAttribute('val') / 100 / 0.75 : null;
        let runs = '';
        for (const r of kids(p, 'a:r')) {
          const rp = kid(r, 'a:rPr');
          const t = kid(r, 'a:t');
          const sz = +rp.getAttribute('sz') / 100 / 0.75;
          const spc = rp.getAttribute('spc') ? +rp.getAttribute('spc') / 100 / 0.75 : 0;
          const face = fundo(rp, 'a:latin').getAttribute('typeface');
          let st = `font-family:'${face}';font-size:${sz}px;letter-spacing:${spc}px;font-weight:${rp.getAttribute('b') === '1' ? 700 : 400};font-style:${rp.getAttribute('i') === '1' ? 'italic' : 'normal'};`;
          const gf = kid(rp, 'a:gradFill');
          if (gf) {
            const stops = kids(fundo(gf, 'a:gsLst'), 'a:gs').map(g => `${corXml(g)} ${+g.getAttribute('pos') / 1000}%`);
            const ang = +fundo(gf, 'a:lin').getAttribute('ang') / 60000 + 90;
            st += `background:linear-gradient(${ang}deg,${stops.join(',')});-webkit-background-clip:text;background-clip:text;color:transparent;`;
          } else st += `color:${corXml(kid(rp, 'a:solidFill')) || '#fff'};`;
          const gl = fundo(rp, 'a:glow');
          if (gl) st += `text-shadow:0 0 ${(+gl.getAttribute('rad') / 12700 / 0.75) * 1.4}px ${corXml(gl)};`;
          if (rp.getAttribute('u') && rp.getAttribute('u') !== 'none') st += 'text-decoration:underline;';
          runs += `<span data-sz="${sz}" style="${st}">${esc(t.textContent)}</span>`;
        }
        ps += `<div class="p" data-lh="${lh || ''}" style="text-align:${algn === 'ctr' ? 'center' : algn === 'r' ? 'right' : 'left'};${lh ? `height:${lh}px;line-height:${lh}px;` : ''}">${runs || '&nbsp;'}</div>`;
      }
      html += `<div style="position:absolute;left:${x}px;top:${y}px;width:${w}px;height:${h}px;white-space:pre">${ps}</div>`;
    }
    // gravado em arquivo (e não setContent) para o @font-face conseguir ler as fontes locais
    const pagina = path.join(OUT, `previa-${pad(i)}.html`);
    fs.writeFileSync(pagina, `<!doctype html><html><head><meta charset="utf-8"><style>${fontFaces()}*{margin:0;padding:0}html,body{width:${W}px;height:${H}px;overflow:hidden;background:#000}</style></head><body>${html}</body></html>`);
    await page.goto(pathToFileURL(pagina).href, { waitUntil: 'load' });
    await page.evaluate(async () => { await Promise.all([...document.fonts].map(f => f.load().catch(() => null))); await document.fonts.ready; });
    const falhas = await page.evaluate(() => [...document.fonts].filter(f => f.status === 'error').map(f => f.family));
    if (falhas.length) console.log('Fontes que a prévia não carregou:', [...new Set(falhas)].join(', '));
    // mesma regra de linha de base usada no converter: base = topo da linha + lh * ascendente/(asc+desc)
    await page.evaluate(() => {
      const ctx = document.createElement('canvas').getContext('2d');
      document.querySelectorAll('.p').forEach(p => {
        const lh = parseFloat(p.dataset.lh); if (!lh) return;
        const spans = [...p.querySelectorAll('span')]; if (!spans.length) return;
        const dom = spans.reduce((a, b) => (+b.dataset.sz > +a.dataset.sz ? b : a));
        const cs = getComputedStyle(dom);
        ctx.font = `${cs.fontStyle} ${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
        const m = ctx.measureText('Hg'); const a = m.fontBoundingBoxAscent, d = m.fontBoundingBoxDescent;
        const css = (lh - (a + d)) / 2 + a, ppt = lh * a / (a + d);
        p.style.transform = `translateY(${ppt - css}px)`;
      });
    });
    const prev = path.join(OUT, `previa-${pad(i)}.png`);
    await page.screenshot({ path: prev });
    fs.unlinkSync(pagina);
    const ref = path.join(A.trabalho, 'ref', `ref-${pad(i)}.jpg`);
    if (fs.existsSync(ref)) {
      const a = await sharp(ref).resize(W, H).toBuffer();
      const b = await sharp(prev).resize(W, H).toBuffer();
      await sharp({ create: { width: W, height: H * 2 + 8, channels: 3, background: '#ff3d7f' } })
        .composite([{ input: a, left: 0, top: 0 }, { input: b, left: 0, top: H + 8 }]).jpeg({ quality: 82 }).toFile(path.join(OUT, `comparar-${pad(i)}.jpg`));
      // diferença média (0 = idêntico), em escala reduzida pra ignorar antisserrilhado
      const ra = await sharp(ref).resize(320, 180).greyscale().raw().toBuffer();
      const rb = await sharp(prev).resize(320, 180).greyscale().raw().toBuffer();
      let s = 0; for (let k = 0; k < ra.length; k++) s += Math.abs(ra[k] - rb[k]);
      const pct = +(s / ra.length / 255 * 100).toFixed(2);
      dif.push({ slide: i, diferenca_pct: pct });
      console.log(`slide ${i}: diferença ${pct}%${pct > 3 ? '  << conferir' : ''}`);
    }
  }
  await browser.close();
  fs.writeFileSync(path.join(OUT, 'diferenca.json'), JSON.stringify(dif, null, 1));
  console.log(`Comparações em ${OUT} (HTML em cima, PPT embaixo).`);
})().catch(e => { console.error('ERRO:', e.message); process.exit(1); });

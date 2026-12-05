#!/usr/bin/env node
// Converte uma apresentação HTML (palco fixo, ex.: 1280x720) em PowerPoint.
//
// Como funciona, por slide:
//   1. lê no navegador as animações de entrada de cada bloco animado (.rv) e os loops de piscar;
//   2. mede cada linha de texto (posição da linha de base, fonte, cor, espaçamento);
//   3. tira "fotos" sem texto: o fundo do slide (tudo que é estático) e cada bloco animado isolado,
//      com fundo transparente. Cards, ícones, gráficos SVG, fotos e degradês ficam idênticos ao HTML;
//   4. monta o PPT: imagens + caixas de texto nativas e editáveis por cima, roteiro nas notas;
//   5. pós-processa o XML: degradê no texto, transição fade, animações e correções do pptxgenjs.
//
// Uso: node converter.js --html <index.html> [--saida <arquivo.pptx>] [--trabalho <pasta>] [--senha <s>]
//      [--palco "#stage"] [--slide ".slide"] [--grupo ".rv"] [--notas data-notes]
//      [--esconder "#controls,#notes,#rotate"] [--sem-fontes] [--google] [--idioma pt-BR]
//
// --idioma: idioma do corretor ortográfico no texto do PPT (pt-BR, es-ES, es-MX, es-AR...). Sem ele, usa o
// lang do <html> da apresentação ("es" vira es-ES, "pt" vira pt-BR) e, se não houver, pt-BR.
//
// --google: versão para Google Apresentações, que ignora "não quebrar linha", espaçamento entre letras,
// degradê no texto e brilho. Texto com algum desses efeitos fica na imagem (fundo ou bloco animado);
// o resto continua editável, em caixas com folga de largura para o Google não quebrar a linha.
const fs = require('fs');
const os = require('os');
const path = require('path');
const { pathToFileURL } = require('url');
const puppeteer = require('puppeteer-core');
const sharp = require('sharp');
const pptxgen = require('pptxgenjs');
const JSZip = require('jszip');
const { FONTES_DIR, acharChrome, mapearFonte, timingXml } = require('./comum');

// ---------- argumentos ----------
const A = { palco: '#stage', slide: '.slide', grupo: '.rv', notas: 'data-notes', esconder: '#controls,#notes,#rotate', escala: 2 };
for (let i = 2; i < process.argv.length; i++) {
  const k = process.argv[i].replace(/^--/, '');
  if (k === 'sem-fontes') { A.semFontes = true; continue; }
  if (k === 'google') { A.google = true; continue; }
  A[k] = process.argv[++i];
}
if (!A.html) { console.error('Faltou --html <caminho do index.html>'); process.exit(1); }
A.html = path.resolve(A.html);
const slug = path.basename(path.dirname(A.html));
A.saida = path.resolve(A.saida || path.join(path.dirname(A.html), `${slug}.pptx`));
A.trabalho = path.resolve(A.trabalho || path.join(os.tmpdir(), 'slides-ppt', slug));
A.escala = Number(A.escala);
fs.mkdirSync(path.join(A.trabalho, 'ref'), { recursive: true });
fs.mkdirSync(path.join(A.trabalho, 'img'), { recursive: true });
const avisos = [];
const avisar = m => { if (!avisos.includes(m)) avisos.push(m); };
const dormir = ms => new Promise(r => setTimeout(r, ms));
const pad = n => String(n).padStart(2, '0');

// ---------- funções que rodam dentro da página ----------
function pgLerAnimacoes(i, sel) {
  const ms = v => { const t = String(v).split(',')[0].trim(); return t.endsWith('ms') ? parseFloat(t) : parseFloat(t) * 1000; };
  const slide = document.querySelectorAll(sel.slide)[i];
  // bloco animado = elemento com animação de entrada (finita), em qualquer classe, mais o que casar com --grupo.
  // Fica só o mais externo: o que está dentro de outro bloco animado entra junto com ele.
  const finita = el => { const c = getComputedStyle(el); return c.animationName !== 'none' && !c.animationIterationCount.includes('infinite') && ms(c.animationDuration) > 0; };
  const extra = sel.grupo ? [...slide.querySelectorAll(sel.grupo)] : [];
  const cand = [...slide.querySelectorAll('*')].filter(el => (!el.closest('svg') || el.tagName.toLowerCase() === 'svg') && (finita(el) || extra.includes(el)));
  const grupos = cand.filter(el => !cand.some(o => o !== el && o.contains(el)));
  const g = grupos.map((el, k) => {
    el.setAttribute('data-spg', String(k));
    const cs = getComputedStyle(el);
    const nome = cs.animationName.split(',')[0].trim();
    const delay = ms(cs.animationDelay) || 0, dur = ms(cs.animationDuration) || 0;
    el.style.animation = 'none';
    const b = getComputedStyle(el); // estado inicial, antes da animação
    const m = b.transform === 'none' ? new DOMMatrixReadOnly() : new DOMMatrixReadOnly(b.transform);
    const [ox, oy] = b.transformOrigin.split(' ').map(parseFloat);
    const r = el.getBoundingClientRect();
    el.style.animation = '';
    let tipo = null, dir = null;
    if (nome !== 'none' && dur > 0) {
      if (Math.abs(m.m41) > 0.5 || Math.abs(m.m42) > 0.5) tipo = 'subir';
      else if (Math.abs(m.d - 1) > 0.01 && Math.abs(m.a - 1) < 0.01) { tipo = 'revelar'; dir = oy <= el.offsetHeight / 2 ? 'down' : 'up'; }
      else if (Math.abs(m.a - 1) > 0.01 && Math.abs(m.d - 1) < 0.01) { tipo = 'revelar'; dir = ox <= el.offsetWidth / 2 ? 'right' : 'left'; }
      else tipo = 'fade';
    }
    return { k, tipo, dir, delay, dur, dx: m.m41, dy: m.m42, area: r.width * r.height };
  });
  // transição do slide
  const cs = getComputedStyle(slide);
  const props = cs.transitionProperty.split(',').map(s => s.trim());
  const durs = cs.transitionDuration.split(',').map(ms);
  let trans = 0;
  props.forEach((p, j) => { if (p === 'opacity' || p === 'all') trans = Math.max(trans, durs[j % durs.length] || 0); });
  // loops de piscar: animação infinita só de opacidade, em elemento pequeno e sem filhos
  const keyframes = nome => {
    for (const sh of document.styleSheets) {
      let rules; try { rules = sh.cssRules; } catch (e) { continue; }
      for (const r of rules) if (r.type === CSSRule.KEYFRAMES_RULE && r.name === nome) return r;
    }
    return null;
  };
  const piscas = [];
  slide.querySelectorAll('*').forEach(el => {
    if (el.closest('svg') || el.children.length) return;
    for (const ps of [null, '::before', '::after']) {
      const c = getComputedStyle(el, ps);
      if (c.animationName === 'none' || !c.animationIterationCount.includes('infinite')) continue;
      const kf = keyframes(c.animationName.split(',')[0].trim());
      if (!kf) continue;
      const ops = []; let soOpac = true;
      for (const f of kf.cssRules) {
        for (let j = 0; j < f.style.length; j++) if (f.style[j] !== 'opacity') soOpac = false;
        if (f.style.opacity !== '') ops.push(parseFloat(f.style.opacity));
      }
      const r = el.getBoundingClientRect();
      const proprio = getComputedStyle(el);
      const limpo = ps === null || (proprio.backgroundImage === 'none' && /rgba\(0, 0, 0, 0\)|transparent/.test(proprio.backgroundColor) && parseFloat(proprio.borderTopWidth) === 0 && proprio.boxShadow === 'none');
      if (!soOpac || !ops.length || Math.min(...ops) >= 1 || r.width * r.height > 160 * 160 || !limpo) continue;
      el.setAttribute('data-spp', String(piscas.length));
      const grupo = el.closest('[data-spg]');
      piscas.push({ k: piscas.length, grupo: grupo ? +grupo.getAttribute('data-spg') : null, dur: ms(c.animationDuration), opac: Math.min(...ops) });
      break;
    }
  });
  return { grupos: g, trans, piscas, notas: slide.getAttribute(sel.notas) || '' };
}

function pgMedirTextos(i, sel) {
  const slide = document.querySelectorAll(sel.slide)[i];
  const palco = document.querySelector(sel.palco).getBoundingClientRect();
  const ctx = document.createElement('canvas').getContext('2d');
  const estilos = [], cache = new Map();
  const alfa = c => { const m = c.match(/rgba?\(([^)]+)\)/); if (!m) return 1; const p = m[1].split(',').map(s => parseFloat(s)); return p.length > 3 ? p[3] : 1; };
  function estilo(el) {
    if (cache.has(el)) return cache.get(el);
    const cs = getComputedStyle(el);
    const fill = cs.webkitTextFillColor || cs.color;
    let grad = null;
    if (alfa(fill) === 0) {
      for (let a = el; a && a !== document.body; a = a.parentElement) {
        const c = getComputedStyle(a);
        if ((c.backgroundClip === 'text' || c.webkitBackgroundClip === 'text') && c.backgroundImage.includes('gradient')) {
          grad = c.backgroundImage; a.setAttribute('data-spclip', ''); break;
        }
      }
    }
    ctx.font = `${cs.fontStyle} ${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
    const mt = ctx.measureText('Hg');
    const st = {
      fam: cs.fontFamily.split(',')[0].trim().replace(/^["']|["']$/g, ''),
      peso: parseInt(cs.fontWeight, 10), it: cs.fontStyle !== 'normal', fs: parseFloat(cs.fontSize),
      cor: alfa(fill) > 0 ? fill : cs.color, grad,
      ls: cs.letterSpacing === 'normal' ? 0 : parseFloat(cs.letterSpacing),
      tt: cs.textTransform, sub: cs.textDecorationLine.includes('underline'), sombra: cs.textShadow,
      asc: mt.fontBoundingBoxAscent, desc: mt.fontBoundingBoxDescent,
    };
    const key = JSON.stringify(st);
    let idx = estilos.findIndex(e => e.key === key);
    if (idx < 0) { estilos.push({ key, st }); idx = estilos.length - 1; }
    cache.set(el, idx);
    return idx;
  }
  // agrupa nós de texto pelo bloco que os contém (primeiro ancestral que não é inline)
  const blocos = new Map();
  const tw = document.createTreeWalker(slide, NodeFilter.SHOW_TEXT);
  let n;
  while ((n = tw.nextNode())) {
    const p = n.parentElement;
    if (!p || p.closest('svg') || !n.textContent.length) continue;
    let b = p;
    while (b !== slide && ['inline', 'contents'].includes(getComputedStyle(b).display)) b = b.parentElement;
    if (!blocos.has(b)) blocos.set(b, []);
    blocos.get(b).push(n);
  }
  const saida = [];
  let nRaster = 0;
  for (const [b, nos] of blocos) {
    const glifos = [];
    for (const no of nos) {
      const st = estilo(no.parentElement);
      const S = estilos[st].st;
      const t = no.textContent;
      for (let j = 0; j < t.length; j++) {
        const cp = t.codePointAt(j), len = cp > 0xffff ? 2 : 1;
        const rg = document.createRange(); rg.setStart(no, j); rg.setEnd(no, j + len);
        const q = [...rg.getClientRects()].find(r => r.width > 0 || r.height > 0);
        const ch = String.fromCodePoint(cp);
        j += len - 1;
        if (!q) continue;
        if (q.right < palco.left || q.left > palco.right || q.bottom < palco.top || q.top > palco.bottom) continue;
        const espaco = /\s/.test(ch);
        if (espaco && q.width < 0.5) continue;
        let c = espaco ? ' ' : ch;
        if (S.tt === 'uppercase') c = c.toUpperCase();
        else if (S.tt === 'lowercase') c = c.toLowerCase();
        else if (S.tt === 'capitalize') { const ant = glifos.length ? glifos[glifos.length - 1].c : ' '; if (ant === ' ') c = c.toUpperCase(); }
        glifos.push({ c, st, esq: q.left - palco.left, dir: q.right - palco.left, base: q.top - palco.top + S.asc, fs: S.fs });
      }
    }
    if (!glifos.some(g => g.c !== ' ')) continue;
    // quebra em linhas pela linha de base
    const linhas = [];
    for (const g of glifos) {
      const l = linhas[linhas.length - 1];
      if (l && Math.abs(g.base - l.base) <= 0.35 * Math.max(g.fs, l.fs)) { l.g.push(g); if (g.fs > l.fs) { l.fs = g.fs; l.base = g.base; } }
      else linhas.push({ g: [g], base: g.base, fs: g.fs });
    }
    const outLinhas = [];
    for (const l of linhas) {
      while (l.g.length && l.g[0].c === ' ') l.g.shift();
      while (l.g.length && l.g[l.g.length - 1].c === ' ') l.g.pop();
      if (!l.g.length) continue;
      const runs = [];
      for (const g of l.g) {
        const r = runs[runs.length - 1];
        if (r && r.st === g.st) r.t += g.c; else runs.push({ t: g.c, st: g.st });
      }
      outLinhas.push({ base: l.base, esq: Math.min(...l.g.map(g => g.esq)), dir: Math.max(...l.g.map(g => g.dir)), runs });
    }
    if (!outLinhas.length) continue;
    // modo Google: texto com efeito que o Google não reproduz fica na foto. O estilo vai inline com !important
    // para vencer a regra que apaga o texto das fotos (inclusive o que seria herdado do ancestral).
    const efeito = S => S.grad || (S.sombra && S.sombra !== 'none') || Math.abs(S.ls) >= 0.3;
    if (sel.google && outLinhas.some(l => l.runs.some(r => efeito(estilos[r.st].st)))) {
      const fixar = el => {
        const c = getComputedStyle(el);
        el.style.setProperty('-webkit-text-fill-color', c.webkitTextFillColor, 'important');
        el.style.setProperty('text-shadow', c.textShadow, 'important');
        el.style.setProperty('text-decoration-color', c.textDecorationColor, 'important');
      };
      [b, ...b.querySelectorAll('*')].filter(el => !el.closest('svg')).forEach(fixar);
      for (const no of nos) {
        const clip = no.parentElement.closest('[data-spclip]');
        if (clip) clip.style.setProperty('background-image', getComputedStyle(clip).backgroundImage, 'important');
      }
      nRaster++;
      continue;
    }
    const cb = getComputedStyle(b);
    const grupo = b.closest('[data-spg]');
    saida.push({
      grupo: grupo ? +grupo.getAttribute('data-spg') : null,
      alinh: /center/.test(cb.textAlign) ? 'ctr' : /right|end/.test(cb.textAlign) ? 'r' : 'l',
      lh: cb.lineHeight === 'normal' ? null : parseFloat(cb.lineHeight),
      linhas: outLinhas,
    });
  }
  return { blocos: saida, estilos: estilos.map(e => e.st), nRaster };
}

// ---------- utilitários ----------
function rgba(c) {
  const m = String(c).match(/rgba?\(([^)]+)\)/);
  if (!m) return { hex: 'FFFFFF', a: 1 };
  const p = m[1].split(/[\s,\/]+/).filter(Boolean).map(parseFloat);
  const hex = p.slice(0, 3).map(v => Math.round(v).toString(16).padStart(2, '0')).join('').toUpperCase();
  return { hex, a: p.length > 3 ? p[3] : 1 };
}
function dividirTopo(s) { // divide por vírgula fora de parênteses
  const out = []; let d = 0, cur = '';
  for (const ch of s) { if (ch === '(') d++; if (ch === ')') d--; if (ch === ',' && d === 0) { out.push(cur.trim()); cur = ''; } else cur += ch; }
  if (cur.trim()) out.push(cur.trim());
  return out;
}
const GRADS = [];
function gradFillXml(css) {
  const m = css.match(/linear-gradient\((.*)\)/);
  if (!m) return null;
  let partes = dividirTopo(m[1]);
  let ang = 180;
  const dir = { 'to top': 0, 'to right': 90, 'to bottom': 180, 'to left': 270 };
  if (/deg$/.test(partes[0])) { ang = parseFloat(partes[0]); partes = partes.slice(1); }
  else if (dir[partes[0]] !== undefined) { ang = dir[partes[0]]; partes = partes.slice(1); }
  const stops = partes.map((p, j) => {
    const cor = p.match(/rgba?\([^)]+\)/);
    const pos = p.match(/([\d.]+)%\s*$/);
    return { c: rgba(cor ? cor[0] : p), pos: pos ? parseFloat(pos[1]) : (j / Math.max(1, partes.length - 1)) * 100 };
  });
  const gs = stops.map(s => `<a:gs pos="${Math.round(s.pos * 1000)}"><a:srgbClr val="${s.c.hex}">${s.c.a < 1 ? `<a:alpha val="${Math.round(s.c.a * 100000)}"/>` : ''}</a:srgbClr></a:gs>`).join('');
  const angPpt = (((ang - 90) % 360) + 360) % 360;
  return `<a:gradFill><a:gsLst>${gs}</a:gsLst><a:lin ang="${Math.round(angPpt * 60000)}" scaled="0"/></a:gradFill>`;
}
function sentinelaGradiente(css) {
  let g = GRADS.find(x => x.css === css);
  if (!g) {
    const xml = gradFillXml(css);
    if (!xml) return null;
    g = { css, xml, cor: 'C2' + (0xA000 + GRADS.length).toString(16).toUpperCase() };
    GRADS.push(g);
  }
  return g.cor;
}
function brilho(sombra) {
  if (!sombra || sombra === 'none') return undefined;
  const ss = dividirTopo(sombra).map(s => {
    const cor = s.match(/rgba?\([^)]+\)/);
    const nums = s.replace(/rgba?\([^)]+\)/, '').trim().split(/\s+/).map(parseFloat);
    return { c: rgba(cor ? cor[0] : 'rgb(255,255,255)'), x: nums[0] || 0, y: nums[1] || 0, blur: nums[2] || 0 };
  });
  if (ss.some(s => s.x || s.y)) { avisar('Sombra de texto com deslocamento virou só brilho (glow).'); }
  const blur = Math.max(...ss.map(s => s.blur));
  const a = Math.max(...ss.map(s => s.c.a));
  if (!blur) return undefined;
  return { size: +Math.min(blur * 0.32, 20).toFixed(1), color: ss[0].c.hex, opacity: +Math.min(a * 0.62, 1).toFixed(2) };
}
const FONTES_USADAS = new Set();
function opcoesRun(st) {
  const f = mapearFonte(st.fam, st.peso);
  if (f.desconhecida) avisar(`Fonte "${st.fam}" não está em assets/fontes: o PowerPoint vai usar o nome, mas não há arquivo para entregar.`);
  else FONTES_USADAS.add(f.file);
  const o = { fontFace: f.face, fontSize: +(st.fs * 0.75).toFixed(2), bold: !!f.bold, italic: !!st.it };
  if (st.ls) o.charSpacing = +(st.ls * 0.75).toFixed(2);
  if (st.sub) o.underline = { style: 'sng' };
  const sent = st.grad ? sentinelaGradiente(st.grad) : null;
  if (sent) o.color = sent;
  else {
    const c = rgba(st.cor);
    o.color = c.hex;
    if (c.a < 0.98) avisar('Texto com cor semitransparente virou cor sólida.');
  }
  const gl = brilho(st.sombra);
  if (gl) o.glow = gl;
  return o;
}

// recorta a área não transparente; devolve null se a imagem estiver vazia
async function recortar(buf, arquivoBase) {
  const { data, info } = await sharp(buf).ensureAlpha().raw().toBuffer({ resolveWithObject: true });
  const { width: W, height: H } = info;
  let x0 = W, y0 = H, x1 = -1, y1 = -1, opaco = true;
  for (let y = 0; y < H; y++) {
    for (let x = 0; x < W; x++) {
      const a = data[(y * W + x) * 4 + 3];
      if (a > 3) { if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; }
    }
  }
  if (x1 < 0) return null;
  for (let y = y0; y <= y1 && opaco; y++) for (let x = x0; x <= x1; x++) if (data[(y * W + x) * 4 + 3] < 255) { opaco = false; break; }
  const ext = sharp(buf).extract({ left: x0, top: y0, width: x1 - x0 + 1, height: y1 - y0 + 1 });
  const arq = arquivoBase + (opaco ? '.jpg' : '.png');
  if (opaco) await ext.jpeg({ quality: 90 }).toFile(arq); else await ext.png({ compressionLevel: 9 }).toFile(arq);
  const s = A.escala;
  return { arq, x: x0 / s, y: y0 / s, w: (x1 - x0 + 1) / s, h: (y1 - y0 + 1) / s };
}

// ---------- principal ----------
(async () => {
  const browser = await puppeteer.launch({ executablePath: acharChrome(), headless: true, args: ['--force-color-profile=srgb', '--hide-scrollbars'] });
  const page = await browser.newPage();
  await page.setViewport({ width: 1280, height: 720, deviceScaleFactor: A.escala });
  try { await page.goto(pathToFileURL(A.html).href, { waitUntil: 'networkidle2', timeout: 60000 }); }
  catch (e) { avisar('A página demorou a carregar tudo (fontes do Google?). Seguindo mesmo assim.'); }

  // senha (apresentações criptografadas)
  const pedeSenha = await page.evaluate(() => { const i = document.querySelector('input[type=password]'); return !!(i && i.offsetParent); });
  if (pedeSenha) {
    if (!A.senha) throw new Error('Esta apresentação tem senha. Rode de novo com --senha "..." (ou use a versão aberta do HTML, se existir).');
    await page.type('input[type=password]', A.senha);
    await page.keyboard.press('Enter');
    await page.waitForFunction(s => document.querySelectorAll(s).length > 0, { timeout: 20000 }, A.slide)
      .catch(() => { throw new Error('Senha não abriu a apresentação.'); });
    await dormir(800);
  }
  await page.evaluate(() => document.fonts.ready);
  if (!A.idioma) {
    const lg = (await page.evaluate(() => document.documentElement.lang || '')).trim();
    const base = { pt: 'pt-BR', es: 'es-ES', en: 'en-US' };
    A.idioma = /^[a-z]{2}-[A-Za-z]{2}$/.test(lg) ? lg : (base[lg.toLowerCase()] || 'pt-BR');
  }
  await dormir(300);

  const palco = await page.evaluate(s => { const e = document.querySelector(s); return e && { w: e.offsetWidth, h: e.offsetHeight, bg: getComputedStyle(e).backgroundColor }; }, A.palco);
  if (!palco) throw new Error(`Palco "${A.palco}" não encontrado. Use --palco com o seletor do contêiner dos slides.`);
  await page.setViewport({ width: palco.w, height: palco.h, deviceScaleFactor: A.escala });
  await page.addStyleTag({ content: `${A.palco}{transform:none!important;position:fixed!important;left:0!important;top:0!important;margin:0!important;border-radius:0!important;box-shadow:none!important}
    ${A.esconder ? A.esconder + '{display:none!important}' : ''} html,body{overflow:hidden!important}
    *,*::before,*::after{font-optical-sizing:none!important}` });
  // Fonte variável com tamanho ótico (ex.: Source Serif 4 do Google Fonts) desenha título grande com outro corte,
  // mais estreito. O PowerPoint só tem o .ttf estático (corte de texto): medir com o tamanho ótico padrão evita
  // título mais largo no PPT do que no HTML.
  const total = await page.evaluate(s => document.querySelectorAll(s).length, A.slide);
  if (!total) throw new Error(`Nenhum slide encontrado com "${A.slide}".`);
  console.log(`Palco ${palco.w}x${palco.h}, ${total} slides.`);

  async function ir(i) {
    await page.keyboard.press('Home');
    for (let k = 0; k < i; k++) await page.keyboard.press('ArrowRight');
    // espera a transição entre slides terminar (o slide anterior some aos poucos)
    const ok = await page.waitForFunction((i, s) => {
      const sl = [...document.querySelectorAll(s)];
      return getComputedStyle(sl[i]).visibility !== 'hidden' && sl.every((x, j) => j === i || getComputedStyle(x).visibility === 'hidden' || getComputedStyle(x).opacity === '0');
    }, { timeout: 3000, polling: 50 }, i, A.slide).then(() => true, () => false);
    if (!ok) {
      avisar('Navegação por teclado não funcionou; troquei a classe "on" dos slides direto.');
      await page.evaluate((i, s) => document.querySelectorAll(s).forEach((x, j) => x.classList.toggle('on', j === i)), i, A.slide);
      await dormir(80);
    }
  }

  // fase 1: animações, com o CSS original
  const meta = [];
  for (let i = 0; i < total; i++) { await ir(i); await dormir(60); meta.push(await page.evaluate(pgLerAnimacoes, i, A)); }

  // fase 2: congela tudo no estado FINAL. Não usar "animation:none": isso volta os elementos ao estado
  // inicial (opacidade 0) e o bloco some do PPT. Aqui toda animação dura 1 ms e para no último quadro.
  await page.addStyleTag({ content: `
    *,*::before,*::after{animation-duration:1ms!important;animation-delay:0s!important;animation-iteration-count:1!important;animation-fill-mode:forwards!important;transition:none!important}
    html.sp-semtexto *:not(svg *){-webkit-text-fill-color:transparent!important;text-shadow:none!important;text-decoration-color:transparent!important}
    html.sp-semtexto [data-spclip]{background-image:none!important}
    html.sp-fundo [data-spg],html.sp-fundo [data-spp]{visibility:hidden!important}
    html.sp-isolar,html.sp-isolar body{background:transparent!important}
    html.sp-isolar *,html.sp-isolar *::before,html.sp-isolar *::after{visibility:hidden!important}
    html.sp-isolar [data-spalvo],html.sp-isolar [data-spalvo] *,html.sp-isolar [data-spalvo]::before,html.sp-isolar [data-spalvo]::after,html.sp-isolar [data-spalvo] *::before,html.sp-isolar [data-spalvo] *::after{visibility:visible!important}
    html.sp-isolar [data-spalvo] [data-spp],html.sp-isolar [data-spalvo] [data-spp]::before,html.sp-isolar [data-spalvo] [data-spp]::after{visibility:hidden!important}` });

  const clip = { x: 0, y: 0, width: palco.w, height: palco.h };
  const classe = (c, on) => page.evaluate((c, on) => document.documentElement.classList.toggle(c, on), c, on);
  const capturarIsolado = async (attr, k, base) => {
    await page.evaluate((a, k) => { document.querySelectorAll('[data-spalvo]').forEach(e => e.removeAttribute('data-spalvo')); const sl = document.querySelector('.sp-atual'); sl.querySelector(`[${a}="${k}"]`).setAttribute('data-spalvo', ''); }, attr, k);
    await classe('sp-isolar', true);
    const buf = await page.screenshot({ clip, omitBackground: true, type: 'png' });
    await classe('sp-isolar', false);
    return recortar(buf, base);
  };

  const slides = [];
  for (let i = 0; i < total; i++) {
    await ir(i);
    await dormir(150); // animações de 1 ms terminam
    await page.evaluate((i, s) => document.querySelectorAll(s).forEach((x, j) => x.classList.toggle('sp-atual', j === i)), i, A.slide);
    await page.screenshot({ path: path.join(A.trabalho, 'ref', `ref-${pad(i + 1)}.jpg`), clip, type: 'jpeg', quality: 85 });
    const textos = await page.evaluate(pgMedirTextos, i, A);
    await classe('sp-semtexto', true);
    await classe('sp-fundo', true);
    const fundo = path.join(A.trabalho, 'img', `s${pad(i + 1)}-fundo.jpg`);
    await page.screenshot({ path: fundo, clip, type: 'jpeg', quality: 90 });
    await classe('sp-fundo', false);
    const grupos = [];
    for (const g of meta[i].grupos) grupos.push({ ...g, img: await capturarIsolado('data-spg', g.k, path.join(A.trabalho, 'img', `s${pad(i + 1)}-g${g.k}`)) });
    const piscas = [];
    for (const p of meta[i].piscas) piscas.push({ ...p, img: await capturarIsolado('data-spp', p.k, path.join(A.trabalho, 'img', `s${pad(i + 1)}-p${p.k}`)) });
    await classe('sp-semtexto', false);
    slides.push({ fundo, textos, grupos, piscas, trans: meta[i].trans, notas: meta[i].notas });
    process.stdout.write(`slide ${i + 1}/${total} medido\n`);
  }
  await browser.close();

  // ---------- monta o PPT ----------
  const I = v => +(v / 96).toFixed(4);
  const pres = new pptxgen();
  pres.defineLayout({ name: 'PALCO', width: palco.w / 96, height: palco.h / 96 });
  pres.layout = 'PALCO';
  pres.title = path.basename(A.saida, '.pptx');
  const bgc = rgba(palco.bg);
  pres.defineSlideMaster({ title: 'HTML', background: { color: bgc.a > 0 ? bgc.hex : '000000' } });

  const anims = [];
  slides.forEach((S, si) => {
    const s = pres.addSlide({ masterName: 'HTML' });
    if (S.notas) s.addNotes(S.notas);
    let n = 0;
    const nome = b => `${b}_${++n}`;
    const plano = { entr: [], loops: [], trans: S.trans };
    anims.push(plano);
    s.addImage({ path: S.fundo, x: 0, y: 0, w: I(palco.w), h: I(palco.h), objectName: nome('fundo') });

    const caixaTexto = (b, nm) => {
      const est = S.textos.estilos;
      const l0 = b.linhas[0];
      const dom = est[l0.runs.reduce((a, r) => (est[r.st].fs > est[a.st].fs ? r : a)).st];
      const razao = dom.asc / (dom.asc + dom.desc);
      const nl = b.linhas.length;
      const lh = nl > 1 ? (b.linhas[nl - 1].base - l0.base) / (nl - 1) : (b.lh || dom.asc + dom.desc);
      const y = l0.base - razao * lh;
      const esq = Math.min(...b.linhas.map(l => l.esq)), dir = Math.max(...b.linhas.map(l => l.dir));
      let x, w;
      // o Google Apresentações sempre quebra a linha na largura da caixa: dá folga para a fonte dele caber
      const folga = A.google ? Math.max(24, 0.15 * (dir - esq)) : 0;
      if (b.alinh === 'ctr') { const cx = (esq + dir) / 2; w = Math.min(dir - esq + 16 + 2 * folga, 2 * Math.min(cx, palco.w - cx)); x = cx - w / 2; }
      else if (b.alinh === 'r') { w = Math.min(dir - esq + 16 + folga, dir); x = dir - w; }
      else { x = Math.max(0, esq); w = Math.min(dir - esq + 12 + folga, palco.w - x); }
      const h = Math.min(lh * nl + 4, palco.h - Math.max(0, y));
      const runs = [];
      b.linhas.forEach((l, li) => l.runs.forEach((r, ri) => {
        const o = opcoesRun(est[r.st]);
        if (ri === l.runs.length - 1 && li < nl - 1) o.breakLine = true;
        runs.push({ text: r.t, options: o });
      }));
      s.addText(runs, {
        x: I(x), y: I(y), w: I(w), h: I(h), margin: 0, valign: 'top', align: b.alinh === 'ctr' ? 'center' : b.alinh === 'r' ? 'right' : 'left',
        wrap: false, isTextBox: true, lineSpacing: +(lh * 0.75).toFixed(2), paraSpaceBefore: 0, paraSpaceAfter: 0,
        fontFace: runs[0].options.fontFace, fontSize: runs[0].options.fontSize, objectName: nm,
      });
    };

    // modo Google: uma caixa por linha, porque o Google não segue o espaçamento exato entre linhas
    if (A.google) S.textos.blocos = S.textos.blocos.flatMap(b => b.linhas.length < 2 ? [b] :
      b.linhas.map(l => ({ ...b, linhas: [l], lh: (b.linhas[b.linhas.length - 1].base - b.linhas[0].base) / (b.linhas.length - 1) })));
    // texto estático
    S.textos.blocos.filter(b => b.grupo === null).forEach(b => caixaTexto(b, nome('texto')));
    // piscas estáticos
    S.piscas.filter(p => p.grupo === null && p.img).forEach(p => {
      const nm = nome('pisca');
      s.addImage({ path: p.img.arq, x: I(p.img.x), y: I(p.img.y), w: I(p.img.w), h: I(p.img.h), objectName: nm });
      plano.loops.push({ nome: nm, delay: 0, meio: p.dur / 2, opacidade: p.opac });
    });
    // blocos animados, na ordem do HTML
    for (const g of S.grupos) {
      const membros = [];
      if (g.img) {
        const nm = nome(`g${g.k}_visual`);
        s.addImage({ path: g.img.arq, x: I(g.img.x), y: I(g.img.y), w: I(g.img.w), h: I(g.img.h), objectName: nm });
        membros.push({ nome: nm, sp: false });
      }
      S.piscas.filter(p => p.grupo === g.k && p.img).forEach(p => {
        const nm = nome(`g${g.k}_pisca`);
        s.addImage({ path: p.img.arq, x: I(p.img.x), y: I(p.img.y), w: I(p.img.w), h: I(p.img.h), objectName: nm });
        membros.push({ nome: nm, sp: false });
        plano.loops.push({ nome: nm, delay: g.tipo ? g.delay + g.dur : 0, meio: p.dur / 2, opacidade: p.opac });
      });
      S.textos.blocos.filter(b => b.grupo === g.k).forEach(b => { const nm = nome(`g${g.k}_texto`); caixaTexto(b, nm); membros.push({ nome: nm, sp: true }); });
      if (g.tipo) membros.forEach(m => plano.entr.push({ ...m, delay: g.delay, dur: g.dur, tipo: g.tipo, dir: g.dir, dx: g.dx / palco.w, dy: g.dy / palco.h }));
    }
  });

  const tmp = A.saida + '.tmp.pptx';
  fs.mkdirSync(path.dirname(A.saida), { recursive: true });
  await pres.writeFile({ fileName: tmp });

  // ---------- pós-processamento ----------
  const zip = await JSZip.loadAsync(fs.readFileSync(tmp));
  let nEntr = 0, nLoops = 0;
  for (let i = 1; i <= total; i++) {
    const p = `ppt/slides/slide${i}.xml`;
    let x = await zip.file(p).async('string');
    // pptxgenjs grava <a:pPr> no meio do parágrafo quando os trechos têm estilos diferentes: o PowerPoint acusa arquivo corrompido
    x = x.replace(/(<\/a:r>)<a:pPr[^>]*\/>/g, '$1').replace(/(<\/a:r>)<a:pPr[^>]*>.*?<\/a:pPr>/g, '$1');
    if (/<\/a:r><a:pPr/.test(x)) throw new Error(`pPr no meio do parágrafo (slide ${i})`);
    x = x.split('lang="en-US"').join(`lang="${A.idioma}"`);
    for (const g of GRADS) x = x.split(`<a:solidFill><a:srgbClr val="${g.cor}"/></a:solidFill>`).join(g.xml);
    for (const g of GRADS) if (x.includes(g.cor)) throw new Error(`Cor-sentinela ${g.cor} sobrou no slide ${i}`);
    // ids dos objetos pelo nome
    const ids = {};
    const re = /<p:cNvPr id="(\d+)" name="([^"]+)"/g; let m;
    while ((m = re.exec(x))) ids[m[2]] = m[1];
    const plano = anims[i - 1];
    const idDe = nm => { if (!ids[nm]) throw new Error(`Objeto ${nm} não encontrado no slide ${i}`); return ids[nm]; };
    const entr = plano.entr.map(e => ({ ...e, id: idDe(e.nome) }));
    const loops = plano.loops.map(l => ({ ...l, id: idDe(l.nome) }));
    nEntr += entr.length; nLoops += loops.length;
    const t = plano.trans;
    const trans = t > 0 ? `<p:transition spd="${t <= 500 ? 'fast' : t <= 750 ? 'med' : 'slow'}"><p:fade/></p:transition>` : '';
    if (!x.includes('</p:clrMapOvr></p:sld>')) throw new Error(`Fim do slide ${i} em formato inesperado`);
    x = x.replace('</p:clrMapOvr></p:sld>', `</p:clrMapOvr>${trans}${timingXml(entr, loops)}</p:sld>`);
    zip.file(p, x);
  }
  // entradas de pasta no ZIP atrapalham abrir o arquivo pelo Drive e outros serviços na nuvem
  for (const n of Object.keys(zip.files)) if (zip.files[n].dir) delete zip.files[n];
  fs.writeFileSync(A.saida, await zip.generateAsync({ type: 'nodebuffer', compression: 'DEFLATE' }));
  fs.unlinkSync(tmp);

  // fontes para instalar no computador que vai apresentar
  if (!A.semFontes && FONTES_USADAS.size) {
    const dirF = path.join(path.dirname(A.saida), 'fontes');
    fs.mkdirSync(dirF, { recursive: true });
    for (const f of FONTES_USADAS) fs.copyFileSync(path.join(FONTES_DIR, f), path.join(dirF, f));
    for (const lic of fs.readdirSync(FONTES_DIR).filter(f => f.startsWith('LICENSE'))) fs.copyFileSync(path.join(FONTES_DIR, lic), path.join(dirF, lic));
  }

  const rel = {
    html: A.html, saida: A.saida, trabalho: A.trabalho, slides: total, palco,
    entradas_animadas: nEntr, loops_piscando: nLoops, fontes: [...FONTES_USADAS], avisos,
    por_slide: slides.map((S, i) => ({ slide: i + 1, textos: S.textos.blocos.length, blocos_animados: S.grupos.filter(g => g.tipo).length, notas: !!S.notas })),
  };
  fs.writeFileSync(path.join(A.trabalho, 'relatorio.json'), JSON.stringify(rel, null, 1));
  const mb = (fs.statSync(A.saida).size / 1048576).toFixed(1);
  console.log(`\nOK: ${A.saida} (${mb} MB)`);
  console.log(`${total} slides, ${nEntr} entradas animadas, ${nLoops} loops piscando, fontes: ${[...FONTES_USADAS].join(', ') || 'nenhuma'}`);
  if (A.google) {
    const nr = slides.reduce((a, S) => a + S.textos.nRaster, 0), ne = slides.reduce((a, S) => a + S.textos.blocos.length, 0);
    console.log(`Modo Google: ${nr} textos com efeito ficaram na imagem, ${ne} continuam editáveis.`);
  }
  if (avisos.length) console.log('Avisos:\n- ' + avisos.join('\n- '));
  console.log(`Prints do HTML e imagens em: ${A.trabalho}`);
})().catch(e => { console.error('ERRO:', e.message); process.exit(1); });

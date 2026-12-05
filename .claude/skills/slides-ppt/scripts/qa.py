#!/usr/bin/env python
"""Verificações do .pptx gerado, antes de entregar.

Uso: python qa.py <arquivo.pptx>
Sai com código 1 se achar ERRO (arquivo que o PowerPoint pode recusar ou texto quebrado).
Precisa de: pip install lxml fonttools
"""
import json
import re
import sys
import zipfile
from pathlib import Path

from fontTools.ttLib import TTFont
from lxml import etree

FONTES_DIR = Path(__file__).resolve().parent.parent / 'assets' / 'fontes'
NS = {'a': 'http://schemas.openxmlformats.org/drawingml/2006/main',
      'p': 'http://schemas.openxmlformats.org/presentationml/2006/main'}
EMU = 9525

mapa = json.loads((FONTES_DIR / 'fontes.json').read_text(encoding='utf8'))
mapa.pop('_comentario', None)
face_arquivo = {}
for fam in mapa.values():
    for v in fam.values():
        face_arquivo[(v['face'], bool(v.get('bold')))] = v['file']
_cache = {}


def metricas(face, bold):
    arq = face_arquivo.get((face, bold)) or face_arquivo.get((face, False))
    if not arq:
        return None
    if arq not in _cache:
        t = TTFont(FONTES_DIR / arq)
        _cache[arq] = (t.getBestCmap(), t['hmtx'].metrics, t['head'].unitsPerEm)
    return _cache[arq]


def main(caminho):
    erros, avisos = [], []
    z = zipfile.ZipFile(caminho)
    nomes = z.namelist()
    pres = etree.fromstring(z.read('ppt/presentation.xml'))
    sz = pres.find('.//p:sldSz', NS)
    W, H = int(sz.get('cx')) / EMU, int(sz.get('cy')) / EMU
    slides = sorted([n for n in nomes if re.fullmatch(r'ppt/slides/slide\d+\.xml', n)], key=lambda n: int(re.findall(r'\d+', n)[0]))
    faces = set()
    com_anim = com_trans = 0
    for n in slides:
        num = int(re.findall(r'\d+', n)[0])
        bruto = z.read(n).decode('utf8')
        try:
            x = etree.fromstring(bruto.encode('utf8'))
        except etree.XMLSyntaxError as e:
            erros.append(f'slide {num}: XML inválido ({e})')
            continue
        if '</a:r><a:pPr' in bruto:
            erros.append(f'slide {num}: <a:pPr> no meio do parágrafo (PowerPoint acusa arquivo corrompido)')
        if 'lang="en-US"' in bruto:
            avisos.append(f'slide {num}: texto marcado como inglês (corretor ortográfico vai sublinhar tudo)')
        if re.search(r'<a:srgbClr val="C2A[0-9A-F]{3}"/>', bruto):
            erros.append(f'slide {num}: sobrou cor-sentinela de degradê (C2Axxx)')
        if '<p:timing>' in bruto:
            com_anim += 1
        if '<p:transition' in bruto:
            com_trans += 1
        for sp in x.iterfind('.//p:sp', NS):
            nome = sp.find('.//p:cNvPr', NS).get('name')
            off, ext = sp.find('.//a:xfrm/a:off', NS), sp.find('.//a:xfrm/a:ext', NS)
            if off is None:
                continue
            X, Y, Wb, Hb = [int(v) / EMU for v in (off.get('x'), off.get('y'), ext.get('cx'), ext.get('cy'))]
            tb = sp.find('p:txBody', NS)
            if tb is None:
                continue
            for p in tb.iterfind('a:p', NS):
                ppr = p.find('a:pPr', NS)
                algn = ppr.get('algn') if ppr is not None else 'l'
                larg, texto = 0.0, ''
                for r in p.iterfind('a:r', NS):
                    rp, t = r.find('a:rPr', NS), (r.find('a:t', NS).text or '')
                    face = rp.find('a:latin', NS).get('typeface')
                    bold = rp.get('b') == '1'
                    faces.add((face, bold))
                    m = metricas(face, bold)
                    if not m:
                        continue
                    cmap, hm, upm = m
                    px = int(rp.get('sz')) / 100 / 0.75
                    spc = int(rp.get('spc') or 0) / 100 / 0.75
                    for ch in t:
                        g = cmap.get(ord(ch))
                        if g is None:
                            erros.append(f'slide {num} [{nome}]: a fonte {face} não tem o caractere {ch!r}')
                            continue
                        larg += hm[g][0] * px / upm + spc
                    texto += t
                if not texto:
                    continue
                esq = X if algn in (None, 'l') else (X + Wb / 2 - larg / 2 if algn == 'ctr' else X + Wb - larg)
                if esq < -1 or esq + larg > W + 1:
                    erros.append(f'slide {num} [{nome}]: texto sai do slide ("{texto[:40]}")')
                elif larg > Wb + 2 and algn in ('ctr', 'r'):
                    avisos.append(f'slide {num} [{nome}]: texto maior que a caixa ({larg:.0f}px > {Wb:.0f}px)')
            if Y + Hb < 0 or Y > H:
                erros.append(f'slide {num} [{nome}]: caixa fora do slide')
    notas = len([n for n in nomes if re.fullmatch(r'ppt/notesSlides/notesSlide\d+\.xml', n)])
    desconhecidas = sorted({f for f, b in faces if (f, b) not in face_arquivo and (f, False) not in face_arquivo})
    usados = sorted({face_arquivo.get((f, b)) or face_arquivo.get((f, False)) for f, b in faces} - {None})

    print(f'{len(slides)} slides | {com_anim} com animação | {com_trans} com transição | {notas} com notas')
    print('Fontes usadas:', ', '.join(usados) or 'nenhuma')
    if desconhecidas:
        avisos.append('Fontes fora do pacote (o PowerPoint troca se não estiverem instaladas): ' + ', '.join(desconhecidas))
    for a in avisos:
        print('AVISO:', a)
    for e in erros:
        print('ERRO:', e)
    print('OK, nenhum erro.' if not erros else f'{len(erros)} erro(s).')
    return 1 if erros else 0


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(sys.argv[1]))

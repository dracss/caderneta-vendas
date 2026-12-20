# -*- coding: utf-8 -*-
"""Cupom de venda e relatórios em PDF."""
from db import data_br, fmt, hoje
from pdfmini import MM, PDF, quebrar

CINZA = (0.45, 0.45, 0.45)
VERDE = (0.18, 0.49, 0.2)


def _hex(c):
    c = (c or "#000000").lstrip("#")
    try:
        return tuple(int(c[i:i + 2], 16) / 255 for i in (0, 2, 4))
    except ValueError:
        return (0, 0, 0)


def _desenhar_cupom(pdf, b, vid, logo, W):
    v = b.venda(vid)
    m = 12
    uw = W - 2 * m
    cx = W / 2
    cor = _hex(b.cfg("cor"))
    y = m

    def centro(txt, tam=9, neg=False, c=(0, 0, 0), esp=1.35):
        nonlocal y
        for ln in quebrar(txt, tam, uw):
            y += tam * esp
            pdf.texto(cx, y, ln, tam, neg, "center", c)

    def par(esq, dir_, tam=9, neg=False, c=(0, 0, 0)):
        nonlocal y
        larg_dir = len(dir_) * tam * 0.6 + tam
        linhas = quebrar(esq, tam, uw - larg_dir)
        for i, ln in enumerate(linhas):
            y += tam * 1.35
            pdf.texto(m, y, ln, tam, neg, "left", c)
            if i == 0:
                pdf.texto(W - m, y, dir_, tam, neg, "right", c)

    def esq(txt, tam=9, neg=False, c=(0, 0, 0)):
        nonlocal y
        for ln in quebrar(txt, tam, uw):
            y += tam * 1.35
            pdf.texto(m, y, ln, tam, neg, "left", c)

    def sep():
        nonlocal y
        y += 7
        pdf.linha(m, y, W - m, y, tracejada=True)
        y += 2

    if logo:
        idx, lw, lh = logo
        h = 64
        w = h * lw / lh
        if w > uw:
            w, h = uw, uw * lh / lw
        pdf.imagem(idx, cx - w / 2, y, w, h)
        y += h + 4
    centro(b.cfg("negocio"), 13, True, cor)
    for k in ("vendedor", "telefone", "endereco"):
        if b.cfg(k):
            centro(b.cfg(k), 8.5, c=CINZA)
    sep()
    centro(f"CUPOM DE VENDA Nº {vid:05d}", 10, True)
    centro(f"Data: {data_br(v['data'])}", 8.5)
    esq(f"Cliente: {v['cliente']}", 9, True)
    sep()
    for it in b.itens(vid):
        esq(it["descricao"], 9)
        par(f"  {it['qtd']:g} x {fmt(it['unit_c'])}", fmt(it["total_c"]), 8.5)
    sep()
    if v["desconto_c"]:
        par("Subtotal", fmt(v["subtotal_c"]), 8.5)
        par("Desconto", "-" + fmt(v["desconto_c"]), 8.5)
    y += 2
    par("TOTAL", fmt(v["total_c"]), 12, True)
    y += 2
    if v["forma"] == "avista":
        esq("Pagamento à vista" + (f" ({v['meio']})" if v["meio"] else ""), 8.5)
    else:
        esq(f"Parcelado em {v['n_parcelas']}x (vencimentos):", 9, True)
        for p in b.parcelas_venda(vid):
            rot = ("Entrada" if p["numero"] == 0
                   else f"{p['numero']}/{v['n_parcelas']}")
            pago = p["pago_c"] >= p["valor_c"]
            par(f"  {rot}  {data_br(p['vencimento'])}",
                fmt(p["valor_c"]) + (" pago" if pago else ""), 8.5,
                c=VERDE if pago else (0, 0, 0))
    if b.cfg("pix"):
        sep()
        centro(f"Pix: {b.cfg('pix')}", 9, True)
    if b.cfg("rodape"):
        sep()
        centro(b.cfg("rodape"), 9)
    y += 4
    centro(f"Emitido em {data_br(hoje())}", 7, c=CINZA)
    return y + m


def cupom_pdf(b, vid, caminho, logo_px=None):
    """logo_px: (w, h, rgb, alfa) ou None."""
    W = 80 * MM
    rasc = PDF()
    rasc.nova_pagina(W, 20000)
    lg = None
    if logo_px:
        lg = (rasc.add_imagem(*logo_px), logo_px[0], logo_px[1])
    altura = _desenhar_cupom(rasc, b, vid, lg, W)

    pdf = PDF(f"Cupom de venda {vid:05d}")
    pdf.nova_pagina(W, max(altura, 120 * MM))
    if logo_px:
        lg = (pdf.add_imagem(*logo_px), logo_px[0], logo_px[1])
    _desenhar_cupom(pdf, b, vid, lg, W)
    return pdf.salvar(caminho)


def relatorio_pdf(b, texto, caminho, logo_px=None, titulo="Relatório"):
    """Relatório em folha A4 a partir do texto do relatório."""
    W, H = 595.28, 841.89
    m = 46
    tam, alt = 10.5, 14.2
    cor = _hex(b.cfg("cor"))
    pdf = PDF(titulo)
    idx = pdf.add_imagem(*logo_px) if logo_px else None
    linhas = []
    for ln in texto.split("\n"):
        if set(ln) <= {"="} and ln:
            linhas.append(("regra", ""))
        elif set(ln) <= {"-"} and ln:
            linhas.append(("tracejado", ""))
        else:
            for parte in quebrar(ln, tam, W - 2 * m):
                linhas.append(("txt", parte))

    def cabecalho():
        y = m
        x = m
        if idx:
            lw, lh = logo_px[0], logo_px[1]
            h = 44
            w = min(h * lw / lh, 90)
            h = w * lh / lw
            pdf.imagem(idx, m, y, w, h)
            x = m + w + 10
        pdf.texto(x, y + 16, b.cfg("negocio"), 15, True, cor=cor)
        sub = " · ".join(s for s in (b.cfg("vendedor"), b.cfg("telefone"),
                                     b.cfg("endereco")) if s)
        pdf.texto(x, y + 31, sub, 8.5, cor=CINZA)
        pdf.texto(W - m, y + 16, f"Emitido em {data_br(hoje())}", 8.5,
                  alinhar="right", cor=CINZA)
        y += 54
        pdf.linha(m, y, W - m, y, esp=1.2, cor=cor)
        return y + 8

    y = None
    for tipo, txt in linhas:
        if y is None or y > H - m - 30:
            pdf.nova_pagina(W, H)
            y = cabecalho()
        if tipo == "regra":
            y += alt * 0.5
            pdf.linha(m, y, W - m, y, esp=0.8, cor=(0.3, 0.3, 0.3))
            y += alt * 0.3
        elif tipo == "tracejado":
            y += alt * 0.5
            pdf.linha(m, y, W - m, y, tracejada=True)
            y += alt * 0.3
        else:
            y += alt
            letras = [c for c in txt if c.isalpha()]
            negrito = (bool(letras) and txt.upper() == txt
                       and not txt.startswith("   ")
                       and ("R$" not in txt
                            or txt.startswith(("TOTAL", "SALDO"))))
            pdf.texto(m, y, txt, tam, negrito)
    n = len(pdf.paginas)
    for i, p in enumerate(pdf.paginas, 1):
        pdf.pag = p
        pdf.linha(m, H - m + 6, W - m, H - m + 6, cor=(0.8, 0.8, 0.8))
        pdf.texto(m, H - m + 20, "Caderneta de Vendas", 7.5, cor=CINZA)
        pdf.texto(W - m, H - m + 20, f"Página {i} de {n}", 7.5,
                  alinhar="right", cor=CINZA)
    return pdf.salvar(caminho)

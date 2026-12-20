# -*- coding: utf-8 -*-
"""Gerador de PDF mínimo, em Python puro (sem dependências).

Usa as fontes padrão Courier e Courier-Bold (largura fixa: 0,6 x tamanho),
o que permite alinhar à direita e centralizar sem tabela de larguras.
Imagens entram como RGB cru comprimido com zlib, com canal alfa opcional.
Coordenadas em pontos (1 mm = 2,8346 pt), medidas a partir do TOPO da página.
"""
import zlib

MM = 72 / 25.4


def _esc(s):
    b = s.encode("cp1252", errors="replace")
    return (b.replace(b"\\", b"\\\\").replace(b"(", b"\\(")
            .replace(b")", b"\\)").replace(b"\r", b""))


def largura(txt, tam):
    return len(txt) * tam * 0.6


def quebrar(txt, tam, larg_max):
    """Quebra o texto em linhas que caibam em larg_max (pontos)."""
    n = max(1, int(larg_max / (tam * 0.6)))
    linhas = []
    for par in str(txt).split("\n"):
        recuo = len(par) - len(par.lstrip(" "))
        if len(par) <= n:
            linhas.append(par)
            continue
        par = par.strip(" ")
        atual = " " * recuo
        for palavra in par.split(" "):
            while len(palavra) > n:
                if atual:
                    linhas.append(atual)
                    atual = ""
                linhas.append(palavra[:n])
                palavra = palavra[n:]
            teste = (atual + " " + palavra) if atual.strip() else atual + palavra
            if len(teste) <= n:
                atual = teste
            else:
                linhas.append(atual)
                atual = palavra
        linhas.append(atual)
    return linhas


class Pagina:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.ops = []
        self.imagens = set()


class PDF:
    def __init__(self, titulo=""):
        self.paginas = []
        self.imagens = []      # (w, h, rgb, alfa)
        self.titulo = titulo

    def nova_pagina(self, w, h):
        p = Pagina(w, h)
        self.paginas.append(p)
        self.pag = p
        return p

    # ------------------------------------------------------------ desenho
    def texto(self, x, y, txt, tam=10, negrito=False, alinhar="left",
              cor=(0, 0, 0)):
        """y = linha de base, medida a partir do topo."""
        if not txt:
            return
        if alinhar == "right":
            x -= largura(txt, tam)
        elif alinhar == "center":
            x -= largura(txt, tam) / 2
        p = self.pag
        f = "F2" if negrito else "F1"
        r, g, b = cor
        p.ops.append(b"BT %.3f %.3f %.3f rg /%s %.2f Tf %.2f %.2f Td ("
                     % (r, g, b, f.encode(), tam, x, p.h - y)
                     + _esc(txt) + b") Tj ET")

    def linha(self, x1, y1, x2, y2, esp=0.6, cor=(0.55, 0.55, 0.55),
              tracejada=False):
        p = self.pag
        r, g, b = cor
        d = b"[3 2] 0 d" if tracejada else b"[] 0 d"
        p.ops.append(b"q %.3f %.3f %.3f RG %.2f w %s %.2f %.2f m %.2f %.2f l S Q"
                     % (r, g, b, esp, d, x1, p.h - y1, x2, p.h - y2))

    def retangulo(self, x, y, w, h, cor):
        p = self.pag
        r, g, b = cor
        p.ops.append(b"q %.3f %.3f %.3f rg %.2f %.2f %.2f %.2f re f Q"
                     % (r, g, b, x, p.h - y - h, w, h))

    def add_imagem(self, w, h, rgb, alfa=None):
        self.imagens.append((w, h, rgb, alfa))
        return len(self.imagens)

    def imagem(self, idx, x, y, w, h):
        p = self.pag
        p.imagens.add(idx)
        p.ops.append(b"q %.2f 0 0 %.2f %.2f %.2f cm /Im%d Do Q"
                     % (w, h, x, p.h - y - h, idx))

    # ------------------------------------------------------------ gravação
    def salvar(self, caminho):
        objs = {}

        def novo(conteudo):
            n = len(objs) + 1
            objs[n] = conteudo
            return n

        catalogo = novo(None)
        paginas_id = novo(None)
        f1 = novo(b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier "
                  b"/Encoding /WinAnsiEncoding >>")
        f2 = novo(b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier-Bold "
                  b"/Encoding /WinAnsiEncoding >>")
        img_ids = {}
        for i, (w, h, rgb, alfa) in enumerate(self.imagens, 1):
            smask = b""
            if alfa is not None:
                da = zlib.compress(alfa, 6)
                sid = novo(b"<< /Type /XObject /Subtype /Image /Width %d "
                           b"/Height %d /ColorSpace /DeviceGray "
                           b"/BitsPerComponent 8 /Filter /FlateDecode "
                           b"/Length %d >>\nstream\n" % (w, h, len(da))
                           + da + b"\nendstream")
                smask = b" /SMask %d 0 R" % sid
            dc = zlib.compress(rgb, 6)
            img_ids[i] = novo(b"<< /Type /XObject /Subtype /Image /Width %d "
                              b"/Height %d /ColorSpace /DeviceRGB "
                              b"/BitsPerComponent 8 /Filter /FlateDecode%s "
                              b"/Length %d >>\nstream\n" % (w, h, smask, len(dc))
                              + dc + b"\nendstream")
        kids = []
        for p in self.paginas:
            corpo = zlib.compress(b"\n".join(p.ops), 6)
            cid = novo(b"<< /Length %d /Filter /FlateDecode >>\nstream\n"
                       % len(corpo) + corpo + b"\nendstream")
            xo = b"".join(b"/Im%d %d 0 R " % (i, img_ids[i])
                          for i in sorted(p.imagens))
            res = (b"<< /Font << /F1 %d 0 R /F2 %d 0 R >>" % (f1, f2)
                   + (b" /XObject << " + xo + b">>" if xo else b"") + b" >>")
            kids.append(novo(b"<< /Type /Page /Parent %d 0 R /MediaBox "
                             b"[0 0 %.2f %.2f] /Resources %s /Contents %d 0 R >>"
                             % (paginas_id, p.w, p.h, res, cid)))
        objs[paginas_id] = (b"<< /Type /Pages /Count %d /Kids [%s] >>"
                            % (len(kids), b" ".join(b"%d 0 R" % k for k in kids)))
        objs[catalogo] = b"<< /Type /Catalog /Pages %d 0 R >>" % paginas_id
        info = novo(b"<< /Title (" + _esc(self.titulo) +
                    b") /Producer (Caderneta de Vendas) >>")

        saida = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        pos = {}
        for n in sorted(objs):
            pos[n] = len(saida)
            saida += b"%d 0 obj\n" % n + objs[n] + b"\nendobj\n"
        xref = len(saida)
        saida += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
        for n in sorted(objs):
            saida += b"%010d 00000 n \n" % pos[n]
        saida += (b"trailer\n<< /Size %d /Root %d 0 R /Info %d 0 R >>\n"
                  b"startxref\n%d\n%%%%EOF\n" % (len(objs) + 1, catalogo,
                                                  info, xref))
        with open(caminho, "wb") as f:
            f.write(saida)
        return caminho


def rgba_para_pdf(largura_px, altura_px, rgba, de_baixo=True, max_px=500):
    """Converte pixels RGBA (como os de uma textura do Kivy) em (w, h, rgb,
    alfa) para o PDF, reduzindo a imagem se for muito grande."""
    from array import array
    passo = max(1, -(-max(largura_px, altura_px) // max_px))
    linha_b = largura_px * 4
    linhas = range(altura_px - 1, -1, -passo) if de_baixo \
        else range(0, altura_px, passo)
    sel = bytearray()
    w = None
    for r in linhas:
        seg = rgba[r * linha_b:(r + 1) * linha_b]
        if passo > 1:
            a = array("I")
            a.frombytes(bytes(seg))
            seg = a[::passo].tobytes()
        if w is None:
            w = len(seg) // 4
        sel += seg
    h = len(sel) // (4 * w)
    n = w * h
    rgb = bytearray(n * 3)
    rgb[0::3] = sel[0::4]
    rgb[1::3] = sel[1::4]
    rgb[2::3] = sel[2::4]
    alfa = bytes(sel[3::4])
    if alfa.count(255) == n:
        alfa = None
    return w, h, bytes(rgb), alfa

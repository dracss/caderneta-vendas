"""Camada de dados da Caderneta de Vendas.

Guarda tudo em SQLite. Valores em centavos (inteiros) para evitar erro de
arredondamento. Datas em texto ISO (AAAA-MM-DD).
"""
import calendar
import csv
import io
import sqlite3
from datetime import date, datetime, timedelta

SCHEMA = """
CREATE TABLE IF NOT EXISTS config (
    chave TEXT PRIMARY KEY,
    valor TEXT
);
CREATE TABLE IF NOT EXISTS clientes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    telefone TEXT DEFAULT '',
    endereco TEXT DEFAULT '',
    obs TEXT DEFAULT '',
    criado_em TEXT
);
CREATE TABLE IF NOT EXISTS vendas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cliente_id INTEGER NOT NULL REFERENCES clientes(id),
    data TEXT NOT NULL,
    subtotal_c INTEGER NOT NULL,
    desconto_c INTEGER NOT NULL DEFAULT 0,
    total_c INTEGER NOT NULL,
    forma TEXT NOT NULL,          -- 'avista' ou 'parcelado'
    meio TEXT DEFAULT '',          -- Dinheiro, Pix, Cartão...
    entrada_c INTEGER NOT NULL DEFAULT 0,
    n_parcelas INTEGER NOT NULL DEFAULT 1,
    obs TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS itens (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    venda_id INTEGER NOT NULL REFERENCES vendas(id) ON DELETE CASCADE,
    descricao TEXT NOT NULL,
    categoria TEXT DEFAULT '',
    qtd REAL NOT NULL DEFAULT 1,
    unit_c INTEGER NOT NULL,
    total_c INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS parcelas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    venda_id INTEGER NOT NULL REFERENCES vendas(id) ON DELETE CASCADE,
    numero INTEGER NOT NULL,       -- 0 = à vista / entrada
    vencimento TEXT NOT NULL,
    valor_c INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS pagamentos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    parcela_id INTEGER NOT NULL REFERENCES parcelas(id) ON DELETE CASCADE,
    data TEXT NOT NULL,
    valor_c INTEGER NOT NULL,
    meio TEXT DEFAULT ''
);
CREATE INDEX IF NOT EXISTS ix_vendas_cliente ON vendas(cliente_id);
CREATE INDEX IF NOT EXISTS ix_parcelas_venda ON parcelas(venda_id);
CREATE INDEX IF NOT EXISTS ix_pag_parcela ON pagamentos(parcela_id);
"""

CONFIG_PADRAO = {
    "negocio": "Minha Loja",
    "vendedor": "",
    "telefone": "",
    "pix": "",
    "endereco": "",
    "rodape": "Obrigada pela preferência!",
    "cor": "#7B1FA2",
    "logo": "",
    "categorias": "Roupas,Cosméticos,Joias,Bijuterias,Perfumes,Acessórios,Outros",
    "meios": "Dinheiro,Pix,Cartão de débito,Cartão de crédito,Transferência",
}

# ----------------------------------------------------------------- utilidades


def hoje():
    return date.today().isoformat()


def reais_para_centavos(txt):
    """Converte '1.234,56', '1234.56', '12' em centavos. Levanta ValueError."""
    if txt is None:
        raise ValueError("valor vazio")
    s = str(txt).strip().replace("R$", "").replace(" ", "")
    if not s:
        raise ValueError("valor vazio")
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    v = round(float(s) * 100)
    if v < 0:
        raise ValueError("valor negativo")
    return int(v)


def fmt(c):
    """Centavos -> 'R$ 1.234,56'."""
    c = int(c or 0)
    neg = c < 0
    c = abs(c)
    inteiro, cent = divmod(c, 100)
    s = f"{inteiro:,}".replace(",", ".")
    return f"{'-' if neg else ''}R$ {s},{cent:02d}"


def fmt_num(c):
    """Centavos -> '1234,56' (para campos de edição)."""
    c = int(c or 0)
    return f"{c // 100},{c % 100:02d}"


def data_br(iso):
    if not iso:
        return ""
    try:
        return datetime.strptime(iso[:10], "%Y-%m-%d").strftime("%d/%m/%Y")
    except ValueError:
        return iso


def data_iso(br):
    """'dd/mm/aaaa' ou 'dd/mm/aa' -> 'aaaa-mm-dd'. Levanta ValueError."""
    s = (br or "").strip()
    for f in ("%d/%m/%Y", "%d/%m/%y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(s, f).date().isoformat()
        except ValueError:
            pass
    raise ValueError(f"data inválida: {br}")


def somar_meses(d, n):
    m = d.month - 1 + n
    a = d.year + m // 12
    m = m % 12 + 1
    dia = min(d.day, calendar.monthrange(a, m)[1])
    return date(a, m, dia)


def inicio_mes(d=None):
    d = d or date.today()
    return d.replace(day=1).isoformat()


def fim_mes(d=None):
    d = d or date.today()
    return d.replace(day=calendar.monthrange(d.year, d.month)[1]).isoformat()


def dividir_parcelas(valor_c, n):
    """Divide valor em n parcelas; a diferença de centavos vai na 1ª."""
    if n < 1:
        raise ValueError("número de parcelas inválido")
    base = valor_c // n
    resto = valor_c - base * n
    return [base + resto] + [base] * (n - 1)


# ------------------------------------------------------------------ banco


class Banco:
    def __init__(self, caminho):
        self.caminho = caminho
        self.con = sqlite3.connect(caminho)
        self.con.row_factory = sqlite3.Row
        self.con.execute("PRAGMA foreign_keys = ON")
        self.con.executescript(SCHEMA)
        self.con.commit()

    def fechar(self):
        self.con.close()

    def _q(self, sql, args=()):
        return self.con.execute(sql, args).fetchall()

    def _q1(self, sql, args=()):
        return self.con.execute(sql, args).fetchone()

    # ------------------------------------------------------------ config
    def cfg(self, chave):
        r = self._q1("SELECT valor FROM config WHERE chave=?", (chave,))
        if r is None:
            return CONFIG_PADRAO.get(chave, "")
        return r["valor"]

    def set_cfg(self, chave, valor):
        self.con.execute(
            "INSERT INTO config(chave, valor) VALUES(?,?) "
            "ON CONFLICT(chave) DO UPDATE SET valor=excluded.valor",
            (chave, str(valor)))
        self.con.commit()

    def lista_cfg(self, chave):
        return [x.strip() for x in self.cfg(chave).split(",") if x.strip()]

    # ------------------------------------------------------------ clientes
    def salvar_cliente(self, nome, telefone="", endereco="", obs="", cid=None):
        nome = (nome or "").strip()
        if not nome:
            raise ValueError("Informe o nome do cliente.")
        if cid:
            self.con.execute(
                "UPDATE clientes SET nome=?, telefone=?, endereco=?, obs=? "
                "WHERE id=?", (nome, telefone.strip(), endereco.strip(),
                               obs.strip(), cid))
        else:
            cur = self.con.execute(
                "INSERT INTO clientes(nome, telefone, endereco, obs, criado_em)"
                " VALUES(?,?,?,?,?)", (nome, telefone.strip(),
                                        endereco.strip(), obs.strip(), hoje()))
            cid = cur.lastrowid
        self.con.commit()
        return cid

    def cliente(self, cid):
        return self._q1("SELECT * FROM clientes WHERE id=?", (cid,))

    def excluir_cliente(self, cid):
        n = self._q1("SELECT COUNT(*) n FROM vendas WHERE cliente_id=?",
                     (cid,))["n"]
        if n:
            raise ValueError(
                "Este cliente tem vendas registradas. Exclua as vendas antes.")
        self.con.execute("DELETE FROM clientes WHERE id=?", (cid,))
        self.con.commit()

    def clientes(self, busca=""):
        """Lista clientes com saldo devedor e atraso."""
        h = hoje()
        sql = """
        SELECT c.*,
          COALESCE((SELECT SUM(p.valor_c) FROM parcelas p
                    JOIN vendas v ON v.id=p.venda_id
                    WHERE v.cliente_id=c.id),0)
          - COALESCE((SELECT SUM(g.valor_c) FROM pagamentos g
                    JOIN parcelas p ON p.id=g.parcela_id
                    JOIN vendas v ON v.id=p.venda_id
                    WHERE v.cliente_id=c.id),0) AS saldo_c,
          (SELECT COUNT(*) FROM parcelas p JOIN vendas v ON v.id=p.venda_id
             WHERE v.cliente_id=c.id AND p.vencimento < ?
             AND p.valor_c > COALESCE((SELECT SUM(valor_c) FROM pagamentos
                                       WHERE parcela_id=p.id),0)) AS atrasadas
        FROM clientes c
        """
        args = [h]
        if busca.strip():
            sql += " WHERE c.nome LIKE ? OR c.telefone LIKE ?"
            b = f"%{busca.strip()}%"
            args += [b, b]
        sql += " ORDER BY c.nome COLLATE NOCASE"
        return self._q(sql, args)

    def saldo_cliente(self, cid):
        r = self._q1("""
          SELECT COALESCE(SUM(p.valor_c),0) total,
                 COALESCE(SUM((SELECT COALESCE(SUM(valor_c),0) FROM pagamentos
                               WHERE parcela_id=p.id)),0) pago
          FROM parcelas p JOIN vendas v ON v.id=p.venda_id
          WHERE v.cliente_id=?""", (cid,))
        return r["total"] - r["pago"]

    # ------------------------------------------------------------ vendas
    def registrar_venda(self, cliente_id, data, itens, desconto_c=0,
                        forma="avista", meio="", entrada_c=0, n_parcelas=1,
                        primeiro_venc=None, obs="", meio_entrada=None,
                        vencimentos=None):
        """itens: lista de dicts {descricao, categoria, qtd, unit_c}.

        À vista: gera uma parcela nº 0 já quitada.
        Parcelado: entrada (opcional, nº 0, quitada) + n parcelas mensais.
        """
        if not cliente_id:
            raise ValueError("Escolha o cliente.")
        if not itens:
            raise ValueError("Adicione pelo menos um item.")
        subtotal = 0
        linhas = []
        for it in itens:
            q = float(it.get("qtd") or 1)
            u = int(it["unit_c"])
            t = int(round(q * u))
            subtotal += t
            linhas.append((it["descricao"].strip() or "Item",
                           it.get("categoria", ""), q, u, t))
        desconto_c = int(desconto_c or 0)
        if desconto_c > subtotal:
            raise ValueError("O desconto é maior que o valor da venda.")
        total = subtotal - desconto_c
        d = data or hoje()

        if forma == "avista":
            n_parcelas, entrada_c = 1, 0
        else:
            n_parcelas = int(n_parcelas or 1)
            entrada_c = int(entrada_c or 0)
            if n_parcelas < 1:
                raise ValueError("Número de parcelas inválido.")
            if entrada_c >= total:
                raise ValueError("A entrada deve ser menor que o total.")

        cur = self.con.cursor()
        try:
            cur.execute(
                "INSERT INTO vendas(cliente_id, data, subtotal_c, desconto_c,"
                " total_c, forma, meio, entrada_c, n_parcelas, obs)"
                " VALUES(?,?,?,?,?,?,?,?,?,?)",
                (cliente_id, d, subtotal, desconto_c, total, forma, meio,
                 entrada_c, n_parcelas, obs))
            vid = cur.lastrowid
            cur.executemany(
                "INSERT INTO itens(venda_id, descricao, categoria, qtd, unit_c,"
                " total_c) VALUES(?,?,?,?,?,?)",
                [(vid,) + ln for ln in linhas])
            if forma == "avista":
                cur.execute("INSERT INTO parcelas(venda_id, numero, vencimento,"
                            " valor_c) VALUES(?,?,?,?)", (vid, 0, d, total))
                cur.execute("INSERT INTO pagamentos(parcela_id, data, valor_c,"
                            " meio) VALUES(?,?,?,?)",
                            (cur.lastrowid, d, total, meio))
            else:
                if entrada_c:
                    cur.execute("INSERT INTO parcelas(venda_id, numero,"
                                " vencimento, valor_c) VALUES(?,?,?,?)",
                                (vid, 0, d, entrada_c))
                    cur.execute("INSERT INTO pagamentos(parcela_id, data,"
                                " valor_c, meio) VALUES(?,?,?,?)",
                                (cur.lastrowid, d, entrada_c,
                                 meio_entrada or meio))
                pv = date.fromisoformat(primeiro_venc) if primeiro_venc \
                    else somar_meses(date.fromisoformat(d), 1)
                if vencimentos and len(vencimentos) != n_parcelas:
                    vencimentos = None
                for i, v in enumerate(dividir_parcelas(total - entrada_c,
                                                       n_parcelas)):
                    venc = (vencimentos[i] if vencimentos
                            else somar_meses(pv, i).isoformat())
                    cur.execute("INSERT INTO parcelas(venda_id, numero,"
                                " vencimento, valor_c) VALUES(?,?,?,?)",
                                (vid, i + 1, venc, v))
            self.con.commit()
        except Exception:
            self.con.rollback()
            raise
        return vid

    def venda(self, vid):
        return self._q1("""SELECT v.*, c.nome cliente, c.telefone
                           FROM vendas v JOIN clientes c ON c.id=v.cliente_id
                           WHERE v.id=?""", (vid,))

    def itens(self, vid):
        return self._q("SELECT * FROM itens WHERE venda_id=? ORDER BY id",
                       (vid,))

    def excluir_venda(self, vid):
        self.con.execute("DELETE FROM vendas WHERE id=?", (vid,))
        self.con.commit()

    def vendas(self, d1=None, d2=None, cliente_id=None):
        sql = """SELECT v.*, c.nome cliente,
                 COALESCE((SELECT SUM(g.valor_c) FROM pagamentos g
                    JOIN parcelas p ON p.id=g.parcela_id
                    WHERE p.venda_id=v.id),0) pago_c
                 FROM vendas v JOIN clientes c ON c.id=v.cliente_id WHERE 1=1"""
        args = []
        if d1:
            sql += " AND v.data >= ?"
            args.append(d1)
        if d2:
            sql += " AND v.data <= ?"
            args.append(d2)
        if cliente_id:
            sql += " AND v.cliente_id = ?"
            args.append(cliente_id)
        sql += " ORDER BY v.data DESC, v.id DESC"
        return self._q(sql, args)

    # ------------------------------------------------------------ parcelas
    _SQL_PARC = """
      SELECT p.*, v.cliente_id, c.nome cliente, c.telefone, v.data data_venda,
             v.n_parcelas,
             COALESCE((SELECT SUM(valor_c) FROM pagamentos
                       WHERE parcela_id=p.id),0) pago_c,
             (SELECT MAX(data) FROM pagamentos WHERE parcela_id=p.id) data_pag
      FROM parcelas p
      JOIN vendas v ON v.id=p.venda_id
      JOIN clientes c ON c.id=v.cliente_id
    """

    def parcela(self, pid):
        return self._q1(self._SQL_PARC + " WHERE p.id=?", (pid,))

    def parcelas_venda(self, vid):
        return self._q(self._SQL_PARC + " WHERE p.venda_id=? ORDER BY p.numero",
                       (vid,))

    def parcelas(self, filtro="abertas", cliente_id=None, d1=None, d2=None):
        """filtro: abertas | atrasadas | semana | pagas | todas"""
        h = hoje()
        sql = "SELECT * FROM (" + self._SQL_PARC + ") x WHERE 1=1"
        args = []
        if cliente_id:
            sql += " AND cliente_id=?"
            args.append(cliente_id)
        if filtro in ("abertas", "atrasadas", "semana"):
            sql += " AND valor_c > pago_c"
        if filtro == "atrasadas":
            sql += " AND vencimento < ?"
            args.append(h)
        elif filtro == "semana":
            sql += " AND vencimento >= ? AND vencimento <= ?"
            args += [h, (date.today() + timedelta(days=7)).isoformat()]
        elif filtro == "pagas":
            sql += " AND valor_c <= pago_c AND numero > 0"
        if d1:
            sql += " AND vencimento >= ?"
            args.append(d1)
        if d2:
            sql += " AND vencimento <= ?"
            args.append(d2)
        sql += (" ORDER BY data_pag DESC" if filtro == "pagas"
                else " ORDER BY vencimento, cliente")
        return self._q(sql, args)

    def pagamentos_parcela(self, pid):
        return self._q("SELECT * FROM pagamentos WHERE parcela_id=? "
                       "ORDER BY data, id", (pid,))

    def dar_baixa(self, pid, valor_c=None, data=None, meio=""):
        """Registra pagamento (total por padrão, ou parcial)."""
        p = self.parcela(pid)
        if p is None:
            raise ValueError("Parcela não encontrada.")
        saldo = p["valor_c"] - p["pago_c"]
        if saldo <= 0:
            raise ValueError("Esta parcela já está paga.")
        v = saldo if valor_c is None else int(valor_c)
        if v <= 0:
            raise ValueError("Informe um valor maior que zero.")
        if v > saldo:
            raise ValueError(f"O valor passa do saldo da parcela ({fmt(saldo)}).")
        self.con.execute("INSERT INTO pagamentos(parcela_id, data, valor_c, meio)"
                         " VALUES(?,?,?,?)", (pid, data or hoje(), v, meio))
        self.con.commit()
        return saldo - v

    def plano_recebimento(self, cid, valor_c, primeira=None):
        """Distribui um valor pelas parcelas abertas do cliente, das mais
        antigas para as mais novas (começando por `primeira`, se dada).
        Não grava nada; devolve a lista do que seria abatido."""
        valor_c = int(valor_c)
        if valor_c <= 0:
            raise ValueError("Informe um valor maior que zero.")
        ps = list(self.parcelas("abertas", cliente_id=cid))
        if primeira:
            ps.sort(key=lambda p: (p["id"] != primeira, p["vencimento"],
                                   p["venda_id"], p["numero"]))
        total = sum(p["valor_c"] - p["pago_c"] for p in ps)
        if total <= 0:
            raise ValueError("Este cliente não tem parcelas em aberto.")
        if valor_c > total:
            raise ValueError("O valor passa do saldo devedor do cliente "
                             f"({fmt(total)}).")
        plano, resta = [], valor_c
        for p in ps:
            if resta <= 0:
                break
            falta = p["valor_c"] - p["pago_c"]
            v = min(falta, resta)
            resta -= v
            plano.append({"pid": p["id"], "venda_id": p["venda_id"],
                          "rotulo": _rotulo(self, p),
                          "vencimento": p["vencimento"], "aplicado": v,
                          "falta": falta - v})
        return plano

    def receber_valor(self, cid, valor_c, data=None, meio="", primeira=None):
        """Grava o recebimento distribuído (ver plano_recebimento)."""
        plano = self.plano_recebimento(cid, valor_c, primeira)
        try:
            for it in plano:
                self.con.execute(
                    "INSERT INTO pagamentos(parcela_id, data, valor_c, meio)"
                    " VALUES(?,?,?,?)", (it["pid"], data or hoje(),
                                         it["aplicado"], meio))
            self.con.commit()
        except Exception:
            self.con.rollback()
            raise
        return plano

    def alterar_vencimento(self, pid, iso):
        date.fromisoformat(iso)
        self.con.execute("UPDATE parcelas SET vencimento=? WHERE id=?",
                         (iso, pid))
        self.con.commit()

    def estornar_parcela(self, pid):
        """Desfaz todos os pagamentos de uma parcela."""
        self.con.execute("DELETE FROM pagamentos WHERE parcela_id=?", (pid,))
        self.con.commit()

    # ------------------------------------------------------------ resumos
    def resumo_geral(self):
        h = hoje()
        r = self._q1("""
          SELECT COALESCE(SUM(valor_c - pago_c),0) aberto,
                 COALESCE(SUM(CASE WHEN vencimento < ? THEN valor_c - pago_c
                                   ELSE 0 END),0) atrasado,
                 COUNT(DISTINCT CASE WHEN vencimento < ? THEN cliente_id END)
                   clientes_atraso,
                 COUNT(DISTINCT cliente_id) clientes_devendo
          FROM (""" + self._SQL_PARC + """) x WHERE valor_c > pago_c""",
                     (h, h))
        i, f = inicio_mes(), fim_mes()
        vm = self._q1("SELECT COUNT(*) n, COALESCE(SUM(total_c),0) t FROM vendas"
                      " WHERE data BETWEEN ? AND ?", (i, f))
        rm = self._q1("SELECT COALESCE(SUM(valor_c),0) t FROM pagamentos"
                      " WHERE data BETWEEN ? AND ?", (i, f))
        nc = self._q1("SELECT COUNT(*) n FROM clientes")["n"]
        return {
            "aberto_c": r["aberto"], "atrasado_c": r["atrasado"],
            "clientes_atraso": r["clientes_atraso"],
            "clientes_devendo": r["clientes_devendo"],
            "vendas_mes_n": vm["n"], "vendas_mes_c": vm["t"],
            "recebido_mes_c": rm["t"], "clientes": nc,
        }

    def recebimentos(self, d1, d2):
        return self._q("""
          SELECT g.*, p.numero, p.venda_id, c.nome cliente, v.n_parcelas
          FROM pagamentos g JOIN parcelas p ON p.id=g.parcela_id
          JOIN vendas v ON v.id=p.venda_id JOIN clientes c ON c.id=v.cliente_id
          WHERE g.data BETWEEN ? AND ? ORDER BY g.data, g.id""", (d1, d2))

    def vendas_por_categoria(self, d1, d2):
        return self._q("""
          SELECT COALESCE(NULLIF(i.categoria,''),'Sem categoria') cat,
                 SUM(i.qtd) qtd, SUM(i.total_c) total
          FROM itens i JOIN vendas v ON v.id=i.venda_id
          WHERE v.data BETWEEN ? AND ? GROUP BY cat ORDER BY total DESC""",
                       (d1, d2))

    def ranking_devedores(self, limite=10):
        return [c for c in sorted(self.clientes(), key=lambda r: -r["saldo_c"])
                if c["saldo_c"] > 0][:limite]

    def ranking_compradores(self, d1, d2, limite=10):
        return self._q("""
          SELECT c.nome, COUNT(*) n, SUM(v.total_c) total
          FROM vendas v JOIN clientes c ON c.id=v.cliente_id
          WHERE v.data BETWEEN ? AND ? GROUP BY c.id ORDER BY total DESC
          LIMIT ?""", (d1, d2, limite))


# ------------------------------------------------------------------ textos

def _linha(esq, dir_, larg=40):
    esp = larg - len(esq) - len(dir_)
    if esp < 1:
        esq = esq[:max(0, larg - len(dir_) - 2)] + "…"
        esp = 1
    return esq + " " * esp + dir_


def _rotulo(b, p):
    """Rótulo de parcela a partir de uma linha do banco."""
    if p["numero"] == 0:
        v = b.venda(p["venda_id"])
        return "À vista" if v and v["forma"] == "avista" else "Entrada"
    return f"{p['numero']}/{p['n_parcelas']}"


def relatorio_cliente(b, cid, larg=40):
    c = b.cliente(cid)
    L = larg
    out = ["EXTRATO DO CLIENTE", "=" * L, c["nome"]]
    if c["telefone"]:
        out.append(f"Tel: {c['telefone']}")
    out.append(f"Emitido em {data_br(hoje())}")
    out.append("=" * L)
    total_comp = total_pago = 0
    vendas = list(reversed(b.vendas(cliente_id=cid)))
    if not vendas:
        out.append("Nenhuma compra registrada.")
    for v in vendas:
        total_comp += v["total_c"]
        out.append(_linha(f"Venda nº {v['id']}  {data_br(v['data'])}",
                          fmt(v["total_c"]), L))
        for it in b.itens(v["id"]):
            q = it["qtd"]
            qs = f"{q:g}x " if q != 1 else ""
            out.append(_linha(f"  {qs}{it['descricao']}", fmt(it["total_c"]), L))
        if v["desconto_c"]:
            out.append(_linha("  Desconto", "-" + fmt(v["desconto_c"]), L))
        for p in b.parcelas_venda(v["id"]):
            total_pago += p["pago_c"]
            if p["pago_c"] >= p["valor_c"]:
                st = f"pago {data_br(p['data_pag'])}"
            elif p["pago_c"]:
                st = f"parcial, falta {fmt(p['valor_c'] - p['pago_c'])}"
            elif p["vencimento"] < hoje():
                st = "ATRASADA"
            else:
                st = "em aberto"
            out.append(_linha(f"   {_rotulo(b, p)} venc {data_br(p['vencimento'])}",
                              fmt(p["valor_c"]), L))
            out.append(f"      {st}")
        out.append("-" * L)
    out.append(_linha("Total comprado", fmt(total_comp), L))
    out.append(_linha("Total pago", fmt(total_pago), L))
    out.append(_linha("SALDO DEVEDOR", fmt(total_comp - total_pago), L))
    return "\n".join(out)


def relatorio_vendas(b, d1, d2, larg=40):
    L = larg
    vs = list(reversed(b.vendas(d1, d2)))
    out = ["RELATÓRIO DE VENDAS", "=" * L,
           f"Período: {data_br(d1)} a {data_br(d2)}", "=" * L]
    tot = av = pa = desc = 0
    for v in vs:
        tot += v["total_c"]
        desc += v["desconto_c"]
        if v["forma"] == "avista":
            av += v["total_c"]
            tipo = "à vista"
        else:
            pa += v["total_c"]
            tipo = f"{v['n_parcelas']}x"
        out.append(_linha(f"{data_br(v['data'])} {v['cliente']}",
                          fmt(v["total_c"]), L))
        out.append(f"   nº {v['id']} · {tipo}"
                   + (f" · {v['meio']}" if v["meio"] else ""))
    if not vs:
        out.append("Nenhuma venda no período.")
    out += ["-" * L,
            _linha("Quantidade de vendas", str(len(vs)), L),
            _linha("À vista", fmt(av), L),
            _linha("Parceladas", fmt(pa), L),
            _linha("Descontos dados", fmt(desc), L),
            _linha("TOTAL VENDIDO", fmt(tot), L)]
    if vs:
        out.append(_linha("Ticket médio", fmt(tot // len(vs)), L))
    cats = b.vendas_por_categoria(d1, d2)
    if cats:
        out += ["", "POR CATEGORIA", "-" * L]
        for c in cats:
            out.append(_linha(f"{c['cat']} ({c['qtd']:g} un.)",
                              fmt(c["total"]), L))
    rk = b.ranking_compradores(d1, d2)
    if rk:
        out += ["", "MAIORES COMPRADORES", "-" * L]
        for r in rk:
            out.append(_linha(f"{r['nome']} ({r['n']})", fmt(r["total"]), L))
    return "\n".join(out)


def relatorio_recebimentos(b, d1, d2, larg=40):
    L = larg
    rs = b.recebimentos(d1, d2)
    out = ["RELATÓRIO DE RECEBIMENTOS", "=" * L,
           f"Período: {data_br(d1)} a {data_br(d2)}", "=" * L]
    tot = 0
    por_meio = {}
    for r in rs:
        tot += r["valor_c"]
        m = r["meio"] or "Não informado"
        por_meio[m] = por_meio.get(m, 0) + r["valor_c"]
        rot = ("À vista/entrada" if r["numero"] == 0
               else f"parc. {r['numero']}/{r['n_parcelas']}")
        out.append(_linha(f"{data_br(r['data'])} {r['cliente']}",
                          fmt(r["valor_c"]), L))
        out.append(f"   venda nº {r['venda_id']} · {rot}")
    if not rs:
        out.append("Nenhum recebimento no período.")
    out += ["-" * L]
    for m, v in sorted(por_meio.items(), key=lambda x: -x[1]):
        out.append(_linha(m, fmt(v), L))
    out.append(_linha("TOTAL RECEBIDO", fmt(tot), L))
    return "\n".join(out)


def relatorio_aberto(b, larg=40):
    L = larg
    ps = b.parcelas("abertas")
    out = ["CONTAS A RECEBER", "=" * L, f"Posição em {data_br(hoje())}",
           "=" * L]
    tot = atr = 0
    cli = None
    for p in ps:
        falta = p["valor_c"] - p["pago_c"]
        tot += falta
        late = p["vencimento"] < hoje()
        if late:
            atr += falta
        out.append(_linha(f"{data_br(p['vencimento'])} {p['cliente']}",
                          fmt(falta), L))
        out.append(f"   {_rotulo(b, p)} · venda nº {p['venda_id']}"
                   + ("  ATRASADA" if late else ""))
    if not ps:
        out.append("Nenhuma parcela em aberto.")
    out += ["-" * L, _linha("Em atraso", fmt(atr), L),
            _linha("A vencer", fmt(tot - atr), L),
            _linha("TOTAL A RECEBER", fmt(tot), L)]
    return "\n".join(out)


def relatorio_geral(b, larg=40):
    L = larg
    r = b.resumo_geral()
    i, f = inicio_mes(), fim_mes()
    out = ["RELATÓRIO GERAL", "=" * L, f"Emitido em {data_br(hoje())}", "=" * L,
           _linha("Clientes cadastrados", str(r["clientes"]), L),
           _linha("Clientes devendo", str(r["clientes_devendo"]), L),
           _linha("Clientes em atraso", str(r["clientes_atraso"]), L),
           "",
           _linha("Total a receber", fmt(r["aberto_c"]), L),
           _linha("Em atraso", fmt(r["atrasado_c"]), L),
           "",
           f"MÊS ATUAL ({data_br(i)} a {data_br(f)})",
           _linha("Vendas", f"{r['vendas_mes_n']}", L),
           _linha("Valor vendido", fmt(r["vendas_mes_c"]), L),
           _linha("Valor recebido", fmt(r["recebido_mes_c"]), L)]
    dv = b.ranking_devedores()
    if dv:
        out += ["", "MAIORES SALDOS DEVEDORES", "-" * L]
        for c in dv:
            out.append(_linha(c["nome"] + (" *" if c["atrasadas"] else ""),
                              fmt(c["saldo_c"]), L))
        out.append("(* com parcela em atraso)")
    # últimos 6 meses
    out += ["", "VENDAS x RECEBIMENTOS (6 meses)", "-" * L]
    d = date.today().replace(day=1)
    for k in range(5, -1, -1):
        m = somar_meses(d, -k)
        a, z = inicio_mes(m), fim_mes(m)
        vv = b._q1("SELECT COALESCE(SUM(total_c),0) t FROM vendas WHERE data"
                   " BETWEEN ? AND ?", (a, z))["t"]
        rr = b._q1("SELECT COALESCE(SUM(valor_c),0) t FROM pagamentos WHERE"
                   " data BETWEEN ? AND ?", (a, z))["t"]
        out.append(f"{m.strftime('%m/%Y')}  V {fmt(vv):>13} R {fmt(rr):>13}")
    return "\n".join(out)


def texto_cupom(b, vid):
    v = b.venda(vid)
    L = 36
    out = []
    out.append(b.cfg("negocio").upper())
    for k in ("vendedor", "telefone", "endereco"):
        if b.cfg(k):
            out.append(b.cfg(k))
    out += ["-" * L, f"CUPOM DE VENDA Nº {vid:05d}",
            f"Data: {data_br(v['data'])}", f"Cliente: {v['cliente']}", "-" * L]
    for it in b.itens(vid):
        q = it["qtd"]
        out.append(it["descricao"])
        out.append(_linha(f"  {q:g} x {fmt(it['unit_c'])}", fmt(it["total_c"]), L))
    out.append("-" * L)
    if v["desconto_c"]:
        out.append(_linha("Subtotal", fmt(v["subtotal_c"]), L))
        out.append(_linha("Desconto", "-" + fmt(v["desconto_c"]), L))
    out.append(_linha("TOTAL", fmt(v["total_c"]), L))
    if v["forma"] == "avista":
        out.append("Pagamento à vista" + (f" ({v['meio']})" if v["meio"] else ""))
    else:
        out.append(f"Parcelado em {v['n_parcelas']}x")
        for p in b.parcelas_venda(vid):
            rot = "Entrada" if p["numero"] == 0 else f"{p['numero']}/{v['n_parcelas']}"
            st = " pago" if p["pago_c"] >= p["valor_c"] else ""
            out.append(_linha(f"  {rot} {data_br(p['vencimento'])}",
                              fmt(p["valor_c"]) + st, L))
    if b.cfg("pix"):
        out += ["-" * L, f"Pix: {b.cfg('pix')}"]
    if b.cfg("rodape"):
        out += ["-" * L, b.cfg("rodape")]
    return "\n".join(out)


def texto_cobranca(b, cid):
    c = b.cliente(cid)
    ps = b.parcelas("abertas", cliente_id=cid)
    nome = c["nome"].split()[0]
    linhas = [f"Olá, {nome}! Tudo bem?",
              f"Aqui é {b.cfg('vendedor') or b.cfg('negocio')}. "
              "Segue o resumo das suas parcelas em aberto:", ""]
    tot = 0
    for p in ps:
        falta = p["valor_c"] - p["pago_c"]
        tot += falta
        st = " (vencida)" if p["vencimento"] < hoje() else ""
        linhas.append(f"• {data_br(p['vencimento'])}: {fmt(falta)}{st}")
    linhas += ["", f"Total: {fmt(tot)}"]
    if b.cfg("pix"):
        linhas.append(f"Pix: {b.cfg('pix')}")
    linhas.append("Agradeço desde já!")
    return "\n".join(linhas)


# ------------------------------------------------------------------ CSV

def csv_vendas(b, d1, d2):
    s = io.StringIO()
    w = csv.writer(s, delimiter=";")
    w.writerow(["Venda", "Data", "Cliente", "Item", "Categoria", "Qtd",
                "Unitário", "Total item", "Desconto venda", "Total venda",
                "Forma", "Parcelas", "Meio"])
    for v in reversed(b.vendas(d1, d2)):
        for it in b.itens(v["id"]):
            w.writerow([v["id"], data_br(v["data"]), v["cliente"],
                        it["descricao"], it["categoria"],
                        f"{it['qtd']:g}".replace(".", ","),
                        fmt_num(it["unit_c"]), fmt_num(it["total_c"]),
                        fmt_num(v["desconto_c"]), fmt_num(v["total_c"]),
                        "À vista" if v["forma"] == "avista" else "Parcelado",
                        v["n_parcelas"], v["meio"]])
    return "\ufeff" + s.getvalue()


def csv_parcelas(b):
    s = io.StringIO()
    w = csv.writer(s, delimiter=";")
    w.writerow(["Cliente", "Telefone", "Venda", "Parcela", "Vencimento",
                "Valor", "Pago", "Saldo", "Situação", "Data pagamento"])
    h = hoje()
    for p in b.parcelas("todas"):
        saldo = p["valor_c"] - p["pago_c"]
        st = ("Paga" if saldo <= 0 else
              "Atrasada" if p["vencimento"] < h else "Em aberto")
        w.writerow([p["cliente"], p["telefone"], p["venda_id"],
                    _rotulo(b, p), data_br(p["vencimento"]),
                    fmt_num(p["valor_c"]), fmt_num(p["pago_c"]),
                    fmt_num(saldo), st, data_br(p["data_pag"])])
    return "\ufeff" + s.getvalue()


def csv_clientes(b):
    s = io.StringIO()
    w = csv.writer(s, delimiter=";")
    w.writerow(["Nome", "Telefone", "Endereço", "Observação", "Saldo devedor",
                "Parcelas atrasadas"])
    for c in b.clientes():
        w.writerow([c["nome"], c["telefone"], c["endereco"], c["obs"],
                    fmt_num(c["saldo_c"]), c["atrasadas"]])
    return "\ufeff" + s.getvalue()

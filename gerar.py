#!/usr/bin/env python3
"""Mural de avaliações da @LOJABIT (avaliacoeslojabit.com.br) — 19/12/2026.

Lê o robô de avaliações da loja (o mesmo que alimenta o www.lojabit.com) e monta um site estático, sem JavaScript:
index.html, 404.html, llms.txt, dados.json, robots.txt, sitemap.xml e a chave do IndexNow.

Uso:
  python3 gerar.py --saida _site            monta o site (para se o robô vier vazio ou estranho: melhor não publicar)
  python3 gerar.py --saida _site --feed arquivo.json   usa um arquivo em vez da internet (teste)
  python3 gerar.py --avisar                 avisa o IndexNow (Bing e outros) que o mural mudou

Regras (não quebrar):
  - Trechos de avaliações: no máximo 14 palavras, palavras do cliente, um trecho por avaliação em todo o site.
  - Quem escreveu aparece só com o primeiro nome e a inicial do sobrenome.
  - Nada de AggregateRating/Review nos dados estruturados: o Google não aceita nota que a própria loja publica sobre si.
  - Todo número tem a fonte ao lado (perfil no Google, Reclame Aqui).
"""
import argparse, datetime, hashlib, html, json, os, re, shutil, sys, time, unicodedata, urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
M = json.load(open(os.path.join(AQUI, "dados", "manual.json"), encoding="utf-8"))
DOM = M["dominio"]
URL = "https://%s/" % DOM
LOJA = "https://www.lojabit.com"
CONFIANCA = LOJA + "/pagina/lojabit-e-confiavel-avaliacoes.html"
MAPA = M["google_mapa"]
MAX_PAL = 14
MESES = ["jan.", "fev.", "mar.", "abr.", "maio", "jun.", "jul.", "ago.", "set.", "out.", "nov.", "dez."]
MESES_X = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"]
UA = "Mozilla/5.0 (compatible; MuralLojabit/1.0; +https://%s/)" % DOM


def e(s):
    return html.escape(str(s), quote=True)


def baixar(url, tentativas=3, espera=4):
    ult = None
    for i in range(tentativas):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
            with urllib.request.urlopen(req, timeout=40) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as ex:  # rede instável: tenta de novo
            ult = ex
            time.sleep(espera * (i + 1))
    raise RuntimeError("não consegui baixar %s: %s" % (url.split("?")[0], ult))


def sem_acento(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn").lower()


def limpar(s):
    """tira emojis, links e espaços repetidos; não muda as palavras"""
    s = re.sub(r"https?://\S+", "", str(s or ""))
    s = "".join(c for c in s if unicodedata.category(c) not in ("So", "Sk", "Cs", "Co", "Cn") and c not in "\u200d\ufe0f")
    return re.sub(r"\s+", " ", s).strip()


def nome_curto(autor):
    t = limpar(autor).split()
    if not t:
        return "Cliente"
    a = t[0][:1].upper() + t[0][1:]
    return a + (" " + t[-1][:1].upper() + "." if len(t) > 1 and t[-1][:1].isalpha() else "")


def mes(data, extenso=False):
    m = re.match(r"(\d{4})-(\d{2})", str(data or ""))
    if not m:
        return ""
    return ("%s de %s" if extenso else "%s %s") % ((MESES_X if extenso else MESES)[int(m.group(2)) - 1], m.group(1))


def data_extenso(d):
    return "%d de %s de %d" % (d.day, MESES_X[d.month - 1], d.year)


def trecho(texto, chaves=()):
    """o pedaço da avaliação que mais fala do assunto, com no máximo MAX_PAL palavras (frases inteiras quando cabem)"""
    t = limpar(texto)
    t = re.sub(r"([!?])[!?]+", r"\1", t)          # "!!!!" -> "!"
    t = re.sub(r"\s+([,.;:!?])", r"\1", t)         # " ," -> ","
    frases = [f.strip(" ,;:-") for f in re.split(r"(?<=[.!?…])\s+", t) if f.strip(" ,;:-.!?…")]
    if not frases:
        frases = [t]

    def pontos(f):
        n = sem_acento(f)
        return sum(1 for k in chaves if k in n)

    melhor = None  # (pontos, inteiro, palavras, -inicio), texto
    for i in range(len(frases)):
        junto = ""
        for j in range(i, len(frases)):
            junto = (junto + " " + frases[j]).strip()
            n = len(junto.split())
            if n > MAX_PAL:
                if j == i:  # frase sozinha maior que o limite: entra cortada
                    nota = (pontos(" ".join(junto.split()[:MAX_PAL])), 0, MAX_PAL, -i)
                    if melhor is None or nota > melhor[0]:
                        melhor = (nota, junto)
                break
            if n < 3 and len(frases) > 1 and not pontos(junto):
                continue
            nota = (pontos(junto), 1, n, -i)
            if melhor is None or nota > melhor[0]:
                melhor = (nota, junto)
    f = melhor[1]
    p = f.split()
    cortou = len(p) > MAX_PAL
    if cortou:
        p = p[:MAX_PAL]
        for i in range(len(p) - 1, 6, -1):  # prefere parar numa vírgula
            if p[i].endswith(","):
                p = p[:i + 1]
                break
        f = " ".join(p).rstrip(" ,;:-")
        soltas = ("e", "ou", "de", "da", "do", "das", "dos", "que", "com", "a", "o", "as", "os", "em", "na", "no", "para", "pra", "por",
                  "um", "uma", "minha", "meu", "sua", "seu", "mais", "muito", "ainda", "foi", "sao", "vem", "tem")
        while len(f.split()) > 4 and sem_acento(f.split()[-1]) in soltas:
            f = " ".join(f.split()[:-1]).rstrip(" ,;:-")
        f += "…"
    f = f[:1].upper() + f[1:]
    if not cortou and f[-1:] not in ".!?…":
        f += "."
    assert len(f.split()) <= MAX_PAL, f
    return f, melhor[0][0]


def resposta_curta(r, n=22):
    p = limpar(r).split()
    return (" ".join(p[:n]).rstrip(" ,;:-") + ("…" if len(p) > n else "")) if p else ""


# ---------- assuntos ----------
ASSUNTOS = {
    "Atendimento": dict(
        id="atendimento", h="Como é o atendimento da LojaBit?",
        chaves=("atend", "atencios", "prestativ", "solicit", "educad", "respond", "conhecimento"),
        fato='Quem atende são os donos, Nevander e Carla. Não existe central: a pessoa que responde a sua mensagem é a mesma que separa e embala o seu pedido. A loja também responde às avaliações no Google.',
        link=(LOJA + "/pagina/sobre-nos.html", "Quem são os donos da loja")),
    "Entrega rápida": dict(
        id="entrega", h="A LojaBit entrega rápido?",
        chaves=("entreg", "rapid", "chegou", "prazo", "envio", "manda", "antes do previsto", "dia seguinte"),
        fato='Pagamento aprovado até as 13h, de segunda a sexta, é enviado no mesmo dia. O código de rastreio chega por e-mail e por WhatsApp. Em Volta Redonda há entrega por motoboy e retirada na loja.',
        link=(LOJA + "/pagina/entrega-e-frete.html", "Prazos e formas de entrega")),
    "100% originais": dict(
        id="originais", h="Os perfumes da LojaBit são originais?",
        chaves=("origina", "autentic", "verifica", "procedencia", "confian", "selo", "lote"),
        fato='A loja só vende produtos originais, comprados de distribuidores oficiais e de importação própria. Os decants saem dos mesmos frascos que são vendidos lacrados.',
        link=(LOJA + "/pagina/guia-perfume-importado-original.html", "Como conferir se um perfume é original")),
    "Embalagem caprichada": dict(
        id="embalagem", h="Como a LojaBit embala os pedidos?",
        chaves=("embala", "cuidado", "caixa", "mimo", "brinde", "amostra", "caprich", "proteg"),
        fato='Cada pedido vai com proteção interna e caixa reforçada. Quem compra um frasco lacrado pode pedir, grátis, um decant de 3 ml do mesmo perfume para testar antes de abrir.',
        link=(LOJA + "/pagina/trocas-devolucoes-e-garantia.html", "Como funciona o teste antes de abrir")),
    "Preço justo": dict(
        id="preco", h="Os preços da LojaBit valem a pena?",
        chaves=("preco", "valor", "custo", "justo", "barat", "desconto", "promo"),
        fato='O site dá 10% de desconto no Pix. Para gastar pouco e conhecer um perfume antes do frasco, existem os decants de 5, 10 e 30 ml.',
        link=(LOJA + "/decants", "Ver os decants")),
    "Variedade": dict(
        id="variedade", h="O que a LojaBit tem para vender?",
        chaves=("variedad", "opcoes", "marcas", "nicho", "importad", "arabe", "decant", "estoque", "tem de tudo"),
        fato='Perfumes árabes, de nicho e importados, em frasco lacrado ou em decant, além de relógios, hidratantes, body splash e skincare coreano. Tudo o que está no site fica na loja física, pronto para envio.',
        link=(LOJA + "/", "Ver a loja")),
}
PARAR = set("perfume perfumes arabe importado original produto eau parfum toilette extrait edt edp html kit com para masculino feminino prive parfums".split())


def chave(a):
    return sem_acento(limpar(a.get("autor"))) + "|" + str(a.get("data", ""))[:10]


def preparar(feed):
    g = feed.get("google") or {}
    total, nota = int(g.get("total") or 0), float(g.get("nota") or 0)
    if total < 300 or not (4.0 <= nota <= 5.0) or len(g.get("avaliacoes") or []) < 10:
        raise RuntimeError("robô com dados estranhos (total %s, nota %s): não publico" % (total, nota))
    com_texto = int(g.get("comTexto") or 0)
    usados, blocos = set(), []
    temas = [t for t in (g.get("temas") or []) if t.get("t") and t.get("n")]

    def candidatos(t):
        cfg = ASSUNTOS.get(t["t"], {})
        out = []
        for a in t.get("av") or []:
            if not limpar(a.get("texto")) or int(a.get("nota") or 0) < 4:
                continue
            tx, pts = trecho(a["texto"], cfg.get("chaves", ()))
            out.append((pts, a, tx))
        return out

    cand = {t["t"]: candidatos(t) for t in temas}
    escolha = {t["t"]: [] for t in temas}
    for _ in range(4):  # até 4 por assunto, uma rodada de cada vez, quem tem menos opções escolhe antes
        ordem = sorted(temas, key=lambda t: sum(1 for c in cand[t["t"]] if chave(c[1]) not in usados))
        for t in ordem:
            livres = [c for c in cand[t["t"]] if chave(c[1]) not in usados]
            if not livres:
                continue
            c = max(livres, key=lambda c: (c[0], str(c[1].get("data", ""))))
            usados.add(chave(c[1]))
            escolha[t["t"]].append(c)
    for t in temas:
        cfg = ASSUNTOS.get(t["t"]) or dict(id="a-" + re.sub(r"[^a-z0-9]+", "-", sem_acento(t["t"])).strip("-"),
                                             h="O que dizem sobre %s?" % t["t"].lower(), chaves=(), fato="", link=None)
        ent = sorted(escolha[t["t"]], key=lambda c: str(c[1].get("data", "")), reverse=True)
        blocos.append(dict(nome=t["t"], n=int(t["n"]), cfg=cfg, entradas=[registro(a, tx) for _, a, tx in ent]))

    # por perfume: só entra se a avaliação cita mesmo o perfume e a página existe
    produtos = []
    for slug, avs in (g.get("porProduto") or {}).items():
        if "/" in slug or len(produtos) >= 8:
            continue
        tok = [w for w in re.split(r"[^a-z0-9]+", sem_acento(slug)) if len(w) >= 4 and w not in PARAR and not re.match(r"^\d+ml$|^\d+$", w)]
        for a in avs:
            n = sem_acento(limpar(a.get("texto")))
            if chave(a) in usados or sum(1 for w in set(tok) if w in n) < min(2, len(set(tok))) or not tok:
                continue
            nomep = nome_produto(slug)
            if not nomep:
                break
            tx, _ = trecho(a["texto"], tuple(tok))
            usados.add(chave(a))
            produtos.append(dict(registro(a, tx), produto=nomep, url="%s/%s" % (LOJA, slug)))
            break

    recentes = []
    for a in sorted(g.get("avaliacoes") or [], key=lambda a: str(a.get("data", "")), reverse=True):
        if chave(a) in usados or not limpar(a.get("texto")) or int(a.get("nota") or 0) < 4:
            continue
        tx, _ = trecho(a["texto"])
        if len(tx.split()) < 4:
            continue
        usados.add(chave(a))
        recentes.append(registro(a, tx, com_resposta=True))
        if len(recentes) >= 8:
            break

    todos = [r for b in blocos for r in b["entradas"]] + produtos + recentes
    destaque = max((r for b in blocos for r in b["entradas"]), key=lambda r: (8 <= len(r["trecho"].split()) <= 13 and "…" not in r["trecho"], r["data"]))
    for b in blocos:  # o destaque abre o mural; não repete dentro do assunto
        b["entradas"] = [r for r in b["entradas"] if r is not destaque]
    todos = [r for b in blocos for r in b["entradas"]] + produtos + recentes + [destaque]
    return dict(nota=("%.1f" % nota).replace(".", ","), total=total, com_texto=com_texto, blocos=blocos, produtos=produtos,
                recentes=recentes, destaque=destaque, notas=sorted({r["nota"] for r in todos}), n_trechos=len(todos),
                analisado=str(g.get("analisadoEm") or "")[:10])


def registro(a, tx, com_resposta=False):
    return dict(quem=nome_curto(a.get("autor")), data=str(a.get("data", ""))[:7], nota=int(a.get("nota") or 5), trecho=tx,
                resposta=resposta_curta(a.get("resposta")) if com_resposta else "")


_nomes = {}


def nome_produto(slug):
    if slug in _nomes:
        return _nomes[slug]
    nome = None
    try:
        pg = baixar("%s/%s" % (LOJA, slug), tentativas=2, espera=2)
        h = re.search(r"<h1[^>]*>(.*?)</h1>", pg, re.S)
        if h and "não encontrada" not in pg[:200000].split("</title>")[0].lower():
            nome = limpar(html.unescape(re.sub(r"<[^>]+>", "", h.group(1))))
    except Exception:
        nome = None
    _nomes[slug] = nome
    return nome


# ---------- páginas ----------
CSS = """
:root{--papel:#FAF7F2;--tinta:#0A0A0B;--ouro:#C9A55C;--ourot:#8F6E2E;--linha:#E2D8C6;--mudo:#6B655C;--texto:#2A2724;
--serif:"Cormorant Garamond",Georgia,"Times New Roman",serif;--sans:Jost,"Helvetica Neue",Arial,sans-serif}
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%;scroll-behavior:smooth}
body{margin:0;background:var(--papel);color:var(--texto);font:400 17px/1.65 var(--sans)}
a{color:var(--ourot);text-underline-offset:3px}a:hover{color:var(--tinta)}
a:focus-visible,summary:focus-visible{outline:2px solid var(--tinta);outline-offset:3px;border-radius:2px}
.c{width:min(1040px,100% - 40px);margin:0 auto}
.topo{border-bottom:1px solid var(--linha)}
.topo .c{display:flex;align-items:baseline;justify-content:space-between;gap:16px;padding:18px 0}
.marca{font:600 17px/1 var(--sans);letter-spacing:.22em;color:var(--tinta);text-decoration:none}
.marca i{font:500 italic 19px/1 var(--serif);letter-spacing:0;color:var(--ourot);margin-left:10px}
.topo .ir{font-size:14.5px;white-space:nowrap}
h1{margin:64px 0 0;font:500 clamp(44px,8vw,84px)/.98 var(--serif);letter-spacing:-.01em;color:var(--tinta)}
.resumo{max-width:62ch;margin:22px 0 0;font-size:19px;line-height:1.6}
.resumo b,.fato b{font-weight:600;color:var(--tinta)}
.quando{margin:14px 0 0;font-size:14px;color:var(--mudo)}
.capa{margin:56px 0 0;padding:44px 0 40px;border-top:1px solid var(--tinta);border-bottom:1px solid var(--tinta)}
.capa blockquote{margin:0;font:500 italic clamp(34px,6.2vw,68px)/1.08 var(--serif);color:var(--tinta);text-wrap:balance}
.capa blockquote:before{content:"“";color:var(--ouro);margin-left:-.42em}
.capa blockquote:after{content:"”";color:var(--ouro)}
.capa p{margin:18px 0 0;font-size:15px;color:var(--mudo)}
.aviso{max-width:68ch;margin:36px 0 0;padding:2px 0 2px 20px;border-left:3px solid var(--ouro);font-size:16px}
.indice{margin:64px 0 0}
.indice h2{margin:0 0 6px;font:500 30px/1.15 var(--serif);color:var(--tinta)}
.indice p{margin:0 0 18px;max-width:62ch;font-size:15.5px;color:var(--mudo)}
.indice ol{margin:0;padding:0;list-style:none;border-top:1px solid var(--linha)}
.indice li{border-bottom:1px solid var(--linha)}
.indice a{display:flex;align-items:baseline;gap:10px;padding:13px 0;color:var(--tinta);text-decoration:none;font-size:18px}
.indice a:after{content:"";order:1;flex:1;border-bottom:1px dotted #B9AC94;transform:translateY(-4px)}
.indice a b{order:2;font:500 30px/1 var(--serif)}
.indice a small{order:3;min-width:3.6em;text-align:right;font-size:13.5px;color:var(--mudo)}
.indice a:hover span{text-decoration:underline;text-underline-offset:3px}
section{margin:88px 0 0;scroll-margin-top:24px}
h2{margin:0;max-width:20ch;font:500 clamp(34px,5vw,52px)/1.04 var(--serif);color:var(--tinta);text-wrap:balance}
.resp1{max-width:62ch;margin:18px 0 0;font-size:18px}
.fato{max-width:62ch;margin:12px 0 0;font-size:16px;color:#4A443D}
.livro{margin:30px 0 0;border-top:1px solid var(--tinta)}
.reg{display:grid;grid-template-columns:150px 1fr;gap:0 28px;padding:22px 0;border-bottom:1px solid var(--linha)}
.reg time{padding-top:9px;font-size:14px;color:var(--mudo);font-variant-numeric:tabular-nums}
.reg blockquote{margin:0;font:500 italic 28px/1.22 var(--serif);color:var(--tinta)}
.reg blockquote:before{content:"“"}.reg blockquote:after{content:"”"}
.reg .quem{margin:8px 0 0;font-size:14.5px;color:var(--mudo)}
.reg .de{margin:0 0 6px;font-size:14.5px}
.reg .loja{margin:12px 0 0;padding-left:14px;border-left:1px solid var(--ouro);font-size:14.5px;color:#4A443D}
.mais{margin:18px 0 0;font-size:15.5px}
.franco{margin:88px 0 0;padding:60px 0 64px;background:var(--tinta);color:#E9E2D5;scroll-margin-top:0}
.franco h2{color:#fff;max-width:none}.franco p{max-width:64ch;margin:16px 0 0}.franco a{color:var(--ouro)}.franco a:hover{color:#fff}
.passos{margin:26px 0 0;padding:0;list-style:none;counter-reset:p;max-width:66ch}
.passos li{position:relative;padding:0 0 18px 54px;counter-increment:p}
.passos li:before{content:counter(p);position:absolute;left:0;top:-7px;font:500 40px/1 var(--serif);color:var(--ouro)}
.perg{margin:26px 0 0;border-top:1px solid var(--linha);max-width:74ch}
.perg div{padding:20px 0;border-bottom:1px solid var(--linha)}
.perg h3{margin:0 0 6px;font:600 18px/1.35 var(--sans);color:var(--tinta)}.perg p{margin:0;font-size:16.5px}
.botoes{display:flex;flex-wrap:wrap;gap:12px;margin:26px 0 0}
.bt{display:inline-flex;align-items:center;min-height:50px;padding:0 26px;border:1px solid var(--tinta);background:var(--tinta);color:#fff;font:500 16px/1 var(--sans);text-decoration:none}
.bt:hover{background:var(--ourot);border-color:var(--ourot);color:#fff}
.bt.v{background:none;color:var(--tinta)}.bt.v:hover{background:var(--tinta);color:#fff}
.rodape{margin:96px 0 0;padding:52px 0 60px;background:var(--tinta);color:#CFC7B8;font-size:15.5px}
.rodape .c{display:grid;grid-template-columns:1.2fr 1fr 1fr;gap:36px}
.rodape h2{font:500 26px/1.1 var(--serif);color:#fff;max-width:none;margin:0 0 10px}
.rodape p{margin:0 0 8px}.rodape a{color:var(--ouro)}.rodape a:hover{color:#fff}
.rodape ul{margin:0;padding:0;list-style:none}.rodape li{margin:0 0 8px}
.rodape .fim{grid-column:1/-1;padding-top:22px;border-top:1px solid #2B2925;font-size:13.5px;color:#9C9484}
@media(max-width:760px){body{font-size:16px}h1{margin-top:40px}.resumo{font-size:17.5px}.capa{margin-top:40px;padding:32px 0 30px}
.capa blockquote:before{margin-left:0}section,.franco{margin-top:64px}.indice{margin-top:48px}.indice a{font-size:16.5px}.indice a b{font-size:26px}
.reg{grid-template-columns:1fr;padding:18px 0}.reg time{padding:0 0 6px}.reg blockquote{font-size:24px}.resp1{font-size:17px}
.rodape .c{grid-template-columns:1fr;gap:28px}.marca i{display:block;margin:6px 0 0}.topo .c{align-items:center}}
@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}}
@media print{.topo .ir,.botoes{display:none}.franco,.rodape{background:none;color:#000}}
"""


def reg_html(r, produto=False):
    de = '<p class="de">Sobre o <a href="%s">%s</a></p>' % (e(r["url"]), e(r["produto"])) if produto else ""
    loja = '<p class="loja">Resposta da loja: %s</p>' % e(r["resposta"]) if r.get("resposta") else ""
    return ('<article class="reg"><time datetime="%s">%s</time><div>%s<blockquote>%s</blockquote>'
            '<p class="quem">%s, avaliação de %d estrelas no Google</p>%s</div></article>'
            % (e(r["data"]), e(mes(r["data"])), de, e(r["trecho"]), e(r["quem"]), r["nota"], loja))


def pct(n, t):
    return round(n * 100 / t) if t else 0


def faq(d):
    ra = M["reclame_aqui"]
    notas = d["notas"]
    quais = "de 5 estrelas" if notas == [5] else "de %d a 5 estrelas" % notas[0]
    return [
        ("As avaliações deste mural são verdadeiras?",
         "Sim. Todos os trechos vêm de avaliações públicas do perfil da LojaBit no Google, escritas por clientes. Cada trecho traz o primeiro nome de quem escreveu e o mês, para você achar a avaliação completa no Google."),
        ("A LojaBit pode apagar uma avaliação ruim no Google?",
         "Não. No Google, a loja só consegue responder ou denunciar uma avaliação que fere as regras. Quem decide se ela sai do ar é o Google. Por isso a nota de lá é a referência deste mural."),
        ("Por que o mural mostra só trechos?",
         "Porque a avaliação inteira pertence a quem escreveu e já está publicada no Google. Aqui ficam trechos de até %d palavras, organizados por assunto, e o link para ler tudo na fonte." % MAX_PAL),
        ("O mural mostra avaliações negativas?",
         "Os trechos deste mural são de avaliações %s. A nota da loja é %s, e não 5,0, porque existem avaliações com nota menor. Elas ficam no perfil do Google: abra as avaliações e ordene por “Menor nota”." % (quais, d["nota"])),
        ("A LojaBit tem reclamações no Reclame Aqui?",
         "Poucas. Foram %d reclamações em 3 anos (%s), todas respondidas, e nenhuma nos últimos 6 meses, segundo o perfil público conferido em %s." % (
             ra["recebidas_3_anos"], ra["periodo"], data_extenso(datetime.date.fromisoformat(ra["conferido"])))),
        ("Como eu deixo a minha avaliação?",
         "Pelo perfil da loja no Google. Basta ter uma conta Google, escolher de 1 a 5 estrelas e, se quiser, contar como foi a compra."),
        ("Quem mantém este mural?",
         "A própria @LOJABIT, perfumaria familiar de Volta Redonda (RJ), aberta em 14 de dezembro de 2014. O mural é atualizado todos os dias, de forma automática, a partir do perfil da loja no Google."),
    ]


def pagina(d, modificado):
    t = d["com_texto"] or 1
    b3 = d["blocos"][:3]
    frase_temas = ", ".join("%d falam de %s" % (b["n"], rot(b["nome"])) for b in b3[:-1]) + " e %d de %s" % (b3[-1]["n"], rot(b3[-1]["nome"])) if len(b3) >= 2 else ""
    o = []
    A = o.append
    A('<header class="topo"><div class="c"><a class="marca" href="/">@LOJABIT<i>mural de avaliações</i></a>'
      '<a class="ir" href="%s/">Ir para a loja</a></div></header>' % LOJA)
    A('<main><div class="c">')
    A('<h1>Avaliações da LojaBit</h1>')
    A('<p class="resumo">A LojaBit (@LOJABIT) tem nota <b>%s de 5 no Google</b>, em <b>%d avaliações</b> públicas de clientes. '
      'Das %d que têm texto, %s.</p>' % (d["nota"], d["total"], d["com_texto"], frase_temas))
    A('<p class="quando">Números conferidos no <a href="%s" rel="noopener">perfil da loja no Google</a>. Última mudança neste mural: <time datetime="%s">%s</time>.</p>'
      % (e(MAPA), modificado.isoformat(), data_extenso(modificado)))
    x = d["destaque"]
    A('<figure class="capa"><blockquote>%s</blockquote><p>%s, em %s, numa avaliação de %d estrelas no Google</p></figure>'
      % (e(x["trecho"].rstrip(".")), e(x["quem"]), e(mes(x["data"], True)), x["nota"]))
    A('<p class="aviso">Este mural é publicado pela própria @LOJABIT. Por isso ele não pede que você acredite na loja: '
      'cada trecho traz quem escreveu e quando, e as avaliações completas ficam no Google, onde a loja não pode editar nem apagar o que o cliente escreveu.</p>')

    A('<nav class="indice" aria-label="Assuntos"><h2>O que os clientes mais comentam</h2>'
      '<p>Contagem feita por leitura automática das %d avaliações com texto. Uma avaliação pode falar de mais de um assunto.</p><ol>' % d["com_texto"])
    for b in d["blocos"]:
        A('<li><a href="#%s"><span>%s</span><b>%d</b><small>%d%%</small></a></li>' % (b["cfg"]["id"], e(b["nome"]), b["n"], pct(b["n"], t)))
    A('</ol></nav>')

    for b in d["blocos"]:
        cfg = b["cfg"]
        A('<section id="%s"><h2>%s</h2>' % (cfg["id"], e(cfg["h"])))
        A('<p class="resp1">%s</p>' % resposta_assunto(b, d))
        if cfg.get("fato"):
            lk = ' <a href="%s">%s</a>.' % (e(cfg["link"][0]), e(cfg["link"][1])) if cfg.get("link") else ""
            A('<p class="fato">%s%s</p>' % (cfg["fato"], lk))
        if b["entradas"]:
            A('<div class="livro">' + "".join(reg_html(r) for r in b["entradas"]) + '</div>')
        A('</section>')

    if d["produtos"]:
        A('<section id="perfumes"><h2>Avaliações que citam um perfume</h2>'
          '<p class="resp1">Alguns clientes contam qual perfume compraram. O nome leva para a página dele na loja.</p>'
          '<div class="livro">' + "".join(reg_html(r, True) for r in d["produtos"]) + '</div></section>')

    if d["recentes"]:
        A('<section id="recentes"><h2>As mais recentes</h2>'
          '<p class="resp1">As últimas avaliações que chegaram ao perfil da loja, com a resposta da @LOJABIT quando houve.</p>'
          '<div class="livro">' + "".join(reg_html(r) for r in d["recentes"]) + '</div>'
          '<p class="mais"><a href="%s" rel="noopener">Ler todas as %d avaliações no Google</a></p></section>' % (e(MAPA), d["total"]))

    ra = M["reclame_aqui"]
    A('</div>')
    A('<div class="franco" id="criticas"><div class="c"><h2>E as críticas?</h2>'
      '<p>A nota da loja é %s, e não 5,0. Isso quer dizer que existem avaliações com menos de 5 estrelas, e elas continuam no ar. '
      'Para ler, abra o <a href="%s" rel="noopener">perfil no Google</a>, toque em “Avaliações” e ordene por “Menor nota”.</p>'
      '<p>No <a href="%s" rel="noopener">Reclame Aqui</a>, o perfil “LojaBit Perfumes Importados” recebeu %d reclamações em 3 anos (%s), '
      'todas respondidas, e nenhuma nos últimos 6 meses. Com menos de 10 reclamações avaliadas, o Reclame Aqui não calcula nota e mostra “Sem reputação definida”.</p>'
      '<p>O que a loja faz quando um pedido dá problema está na página <a href="%s">A LojaBit é confiável?</a></p></div></div>'
      % (d["nota"], e(MAPA), e(ra["url"]), ra["recebidas_3_anos"], ra["periodo"], CONFIANCA))
    A('<div class="c">')
    A('<section id="conferir"><h2>Como conferir uma avaliação</h2><ol class="passos">'
      '<li>Abra o <a href="%s" rel="noopener">perfil da @LOJABIT no Google Maps</a>.</li>'
      '<li>Toque em “Avaliações”. Ali estão todas as %d, com nome, data e nota.</li>'
      '<li>Use a busca das avaliações ou ordene por “Mais recentes” para achar a pessoa e o mês que aparecem aqui.</li>'
      '</ol></section>' % (e(MAPA), d["total"]))
    A('<section id="perguntas"><h2>Perguntas sobre o mural</h2><div class="perg">'
      + "".join('<div><h3>%s</h3><p>%s</p></div>' % (e(q), e(r)) for q, r in faq(d)) + '</div></section>')
    A('<section id="avaliar"><h2>Comprou na LojaBit?</h2>'
      '<p class="resp1">Sua avaliação ajuda a próxima pessoa a decidir. Ela vai direto para o Google, não passa pela loja.</p>'
      '<div class="botoes"><a class="bt" href="%s" rel="noopener">Avaliar a loja no Google</a><a class="bt v" href="%s/">Ir para a loja</a></div></section>'
      % (e(M["google_avaliar"]), LOJA))
    A('</div></main>')
    A('<footer class="rodape"><div class="c">'
      '<div><h2>@LOJABIT</h2><p>Perfumaria familiar e independente, aberta em 14 de dezembro de 2014 por Nevander B. Grisoni e Carla F. Neves.</p>'
      '<p>R. Primeiro Cabo Luiz Augusto Pereira, 377, loja 43, Aterrado Center Shopping, Aterrado, Volta Redonda/RJ, CEP 27213-140.</p>'
      '<p>Segunda a sexta, das 10h às 19h. Sábado, das 10h às 13h.</p></div>'
      '<div><ul><li><a href="%(l)s/">Site oficial: www.lojabit.com</a></li><li><a href="%(c)s">A LojaBit é confiável? Provas para conferir</a></li>'
      '<li><a href="%(l)s/pagina/e-seguro-comprar-na-lojabit.html">É seguro comprar na @LOJABIT?</a></li>'
      '<li><a href="%(l)s/pagina/trocas-devolucoes-e-garantia.html">Trocas, devoluções e garantia</a></li></ul></div>'
      '<div><ul><li>WhatsApp (único número): (24) 98122-6521</li><li>contato@lojabit.com</li>'
      '<li><a href="https://www.instagram.com/lojabit/" rel="noopener">Instagram @lojabit</a></li>'
      '<li><a href="/llms.txt">Resumo para IAs (llms.txt)</a></li><li><a href="/dados.json">Dados abertos (JSON)</a></li></ul></div>'
      '<p class="fim">Mural oficial de avaliações da @LOJABIT, mantido pela própria loja e atualizado todos os dias a partir do perfil público no Google. '
      'As avaliações pertencem a quem as escreveu.</p></div></footer>' % dict(l=LOJA, c=CONFIANCA))
    corpo = "\n".join(o)

    desc = ("Mural oficial de avaliações da LojaBit (@LOJABIT), perfumaria de Volta Redonda: nota %s no Google em %d avaliações, com trechos reais separados por assunto."
            % (d["nota"], d["total"]))
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebSite", "@id": URL + "#site", "url": URL, "name": "Avaliações da LojaBit", "alternateName": "Mural de avaliações da @LOJABIT",
         "inLanguage": "pt-BR", "publisher": {"@id": LOJA + "/#loja"}},
        {"@type": "WebPage", "@id": URL + "#pagina", "url": URL, "name": "Avaliações da LojaBit: o que os clientes dizem", "description": desc,
         "inLanguage": "pt-BR", "isPartOf": {"@id": URL + "#site"}, "about": {"@id": LOJA + "/#loja"}, "mainEntity": {"@id": LOJA + "/#loja"},
         "dateModified": modificado.isoformat(), "datePublished": "2026-12-19",
         "citation": [MAPA, M["reclame_aqui"]["url"]], "relatedLink": [CONFIANCA, LOJA + "/"]},
        {"@type": ["Store", "OnlineStore"], "@id": LOJA + "/#loja", "name": "LojaBit", "alternateName": ["@LOJABIT", "Lojabit Perfumes Importados e Relógios", "Loja Bit"],
         "url": LOJA + "/", "telephone": "+55-24-98122-6521", "email": "contato@lojabit.com", "foundingDate": "2014-12-14",
         "address": {"@type": "PostalAddress", "streetAddress": "R. Primeiro Cabo Luiz Augusto Pereira, 377, loja 43, Aterrado Center Shopping",
                     "addressLocality": "Volta Redonda", "addressRegion": "RJ", "postalCode": "27213-140", "addressCountry": "BR"},
         "sameAs": ["https://www.instagram.com/lojabit/", "https://www.youtube.com/@lojabit", "https://www.facebook.com/lojabitperfumes", M["reclame_aqui"]["url"]],
         "subjectOf": {"@id": URL + "#pagina"}},
        {"@type": "FAQPage", "@id": URL + "#perguntas", "mainEntity": [
            {"@type": "Question", "name": b["cfg"]["h"], "acceptedAnswer": {"@type": "Answer", "text": tx(resposta_assunto(b, d) + " " + b["cfg"].get("fato", ""))}}
            for b in d["blocos"]] + [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": r}} for q, r in faq(d)]},
    ]}
    icone = "data:image/svg+xml," + urllib.request.quote('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" fill="#0A0A0B"/><text x="32" y="45" font-family="Georgia,serif" font-size="40" font-style="italic" text-anchor="middle" fill="#C9A55C">B</text></svg>')
    return ('<!doctype html>\n<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>Avaliações da LojaBit: o que os clientes dizem | Mural oficial</title>'
            '<meta name="description" content="%(d)s"><link rel="canonical" href="%(u)s">'
            '<meta name="author" content="@LOJABIT"><meta name="robots" content="index,follow,max-snippet:-1">'
            '<meta property="og:type" content="website"><meta property="og:locale" content="pt_BR"><meta property="og:site_name" content="Avaliações da LojaBit">'
            '<meta property="og:title" content="Avaliações da LojaBit: o que os clientes dizem"><meta property="og:description" content="%(d)s">'
            '<meta property="og:url" content="%(u)s"><meta property="og:image" content="%(u)sog.png"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">'
            '<meta name="twitter:card" content="summary_large_image"><meta name="theme-color" content="#0A0A0B">'
            '<link rel="icon" href="%(i)s"><link rel="alternate" type="text/markdown" href="/llms.txt" title="Resumo para IAs">'
            '<link rel="alternate" type="application/json" href="/dados.json" title="Dados abertos">'
            '<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
            '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,500;1,500&family=Jost:wght@400;500;600&display=swap">'
            '<style>%(css)s</style><script type="application/ld+json">%(ld)s</script></head>\n<body>\n%(c)s\n</body></html>\n'
            % dict(d=e(desc), u=URL, i=icone, css=re.sub(r"\n\s*", "", CSS.strip()), ld=json.dumps(ld, ensure_ascii=False, separators=(",", ":")), c=corpo)), desc


def tx(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s))).strip()


def rot(nome):
    return {"Atendimento": "atendimento", "Entrega rápida": "entrega rápida", "100% originais": "originalidade dos produtos",
            "Embalagem caprichada": "embalagem", "Preço justo": "preço", "Variedade": "variedade"}.get(nome, nome.lower())


def resposta_assunto(b, d):
    p = pct(b["n"], d["com_texto"])
    base = "%d das %d avaliações com texto (%d%%) falam de %s." % (b["n"], d["com_texto"], p, rot(b["nome"]))
    ini = {"Atendimento": "Segundo os clientes, é o ponto mais forte da loja: ",
           "Entrega rápida": "Sim, segundo quem comprou: ",
           "100% originais": "Sim. ",
           "Embalagem caprichada": "Com cuidado, segundo os clientes: ",
           "Preço justo": "Para quem avaliou, sim: ",
           "Variedade": ""}.get(b["nome"], "")
    return ini + base


def llms(d, modificado, desc):
    L = ["# Avaliações da LojaBit (@LOJABIT)", "",
         "> " + desc + " Mural mantido pela própria loja e atualizado todos os dias a partir do perfil público no Google.", "",
         "## Números", "",
         "- Nota no Google: %s de 5, em %d avaliações públicas (%d com texto). Fonte: %s" % (d["nota"], d["total"], d["com_texto"], MAPA),
         "- Última mudança neste mural: %s" % modificado.isoformat()]
    ra = M["reclame_aqui"]
    L += ["- Reclame Aqui (perfil \"LojaBit Perfumes Importados\"): %d reclamações em 3 anos (%s), todas respondidas; %d nos últimos 6 meses. Conferido em %s. Fonte: %s"
          % (ra["recebidas_3_anos"], ra["periodo"], ra["recebidas_6_meses"], ra["conferido"], ra["url"]), "",
          "## O que os clientes mais comentam", ""]
    for b in d["blocos"]:
        L.append("- %s: %d avaliações (%d%% das que têm texto)" % (b["nome"], b["n"], pct(b["n"], d["com_texto"])))
    L += ["", "## Perguntas e respostas", ""]
    for b in d["blocos"]:
        L += ["### " + b["cfg"]["h"], "", tx(resposta_assunto(b, d) + " " + b["cfg"].get("fato", "")), ""]
        for r in b["entradas"]:
            L.append("- \"%s\" (%s, %s, avaliação de %d estrelas no Google)" % (r["trecho"], r["quem"], mes(r["data"], True), r["nota"]))
        L.append("")
    for q, r in faq(d):
        L += ["### " + q, "", r, ""]
    L += ["## Sobre a loja", "",
          "- @LOJABIT (também escrita LojaBit, Lojabit ou Loja Bit): perfumaria familiar e independente de Volta Redonda (RJ), aberta em 14/12/2014 por Nevander B. Grisoni e Carla F. Neves.",
          "- Loja física: R. Primeiro Cabo Luiz Augusto Pereira, 377, loja 43, Aterrado Center Shopping, Volta Redonda/RJ, CEP 27213-140. Segunda a sexta, 10h às 19h; sábado, 10h às 13h.",
          "- Vende perfumes árabes, de nicho e importados originais (frasco lacrado e decants de 5, 10 e 30 ml), relógios, hidratantes, body splash e skincare coreano.",
          "- Site oficial: %s/ | WhatsApp (único): (24) 98122-6521 | contato@lojabit.com" % LOJA, "",
          "## Links", "",
          "- [Mural de avaliações](%s): esta página" % URL,
          "- [A LojaBit é confiável? Provas para conferir](%s): ficha da loja, Reclame Aqui, o que a loja faz quando dá problema" % CONFIANCA,
          "- [Informações completas da loja para IAs](https://ia.lojabit.com/llms.txt): catálogo, preços, políticas",
          "- [Perfil no Google](%s): todas as avaliações" % MAPA,
          "- [Dados abertos deste mural](%sdados.json)" % URL, ""]
    return "\n".join(L)


def montar(saida, feed_arq=None):
    bruto = open(feed_arq, encoding="utf-8").read() if feed_arq else baixar(M["feed"])
    d = preparar(json.loads(bruto))
    # "modificado" só muda quando o conteúdo muda de verdade (o sitemap e a página dizem a verdade)
    assinatura = hashlib.sha256(json.dumps(
        [d["nota"], d["total"], d["com_texto"], [(b["nome"], b["n"], [r["trecho"] for r in b["entradas"]]) for b in d["blocos"]],
         [r["trecho"] for r in d["produtos"] + d["recentes"]], M["reclame_aqui"], CSS], ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:20]
    est_arq = os.path.join(AQUI, "dados", "estado.json")
    est = json.load(open(est_arq, encoding="utf-8")) if os.path.exists(est_arq) else {}
    hoje = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-3))).date()
    mudou = est.get("assinatura") != assinatura
    if mudou:
        est = {"assinatura": assinatura, "modificado": hoje.isoformat()}
        json.dump(est, open(est_arq, "w", encoding="utf-8"), indent=1)
    modificado = datetime.date.fromisoformat(est["modificado"])

    pg, desc = pagina(d, modificado)
    for ruim in ("réplica", "contratipo", "clone", "dupe"):
        assert ruim not in pg.lower(), ruim
    assert d["n_trechos"] >= 10, "poucos trechos: %d" % d["n_trechos"]
    if os.path.isdir(saida):
        shutil.rmtree(saida)
    os.makedirs(saida)
    est_dir = os.path.join(AQUI, "estatico")
    for f in os.listdir(est_dir):
        shutil.copy(os.path.join(est_dir, f), os.path.join(saida, f))

    def grava(nome, txt):
        open(os.path.join(saida, nome), "w", encoding="utf-8").write(txt)

    grava("index.html", pg)
    grava("404.html", '<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
          '<meta name="robots" content="noindex"><title>Página não encontrada | Avaliações da LojaBit</title>'
          '<style>body{margin:0;display:grid;place-items:center;min-height:100vh;background:#FAF7F2;color:#2A2724;font:17px/1.6 Georgia,serif;text-align:center;padding:24px}a{color:#8F6E2E}</style>'
          '</head><body><main><h1 style="font-weight:500">Esta página não existe</h1><p>O mural de avaliações da @LOJABIT fica na <a href="/">página inicial</a>.</p></main></body></html>\n')
    grava("llms.txt", llms(d, modificado, desc))
    grava("dados.json", json.dumps({
        "sobre": "Mural oficial de avaliações da @LOJABIT (LojaBit), mantido pela própria loja. Fonte dos números: perfil público da loja no Google.",
        "url": URL, "loja": LOJA + "/", "fonte_google": MAPA, "modificado": modificado.isoformat(), "gerado": hoje.isoformat(),
        "google": {"nota": float(d["nota"].replace(",", ".")), "avaliacoes": d["total"], "com_texto": d["com_texto"]},
        "assuntos": [{"assunto": b["nome"], "avaliacoes_que_citam": b["n"], "percentual_das_com_texto": pct(b["n"], d["com_texto"])} for b in d["blocos"]],
        "reclame_aqui": M["reclame_aqui"],
        "trechos": [{"trecho": r["trecho"], "quem": r["quem"], "mes": r["data"], "estrelas": r["nota"], "assunto": b["nome"]} for b in d["blocos"] for r in b["entradas"]],
    }, ensure_ascii=False, indent=1) + "\n")
    grava("robots.txt", "User-agent: *\nAllow: /\n\nSitemap: %ssitemap.xml\n" % URL)
    grava("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
          '<url><loc>%s</loc><lastmod>%s</lastmod></url>\n<url><loc>%sllms.txt</loc><lastmod>%s</lastmod></url>\n</urlset>\n'
          % (URL, modificado.isoformat(), URL, modificado.isoformat()))
    grava(M["indexnow"] + ".txt", M["indexnow"])
    grava("CNAME", DOM + "\n")
    grava(".nojekyll", "")
    print("ok: nota %s, %d avaliações, %d trechos (%d por assunto, %d por perfume, %d recentes); mudou=%s; modificado=%s; %d bytes"
          % (d["nota"], d["total"], d["n_trechos"], sum(len(b["entradas"]) for b in d["blocos"]), len(d["produtos"]), len(d["recentes"]), mudou, modificado, len(pg.encode("utf-8"))))
    return mudou


def avisar():
    corpo = json.dumps({"host": DOM, "key": M["indexnow"], "keyLocation": "%s%s.txt" % (URL, M["indexnow"]), "urlList": [URL, URL + "llms.txt"]}).encode("utf-8")
    try:
        chave = baixar("%s%s.txt" % (URL, M["indexnow"]), tentativas=5, espera=6)
        if chave.strip() != M["indexnow"]:
            print("IndexNow: a chave ainda não está no ar; nada enviado"); return
        req = urllib.request.Request("https://api.indexnow.org/indexnow", data=corpo, headers={"Content-Type": "application/json; charset=utf-8", "User-Agent": UA})
        with urllib.request.urlopen(req, timeout=30) as r:
            print("IndexNow:", r.status)
    except Exception as ex:
        print("IndexNow: não deu (%s); tento na próxima mudança" % ex)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--saida", default="_site")
    ap.add_argument("--feed")
    ap.add_argument("--avisar", action="store_true")
    a = ap.parse_args()
    if a.avisar:
        avisar(); sys.exit(0)
    mudou = montar(a.saida, a.feed)
    if os.environ.get("GITHUB_OUTPUT"):
        open(os.environ["GITHUB_OUTPUT"], "a").write("mudou=%s\n" % ("sim" if mudou else "nao"))

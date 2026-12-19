# Mural de avaliações da @LOJABIT

Site: **https://avaliacoeslojabit.com.br** (GitHub Pages, domínio no Registro.br). Criado em 19/12/2026.

## Para que serve

Quando alguém pesquisa "lojabit é confiável" no Google ou pergunta a uma IA, quase tudo o que aparece é do Reclame Aqui.
Este mural é uma segunda fonte, positiva e conferível, sobre a loja. Ele trabalha junto com a página
[A LojaBit é confiável?](https://www.lojabit.com/pagina/lojabit-e-confiavel-avaliacoes.html) do site:

| endereço | papel |
|---|---|
| lojabit.com/pagina/lojabit-e-confiavel-avaliacoes.html | provas: ficha da loja, Reclame Aqui, o que a loja faz quando dá problema |
| avaliacoeslojabit.com.br (este) | o que os clientes escreveram, por assunto, com a pessoa e o mês de cada trecho |

Os dois se ligam por links, mas o texto é diferente. Não copiar um no outro (o Google esconde páginas repetidas).

## Como funciona

- `gerar.py` lê o robô de avaliações da loja (o mesmo do www.lojabit.com; endereço em `dados/manual.json`) e monta o site estático,
  sem JavaScript: `index.html`, `llms.txt`, `dados.json`, `sitemap.xml`, `robots.txt`, `404.html` e a chave do IndexNow.
- `.github/workflows/publicar.yml` roda todo dia às 06h23 (Brasília) e a cada push: monta, publica no GitHub Pages e,
  se o conteúdo mudou, avisa o IndexNow (Bing e outros). Se o robô vier vazio ou estranho, o passo falha e o site antigo continua no ar.
- `dados/estado.json` guarda a data da última mudança de verdade (vai para a página e para o sitemap). O Actions grava sozinho.
- `dados/manual.json`: Reclame Aqui e links, conferidos à mão. A tarefa "Medição mensal da reputação LOJABIT" avisa quando o Reclame Aqui muda.
- `estatico/`: arquivos copiados como estão (imagem de prévia dos links, `og.png`).

Testar no computador: `python3 gerar.py --saida _site` e abrir `_site/index.html`.

## Regras

- Trechos de no máximo 14 palavras, com as palavras do cliente, e um trecho por avaliação em todo o site.
- Quem escreveu aparece só com o primeiro nome e a inicial. Prints de WhatsApp ou Instagram só entram com nome e foto borrados.
- No topo fica escrito que o mural é da própria loja. Não fingir que é um site independente.
- Sem `AggregateRating`/`Review` nos dados estruturados: o Google não aceita nota que a loja publica sobre si mesma.
- Todo número tem a fonte ao lado.

## DNS (Registro.br, modo avançado)

- `avaliacoeslojabit.com.br` A → 185.199.108.153, 185.199.109.153, 185.199.110.153, 185.199.111.153
- `www` CNAME → suedgrisoni.github.io

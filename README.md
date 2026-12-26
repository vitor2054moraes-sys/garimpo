# Garimpo: comparador de preços com chat de IA

O **Garimpo** (antes "Monitor de Preços") procura o preço de um produto em **8 lojas brasileiras** conversando com o Claude, que pesquisa na
internet. Tem uma versão **com tela** (React) e uma **de terminal** (Python).

**Lojas:** Mercado Livre · Amazon Brasil · Magazine Luiza · Americanas · Shopee · Casas Bahia · Kabum · AliExpress

## De onde vêm os preços

**Não há integração com as lojas.** A IA pesquisa na internet, lê as páginas e devolve o que encontrou. Ela pode errar, pegar um preço
antigo ou não achar uma loja. Confira na loja antes de comprar.

O que dá para conferir sem confiar na IA é conferido no código:

- só entram as 8 lojas, e só com um preço que faça sentido;
- o link precisa ser do site daquela loja. Endereço que só imita o da loja é descartado, e a oferta fica sem o botão;
- nenhum texto das páginas vira código na tela, no terminal ou no e-mail. A IA também recebe a instrução de não obedecer ao que estiver
  escrito nelas, mas isso não é garantia.

| O que faz | Tela | Terminal |
|---|:---:|:---:|
| Chat com IA, que pergunta o que falta antes de pesquisar | ✅ | ✅ |
| Preços do menor para o maior, com a economia | ✅ | ✅ |
| Filtro por loja e "só frete grátis" | ✅ | — |
| Comparação em barras e preços das suas buscas anteriores | ✅ | — |
| Favoritos (até 5), histórico (20) e alertas, guardados | ✅ | ✅ |
| Aviso quando uma busca nova acha o preço alvo | na tela | no terminal e por e-mail |
| Temas Escuro, Claro e Noturno | ✅ | — |

O alerta só é conferido quando você faz uma busca: nada roda sozinho.

## Antes de começar

Você precisa do Python 3.12 e de uma chave da API da Anthropic. **Cada busca é cobrada na sua conta.** Para gastar menos, troque o `MODELO`
por `claude-sonnet-5-5` no começo de `monitor_preco.py` e de `MonitorPreco.jsx`.

```bash
pip install -r requirements.txt
```

Copie `.env.example` para `.env` e preencha a `ANTHROPIC_API_KEY`. O `.env` nunca vai para o Git.

## Versão com tela

Precisa também do Node 18 ou mais novo, só para montar a tela:

```bash
npm ci
npm run build              # uma vez
python servidor.py         # abre http://127.0.0.1:8780
```

A chave não chega ao navegador: a tela fala com o `servidor.py`, e só ele fala com a Anthropic. Ele atende apenas este computador e recusa
pedidos de outros sites.

O `MonitorPreco.jsx` também roda sozinho como **artefato no Claude.ai**: cole o arquivo numa conversa e peça para abrir.

## Versão de terminal

```bash
python monitor_preco.py
```

| Comando | O que faz |
|---|---|
| `/historico`, `/favoritos`, `/alertas` | mostra as listas |
| `/favoritar` | guarda o menor preço da última busca |
| `/add-alerta` | cria um alerta (produto, loja, preço alvo e e-mail, se quiser) |
| `/remover-fav <n>`, `/remover-alerta <n>` | tira um item da lista |
| `/nova` | começa outra conversa |
| `/ajuda`, `/sair` | ajuda e sair |

As listas ficam em `~/.garimpo.json`, na sua pasta de usuário. Para o alerta por e-mail, preencha `SMTP_*` no `.env`. No Gmail, use uma *senha
de app*.

## Testes

```bash
python -m unittest discover -s tests -t .      # sem internet e sem chave
```

Eles rodam no GitHub a cada mudança, junto com a montagem da tela. **A busca com a API de verdade não é testada:** ela custa.

## Arquivos

| Arquivo | O que é |
|---|---|
| `monitor_preco.py` | a conversa com a IA, as conferências e a versão de terminal |
| `servidor.py` | a tela no seu computador, com a chave protegida |
| `MonitorPreco.jsx` | a tela |
| `src/`, `index.html`, `vite.config.js` | o que monta a tela |
| `tests/` | os testes |

## Sobre o projeto

Projeto pessoal, construído com apoio de IA (Claude Code) como par de programação: por isso alguns commits o trazem como autor ou coautor.

## Licença

MIT

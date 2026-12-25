const $ = id => document.getElementById(id);

const AVISO = "Projeto de estudo, não é canal oficial da ANAC. Confira o artigo citado.";

const iso = d => new Date(d - d.getTimezoneOffset() * 6e4).toISOString().slice(0, 10);
const hoje = () => iso(new Date());
const br = data => data.split("-").reverse().join("/");
const vespera = data => { const d = new Date(data + "T12:00"); d.setDate(d.getDate() - 1); return iso(d); };

const cria = (tag, texto, classe) => {
  const e = document.createElement(tag);
  if (texto) e.textContent = texto;
  if (classe) e.className = classe;
  return e;
};
const botao = (texto, classe, acao) => {
  const b = cria("button", texto, classe);
  b.type = "button";
  b.onclick = acao;
  return b;
};

const figura = nome => $("figuras").content.querySelector(`[data-nome="${nome}"]`).cloneNode(true);

// Enfeite escolhido por palavra da pergunta. Não é leitura da IA e não muda a resposta.
const TEMAS = [["alerta", /indisciplin|suspens|suspenso/], ["comida", /comida|comer|lanche|refei|aliment|restaurante/],
               ["hotel", /hotel|hosped|pernoit|dormir/], ["mala", /mala|bagage/], ["dinheiro", /reembols|dinheiro|multa|indeniz|devol/],
               ["cancelado", /cancel/], ["celular", /celular|avis|notícia|inform|aplicativo/], ["relogio", /atras|hora|esper|minuto/]];
const temaDe = texto => TEMAS.find(([, palavra]) => palavra.test(texto.toLowerCase()))?.[0] ?? "bilhete";

function montarCena() {
  const nuvens = ["a", "b", "c"].map(n => { const nuvem = figura("solta"); nuvem.classList.add("solta", n); return nuvem; });
  document.querySelector(".cena").append(figura("sol"), ...nuvens, figura("torre"), figura("chao"), figura("jato"));
}

// Placa de aeroporto ao lado da frase principal. Sem sim, não ou depende no começo, vai só a frase.
function comPlaca(frase, nome) {
  if (!nome) return frase;
  const caixa = cria("div", "", "veredito"), sinal = cria("div", "", "sinal");
  sinal.append(figura(nome));
  caixa.append(sinal, frase);
  return caixa;
}

// "Norma · Capítulo · Art. 32 · texto compilado consultado em ..." vira nome, artigo e lugar.
function lerTopo(topo) {
  const partes = topo.split(" · ");
  const data = partes.length > 2 && /consultado em/.test(partes.at(-1)) ? partes.pop() : "";
  const norma = partes.shift();
  const artigo = partes.pop() || "";
  return { norma, artigo, onde: [...partes, data].filter(Boolean).join(" · ") };
}

// A conclusão sobe para o começo; as palavras da IA não mudam.
function separar(resposta) {
  const blocos = resposta.replaceAll("**", "").replace(AVISO, "").split(/\n+/).map(t => t.trim()).filter(Boolean);
  const onde = blocos.findLastIndex(t => /^conclusão:\s*\S/i.test(t));
  const conclusao = onde < 0 ? "" : blocos.splice(onde, 1)[0].replace(/^conclusão:\s*/i, "");
  return { conclusao, blocos };
}

// Uma aba por vez: a pessoa escolhe o que quer ver, em vez de rolar por tudo.
function abas(itens, nome) {
  const caixa = cria("section", "", "abas"), lista = cria("div", "", "troca"), painel = cria("div", "", "painel");
  lista.setAttribute("role", "tablist");
  lista.setAttribute("aria-label", nome);
  painel.setAttribute("role", "tabpanel");
  const abrir = i => {
    [...lista.children].forEach((b, k) => { b.setAttribute("aria-selected", k === i); b.tabIndex = k === i ? 0 : -1; });
    painel.setAttribute("aria-label", itens[i][0]);
    painel.replaceChildren(itens[i][1]());
  };
  itens.forEach(([texto, , desenho], i) => {
    const b = botao("", "", () => abrir(i));
    b.append(figura(desenho), texto);
    b.setAttribute("role", "tab");
    lista.append(b);
  });
  lista.onkeydown = ev => {
    const passo = { ArrowRight: 1, ArrowLeft: -1 }[ev.key];
    if (!passo) return;
    const i = ([...lista.children].indexOf(document.activeElement) + passo + itens.length) % itens.length;
    abrir(i);
    lista.children[i].focus();
  };
  caixa.append(lista, painel);
  abrir(0);
  return caixa;
}

// Escolha entre poucas opções. `ver` desenha a escolhida.
function chaveador(opcoes, inicial, ver) {
  const troca = cria("div", "", "troca");
  const escolher = i => {
    [...troca.children].forEach((b, k) => b.setAttribute("aria-pressed", k === i));
    ver(opcoes[i][0]);
  };
  troca.append(...opcoes.map(([, texto], i) => botao(texto, "", () => escolher(i))));
  escolher(opcoes.findIndex(([valor]) => valor === inicial));
  return troca;
}

// O artigo em uma época por vez, com o que é só dela destacado. Quem compara é o programa, não a IA.
function duasEpocas(linhas, desde, comecaAntiga = false) {
  const caixa = cria("div", "", "epocas"), texto = cria("div");
  const ver = tipo => {
    const daEpoca = linhas.map(l => l.filter(([t]) => t === "igual" || t === tipo)).filter(l => l.length);
    texto.replaceChildren(...daEpoca.map(pedacos => {
      // Linha toda nova ganha uma barra ao lado; pintar o parágrafo inteiro cansa a leitura.
      const p = cria("p", "", "linha" + (pedacos.every(([t]) => t !== "igual") ? ` toda ${tipo}` : ""));
      p.append(...pedacos.map(([t, trecho]) => t === "igual" ? trecho : cria("mark", trecho, tipo)));
      return p;
    }));
    if (!daEpoca.length) texto.append(cria("p", "Nesta época, este trecho não existia.", "suave"));
  };
  caixa.append(chaveador([["saiu", `Até ${br(vespera(desde))}`], ["entrou", `Desde ${br(desde)}`]], comecaAntiga ? "saiu" : "entrou", ver), texto);
  return caixa;
}

const CITADA = /^ ?\(?((?:Resolução (?:ANAC nº )?(\d+)|Código Brasileiro de Aeronáutica)[^,.;[\]]*), art\. (\d+(?:-[A-Z]\b)?)[ºo]?((?:, (?:§ ?\d+º?|(?:inciso )?[IVX]+\b|parágrafo único))*)\)?/;

// "[1] Resolução ANAC nº 400/2016, art. 27, II" vira só a etiqueta "Art. 27, II". Se o texto da IA
// não bate com o trecho que o número aponta, ele fica inteiro: a diferença precisa aparecer.
function comCitacoes(alvo, texto, achar, etiqueta) {
  let fim = 0;
  for (const m of texto.matchAll(/\[(\d+(?: ?(?:,|e) ?\d+)*)\]/g)) {
    const achados = m[1].match(/\d+/g).map(n => achar(Number(n)));
    if (achados.includes(undefined)) continue;
    comDestaque(alvo, texto.slice(fim, m.index));
    fim = m.index + m[0].length;
    let detalhe = "";
    const c = achados.length === 1 && texto.slice(fim).match(CITADA);
    if (c) {
      const { norma, artigo } = achados[0];
      const mesmaNorma = c[2] ? norma.includes(`nº ${c[2]}/`) : norma.startsWith("Código Brasileiro");
      if (mesmaNorma && artigo.match(/\d+(?:-[A-Z]\b)?/)?.[0] === c[3]) { detalhe = c[4]; fim += c[0].length; }
    }
    achados.forEach((a, i) => alvo.append(i ? " " : "", etiqueta(a, a.artigo + detalhe)));
  }
  comDestaque(alvo, texto.slice(fim));
  return alvo;
}

// Prazos e quantias em negrito, para achar a resposta batendo o olho.
function comDestaque(alvo, texto) {
  texto.split(/((?:R\$ ?[\d.,]*\d|\d[\d.,]*(?: \([^)]{1,30}\))? (?:horas?|dias?|minutos?|meses|anos?|DES|quilos|kg)(?![\p{L}])))/u)
    .forEach((t, i) => t && alvo.append(i % 2 ? cria("strong", t) : t));
}

// Uma lista de normas, cada uma com seus artigos: [nome, chave].
const LUGARES = JSON.parse($("lugares").textContent);
const NOMES = new Map(LUGARES.flatMap(({ norma, artigos }) => artigos.map(([artigo, chave]) => [chave, { norma, artigo }])));

// Cada artigo é um lugar do avião. A cor mostra em que posição a busca o deixou.
function mapaDeLugares(posicoes, { lidos = [], citados = [], certo, resumo, abrir }) {
  const fig = cria("figure", "", "raiox"), aviao = cria("div", "", "aviao"), legenda = cria("figcaption", resumo), cores = cria("p", "", "cores");
  const fundo = Math.log(NOMES.size);
  for (const { norma, artigos } of LUGARES) {
    const grupo = cria("div", "", "norma"), grade = cria("div", "", "grade");
    grupo.style.setProperty("--c8", Math.ceil(artigos.length / 8));
    grupo.style.setProperty("--c12", Math.ceil(artigos.length / 12));
    for (const [, chave] of artigos) {
      const lugar = cria("i"), posicao = posicoes[chave], leu = lidos.indexOf(chave);
      lugar.dataset.chave = chave;
      if (!posicao) lugar.className = "fora";
      else lugar.style.setProperty("--perto", Math.round(55 * (1 - Math.log(posicao) / fundo)) + "%");
      if (leu >= 0) { lugar.classList.add("lido"); lugar.style.setProperty("--vez", leu); }
      lugar.classList.toggle("citado", citados.includes(chave));
      lugar.classList.toggle("certo", chave === certo);
      grade.append(lugar);
    }
    if (artigos.length > 40) grupo.append(cria("span", norma.replace(/^Resolução ANAC nº (\d+).*/, "Res. $1").replace(/^Convenção de | \(.*/g, ""), "sigla"));
    grupo.append(grade);
    aviao.append(grupo);
  }
  aviao.setAttribute("role", "img");
  aviao.setAttribute("aria-label", `Mapa com ${NOMES.size} artigos em forma de lugares de avião. ${resumo}`);
  const mostrar = ev => {
    const chave = ev.target.dataset?.chave;
    if (!chave) { legenda.textContent = resumo; return; }
    const { norma, artigo } = NOMES.get(chave), p = posicoes[chave];
    const papel = citados.includes(chave) ? ", lido e citado" : lidos.includes(chave) ? ", lido" : "";
    legenda.textContent = `${artigo}, ${norma}: ${p ? `${p}º lugar na busca${papel}` : "ficou fora da busca"}`;
  };
  aviao.onpointerover = aviao.onpointerdown = mostrar;
  aviao.onpointerleave = ev => { if (ev.pointerType === "mouse") legenda.textContent = resumo; };
  if (abrir) aviao.onclick = ev => { if (lidos.includes(ev.target.dataset.chave)) abrir(ev.target.dataset.chave); };
  const amostras = [["perto", "mais parecido com a pergunta"], ["lido", "a IA leu"]];
  if (citados.length) amostras.push(["lido citado", "a IA citou"]);
  if (certo) amostras.push(["certo", "artigo certo"]);
  if (aviao.querySelector(".fora")) amostras.push(["fora", "não valia na data"]);
  cores.append(...amostras.map(([classe, nome]) => { const s = cria("span"); s.append(cria("i", "", classe), nome); return s; }));
  const casco = cria("div", "", "casco");
  casco.append(...["cima", "baixo", "cima rabo", "baixo rabo"].map(parte => cria("i", "", parte)), aviao);
  fig.append(casco, cores, legenda);
  return fig;
}

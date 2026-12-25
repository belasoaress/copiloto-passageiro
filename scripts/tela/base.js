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

// O texto que saiu vem riscado e o que entrou, destacado. Quem compara é o programa, não a IA.
function linhaMudada(pedacos) {
  const p = cria("p", "", "linha" + (pedacos.some(([tipo]) => tipo === "entrou") ? " nova" : ""));
  for (const [tipo, texto] of pedacos) {
    if (tipo === "igual") { p.append(texto); continue; }
    p.append(cria("span", tipo === "saiu" ? " [saiu:" : " [entrou:", "oculto"),
             cria(tipo === "saiu" ? "del" : "ins", texto), cria("span", "] ", "oculto"));
  }
  return p;
}


// Só depois do que saiu e do que entrou no lugar a lista pode ser cortada.
function linhasDaMudanca(linhas) {
  const todas = linhas.map(linhaMudada);
  let corte = 6;
  while (todas[corte]?.matches(".nova") && !todas[corte - 1].matches(".nova")) corte++;
  if (todas.length <= corte) return todas;
  const d = cria("details");
  d.append(cria("summary", `Ver o resto da mudança (${todas.length - corte})`), ...todas.slice(corte));
  return [...todas.slice(0, corte), d];
}

// Uma lista de normas, cada uma com seus artigos: [nome, chave].
const LUGARES = JSON.parse($("lugares").textContent);
const NOMES = new Map(LUGARES.flatMap(({ norma, artigos }) => artigos.map(([artigo, chave]) => [chave, { norma, artigo }])));

// Cada artigo é um lugar do avião. A cor mostra em que posição a busca o deixou.
function mapaDeLugares(posicoes, { lidos = [], citados = [], certo, resumo, abrir }) {
  const fig = cria("figure", "", "raiox"), aviao = cria("div", "", "aviao"), legenda = cria("figcaption", resumo);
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
  fig.append(aviao, legenda);
  return fig;
}

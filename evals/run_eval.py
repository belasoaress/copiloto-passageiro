"""Roda o gold set em uma configuração e grava os resultados.

Sem AWS e sem custo, só a busca:
  python evals/run_eval.py --local --config A_fixo B_por_artigo --subset todos
Com Bedrock (gasta crédito; o teto é obrigatório):
  python evals/run_eval.py --config B_por_artigo --subset dev --max-usd 0.50
Com a IA aberta no próprio computador, sem custo (ver README):
  python evals/run_eval.py --ia-local --config B_por_artigo --subset todos
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import os
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path

import yaml
from botocore.exceptions import BotoCoreError, ClientError

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ), str(RAIZ / "src")]

from copiloto import generate, local, pricing, retrieve  # noqa: E402
from evals import juiz, metrics  # noqa: E402

GOLD = RAIZ / "evals/gold/gold_v1.jsonl"
# Escritas por quem não leu a instrução nem os resultados. A `inedita` conferiu a instrução e os
# modelos e depois serviu para escolher a busca ampla; a `inedita2` confere a busca ampla.
# A `recusa` reprovou a triagem antes da busca e serviu para refazê-la; a `recusa2` confere a nova.
# Nas duas, metade deve ser recusada e metade só parece caso de recusa.
INEDITAS = {
    "inedita": GOLD.with_name("gold_v2_ineditas.jsonl"),
    "inedita2": GOLD.with_name("gold_v3_ineditas.jsonl"),
    "recusa": GOLD.with_name("gold_v4_recusa.jsonl"),
    "recusa2": GOLD.with_name("gold_v5_recusa.jsonl"),
}
RESULTADOS = RAIZ / "evals/results"
PROMPTS = {"v1": generate.PROMPT, "v2": generate.PROMPT_EXCECOES}
BUSCA = ["hit1", "hit5", "hit5_completo", "mrr5"]
COLUNAS = ["run_id", "config", "id", *BUSCA, "hit5_artigo", "cita_certo", "afirma_proibida"]
COLUNAS += ["correcao", "fiel", "regra_vigente", "busca_ms", "geracao_ms", "custo_usd"]


class TetoAtingido(RuntimeError):
    pass


class Caixa:
    """Soma o gasto e barra a chamada que, no pior caso, passaria do teto."""

    def __init__(self, precos: pricing.Precos | pricing.SemCusto, max_usd: float):
        self.precos, self.max_usd = precos, max_usd
        self.sistema = self.juiz = 0.0

    @property
    def total(self) -> float:
        return self.sistema + self.juiz

    def reservar(self, valor: float) -> None:
        if self.total + valor > self.max_usd:
            raise TetoAtingido(f"gasto US$ {self.total:.4f}; a próxima chamada pode furar o teto")

    def conversar(self, modelo: generate.ModeloBedrock, sistema: str, mensagem: str, conta: str):
        # Dois caracteres por token é pessimista de propósito: o teto erra para o lado seguro.
        pior = pricing.Uso((len(sistema) + len(mensagem)) // 2, modelo.max_tokens)
        self.reservar(self.precos.modelo(modelo.modelo, pior))
        resposta = modelo.conversar(sistema, mensagem)
        custo = self.precos.modelo(modelo.modelo, resposta.uso)
        setattr(self, conta, getattr(self, conta) + custo)
        return resposta, custo


def ler_gold(subset: str) -> list[dict]:
    texto = INEDITAS.get(subset, GOLD).read_text(encoding="utf-8")
    itens = [json.loads(li) for li in texto.splitlines()]
    return [i for i in itens if subset in ("todos", *INEDITAS) or subset == i["split"]]


def media(valores: list[float]) -> float:
    return sum(valores) / len(valores) if valores else 0.0


def avaliar_busca(itens: list[dict], buscador: retrieve.Buscador) -> list[dict]:
    linhas = []
    for item in (i for i in itens if i["tipo"] != "recusa"):
        trechos = buscador.buscar(item["pergunta"])
        linhas.append(
            {"id": item["id"], "categoria": item["categoria"], "split": item["split"]}
            | metrics.busca(item, trechos)
        )
    return linhas


def rodar_bedrock(
    itens: list[dict],
    buscador: retrieve.Buscador,
    gerador: generate.ModeloBedrock,
    caixa: Caixa,
    rerank: str | None = None,
    modelo_juiz: generate.ModeloBedrock | None = None,
    gravar: Callable[[dict], None] = lambda linha: None,
    sem_busca: bool = False,
    prompt: Path = generate.PROMPT,
    triagem: local.Triagem | None = None,
) -> tuple[list[dict], bool]:
    """Devolve as linhas e se terminou. No teto ou em erro da AWS, entrega o que já foi medido.

    `gravar` recebe cada linha assim que ela fica pronta: o que já foi pago não se perde.
    """
    sistema = (generate.PROMPT_SEM_BUSCA if sem_busca else prompt).read_text(encoding="utf-8")
    prompt_juiz = juiz.PROMPT.read_text(encoding="utf-8")
    linhas: list[dict] = []
    for item in itens:
        linha = None
        try:
            custo_busca = caixa.precos.busca(rerank)
            caixa.reservar(custo_busca)
            t0 = time.perf_counter()
            trechos = buscador.buscar(item["pergunta"])
            t1 = time.perf_counter()
            caixa.sistema += custo_busca
            mensagem = generate.montar_mensagem(item["pergunta"], None if sem_busca else trechos)
            t2 = time.perf_counter()
            resposta, custo = caixa.conversar(gerador, sistema, mensagem, "sistema")
            t3 = time.perf_counter()
            texto = resposta.texto
            if triagem:
                texto = triagem.conferir(item["pergunta"], texto)
            triagem_ms = (time.perf_counter() - t3) * 1000
            linha = {
                "id": item["id"],
                "resposta": texto,
                "resposta_antes": resposta.texto,
                "parada": resposta.motivo_parada,
                "trechos": [vars(t) for t in trechos],
                "tokens": vars(resposta.uso),
                "triagem_ms": triagem_ms,
                "busca_ms": (t1 - t0) * 1000,
                "geracao_ms": (t3 - t2) * 1000,
                "custo_usd": custo + custo_busca,
            }
            if item["tipo"] != "recusa":
                linha |= metrics.busca(item, trechos)
                linha["cita_certo"] = metrics.cita_certo(item, texto, trechos)
                linha["afirma_proibida"] = metrics.afirma_proibida(item, texto)
            linhas.append(linha)
            if modelo_juiz and item["tipo"] != "recusa":
                nota, custo_juiz = caixa.conversar(
                    modelo_juiz, prompt_juiz, juiz.montar(item, texto, trechos), "juiz"
                )
                linha |= {"juiz": juiz.ler_nota(nota), "custo_juiz_usd": custo_juiz}
        except (TetoAtingido, ClientError, BotoCoreError, local.FalhaLocal) as motivo:
            print(f"PAROU em {item['id']}: {motivo}", file=sys.stderr)
            return linhas, False
        finally:
            if linha:
                gravar(linha)
    return linhas, True


def resumir(itens: list[dict], linhas: list[dict], caixa: Caixa, completo: bool) -> dict:
    por_id = {i["id"]: i for i in itens}
    com_norma = [li for li in linhas if "hit5" in li]
    notas = [li["juiz"] for li in linhas if "juiz" in li]
    custo = media([li["custo_usd"] for li in linhas])
    return {
        "completo": completo,
        "perguntas": len(linhas),
        "hits5": int(sum(li["hit5"] for li in com_norma)),
        **{m: media([li[m] for li in com_norma]) for m in BUSCA},
        # Só existe quando o trecho sabe de qual artigo veio: na A, fica sem valor.
        "hit5_artigo": media([li["hit5_artigo"] for li in com_norma])
        if any(t["artigo"] for li in com_norma for t in li["trechos"])
        else None,
        "cita_certo": media([float(li["cita_certo"]) for li in com_norma]),
        "afirmacoes_proibidas": sum(li["afirma_proibida"] for li in com_norma),
        "recusa": metrics.recusa(
            [por_id[li["id"]] for li in linhas], [li["resposta"] for li in linhas]
        ),
        "correcao": {
            n: sum(x["correcao"] == n for x in notas)
            for n in ("correta", "parcial", "errada", "invalida")
        },
        "atualidade": metrics.atualidade(itens, linhas) or "não medida",
        "fieis": sum(x["fiel"] is True for x in notas),
        "latencia_ms": {
            nome: {p: metrics.percentil([li[f"{nome}_ms"] for li in linhas], p) for p in (50, 95)}
            for nome in ("busca", "geracao")
            if linhas
        },
        "custo_usd": caixa.sistema,
        "custo_juiz_usd": caixa.juiz,
        "custo_por_pergunta_usd": custo,
        "custo_por_1000_perguntas_brl": caixa.precos.em_reais(custo * 1000),
    }


def gravar_csv(caminho: Path, linhas: list[dict]) -> None:
    """Uma linha por pergunta, só com números e notas: pode ir para o repositório."""
    with caminho.open("w", encoding="utf-8", newline="") as arq:
        w = csv.DictWriter(arq, COLUNAS, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        w.writerows(li | li.get("juiz", {}) for li in linhas)


def bases_da_aws(cfg: dict, nomes: list[str]) -> dict[str, str]:
    """{configuração: id da Knowledge Base}. Confere tudo antes da primeira chamada paga."""
    bases = {}
    for nome in nomes:
        config = cfg["configs"].get(nome)
        if config is None:
            raise SystemExit(f"{nome} não existe em configs.yaml")
        if "kb_env" not in config:
            raise SystemExit(f"{nome} só existe na medição local")
        # No GitHub Actions, variável não definida chega como texto vazio.
        bases[nome] = os.environ.get(config["kb_env"], "").strip()
        if not bases[nome]:
            raise SystemExit(f"falta a variável {config['kb_env']}, usada por {nome}")
    return bases


def versao_git() -> str:
    saida = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"], cwd=RAIZ, capture_output=True, text=True
    )
    return saida.stdout.strip() or "sem-commit"


def relatorio_local(subset: str, medidas: dict[str, list[dict]], com_artigo: set[str]) -> str:
    """`com_artigo`: configurações em que cada trecho sabe de qual artigo veio."""
    n = len(next(iter(medidas.values())))
    linhas = [
        "# Busca local (BM25), sem AWS",
        "",
        f"{dt.date.today():%d/%m/%Y} · subset {subset} · {n} perguntas com resposta na norma.",
        "",
        "Estes números medem a busca por palavras no computador. **Não são resultado do Titan nem "
        "do Bedrock.** O gold set ainda é rascunho, sem revisão humana.",
        "",
        "| Configuração | hit@1 | hit@5 | hit@5 com todas as normas | MRR@5 | hit@5 por artigo |",
        "|---|---|---|---|---|---|",
    ]
    for nome, medida in medidas.items():
        v = [media([li[m] for li in medida]) for m in BUSCA]
        artigo = "não se aplica"
        if nome in com_artigo:
            artigo = f"{media([li['hit5_artigo'] for li in medida]):.0%}"
        linhas.append(f"| {nome} | {v[0]:.0%} | {v[1]:.0%} | {v[2]:.0%} | {v[3]:.2f} | {artigo} |")
    (na, a), *outras = medidas.items()
    for nb, b in outras:
        linhas += ["", f"Diferença {nb} menos {na}, com intervalo de 95% (bootstrap pareado):", ""]
        for m in ("hit1", "hit5", "mrr5"):
            d, lo, hi = metrics.bootstrap_pareado([x[m] for x in a], [x[m] for x in b])
            leitura = "sem diferença clara" if lo <= 0 <= hi else "diferença clara"
            linhas.append(f"- {m}: {d:+.2f} [{lo:+.2f}; {hi:+.2f}], {leitura}")
    for nome, medida in medidas.items():
        falhas = [li for li in medida if not li["hit5"]]
        # As de teste saem só em número: ver quais falharam convida a ajustar o código por elas.
        dev = [f"{li['id']} ({li['categoria']})" for li in falhas if li["split"] == "dev"]
        linhas += [
            "",
            f"Sem evidência no top 5, {nome}: {len(falhas)}. "
            f"Só as de dev por nome: {', '.join(dev) or 'nenhuma'}.",
        ]
    return "\n".join(linhas) + "\n"


def argumentos(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--config", nargs="+", required=True)
    ap.add_argument("--subset", choices=["dev", "teste", "todos", *INEDITAS], default="dev")
    ap.add_argument("--local", action="store_true", help="só a busca, no computador, sem custo")
    ap.add_argument("--ia-local", action="store_true", help="busca e resposta no computador")
    ap.add_argument(
        "--busca",
        choices=["palavras", "sentido", "hibrida", "ampla", "nenhuma"],
        default="sentido",
    )
    ap.add_argument(
        "--corretiva", action="store_true", help="a IA local descarta trecho que não serve"
    )
    ap.add_argument(
        "--triagem",
        action="store_true",
        help="a IA local confere a recusa da resposta inconclusiva",
    )
    ap.add_argument("--prompt", nargs="+", choices=list(PROMPTS), default=["v1"])
    ap.add_argument("--modelo", help="outra IA local, de `alternativas` em configs.yaml")
    ap.add_argument("--runs", type=int, default=1)
    ap.add_argument("--juiz-runs", type=int, default=0, help="em quantas execuções usar o juiz")
    ap.add_argument("--max-usd", type=float, help="teto da rodada inteira, juiz incluído")
    args = ap.parse_args(argv)
    if not (args.local or args.ia_local) and not (args.max_usd and args.max_usd > 0):
        ap.error("--max-usd é obrigatório quando usa a AWS")
    if (args.triagem or args.corretiva) and not args.ia_local:
        ap.error("--triagem e --corretiva só existem com --ia-local")
    return args


def medir_ia_local(args: argparse.Namespace, cfg: dict, itens: list[dict]) -> int:
    """Uma execução por configuração, sem juiz: a IA pequena não serve para dar nota."""
    ia = local.escolher_busca(local.escolher_modelo(cfg["local"], args.modelo), args.busca)
    with local.servidores(ia, RAIZ):
        for nome in args.config:
            c = cfg["configs"].get(nome)
            if c is None or "rerank" in c:
                raise SystemExit(f"{nome} não roda no computador")
            corpus = retrieve.carregar_corpus(RAIZ / "corpus/txt", c["corte_local"])
            fundo = local.CORRETIVA_FUNDO if args.corretiva else c["top_k"]
            buscador = local.montar_buscador(args.busca, corpus, ia, RAIZ / ".cache", fundo)
            if args.corretiva:
                avaliador = local.ModeloLocal(ia["gerador"] | {"max_tokens": 4})
                buscador = local.BuscadorCorretivo(buscador, avaliador, c["top_k"])
            busca = args.busca + ("-corretiva" if args.corretiva else "")
            busca += "-triagem" if args.triagem else ""
            ident = f"{nome}-{busca}" + (f"-{args.modelo}" if args.modelo else "")
            for versao in args.prompt:
                quando = dt.datetime.now(dt.UTC).strftime("%Y%m%dT%H%M%SZ")
                base = RESULTADOS / f"{quando}-ia-local-{ident}-{versao}-{args.subset}"
                caixa = Caixa(pricing.SemCusto(), 0.0)
                with base.with_suffix(".jsonl").open("w", encoding="utf-8", buffering=1) as saida:

                    def gravar(linha: dict, saida=saida, rodada=base.name, nome=nome) -> None:
                        linha |= {"run_id": rodada, "config": nome}
                        print(json.dumps(linha, ensure_ascii=False), file=saida)

                    modelo = local.ModeloLocal(ia["gerador"])
                    linhas, completo = rodar_bedrock(
                        itens,
                        buscador,
                        modelo,
                        caixa,
                        gravar=gravar,
                        sem_busca=args.busca == "nenhuma",
                        prompt=PROMPTS[versao],
                        triagem=local.Triagem(modelo) if args.triagem else None,
                    )
                gravar_csv(base.with_suffix(".csv"), linhas)
                resumo = resumir(itens, linhas, caixa, completo) | {
                    "origem": f"computador local, {modelo.modelo}, busca {busca}, prompt {versao}",
                    "config": nome,
                    "subset": args.subset,
                    "commit": versao_git(),
                }
                texto = json.dumps(resumo, ensure_ascii=False, indent=2)
                base.with_suffix(".json").write_text(texto, encoding="utf-8")
                print(texto)
                if not completo:
                    return 2
    return 0


def main() -> int:
    args = argumentos()
    cfg = yaml.safe_load((RAIZ / "configs.yaml").read_text(encoding="utf-8"))
    itens = ler_gold(args.subset)

    if args.local:
        medidas = {}
        for nome in args.config:
            c = cfg["configs"].get(nome)
            if c is None:
                raise SystemExit(f"{nome} não existe em configs.yaml")
            if "rerank" in c:
                raise SystemExit(f"{nome} usa rerank, que só existe no Bedrock")
            corpus = retrieve.carregar_corpus(RAIZ / "corpus/txt", c["corte_local"])
            medidas[nome] = avaliar_busca(itens, retrieve.BuscadorLocal(corpus, c["top_k"]))
        com_artigo = {n for n in medidas if cfg["configs"][n]["corte_local"] != "fixo"}
        texto = relatorio_local(args.subset, medidas, com_artigo)
        (RESULTADOS / f"local-{args.subset}.md").write_text(texto, encoding="utf-8")
        print(texto)
        return 0

    if args.ia_local:
        return medir_ia_local(args, cfg, itens)

    import boto3

    bases = bases_da_aws(cfg, args.config)
    regiao = cfg["regiao"]
    runtime = boto3.client("bedrock-runtime", region_name=regiao)
    agente = boto3.client("bedrock-agent-runtime", region_name=regiao)
    precos = pricing.Precos(RAIZ / "evals/config/pricing.yaml")
    caixa_geral = 0.0
    for nome in args.config:
        c = cfg["configs"][nome]
        buscador = retrieve.BuscadorBedrock(agente, bases[nome], c, regiao)
        for n in range(1, args.runs + 1):
            caixa = Caixa(precos, args.max_usd - caixa_geral)
            quando = dt.datetime.now(dt.UTC).strftime("%Y%m%dT%H%M%SZ")
            base = RESULTADOS / f"{quando}-{nome}-{args.subset}-r{n}"
            rodada = {"run_id": base.name, "config": nome}
            with base.with_suffix(".jsonl").open("w", encoding="utf-8", buffering=1) as saida:

                def gravar(linha: dict, saida=saida, rodada=rodada) -> None:
                    linha |= rodada
                    print(json.dumps(linha, ensure_ascii=False), file=saida)

                linhas, completo = rodar_bedrock(
                    itens,
                    buscador,
                    generate.ModeloBedrock(runtime, cfg["gerador"]),
                    caixa,
                    c.get("rerank"),
                    generate.ModeloBedrock(runtime, cfg["juiz"]) if n <= args.juiz_runs else None,
                    gravar,
                )
            gravar_csv(base.with_suffix(".csv"), linhas)
            caixa_geral += caixa.total
            resumo = resumir(itens, linhas, caixa, completo)
            resumo |= {
                "origem": "Bedrock",
                "config": nome,
                "subset": args.subset,
                "commit": versao_git(),
            }
            base.with_suffix(".json").write_text(
                json.dumps(resumo, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            print(json.dumps(resumo, ensure_ascii=False, indent=2))
            if not completo:
                return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

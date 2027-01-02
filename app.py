import io
import math
import os
import estrategia_times
import estrategia_over
import estrategia_2de3


import numpy as np, pandas as pd, streamlit as st
from numpy.lib.stride_tricks import sliding_window_view as swv
from estrategia_favoritos import render as render_fav

st.set_page_config(page_title="Teoria dos Retornos", layout="wide",
                   initial_sidebar_state="auto")

NL, NC, NH, JI, JV, JN = 16, 8, 4, 5, 10, 5
JANELA = 101       # datas anteriores usadas na busca (101 + atual = 102)
ULT = 20           # últimas rodadas unânimes usadas na taxa de acerto
LINHAS = 10        # linhas visíveis por tabela (menor = barra de rolagem sempre visível)
ARQ_HIST = "historico_previsoes.csv"
K_OPCOES = [3, 4, 5]   # opções de comparações (vizinhos)

# ================= CONFIGURAÇÃO =================
def temporada(d):   # temporada vira em agosto
    a = d.year if d.month >= 8 else d.year - 1
    return f"{a % 100:02d}{(a + 1) % 100:02d}"

_AGORA = pd.Timestamp.now(tz="America/Sao_Paulo")
TEMP_ATUAL = temporada(_AGORA)
_A0 = 2000 + int(TEMP_ATUAL[:2])
TEMP_ANTIGAS = tuple(temporada(pd.Timestamp(_A0 - i, 9, 1)) for i in range(5, 0, -1))

LIGAS = {
    "E0": ("gb-eng", "Premier League"), "E1": ("gb-eng", "Championship"),
    "E2": ("gb-eng", "League One"), "E3": ("gb-eng", "League Two"),
    "EC": ("gb-eng", "National League"),
    "SC0": ("gb-sct", "Premiership"), "SC1": ("gb-sct", "Championship"),
    "SC2": ("gb-sct", "League One"), "SC3": ("gb-sct", "League Two"),
    "D1": ("de", "Bundesliga"), "D2": ("de", "2. Bundesliga"),
    "I1": ("it", "Serie A"), "I2": ("it", "Serie B"),
    "SP1": ("es", "La Liga"), "SP2": ("es", "La Liga 2"),
    "F1": ("fr", "Ligue 1"), "F2": ("fr", "Ligue 2"),
    "N1": ("nl", "Eredivisie"), "B1": ("be", "Pro League"),
    "P1": ("pt", "Liga Portugal"), "T1": ("tr", "Süper Lig"), "G1": ("gr", "Super League"),
}
PAIS = {"gb-eng": "Inglaterra", "gb-sct": "Escócia", "de": "Alemanha", "it": "Itália",
        "es": "Espanha", "fr": "França", "nl": "Holanda", "be": "Bélgica",
        "pt": "Portugal", "tr": "Turquia", "gr": "Grécia"}

CODIGOS = {c: f"{PAIS[i]} - {n}" for c, (i, n) in LIGAS.items()}

# ================= FAVORITOS (agenda) =================
FAVORITOS = {
    "E0":  ["Arsenal", "Chelsea", "Liverpool", "Man City", "Man United", "Tottenham"],
    "D1":  ["Bayern Munich", "Dortmund"],
    "SP1": ["Real Madrid", "Barcelona", "Ath Madrid"],
    "F1":  ["Paris SG", "Lyon", "Marseille"],
    "I1":  ["Inter", "Milan", "Juventus", "Napoli", "Roma"],
    "P1":  ["Benfica", "Porto", "Sp Lisbon"],
    "N1":  ["Ajax", "PSV Eindhoven", "Feyenoord"],
    "SC0": ["Celtic", "Rangers"],
    "B1":  ["Club Brugge", "Anderlecht", "Genk"],
    "T1":  ["Galatasaray", "Fenerbahce", "Besiktas", "Trabzonspor"],
    "G1":  ["Olympiakos", "Panathinaikos", "AEK", "PAOK"],
}

URL = "https://www.football-data.co.uk/mmz4281/{t}/{c}.csv"
URL_FIX = "https://www.football-data.co.uk/fixtures.csv"
MARGEM, FATOR_1T = 0.06, 0.45

M_UT, M_JT, M_OV = "Ganha um dos tempos", "Jogo todo", "Over 2,5"
MERCADOS = [M_UT, M_JT, M_OV]
CURTO = {M_UT: "1º/2º", M_JT: "FT", M_OV: "Gols"}   # nomes curtos (resumo/desempenho)
COR_MERC = {M_UT: "#8b5cf6", M_JT: "#3b82f6", M_OV: "#f59e0b"}   # cores da barra do resumo

# ================= COLUNAS EM PORTUGUÊS =================
PT = {"data": "Data", "HomeTeam": "Mandante", "AwayTeam": "Visitante",
      "OH": "Odd Casa", "OD": "Odd Empate", "OA": "Odd Visit.",
      "OO": "Odd Over 2,5", "OU": "Odd Under 2,5",
      "Odd Casa UT": "Odd Casa (1º/2º)", "Odd Vis UT": "Odd Visit. (1º/2º)",
      "HTHG": "Gols HT Casa", "HTAG": "Gols HT Visit.",
      "FTHG": "Gols FT Casa", "FTAG": "Gols FT Visit.",
      "H": "Lucro Casa", "D": "Lucro Empate", "A": "Lucro Visit.",
      "UH": "Lucro Casa (1º/2º)", "UA": "Lucro Visit. (1º/2º)",
      "O": "Lucro Over", "U": "Lucro Under"}
ODDS_PT = ["Odd Casa", "Odd Empate", "Odd Visit.", "Odd Over 2,5", "Odd Under 2,5",
           "Odd Casa (1º/2º)", "Odd Visit. (1º/2º)"]
FIXAS = ["Data", "Liga", "Mandante", "Visitante"]   # colunas congeladas à esquerda

def pt(df):
    return df.rename(columns=PT)

# ================= VISUAL =================
NOME = {"H": "CASA", "A": "VISITANTE", "D": "EMPATE", "O": "OVER", "U": "UNDER"}
DOT = {"H": "🟢", "A": "🔵", "D": "🟡", "O": "🟠", "U": "🟣"}
COR = {"H": "#16a34a", "A": "#2563eb", "D": "#eab308", "O": "#ea580c", "U": "#9333ea"}

def fmt(p):
    return f"{DOT[p]} {NOME[p]}" if p in NOME else "—"

def fmt_html(p):
    if p not in NOME:
        return "—"
    return f'<span class="dot" style="background:{COR[p]}"></span>{NOME[p]}'

def curto(m, p):   # texto curto: Casa → 1º/2º | Casa FT | Over 2,5
    if p not in DOT:
        return "—"
    if m == M_OV:
        return f"{DOT[p]} {'Over' if p == 'O' else 'Under'} 2,5"
    nome = {"H": "Casa", "A": "Visit.", "D": "Empate"}[p]
    return f"{DOT[p]} {nome} " + ("→ 1º/2º" if m == M_UT else "FT")

def badge(txt, cor):
    return f'<span class="badge" style="background:{cor}22;color:{cor};border-color:{cor}">{txt}</span>'

def cor_pct(v):   # verde ≥ 50 · amarelo 40–49 · vermelho < 40
    return "#16a34a" if v >= 50 else ("#eab308" if v >= 40 else "#dc2626")

TEMAS = {
    "escuro": dict(bg="#0b0b1f", surface="#14142e", head="#101026", text="#e8e8f5",
                   muted="#8b8bb0", border="#26264d", band0="#14142e", band1="#18183a",
                   hover="#22224a", accent="#7c5cff", inp="#101026", hl="#1f3d2e"),
    "claro": dict(bg="#f1f5f9", surface="#ffffff", head="#e2e8f0", text="#0f172a",
                  muted="#475569", border="#cbd5e1", band0="#ffffff", band1="#e9eef5",
                  hover="#bfdbfe", accent="#2563eb", inp="#ffffff", hl="#bbf7d0"),
}

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
.stApp, .stApp p, .stApp div, .stApp label, .stApp input, .stApp button, .stApp th, .stApp td,
.stApp h1, .stApp h2, .stApp h3 {font-family:'Inter',sans-serif;}
[data-testid="stIconMaterial"], .material-symbols-rounded, .material-icons
  {font-family:'Material Symbols Rounded' !important;}
.stApp {background:var(--bg); color:var(--text);}

/* ================= BARRA LATERAL (260px · margens 16px · base 8px) ================= */
:root {--sb-acc:#7c5cff; --sb-card:rgba(127,127,127,.07); --sb-r:8px;}
[data-testid="stSidebar"] {background:var(--surface); border-right:1px solid var(--border);}
[data-testid="stSidebar"] > div:first-child {width:280px;}
[data-testid="stSidebarCollapseButton"] {display:flex !important; opacity:1 !important;}
[data-testid="stSidebarHeader"] {height:1.6rem !important; min-height:1.6rem !important; padding:0 .5rem !important;}
[data-testid="stSidebarContent"] {padding-top:0 !important;}
[data-testid="stSidebarUserContent"] {padding:0 16px 16px !important; margin-top:-.8rem;}
[data-testid="stSidebar"] div[data-testid="stVerticalBlock"] {gap:8px;}
[data-testid="stSidebar"] [data-testid="stHorizontalBlock"] {gap:6px !important;}
[data-testid="stSidebar"] p, [data-testid="stSidebar"] label {font-size:13px;}

/* cabeçalho */
.sb-brand {display:flex; flex-direction:column; line-height:1.15;}
.sb-brand b {font-size:14px; font-weight:700; letter-spacing:-.01em; color:var(--text);}
.sb-brand span {font-size:11px; color:var(--muted); margin-top:2px;}

/* botões do cabeçalho (tema e atualizar) */
.st-key-btn_tema button, .st-key-btn_atualizar button {width:30px !important; height:30px;
  min-height:30px; padding:0 !important; margin-left:auto; border-radius:var(--sb-r);
  border:1px solid var(--border); background:var(--sb-card); font-size:14px;}

/* rótulo de seção: centralizado, mais alto e com espaço até a caixa */
.sb-lbl {display:flex; justify-content:center; align-items:center; gap:6px;
  margin:28px 0 12px; font-size:11px; font-weight:700; letter-spacing:.08em;
  text-transform:uppercase; color:var(--text); opacity:.85; text-align:center;}
.sb-val {color:var(--sb-acc); font-size:13px; letter-spacing:0;}

/* botões de opção (comparações e mercados) */
[data-testid="stSidebar"] [class*="st-key-opt_"] button {width:100% !important; height:38px;
  min-height:38px; padding:0 10px !important; border-radius:var(--sb-r) !important;
  border:1px solid var(--border) !important; background:var(--sb-card) !important;
  color:var(--muted) !important; font-size:13px; font-weight:600; white-space:nowrap;
  display:flex; align-items:center; justify-content:center;}
[data-testid="stSidebar"] [class*="st-key-opt_"] button:hover {border-color:var(--sb-acc) !important;
  color:var(--text) !important;}

/* selecionado: fundo azul preenchido */
[data-testid="stSidebar"] [class*="st-key-opt_"] [data-testid="stBaseButton-primary"]
  {background:var(--sb-acc) !important; border-color:var(--sb-acc) !important; color:#fff !important;}
[data-testid="stSidebar"] [class*="st-key-opt_"] [data-testid="stBaseButton-primary"] p {color:#fff !important;}
[data-testid="stSidebar"] [class*="st-key-opt_"] button p {font-size:13px; font-weight:600;}

/* seletor de ligas: compacto, sem cortar os nomes */
[data-testid="stSidebar"] [data-baseweb="select"] > div {min-height:36px !important; height:auto !important;
  padding-top:2px; padding-bottom:2px;
  border-radius:var(--sb-r) !important; background:var(--sb-card) !important;
  border:1px solid var(--border) !important; font-size:13px;}
[data-testid="stSidebar"] [data-baseweb="tag"] {margin:2px !important; max-width:100% !important;}
[data-testid="stSidebar"] [data-baseweb="tag"] span {overflow:visible !important; text-overflow:clip !important;
  white-space:normal !important;}

/* cartões */
.sb-card {background:var(--sb-card); border:1px solid var(--border); border-radius:var(--sb-r);
  padding:12px; color:var(--text);}
.sb-hero {display:flex; justify-content:space-between; align-items:baseline;}
.sb-hero b {font-size:28px; font-weight:800; line-height:1;}
.sb-hero span {font-size:11px; letter-spacing:.08em; text-transform:uppercase; color:var(--muted);}
.sb-sep {height:1px; background:var(--border); margin:10px 0;}
.sb-duo {display:grid; grid-template-columns:1fr 1fr; gap:8px;}
.sb-duo div {display:flex; flex-direction:column;}
.sb-duo b {font-size:18px; font-weight:700; line-height:1.1;}
.sb-duo span {font-size:11px; color:var(--muted);}
.sb-stack {display:flex; height:6px; border-radius:3px; overflow:hidden; background:var(--border); gap:2px;}
.sb-stack i {display:block; height:100%;}
.sb-leg-m {display:flex; justify-content:space-between; margin-top:6px; font-size:11px; color:var(--muted);}
.sb-leg-m em {font-style:normal; display:inline-flex; align-items:center; gap:4px;}
.sb-leg-m em::before {content:""; width:6px; height:6px; border-radius:50%; background:var(--c);}
.sb-leg-m b {color:var(--text);}

/* desempenho */
.sb-perf + .sb-perf {margin-top:10px;}
.sb-perf .l {display:flex; justify-content:space-between; align-items:baseline; font-size:13px;}
.sb-perf .l b {font-weight:700;}
.sb-perf .l small {font-size:11px; color:var(--muted); margin-left:4px; font-weight:400;}
.sb-perf .bar {height:4px; border-radius:2px; background:var(--border); margin-top:5px; overflow:hidden;}
.sb-perf .bar i {display:block; height:100%; border-radius:2px;}

/* legenda (popover) */
[data-testid="stSidebar"] [data-testid="stPopover"] button {width:100% !important; height:30px;
  min-height:30px; margin-top:16px; font-size:12px; border-radius:var(--sb-r);
  border:1px solid var(--border); background:transparent; color:var(--muted);}
.sb-leg {display:grid; grid-template-columns:1fr 1fr; gap:6px 14px; font-size:12px; white-space:nowrap;}

/* ================= ÁREA PRINCIPAL ================= */
[data-testid="stHeader"] {background:transparent;}
.stApp h1,.stApp h2,.stApp h3,.stApp h4,.stApp p,.stApp label {color:var(--text);}
.block-container {padding-top:2rem; max-width:100%;}
div[data-testid="stVerticalBlock"] {gap:1.1rem;}
[data-stale="true"], .stale-element {opacity:1 !important; transition:none !important;}
[data-baseweb="input"], [data-baseweb="input"] input, [data-baseweb="select"] > div,
[data-testid="stNumberInput"] button {background:var(--inp) !important; color:var(--text) !important;
  border-color:var(--border) !important;}
.stButton button, .stDownloadButton button {background:var(--inp); color:var(--text);
  border:1px solid var(--border); font-weight:600;}
.stButton button:hover, .stDownloadButton button:hover {border-color:var(--accent); color:var(--accent);}
[data-testid="stWidgetLabel"] p, [data-testid="stToggle"] p {color:var(--text) !important; font-weight:500;}
[data-testid="stExpander"] {background:var(--surface); border:1px solid var(--border); border-radius:14px;}
[data-testid="stExpander"] summary p {font-size:1.1rem; font-weight:700; color:var(--text);}
.hdr {background:linear-gradient(135deg,var(--surface),var(--head)); border:1px solid var(--border);
  border-radius:16px; padding:22px 28px; display:flex; justify-content:space-between; align-items:center;}
.hdr h1 {margin:0; font-size:1.9rem; font-weight:700; letter-spacing:-.02em; color:var(--text);}
.hdr .sub {color:var(--muted); font-size:.9rem; margin-top:4px;}
.hdr .info {text-align:right; color:var(--muted); font-size:.85rem;}
.badge {display:inline-block; padding:2px 10px; border-radius:999px; font-size:.75rem;
  font-weight:700; border:1px solid; letter-spacing:.03em;}
.cards {display:grid; grid-template-columns:repeat(auto-fit,minmax(190px,1fr)); gap:14px; margin:6px 0 10px;}
.card {background:var(--surface); border:1px solid var(--border); border-radius:14px;
       padding:16px 20px; box-shadow:0 4px 14px rgba(0,0,0,.08);}
.card-t {font-size:.78rem; color:var(--muted); text-transform:uppercase; letter-spacing:.05em; font-weight:600;}
.card-v {font-size:1.35rem; font-weight:700; margin-top:6px; color:var(--text);}
.card.prev {border-left:6px solid var(--c);} .card.prev .card-v {font-size:1.7rem;}
.card.ok {border-left:6px solid #16a34a;} .card.no {border-left:6px solid #dc2626;}
.dot {display:inline-block; width:12px; height:12px; border-radius:50%; margin-right:8px;
      vertical-align:middle; box-shadow:0 0 0 1px rgba(0,0,0,.18);}
.viz .dot {width:15px; height:15px; margin-right:5px; cursor:help;}
.tbl-wrap {max-height:var(--tblh); overflow:auto; border:1px solid var(--border); border-radius:14px;
           background:var(--surface);}
.tbl {width:100%; border-collapse:separate; border-spacing:0; font-size:.9rem;}
.tbl th {position:sticky; top:0; z-index:2; background:var(--head); color:var(--text); text-align:left;
         padding:12px; font-weight:700; border-bottom:2px solid var(--border); white-space:nowrap;}
.tbl td {padding:10px 12px; border-bottom:1px solid var(--border); color:var(--text); white-space:nowrap;}
.tbl th:first-child, .tbl td:first-child {position:sticky; left:0; border-right:1px solid var(--border);}
.tbl td:first-child {z-index:1;} .tbl th:first-child {z-index:3;}
.tbl tr.b0 td {background:var(--band0);} .tbl tr.b1 td {background:var(--band1);}
.tbl tr.hl td {background:var(--hl);}
.tbl tbody tr:hover td {background:var(--hover); transition:background .15s;}
.flag {width:22px; height:15px; border-radius:3px; margin-right:9px; vertical-align:middle;
       object-fit:cover; box-shadow:0 0 0 1px rgba(0,0,0,.15);}
.rodape {margin-top:40px; padding:16px 0; border-top:1px solid var(--border); color:var(--muted);
  font-size:.8rem; text-align:center;}
"""

def aplicar_tema(nome):
    v = dict(TEMAS[nome], tblh=f"{LINHAS * 44 + 48}px")   # altura = LINHAS linhas + cabeçalho
    raiz = ":root{" + "".join(f"--{k}:{c};" for k, c in v.items()) + "}"
    st.markdown(f"<style>{raiz}{CSS}</style>", unsafe_allow_html=True)

def cards(*itens):
    st.markdown('<div class="cards">' + "".join(itens) + "</div>", unsafe_allow_html=True)

def card(titulo, valor, classe="", estilo=""):
    return (f'<div class="card {classe}" style="{estilo}"><div class="card-t">{titulo}</div>'
            f'<div class="card-v">{valor}</div></div>')

def tabela(cab, linhas):   # linhas = [(classe ou faixa, [células])]
    corpo = "".join(f'<tr class="{f if isinstance(f, str) else "b" + str(f)}">'
                    + "".join(f"<td>{c}</td>" for c in cel) + "</tr>" for f, cel in linhas)
    st.markdown('<div class="tbl-wrap"><table class="tbl"><thead><tr>'
                + "".join(f"<th>{c}</th>" for c in cab) + "</tr></thead><tbody>"
                + corpo + "</tbody></table></div>", unsafe_allow_html=True)

def altura(n):   # altura do st.dataframe: até LINHAS linhas visíveis + cabeçalho fixo
    return 35 * (min(max(n, 1), LINHAS) + 1) + 3

def ver(df, sty=None, fixas=FIXAS, index=False, larg=None):
    """Tabela com altura fixa, cabeçalho fixo, colunas congeladas e odds 0,00."""
    sty = df.style if sty is None else sty
    oc = [c for c in ODDS_PT if c in df.columns]
    if oc:
        sty = sty.format(precision=2, decimal=",", na_rep="—", subset=oc)
    cfg = {c: st.column_config.Column(pinned=True) for c in fixas if c in df.columns}
    for c, w in (larg or {}).items():
        if c in df.columns:
            cfg[c] = st.column_config.Column(width=w, pinned=c in fixas)
    st.dataframe(sty, hide_index=not index, use_container_width=True,
                 height=altura(len(df)), column_config=cfg)

def botao_excel(df, nome):
    buf = io.BytesIO()
    df = df.copy()
    oc = [c for c in ODDS_PT if c in df.columns]
    df[oc] = df[oc].round(2)
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        df.to_excel(w, index=False, sheet_name="Dados")
        ws = w.sheets["Dados"]
        ws.freeze_panes = "A2"
        for i, c in enumerate(df.columns, 1):
            if c in oc:
                for (cel,) in ws.iter_rows(min_row=2, min_col=i, max_col=i):
                    cel.number_format = "0.00"   # Excel pt-BR exibe 1,85
    st.download_button("Exportar para Excel", buf.getvalue(), f"{nome}.xlsx",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                       key=f"xls_{nome}")

def viz_html(r, K):
    if r["vizJ"] is None:
        return "—"
    out = []
    for i, (_, v) in enumerate(r["vizJ"].head(K).iterrows()):
        p = v["Dominante do dia"]
        out.append(f'<span class="dot" style="background:{COR.get(p, "#94a3b8")}" '
                   f'title="{i+1}º – {pd.Timestamp(v["Data"]):%d/%m/%Y} – {NOME.get(p, "—")}"></span>')
    return '<span class="viz">' + "".join(out) + "</span>"

def acao(mercado, p):   # (pode, não pode) — só o texto mudou, a lógica é a mesma
    if mercado == M_UT and p in ("H", "A"):
        return (("Back Casa → 1º/2º", "Lay Casa → 1º/2º") if p == "H"
                else ("Back Visit. → 1º/2º", "Lay Visit. → 1º/2º"))
    if mercado == M_JT and p in ("H", "D", "A"):
        return {"H": ("Back Casa FT", "Lay Casa FT"),
                "D": ("Back Empate FT", "Lay Empate FT"),
                "A": ("Back Visit. FT", "Lay Visit. FT")}[p]
    if mercado == M_OV and p in ("O", "U"):
        return (("Back Over 2,5", "Back Under 2,5") if p == "O"
                else ("Back Under 2,5", "Back Over 2,5"))
    return None, None

# ================= ODD ESTIMADA "GANHA UM DOS TEMPOS" =================
KK = np.arange(11); FAT = np.array([math.factorial(k) for k in KK], float)
pois = lambda l: np.exp(-l) * l ** KK / FAT

def p_vit(lh, la):
    m = np.outer(pois(lh), pois(la))
    return np.tril(m, -1).sum(), np.triu(m, 1).sum()

def total_gols(p_over):
    lo, hi = 0.2, 7.0
    for _ in range(25):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if 1 - pois(mid)[:3].sum() < p_over else (lo, mid)
    return (lo + hi) / 2

def odds_um_tempo(oh, od, oa, oo, ou, f1=FATOR_1T):
    try:
        inv = np.array([1 / oh, 1 / od, 1 / oa]); ph, _, pa = inv / inv.sum()
        T = total_gols((1 / oo) / (1 / oo + 1 / ou)) if pd.notna(oo) and pd.notna(ou) else 2.6
        lo, hi = 0.02, 0.98
        for _ in range(25):
            s = (lo + hi) / 2; h, a = p_vit(T * s, T * (1 - s))
            lo, hi = (s, hi) if h - a < ph - pa else (lo, s)
        lh, la = T * s, T * (1 - s)
        h1, a1 = p_vit(lh * f1, la * f1)
        h2, a2 = p_vit(lh * (1 - f1), la * (1 - f1))
        pc, pv = 1 - (1 - h1) * (1 - h2), 1 - (1 - a1) * (1 - a2)
        return round(1 / (pc * (1 + MARGEM)), 2), round(1 / (pv * (1 + MARGEM)), 2)
    except Exception:
        return np.nan, np.nan

def col(df, *nomes):
    s = pd.Series(np.nan, index=df.index)
    for n in nomes:
        if n in df.columns:
            s = s.fillna(pd.to_numeric(df[n], errors="coerce"))
    return s

def preparar(df):
    df = df.dropna(subset=["HomeTeam", "AwayTeam"]).copy()
    df["data"] = pd.to_datetime(df["Date"], dayfirst=True, errors="coerce")
    df["OH"], df["OD"], df["OA"] = (col(df, "B365H", "AvgH", "PSH"),
                                    col(df, "B365D", "AvgD", "PSD"),
                                    col(df, "B365A", "AvgA", "PSA"))
    df["OO"] = col(df, "Avg>2.5", "B365>2.5", "P>2.5")
    df["OU"] = col(df, "Avg<2.5", "B365<2.5", "P<2.5")
    df = df.dropna(subset=["data", "OH", "OD", "OA"])
    od = [odds_um_tempo(*v) for v in zip(df.OH, df.OD, df.OA, df.OO, df.OU)]
    df["Odd Casa UT"] = [o[0] for o in od]; df["Odd Vis UT"] = [o[1] for o in od]
    if "FTR" in df.columns:
        for s, o in (("H", "OH"), ("D", "OD"), ("A", "OA")):
            df[s] = np.where(df["FTR"] == s, 100 * df[o] - 100, -100)
        for c in ("HTHG", "HTAG", "FTHG", "FTAG"):
            df[c] = col(df, c)
        h2, a2 = df.FTHG - df.HTHG, df.FTAG - df.HTAG
        cv = (df.HTHG > df.HTAG) | (h2 > a2); vv = (df.HTAG > df.HTHG) | (a2 > h2)
        ok = df[["HTHG", "HTAG", "FTHG", "FTAG"]].notna().all(axis=1)
        df["UH"] = np.where(ok, np.where(cv, 100 * df["Odd Casa UT"] - 100, -100), np.nan)
        df["UA"] = np.where(ok, np.where(vv, 100 * df["Odd Vis UT"] - 100, -100), np.nan)
        gols = df.FTHG + df.FTAG
        ok2 = gols.notna() & df.OO.notna() & df.OU.notna()
        df["O"] = np.where(ok2, np.where(gols >= 3, 100 * df.OO - 100, -100), np.nan)
        df["U"] = np.where(ok2, np.where(gols <= 2, 100 * df.OU - 100, -100), np.nan)
    return df

# ================= DOWNLOAD =================
def baixar(url):
    try:
        d = pd.read_csv(url, encoding="latin-1")
        d.columns = [c.replace("\ufeff", "").replace("ï»¿", "").strip() for c in d.columns]
        return d
    except Exception:
        return pd.DataFrame()

@st.cache_data(ttl=None, persist="disk", show_spinner=False)
def antigas(cod, temps, versao=5):
    dfs = [d for d in (baixar(URL.format(t=t, c=cod)) for t in temps) if not d.empty]
    if len(dfs) < len(temps):   # falha não fica gravada no cache
        raise RuntimeError("download incompleto")
    return preparar(pd.concat(dfs, ignore_index=True))

def antigas_seguro(cod, temps):
    try:
        return antigas(cod, temps)
    except Exception:
        dfs = [d for d in (baixar(URL.format(t=t, c=cod)) for t in temps) if not d.empty]
        return preparar(pd.concat(dfs, ignore_index=True)) if dfs else pd.DataFrame()

@st.cache_data(ttl=6 * 3600, show_spinner=False)
def atual(cod, temp):
    d = baixar(URL.format(t=temp, c=cod))
    return preparar(d.dropna(subset=["FTR"])) if "FTR" in d.columns else pd.DataFrame()

@st.cache_data(ttl=6 * 3600, show_spinner=False)
def proximos():
    d = baixar(URL_FIX)
    return preparar(d[d["Div"].isin(CODIGOS)]) if "Div" in d.columns else pd.DataFrame()

    return preparar(d[d["Div"].isin(CODIGOS)]) if "Div" in d.columns else pd.DataFrame()

@st.cache_data(ttl=6 * 3600, show_spinner=False)
def hist_estrategia(cod, temps, temp_atual):
    h = pd.concat([antigas_seguro(cod, temps), atual(cod, temp_atual)], ignore_index=True)
    if h.empty or "FTHG" not in h.columns:
        return pd.DataFrame(), FATOR_1T
    g = h[["HTHG", "HTAG", "FTHG", "FTAG"]].dropna()
    ft = (g.FTHG + g.FTAG).sum()
    f1 = float((g.HTHG + g.HTAG).sum() / ft) if ft else FATOR_1T
    od = [odds_um_tempo(*v, f1=f1) for v in zip(h.OH, h.OD, h.OA, h.OO, h.OU)]
    h["Odd Casa UT"] = [o[0] for o in od]; h["Odd Vis UT"] = [o[1] for o in od]
    return h, f1
  
# ================= MODELO (vetorizado) =================
def _jan(x, n):
    return swv(x, n) if len(x) >= n else None

def _put(x, n, r):
    out = np.full(len(x), np.nan)
    if r is not None:
        out[n - 1:] = r
    return out

def wma(x, p, n):
    V, W = _jan(x, n), _jan(p, n)
    return _put(x, n, None if V is None else (V * W).sum(1) / W.sum(1))

def slope(x, p, n):
    V, W = _jan(x, n), _jan(p, n)
    if V is None:
        return _put(x, n, None)
    Wc = W - W.mean(1, keepdims=True); Vc = V - V.mean(1, keepdims=True)
    return _put(x, n, (Wc * Vc).sum(1) / (Wc ** 2).sum(1))

def dp(x, n):
    V = _jan(x, n)
    return _put(x, n, None if V is None else V.std(1))

def amp(x, n):
    V = _jan(x, n)
    return _put(x, n, None if V is None else V.max(1) / V.min(1))

def normal(x, n):
    V = _jan(x, n)
    if V is None:
        return _put(x, n, None)
    mx, mn = V.max(1), V.min(1)
    r = np.where(mx > mn, (V[:, -1] - mn) / (mx - mn), 0.0)
    r[np.isnan(V).any(1)] = np.nan
    return _put(x, n, r)

def ordem_viz(h, alvo, idx):   # menor distância; empate -> data mais recente
    dist = np.abs(h - alvo).sum(1)
    return np.lexsort((-idx, dist)), dist

def moda(v):
    u, c = np.unique(v, return_counts=True)
    return u[c.argmax()]

def modelo(g, series, K=3, prox=None):
    d = g.groupby(g["data"].dt.normalize())[series].sum().sort_index()
    cnt = g.groupby(g["data"].dt.normalize()).size().reindex(d.index).to_numpy()
    N0 = len(d); p = np.arange(1, N0 + 1, dtype=float)
    feats, acus = {}, {}
    with np.errstate(all="ignore"):
        for s in series:
            acu = d[s].cumsum().to_numpy(dtype=float, copy=True); acu[0] = np.nan
            acus[s] = acu
            hull = wma(2 * wma(acu, p, NC) - wma(acu, p, NL), p, NH)
            prev = np.r_[np.nan, hull[:-1]]
            feats[s + "hull"] = hull
            feats[s + "dist"] = acu / hull
            feats[s + "r"] = (hull - prev) / np.abs(prev)
            feats[s + "inc"] = slope(hull, p, JI)
            feats[s + "dp"] = dp(acu, JV)
            feats[s + "amp"] = amp(acu, JV)
        ini = NL + NH + JI + JN - 3
        norm = {}
        for k, x in feats.items():
            x = np.where(np.isfinite(x), x, np.nan)
            n_ = normal(x, JN)
            n_[ini:] = np.nan_to_num(n_[ini:], nan=0.0)
            norm[k] = n_
    Z = pd.DataFrame(norm, index=d.index)
    dom = d[series].idxmax(axis=1)

    alvo = prox if prox is not None and prox > d.index[-1] else d.index[-1] + pd.Timedelta(days=1)
    Z.loc[alvo] = np.nan
    Z = Z.shift(1); ini += 1
    N = len(Z)

    dia = d.copy()
    for s in series:
        dia[s + "acu"] = acus[s]
    dia = dia.reindex(Z.index)
    dia["Dominante"] = dom
    res = {"N": N0, "jogos": len(g), "acu": pd.DataFrame(acus, index=d.index),
           "ultimo": d.index[-1], "alvo": Z.index[-1], "viz": None, "vizJ": None,
           "prev": "—", "prev_geral": "—", "top": ["—"] * K, "dia": dia, "bt": None}
    if N - 1 <= ini:
        return res

    Zv, domv, idx = Z.to_numpy(), dom.to_numpy(), np.arange(N)

    def vizinhos(a, b):
        o, dist = ordem_viz(Zv[a:b], Zv[-1], idx[a:b])
        rk = pd.Series(dist).rank(method="min").astype(int).to_numpy()
        return pd.DataFrame({"Data": Z.index[a:b][o], "Dist.": dist[o], "Rank": rk[o],
                             "Dominante do dia": domv[a:b][o]})

    def previsao(v):
        top = v["Dominante do dia"].head(K).tolist()
        top += ["—"] * (K - len(top))
        val = [t for t in top if t != "—"]
        return top, (moda(val) if val else "—")

    viz = vizinhos(ini, N - 1)
    vizJ = vizinhos(max(ini, N - 1 - JANELA), N - 1)
    _, prev_geral = previsao(viz)
    top, prev = previsao(vizJ)

    dia[f"Dist. ({JANELA})"] = vizJ.set_index("Data")["Dist."]
    dia[f"Rank ({JANELA})"] = vizJ.set_index("Data")["Rank"]

    # ---------- BACKTEST (walk-forward, stake 100 por jogo) ----------
    dv = d[series].to_numpy(); col_i = {s: i for i, s in enumerate(series)}
    reg, dois = [], []
    for i in range(ini + 1, N0):
        a = max(ini, i - JANELA)
        o, _ = ordem_viz(Zv[a:i], Zv[i], idx[a:i])
        tv = domv[a:i][o][:K]
        pr = moda(tv)
        un = len(tv) >= 3 and len(set(tv[:3])) == 1
        reg.append((pr == domv[i], dv[i, col_i[pr]], cnt[i], un))
        t3 = list(tv[:3])
        if len(t3) == 3:
            p3 = moda(t3)
            if t3.count(p3) == 2:
                dois.append((p3, p3 == domv[i], dv[i, col_i[p3]], cnt[i]))
    res["dois"] = dois
    if reg:
        b = np.array(reg, dtype=float)
        def resumo(m):
            if not m.any():
                return dict(dias=0, acertos=0, acerto=np.nan, lucro=0.0, roi=np.nan)
            return dict(dias=int(m.sum()), acertos=int(b[m, 0].sum()), acerto=100 * b[m, 0].mean(),
                        lucro=b[m, 1].sum(), roi=100 * b[m, 1].sum() / (100 * b[m, 2].sum()))
        mu = b[:, 3] == 1
        ult = np.zeros(len(b), bool); ult[np.where(mu)[0][-ULT:]] = True
        res["bt"] = {"todos": resumo(np.ones(len(b), bool)), "unan": resumo(mu), "ult": resumo(ult)}

    res.update(viz=viz, vizJ=vizJ, top=top, prev=prev, prev_geral=prev_geral, dia=dia)
    return res

def unanime(r):   # os 3 vizinhos mais próximos iguais
    if r["vizJ"] is None:
        return False
    t = r["vizJ"]["Dominante do dia"].head(3).tolist()
    return len(t) == 3 and len(set(t)) == 1

# ================= PROCESSAMENTO (em cache) =================
def fx_liga(fx, cod, ultimo, hoje):
    if fx.empty:
        return fx
    p = fx[fx["Div"] == cod]
    ult = ultimo.get(cod)
    lim = max(hoje, ult + pd.Timedelta(days=1)) if ult is not None else hoje
    return p[p["data"].dt.normalize() >= lim]

@st.cache_data(ttl=6 * 3600, show_spinner=False)
def processar(K, temps, temp_atual, hoje):
    fx = proximos()
    ligas, RES, PROX, ultimo = {}, {}, {}, {}
    falhas, sem_atual = [], []
    for cod, nome in CODIGOS.items():
        ha, hc = antigas_seguro(cod, temps), atual(cod, temp_atual)
        if hc.empty:
            sem_atual.append(nome)
        h = pd.concat([ha, hc], ignore_index=True)
        if h.empty or "H" not in h.columns:
            falhas.append(nome)
            continue
        ultimo[cod] = h["data"].max().normalize()
        if {"UH", "UA"}.issubset(h.columns):
            ut = h[["data", "UH", "UA"]].rename(columns={"UH": "H", "UA": "A"}).dropna()
            if not ut.empty:
                ligas[f"{nome} ({M_UT})"] = (["H", "A"], ut, cod, M_UT)
        ligas[f"{nome} ({M_JT})"] = (["H", "D", "A"], h[["data", "H", "D", "A"]].dropna(), cod, M_JT)
        if {"O", "U"}.issubset(h.columns):
            ov = h[["data", "O", "U"]].dropna()
            if not ov.empty:
                ligas[f"{nome} ({M_OV})"] = (["O", "U"], ov, cod, M_OV)
    for cod in CODIGOS:
        p = fx_liga(fx, cod, ultimo, hoje)
        PROX[cod] = p["data"].min().normalize() if not p.empty else None
    for chave, (series, g, cod, _) in ligas.items():
        RES[chave] = modelo(g, series, K, PROX[cod])
    return fx, ligas, RES, PROX, ultimo, falhas, sem_atual

# ================= HISTÓRICO DE PREVISÕES =================
def salvar_hist(ligas, RES, K):
    agora = pd.Timestamp.now(tz="America/Sao_Paulo").strftime("%d/%m/%Y %H:%M")
    novos = pd.DataFrame([{
        "Cod": ligas[ch][2], "Liga": CODIGOS[ligas[ch][2]], "Mercado": ligas[ch][3], "K": K,
        "Base até": r["ultimo"].strftime("%Y-%m-%d"), "Previsão": r["prev"],
        "Prev. histórico": r["prev_geral"], "Unânime": unanime(r), "Salvo em": agora}
        for ch, r in RES.items() if r["vizJ"] is not None])
    if novos.empty:
        return
    try:
        velho = pd.read_csv(ARQ_HIST) if os.path.exists(ARQ_HIST) else pd.DataFrame()
        tudo = pd.concat([velho, novos], ignore_index=True)
        tudo = tudo.drop_duplicates(["Cod", "Mercado", "K", "Base até"], keep="first")
        tudo.to_csv(ARQ_HIST, index=False)
    except Exception:
        pass

def conferir_hist(RES):
    if not os.path.exists(ARQ_HIST):
        return pd.DataFrame()
    h = pd.read_csv(ARQ_HIST)
    reais, datas = [], []
    for _, l in h.iterrows():
        r = RES.get(f"{l['Liga']} ({l['Mercado']})")
        real, dt = "—", ""
        if r is not None:
            dom = r["dia"]["Dominante"].dropna()
            dep = dom[dom.index > pd.Timestamp(l["Base até"])]
            if not dep.empty:
                real, dt = dep.iloc[0], f"{dep.index[0]:%d/%m/%Y}"
        reais.append(real); datas.append(dt)
    h["Data do jogo"], h["Real"] = datas, reais
    h["Resultado"] = np.where(h["Real"] == "—", "Aguardando",
                              np.where(h["Real"] == h["Previsão"], "ACERTOU", "ERROU"))
    return h
# ================= INTERFACE =================
def mostrar_viz(v, K):
    v = v.head(K).copy()
    v["Data"] = pd.to_datetime(v["Data"]).dt.strftime("%d/%m/%Y")
    v["Dominante do dia"] = v["Dominante do dia"].map(fmt)
    st.dataframe(v[["Rank", "Data", "Dist.", "Dominante do dia"]].round(3),
                 hide_index=True, use_container_width=True)

def sb_rotulo(txt, valor=""):
    v = f'<span class="sb-val">{valor}</span>' if valor != "" else ""
    st.markdown(f'<div class="sb-lbl"><span>{txt}</span>{v}</div>', unsafe_allow_html=True)

def sb_card(html):
    st.markdown(f'<div class="sb-card">{html}</div>', unsafe_allow_html=True)

# ---------- BARRA LATERAL: CABEÇALHO E COMPARAÇÕES ----------
if "tema_escuro" not in st.session_state:
    st.session_state.tema_escuro = True

with st.sidebar:
    c_m, c_t, c_r = st.columns([6, 2, 2], gap="small", vertical_alignment="center")
    with c_m:
        st.markdown(f'<div class="sb-brand"><b>Teoria dos Retornos</b>'
                    f'<span>Temporada {TEMP_ATUAL[:2]}/{TEMP_ATUAL[2:]}</span></div>',
                    unsafe_allow_html=True)
    with c_t:
        if st.button("☀️" if st.session_state.tema_escuro else "🌙",
                     key="btn_tema", help="Alternar tema"):
            st.session_state.tema_escuro = not st.session_state.tema_escuro
            st.rerun()
    with c_r:
        if st.button("🔄", key="btn_atualizar", help="Atualizar dados"):
            atual.clear(); proximos.clear(); processar.clear()
            st.rerun()

    def _set_k(v):
        st.session_state.k_sel = v

    st.session_state.setdefault("k_sel", 3)
    sb_rotulo("Comparações")
    for col_k, v in zip(st.columns(len(K_OPCOES), gap="small"), K_OPCOES):
        with col_k:
            st.button(str(v), key=f"opt_k{v}", on_click=_set_k, args=(v,),
                      type="primary" if st.session_state.k_sel == v else "secondary",
                      use_container_width=True)
    K = st.session_state.k_sel

escuro = st.session_state.tema_escuro
aplicar_tema("escuro" if escuro else "claro")

HOJE = pd.Timestamp.now(tz="America/Sao_Paulo").normalize().tz_localize(None)

with st.spinner("Carregando ligas (a 1ª vez demora alguns minutos)..."):
    fx, ligas, RES, PROX, ultimo_res, FALHAS, SEM_ATUAL = processar(
        int(K), TEMP_ANTIGAS, TEMP_ATUAL, HOJE)

if not ligas:
    st.error("Não foi possível baixar os dados. Tente novamente mais tarde.")
    st.stop()

salvar_hist(ligas, RES, int(K))

st.markdown(f'''<div class="hdr"><div><h1>Teoria dos Retornos</h1>
<div class="sub">{len(CODIGOS)} ligas · {len(MERCADOS)} mercados</div></div>
<div class="info">Atualizado em {pd.Timestamp.now(tz="America/Sao_Paulo"):%d/%m/%Y %H:%M}<br>
</div></div>''', unsafe_allow_html=True)

# ---------- AVISOS DE FALHA ----------
if FALHAS:
    st.error("Não carregaram (falha no download): **" + ", ".join(FALHAS) + "**. "
             "Clique em 🔄 na barra lateral para tentar de novo.")
if SEM_ATUAL:
    with st.expander(f"Aviso: {len(SEM_ATUAL)} liga(s) sem dados da temporada atual"):
        st.write(", ".join(SEM_ATUAL))
        st.caption("Pode ser falha no download ou a temporada ainda não começou nessa liga.")
if fx.empty:
    st.warning("Não foi possível baixar os próximos jogos (fixtures).")

def rot_alvo(cod, r):
    pd_ = PROX.get(cod)
    return f"{r['alvo']:%d/%m}" if pd_ is not None and pd_ > r["ultimo"] else "Próx. rodada"

def celula_liga(cod):
    iso, nome_lg = LIGAS[cod]
    return f'<img class="flag" src="https://flagcdn.com/w40/{iso}.png"><b>{nome_lg}</b>'

def f_roi(r, k="unan"):
    b = r.get("bt")
    if not b or not b[k]["dias"]:
        return "—"
    v = b[k]["roi"]
    return f'<b style="color:{"#16a34a" if v >= 0 else "#dc2626"}">{v:+.1f}%</b>'

def f_acerto(r, k="ult"):
    b = r.get("bt")
    if not b or not b[k]["dias"]:
        return "—"
    x = b[k]
    return f'{x["acertos"]}/{x["dias"]} ({x["acerto"]:.0f}%)'

def confianca(r):
    if unanime(r) and r["prev"] == r["prev_geral"]:
        return badge("ALTA", "#16a34a")
    if unanime(r):
        return badge("MÉDIA", "#eab308")
    return badge("BAIXA", "#94a3b8")


def status_teoria(r):
    if r["vizJ"] is None or not unanime(r):
        return "—"
    if r["prev"] == r["prev_geral"]:
        return "✅ Unânime"
    return "🟡 3 iguais"

UNAN = [(ch, ligas[ch][2], ligas[ch][3], r) for ch, r in RES.items() if unanime(r)]
UNAN.sort(key=lambda x: (x[3]["prev"] != x[3]["prev_geral"],
                         list(CODIGOS).index(x[1]), MERCADOS.index(x[2])))

# ---------- BARRA LATERAL: FILTROS ----------
with st.sidebar:
    sb_rotulo("Mercados")

    def _tog_m(m):
        s = st.session_state.m_sel
        s.remove(m) if m in s else s.append(m)

    st.session_state.setdefault("m_sel", list(MERCADOS))
    for i, m in enumerate(MERCADOS):
        st.button(m, key=f"opt_m{i}", on_click=_tog_m, args=(m,),
                  type="primary" if m in st.session_state.m_sel else "secondary",
                  use_container_width=True)
    f_merc = [m for m in MERCADOS if m in st.session_state.m_sel]   # mantém a ordem padrão

    ordem_lg = list(CODIGOS.values())
    lig_un = sorted({CODIGOS[c] for _, c, _, _ in UNAN}, key=ordem_lg.index)
    sb_rotulo("Ligas")
    f_liga = st.multiselect("Ligas", lig_un, placeholder="Todas as ligas",
                            label_visibility="collapsed")

UNAN = [u for u in UNAN if u[2] in f_merc and (not f_liga or CODIGOS[u[1]] in f_liga)]

DIAS_RODADA = 3

def jogos_rodada(cods):
    if fx.empty:
        return fx
    j = fx[fx["Div"].isin(cods)].copy()
    ini = pd.to_datetime(j["Div"].map(PROX))
    d = j["data"].dt.normalize()
    return j[(d >= ini) & (d <= ini + pd.Timedelta(days=DIAS_RODADA))]

# ---------- BARRA LATERAL: RESUMO, DESEMPENHO, LEGENDA ----------
with st.sidebar:
    fortes_sb = sum(r["prev"] == r["prev_geral"] for *_, r in UNAN)
    n_jog = len(jogos_rodada({c for _, c, _, _ in UNAN}))
    tot = len(UNAN)
    cont = {m: sum(u[2] == m for u in UNAN) for m in f_merc}

    barra = "".join(f'<i style="width:{100 * n / tot:.1f}%;background:{COR_MERC[m]}"></i>'
                    for m, n in cont.items() if n) if tot else ""
    leg = "".join(f'<em style="--c:{COR_MERC[m]}">{CURTO[m]} <b>{n}</b></em>'
                  for m, n in cont.items())

    sb_rotulo("Resumo do dia")
    sb_card(f'<div class="sb-hero"><b>{tot}</b><span>Unânimes</span></div>'
            f'<div class="sb-sep"></div>'
            f'<div class="sb-duo"><div><b>{fortes_sb}</b><span>Batem hist.</span></div>'
            f'<div><b>{n_jog}</b><span>Jogos</span></div></div>'
            f'<div class="sb-sep"></div>'
            f'<div class="sb-stack">{barra}</div><div class="sb-leg-m">{leg}</div>')

    des = ""
    for m in f_merc:
        a = d_ = 0
        for ch, (_, _, _, mm) in ligas.items():
            b = RES[ch].get("bt")
            if mm == m and b:
                a += b["ult"]["acertos"]; d_ += b["ult"]["dias"]
        if d_:
            pc = 100 * a / d_; c = cor_pct(pc)
            des += (f'<div class="sb-perf"><div class="l"><span>{CURTO[m]}</span>'
                    f'<b style="color:{c}">{pc:.0f}%<small>{a}/{d_}</small></b></div>'
                    f'<div class="bar"><i style="width:{pc:.0f}%;background:{c}"></i></div></div>')
        else:
            des += (f'<div class="sb-perf"><div class="l"><span>{CURTO[m]}</span><b>—</b></div>'
                    f'<div class="bar"></div></div>')

    sb_rotulo(f"Acerto · últimos {ULT}")
    sb_card(des or '<span style="font-size:12px;opacity:.6">Nenhum mercado selecionado</span>')

    with st.popover("ⓘ  Legenda", use_container_width=True):
        st.markdown('<div class="sb-leg">'
                    '<span>🟢 Casa</span><span>🔵 Visitante</span>'
                    '<span>🟡 Empate</span><span>🟠 Over 2,5</span>'
                    '<span>🟣 Under 2,5</span><span>✅ Bate hist.</span>'
                    '<span><b>1º/2º</b> um tempo</span><span>❌ Não bate</span>'
                    '<span><b>FT</b> jogo todo</span><span><b>Gols</b> Over 2,5</span>'
                    '</div>', unsafe_allow_html=True)

# ---------- SEÇÕES RECOLHÍVEIS (uma embaixo da outra) ----------
aba_tr, aba_est, aba_over, aba_23 = st.tabs(["📈 Teoria dos Retornos", "📊 Vence um dos Tempos", "⚽ Over 2,5", "🎲 2 de 3"])

     
with aba_tr:
    sec0 = st.expander(f"Unânimes ({len(UNAN)})", expanded=True)
    sec1 = st.expander("Liga", expanded=False)
    sec2 = st.expander("Todas as ligas", expanded=False)
    sec3 = st.expander("Próximos jogos", expanded=False)
    sec4 = st.expander("Backtest", expanded=False)
    sec5 = st.expander("Histórico de previsões", expanded=False)
    sec6 = st.expander("⭐ Favoritos", expanded=False)
with aba_est:
    sec7 = st.container()

# ---------- UNÂNIMES ----------
with sec0:
    if not UNAN:
        st.info("Nenhuma liga com os 3 vizinhos mais próximos apontando o mesmo resultado.")
    else:
        fortes = sum(r["prev"] == r["prev_geral"] for *_, r in UNAN)
        st.caption(f"Ligas e mercados em que os **3 vizinhos mais próximos** apontam o mesmo resultado. "
                   f"Batem com o histórico completo: **{fortes} de {len(UNAN)}**. "
                   f"Acerto = últimas {ULT} rodadas unânimes da liga/mercado.")
        linhas = []
        for i, (ch, cod, m, r) in enumerate(UNAN):
            pode, nao = acao(m, r["prev"])
            bate = r["prev"] == r["prev_geral"]
            linhas.append(("hl" if bate else i % 2,
                           [celula_liga(cod), m, f"<b>{curto(m, r['prev'])}</b>", viz_html(r, K),
                            badge("HISTÓRICO ✓", "#16a34a") if bate else badge("NÃO BATE", "#dc2626"),
                            confianca(r), f_acerto(r), f_roi(r, "ult"), f_roi(r),
                            pode or "—", nao or "—", rot_alvo(cod, r)]))
        tabela(["Liga", "Mercado", "Unanimidade", "Vizinhos", "Histórico", "Confiança",
                f"Acerto (últ. {ULT})", f"ROI (últ. {ULT})", "ROI total unân.",
                "Pode fazer", "Não pode fazer", "Analisada"], linhas)

        st.subheader("Jogos da rodada (ligas unânimes)")
        cods = {cod for _, cod, _, _ in UNAN}
        if fx.empty:
            st.info("Jogos ainda não publicados.")
        else:
            j = jogos_rodada(cods)
            if j.empty:
                st.info("Os jogos dessas ligas ainda não foram publicados.")
            else:
                ft_s, ut_s, gol_s, det, bat = {}, {}, {}, {}, {}
                for _, cod, m, r in UNAN:
                    pode, _ = acao(m, r["prev"])
                    bate = r["prev"] == r["prev_geral"]
                    marca = " ✅" if bate else " ❌"
                    alvo_d = {M_JT: ft_s, M_UT: ut_s, M_OV: gol_s}[m]
                    alvo_d.setdefault(cod, []).append(curto(m, r["prev"]) + marca)
                    det.setdefault(cod, []).append(f"{m}{' ✓' if bate else ''}: {pode or fmt(r['prev'])}")
                    bat.setdefault(cod, []).append(bate)

                def f_hist(c):
                    v = bat[c]; s = sum(v)
                    return "✅" if s == len(v) else ("❌" if s == 0 else f"✅ {s}/{len(v)}")

                j["Liga"] = j["Div"].map(CODIGOS)
                j["Resultado FT"] = j["Div"].map(lambda c: " · ".join(ft_s.get(c, [])) or "—")
                j["Resultado 1º/2º"] = j["Div"].map(lambda c: " · ".join(ut_s.get(c, [])) or "—")
                j["Gols"] = j["Div"].map(lambda c: " · ".join(gol_s.get(c, [])) or "—")
                j["Histórico"] = j["Div"].map(f_hist)
                j["Métodos"] = j["Div"].map(lambda c: len(bat[c]))
                j["Detalhe"] = j["Div"].map(lambda c: " | ".join(det[c]))
                j["_ok"] = j["Div"].map(lambda c: any(bat[c]))

                c1, c2 = st.columns([3, 2])
                with c1:
                    GRUPOS = {"Odds 1X2": ["OH", "OD", "OA"], "Odds 1º/2º": ["Odd Casa UT", "Odd Vis UT"],
                              "Odds Gols": ["OO", "OU"], "Detalhe": ["Detalhe"]}
                    sel = st.pills("Colunas extras", list(GRUPOS), selection_mode="multi",
                                   default=["Odds 1X2"], key="cols_unan") or []
                with c2:
                    so_ok = st.checkbox("Mostrar só os que batem com o histórico")
                st.caption("✅ bate com o histórico completo · ❌ não bate · linha verde = ao menos um método bate.")
                if so_ok:
                    j = j[j["_ok"]]
                j = j.sort_values(["Liga", "_ok", "data"], ascending=[True, False, True])
                j["data"] = j["data"].dt.strftime("%d/%m/%Y")
                cj = (["data", "Liga", "HomeTeam", "AwayTeam",
                       "Resultado FT", "Resultado 1º/2º", "Gols", "Histórico", "Métodos"]
                      + sum((GRUPOS[g] for g in GRUPOS if g in sel), []))
                ok = j["_ok"].tolist()
                jt = pt(j[cj]).reset_index(drop=True)
                verde = "background-color:#bbf7d0;color:#14532d;font-weight:600"
                sty = jt.style.apply(lambda l: [verde if ok[l.name] else ""] * len(l), axis=1)
                ver(jt, sty, larg={"Resultado FT": 125, "Resultado 1º/2º": 140,
                                   "Gols": 115, "Histórico": "small", "Métodos": "small"})
                botao_excel(jt, "unanimes_jogos")


# ---------- LIGA ----------
def aba_liga():
    mercado = st.segmented_control("Mercado", MERCADOS, default=M_UT) or M_UT
    ordem = list(CODIGOS.values())
    opcoes = sorted({l.rsplit(" (", 1)[0] for l, v in ligas.items() if v[3] == mercado},
                    key=ordem.index)
    if not opcoes:
        st.warning("Nenhuma liga disponível para este mercado.")
        return
    padrao = st.session_state.get("liga_sel")
    padrao = padrao if padrao in opcoes else opcoes[0]
    liga = st.pills("Liga", opcoes, default=padrao) or padrao
    st.session_state["liga_sel"] = liga
    series, g, cod, _ = ligas[f"{liga} ({mercado})"]
    r = RES[f"{liga} ({mercado})"]

    fl = fx_liga(fx, cod, ultimo_res, HOJE)
    jp = fl[fl["data"].dt.normalize() == r["alvo"]] if not fl.empty else fl
    publicado = not jp.empty

    cards(card("Jogos", r["jogos"]), card("Datas", r["N"]),
          card("Último resultado", f"{r['ultimo']:%d/%m/%Y}"),
          card("Data analisada", f"{r['alvo']:%d/%m/%Y}" if publicado else "Próxima rodada"))
    cards(card(f"Acerto unânimes (últ. {ULT})", f_acerto(r)),
          card(f"ROI unânimes (últ. {ULT})", f_roi(r, "ult")),
          card("ROI unânimes (total)", f_roi(r)), card("ROI todos os dias", f_roi(r, "todos")))

    if publicado:
        st.info(f"Próxima rodada: **{r['alvo']:%d/%m/%Y}** (ainda sem resultado)")
        ver(pt(jp[["HomeTeam", "AwayTeam", "OH", "OD", "OA",
                   "Odd Casa UT", "Odd Vis UT", "OO", "OU"]]))
    else:
        st.warning(f"Análise da **próxima rodada**, feita com os dados até "
                   f"{r['ultimo']:%d/%m/%Y}. Os jogos e as odds ainda não foram publicados; "
                   "eles aparecem sozinhos quando o site publicar.")

    rot = f"{r['alvo']:%d/%m/%Y}" if publicado else "a próxima rodada"
    if r["vizJ"] is None:
        st.warning("Histórico insuficiente (precisa de mais de 29 datas).")
    else:
        p = r["prev"]
        itens = [card(f"Previsão para {rot}", curto(mercado, p), "prev", f"--c:{COR.get(p, '#64748b')}"),
                 card("Confiança", confianca(r))]
        pode, nao = acao(mercado, p)
        if pode:
            itens += [card("Pode fazer", pode, "ok"), card("Não pode fazer", nao, "no")]
        cards(*itens)
        if unanime(r):
            st.success(f"Unanimidade: os 3 vizinhos mais próximos apontam {curto(mercado, p)}")

        st.subheader(f"Os {K} dias mais parecidos com {rot} ({JANELA} datas anteriores)")
        mostrar_viz(r["vizJ"], K)
        # expander dentro de expander não é permitido -> toggle
        if st.toggle(f"Previsão usando todo o histórico: {curto(mercado, r['prev_geral'])}"):
            mostrar_viz(r["viz"], K)

    st.subheader(f"Últimas {JANELA + 1} datas (inclui a analisada)")
    t = r["dia"].tail(JANELA + 1).iloc[::-1].round(3)
    t["Dominante"] = t["Dominante"].map(fmt)
    t.index = t.index.strftime("%d/%m/%Y"); t.index.name = "Data"
    st.dataframe(t, use_container_width=True, height=altura(len(t)))
    st.line_chart(r["acu"])

    st.subheader("Jogos de cada data")
    hist = pd.concat([antigas_seguro(cod, TEMP_ANTIGAS), atual(cod, TEMP_ATUAL), fl], ignore_index=True)
    hist["dia"] = hist["data"].dt.normalize()
    datas = list(r["dia"].tail(JANELA + 1).index[::-1])
    top_d = set(pd.to_datetime(r["vizJ"]["Data"].head(K))) if r["vizJ"] is not None else set()

    def rotulo(d):
        if d == datas[0]:
            return f"{d:%d/%m/%Y}  (próxima rodada)" if publicado else "Próxima rodada (não publicada)"
        return f"{d:%d/%m/%Y}  ★ parecido" if d in top_d else f"{d:%d/%m/%Y}"

    extras = {M_UT: ["Odd Casa UT", "Odd Vis UT", "UH", "UA"],
              M_JT: ["OH", "OD", "OA", "H", "D", "A"],
              M_OV: ["OO", "OU", "O", "U"]}[mercado]
    cols = ["data", "HomeTeam", "AwayTeam", "HTHG", "HTAG", "FTHG", "FTAG"] + extras

    if st.toggle(f"Mostrar jogos de todas as {JANELA + 1} datas"):
        j = hist[hist["dia"].isin(datas)]
    else:
        escolha = st.selectbox("Data", datas, format_func=rotulo)
        j = hist[hist["dia"] == escolha]
    j = j[[c for c in cols if c in j.columns]].sort_values("data", ascending=False)
    j["data"] = j["data"].dt.strftime("%d/%m/%Y")
    st.caption(f"{len(j)} jogos")
    ver(pt(j))

with sec1:
    aba_liga()

# ---------- TODAS AS LIGAS ----------
with sec2:
    st.caption("Passe o mouse sobre as bolinhas para ver a posição, a data e o resultado de cada vizinho.")
    linhas, faixa = [], 0
    for cod, nome in CODIGOS.items():
        chaves = [(m, f"{nome} ({m})") for m in MERCADOS if f"{nome} ({m})" in RES]
        if not chaves:
            continue
        for m, chave in chaves:
            r = RES[chave]
            pode, _ = acao(m, r["prev"])
            linhas.append((faixa, [celula_liga(cod), m, f"<b>{curto(m, r['prev'])}</b>",
                                   curto(m, r["prev_geral"]), viz_html(r, K), confianca(r),
                                   pode or "—", f_roi(r, "todos"), f"{r['ultimo']:%d/%m}",
                                   rot_alvo(cod, r)]))
        faixa = 1 - faixa
    tabela(["Liga", "Mercado", f"Previsão ({JANELA})", "Prev. histórico", f"Vizinhos ({K})",
            "Confiança", "Pode fazer", "ROI backtest", "Último", "Analisada"], linhas)

# ---------- PRÓXIMOS JOGOS ----------
with sec3:
    if fx.empty:
        st.info("Nenhum jogo futuro disponível no momento.")
    else:
        prevs = {c: {} for c in CODIGOS}
        for chave, (_, _, cod, m) in ligas.items():
            prevs[cod][m] = RES[chave]["prev"]
        t = fx.copy()
        t["Liga"] = t["Div"].map(CODIGOS)
        ini = pd.to_datetime(t["Div"].map(PROX))
        dt_n = t["data"].dt.normalize()
        t = t[(dt_n >= ini) & (dt_n <= ini + pd.Timedelta(days=DIAS_RODADA))]
        rot_m = {M_UT: "Prev. 1º/2º", M_JT: "Prev. FT", M_OV: "Prev. Gols"}
        for m in MERCADOS:
            t[rot_m[m]] = t["Div"].map(lambda c, m=m: curto(m, prevs.get(c, {}).get(m, "—")))
        if t.empty:
            st.info("Nenhum jogo sem resultado publicado no momento.")
        else:
            t = t.sort_values("data")
            t["data"] = t["data"].dt.strftime("%d/%m/%Y")
            ct = (["data", "Liga", "HomeTeam", "AwayTeam"] + list(rot_m.values())
                  + ["OH", "OD", "OA", "Odd Casa UT", "Odd Vis UT", "OO", "OU"])
            tt = pt(t[ct]).reset_index(drop=True)
            ver(tt)
            botao_excel(tt, "proximos_jogos")

# ---------- BACKTEST ----------
with sec4:
    st.caption("Simulação walk-forward: em cada data passada, a previsão usa só as datas anteriores. "
               "Stake de 100 por jogo, apostando no resultado previsto.")
    lin = []
    for chave, (_, _, cod, m) in ligas.items():
        b = RES[chave].get("bt")
        if not b:
            continue
        a, u, l = b["todos"], b["unan"], b["ult"]
        lin.append({"Liga": CODIGOS[cod], "Mercado": m,
                    "Dias": a["dias"], "Acerto %": a["acerto"], "Lucro": a["lucro"], "ROI %": a["roi"],
                    "Dias unân.": u["dias"], "Acerto unân. %": u["acerto"],
                    "Lucro unân.": u["lucro"], "ROI unân. %": u["roi"],
                    f"Acerto últ. {ULT} %": l["acerto"], f"ROI últ. {ULT} %": l["roi"]})
    if not lin:
        st.info("Sem dados suficientes para o backtest.")
    else:
        bt = pd.DataFrame(lin).round(1)
        mf = st.multiselect("Mercados", MERCADOS, default=MERCADOS)
        bt = bt[bt["Mercado"].isin(mf)].sort_values("ROI unân. %", ascending=False)
        resumo = bt.groupby("Mercado")[["Lucro", "Lucro unân."]].sum().round(0)
        cards(*[card(f"{m} · lucro unânimes", f"{v:+,.0f}".replace(",", "."))
                for m, v in resumo["Lucro unân."].items()])
        cor = lambda v: ("color:#16a34a" if v > 0 else "color:#dc2626") if pd.notna(v) else ""
        ver(bt, bt.style.map(cor, subset=["ROI %", "ROI unân. %", f"ROI últ. {ULT} %"])
            .format(precision=1), fixas=["Liga", "Mercado"])
        botao_excel(bt, "backtest")

# ---------- HISTÓRICO DE PREVISÕES ----------
with sec5:
    h = conferir_hist(RES)
    if h.empty:
        st.info("Ainda não há previsões salvas.")
    else:
        so_un = st.checkbox("Só unânimes", value=True)
        if so_un:
            h = h[h["Unânime"].astype(str) == "True"]
        conf = h[h["Resultado"] != "Aguardando"]
        ac = (conf["Resultado"] == "ACERTOU").sum()
        cards(card("Previsões salvas", len(h)), card("Conferidas", len(conf)),
              card("Acertos", f"{ac}/{len(conf)} ({100 * ac / len(conf):.0f}%)" if len(conf) else "—"),
              card("Aguardando resultado", (h["Resultado"] == "Aguardando").sum()))
        v = h.copy()
        for c in ("Previsão", "Prev. histórico", "Real"):
            v[c] = [curto(m, p) for m, p in zip(v["Mercado"], v[c])]
        v["Base até"] = pd.to_datetime(v["Base até"]).dt.strftime("%d/%m/%Y")
        v = v[["Salvo em", "Liga", "Mercado", "K", "Base até", "Data do jogo", "Previsão",
               "Prev. histórico", "Unânime", "Real", "Resultado"]].iloc[::-1]
        cr = {"ACERTOU": "background-color:#bbf7d0;color:#14532d;font-weight:600",
              "ERROU": "background-color:#fecaca;color:#7f1d1d;font-weight:600"}
        ver(v, v.style.map(lambda x: cr.get(x, ""), subset=["Resultado"]),
            fixas=["Salvo em", "Liga", "Mercado"])
        botao_excel(v, "historico_previsoes")

# ---------- FAVORITOS (agenda) ----------
with sec6:
    if fx.empty:
        st.info("Não foi possível baixar os próximos jogos.")
    else:
        t = fx[fx["Div"].isin(FAVORITOS)].copy()
        t = t[t["data"].dt.normalize() >= HOJE]
        fav = t["Div"].map(FAVORITOS)
        t["cf"] = [h in f for h, f in zip(t["HomeTeam"], fav)]
        t["vf"] = [a in f for a, f in zip(t["AwayTeam"], fav)]
        t = t[t["cf"] | t["vf"]].copy()
        t["cl"] = t["cf"] & t["vf"]
        t["hora"] = t["Time"].fillna("") if "Time" in t.columns else ""

        if t.empty:
            st.info("Nenhum jogo dos favoritos nos próximos dias.")
        else:
            ordem_cod = list(CODIGOS)
            opc = sorted(t["Div"].unique(), key=ordem_cod.index)
            c1, c2 = st.columns([3, 1])
            with c1:
                lg = st.multiselect("Ligas", opc, format_func=CODIGOS.get,
                                    placeholder="Todas as ligas", key="fav_ligas")
            with c2:
                so_cl = st.toggle("Só clássicos ⭐", key="fav_cl")
            if lg:
                t = t[t["Div"].isin(lg)]
            if so_cl:
                t = t[t["cl"]]

            t = t.sort_values(["data", "hora"])
            st.caption(f"{len(t)} jogos · {int(t['cl'].sum())} clássicos · "
                       "favorito em **negrito** · linha verde = clássico")

            o = lambda v: f"{v:.2f}".replace(".", ",") if pd.notna(v) else "—"
            b = lambda n, f: f"<b>{n}</b>" if f else n
            linhas = [("hl" if r.cl else i % 2,
                       ["⭐" if r.cl else "", f"{r.data:%d/%m}", r.hora, celula_liga(r.Div),
                        b(r.HomeTeam, r.cf), b(r.AwayTeam, r.vf), o(r.OH), o(r.OD), o(r.OA)])
                      for i, r in enumerate(t.itertuples())]
            tabela(["", "Data", "Hora", "Liga", "Mandante", "Visitante",
                    "Odd Casa", "Odd Empate", "Odd Visit."], linhas)

# ---------- RODAPÉ ----------
with sec7:
    carregar_jogos = lambda c: pd.concat(
        [antigas_seguro(c, TEMP_ANTIGAS), atual(c, TEMP_ATUAL)],
        ignore_index=True)

           # Filtro 3: liga a Teoria dos Retornos à estratégia
    teoria = {}
    aprov_um_tempo = {}   # ligas aprovadas só no mercado 1º/2º (para o resumo histórico)
    for chave, (_, _, cod, m) in ligas.items():
        r = RES[chave]
        s = status_teoria(r)
        if s != "—":
            teoria.setdefault(cod, []).append(f"{s[0]} {CURTO[m]}: {curto(m, r['prev'])}")
        if CURTO[m] == "1º/2º" and s.startswith("✅"):
            aprov_um_tempo[cod] = curto(m, r['prev'])   # ex.: "Casa → 1º/2º"

    dias = [(pd.Timestamp(HOJE) + pd.Timedelta(days=i)).date() for i in range(8)]
    teoria = {(c, d): " | ".join(v) for c, v in teoria.items() for d in dias}
       estrategia_times.render(carregar_jogos, CODIGOS, fx, HOJE, odds_um_tempo,
                            teoria=teoria, aprov_um_tempo=aprov_um_tempo)

with aba_23:
    estrategia_2de3.render(RES, ligas, CODIGOS, jogos_rodada, carregar_jogos, fx, HOJE, odds_um_tempo)

with aba_over:
    teoria_over = {}
    for chave, (_, _, cod, m) in ligas.items():
        s = status_teoria(RES[chave])
        if m == M_OV and RES[chave]["prev"] == "O" and s != "—":
            teoria_over[cod] = f"{s[0]} OVER"
    estrategia_over.render(
        lambda c: pd.concat([antigas_seguro(c, TEMP_ANTIGAS), atual(c, TEMP_ATUAL)],
                            ignore_index=True),
        CODIGOS, fx, HOJE, teoria=teoria_over)







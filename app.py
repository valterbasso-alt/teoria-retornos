import math
import numpy as np, pandas as pd, streamlit as st

st.set_page_config(page_title="Teoria dos Retornos", layout="wide")
NL, NC, NH, JI, JV, JN = 16, 8, 4, 5, 10, 5
JANELA = 101   # datas anteriores usadas na busca (101 + atual = 102)

# ================= CONFIGURAÇÃO =================
TEMP_ANTIGAS = ["2122", "2223", "2324", "2425", "2526"]
TEMP_ATUAL = "2627"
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

def emoji(iso):
    if "-" in iso:   # Inglaterra / Escócia (bandeiras com tag)
        return "\U0001F3F4" + "".join(chr(0xE0000 + ord(c)) for c in "gb" + iso.split("-")[1]) + "\U000E007F"
    return "".join(chr(0x1F1E6 + ord(c) - 65) for c in iso.upper())

CODIGOS = {c: f"{emoji(i)} {n}" for c, (i, n) in LIGAS.items()}
URL = "https://www.football-data.co.uk/mmz4281/{t}/{c}.csv"
URL_FIX = "https://www.football-data.co.uk/fixtures.csv"
MARGEM, FATOR_1T = 0.06, 0.45

M_UT, M_JT, M_OV = "Ganha um dos tempos", "Jogo todo", "Over 2,5"
MERCADOS = [M_UT, M_JT, M_OV]

# ================= VISUAL =================
NOME = {"H": "CASA", "A": "VISITANTE", "D": "EMPATE", "O": "OVER", "U": "UNDER"}
DOT = {"H": "🟢", "A": "🔵", "D": "🟡", "O": "🟠", "U": "🟣"}
COR = {"H": "#16a34a", "A": "#2563eb", "D": "#eab308", "O": "#ea580c", "U": "#9333ea"}

def fmt(p):   # texto com bolinha (para tabelas nativas)
    return f"{DOT[p]} {NOME[p]}" if p in NOME else "—"

def fmt_html(p):   # bolinha em HTML (tabela e cartões)
    if p not in NOME:
        return "—"
    return f'<span class="dot" style="background:{COR[p]}"></span>{NOME[p]}'

TEMAS = {
    "escuro": dict(bg="#0f172a", surface="#1e293b", head="#0b1220", text="#e2e8f0",
                   muted="#94a3b8", border="#334155", band0="#1e293b", band1="#162033",
                   hover="#2b3d5c", accent="#22c55e", inp="#0f172a"),
    "claro": dict(bg="#f1f5f9", surface="#ffffff", head="#e2e8f0", text="#0f172a",
                  muted="#475569", border="#cbd5e1", band0="#ffffff", band1="#e9eef5",
                  hover="#bfdbfe", accent="#2563eb", inp="#ffffff"),
}

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
.stApp, .stApp p, .stApp div, .stApp label, .stApp input, .stApp button, .stApp th, .stApp td,
.stApp h1, .stApp h2, .stApp h3 {font-family:'Inter',sans-serif;}
[data-testid="stIconMaterial"], .material-symbols-rounded, .material-icons
  {font-family:'Material Symbols Rounded' !important;}
.stApp {background:var(--bg); color:var(--text);}
[data-testid="stSidebar"] {background:var(--surface); border-right:1px solid var(--border);}
[data-testid="stHeader"] {background:transparent;}
.stApp h1,.stApp h2,.stApp h3,.stApp h4,.stApp p,.stApp label {color:var(--text);}
.stApp h1 {font-weight:700; letter-spacing:-.02em;}
.block-container {padding-top:2rem; max-width:1500px;}
div[data-testid="stVerticalBlock"] {gap:1.1rem;}
/* não "apagar" a tela durante o carregamento */
[data-stale="true"], .stale-element {opacity:1 !important; transition:none !important;}
/* componentes seguem o tema */
[data-baseweb="input"], [data-baseweb="input"] input, [data-baseweb="select"] > div,
[data-testid="stNumberInput"] button {background:var(--inp) !important; color:var(--text) !important;
  border-color:var(--border) !important;}
.stButton button {background:var(--inp); color:var(--text); border:1px solid var(--border); font-weight:600;}
.stButton button:hover {border-color:var(--accent); color:var(--accent);}
[data-testid="stWidgetLabel"] p, [data-testid="stToggle"] p {color:var(--text) !important; font-weight:500;}
.stTabs [data-baseweb="tab"] p {color:var(--muted); font-weight:600;}
.stTabs [aria-selected="true"] p {color:var(--text);}
.cards {display:grid; grid-template-columns:repeat(auto-fit,minmax(190px,1fr)); gap:14px; margin:6px 0 10px;}
.card {background:var(--surface); border:1px solid var(--border); border-radius:14px;
       padding:16px 20px; box-shadow:0 4px 14px rgba(0,0,0,.08);}
.card-t {font-size:.78rem; color:var(--muted); text-transform:uppercase; letter-spacing:.05em; font-weight:600;}
.card-v {font-size:1.35rem; font-weight:700; margin-top:6px; color:var(--text);}
.card.prev {border-left:6px solid var(--c);}
.card.prev .card-v {font-size:1.7rem;}
.card.ok {border-left:6px solid #16a34a;} .card.no {border-left:6px solid #dc2626;}
.dot {display:inline-block; width:12px; height:12px; border-radius:50%; margin-right:8px;
      vertical-align:middle; box-shadow:0 0 0 1px rgba(0,0,0,.18);}
.viz .dot {width:15px; height:15px; margin-right:5px; cursor:help;}
.tbl-wrap {max-height:680px; overflow:auto; border:1px solid var(--border); border-radius:14px;
           background:var(--surface);}
.tbl {width:100%; border-collapse:separate; border-spacing:0; font-size:.9rem;}
.tbl th {position:sticky; top:0; z-index:2; background:var(--head); color:var(--text); text-align:left;
         padding:12px 12px; font-weight:700; border-bottom:2px solid var(--border); white-space:nowrap;}
.tbl td {padding:10px 12px; border-bottom:1px solid var(--border); color:var(--text); white-space:nowrap;}
.tbl th:first-child, .tbl td:first-child {position:sticky; left:0; border-right:1px solid var(--border);}
.tbl td:first-child {z-index:1;} .tbl th:first-child {z-index:3;}
.tbl tr.b0 td {background:var(--band0);} .tbl tr.b1 td {background:var(--band1);}
.tbl tbody tr:hover td {background:var(--hover); transition:background .15s;}
.flag {width:22px; height:15px; border-radius:3px; margin-right:9px; vertical-align:middle;
       object-fit:cover; box-shadow:0 0 0 1px rgba(0,0,0,.15);}
"""

def aplicar_tema(nome):
    v = TEMAS[nome]
    raiz = ":root{" + "".join(f"--{k}:{c};" for k, c in v.items()) + "}"
    st.markdown(f"<style>{raiz}{CSS}</style>", unsafe_allow_html=True)

def cards(*itens):
    st.markdown('<div class="cards">' + "".join(itens) + "</div>", unsafe_allow_html=True)

def card(titulo, valor, classe="", estilo=""):
    return (f'<div class="card {classe}" style="{estilo}"><div class="card-t">{titulo}</div>'
            f'<div class="card-v">{valor}</div></div>')

def tabela(cab, linhas):   # linhas = [(faixa, [células])]
    corpo = "".join(f'<tr class="b{f}">' + "".join(f"<td>{c}</td>" for c in cel) + "</tr>"
                    for f, cel in linhas)
    st.markdown('<div class="tbl-wrap"><table class="tbl"><thead><tr>'
                + "".join(f"<th>{c}</th>" for c in cab) + "</tr></thead><tbody>"
                + corpo + "</tbody></table></div>", unsafe_allow_html=True)

def viz_html(r, K):   # bolinhas dos vizinhos com tooltip
    if r["vizJ"] is None:
        return "—"
    out = []
    for i, (_, v) in enumerate(r["vizJ"].head(K).iterrows()):
        p = v["Dominante do dia"]
        out.append(f'<span class="dot" style="background:{COR.get(p, "#94a3b8")}" '
                   f'title="{i+1}º – {pd.Timestamp(v["Data"]):%d/%m/%Y} – {NOME.get(p, "—")}"></span>')
    return '<span class="viz">' + "".join(out) + "</span>"

def acao(mercado, p):   # (pode, não pode)
    if mercado == M_UT and p in ("H", "A"):
        return (("Back Casa ganha um dos tempos", "Lay Casa ganha um dos tempos") if p == "H"
                else ("Lay Visit. ganha um dos tempos", "Back Visit. ganha um dos tempos"))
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

def odds_um_tempo(oh, od, oa, oo, ou):
    try:
        inv = np.array([1 / oh, 1 / od, 1 / oa]); ph, _, pa = inv / inv.sum()
        T = total_gols((1 / oo) / (1 / oo + 1 / ou)) if pd.notna(oo) and pd.notna(ou) else 2.6
        lo, hi = 0.02, 0.98
        for _ in range(25):
            s = (lo + hi) / 2; h, a = p_vit(T * s, T * (1 - s))
            lo, hi = (s, hi) if h - a < ph - pa else (lo, s)
        lh, la = T * s, T * (1 - s)
        h1, a1 = p_vit(lh * FATOR_1T, la * FATOR_1T)
        h2, a2 = p_vit(lh * (1 - FATOR_1T), la * (1 - FATOR_1T))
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
def antigas(cod, versao=3):
    dfs = [d for d in (baixar(URL.format(t=t, c=cod)) for t in TEMP_ANTIGAS) if not d.empty]
    return preparar(pd.concat(dfs, ignore_index=True)) if dfs else pd.DataFrame()

@st.cache_data(ttl=6 * 3600, show_spinner=False)
def atual(cod):
    d = baixar(URL.format(t=TEMP_ATUAL, c=cod))
    return preparar(d.dropna(subset=["FTR"])) if "FTR" in d.columns else pd.DataFrame()

@st.cache_data(ttl=6 * 3600, show_spinner=False)
def proximos():
    d = baixar(URL_FIX)
    return preparar(d[d["Div"].isin(CODIGOS)]) if "Div" in d.columns else pd.DataFrame()

# ================= MODELO =================
def janela(x, n, f, p=None):
    out = np.full(len(x), np.nan)
    for i in range(n - 1, len(x)):
        v = x[i - n + 1:i + 1]
        if not np.isnan(v).any():
            out[i] = f(v, p[i - n + 1:i + 1]) if p is not None else f(v)
    return out

wma = lambda x, p, n: janela(x, n, lambda v, w: (v * w).sum() / w.sum(), p)
slope = lambda x, p, n: janela(x, n, lambda v, w: np.polyfit(w, v, 1)[0], p)

def modelo(g, series, K=3, prox=None):
    d = g.groupby(g["data"].dt.normalize())[series].sum().sort_index()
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
            feats[s + "dp"] = janela(acu, JV, np.std)
            feats[s + "amp"] = janela(acu, JV, lambda v: v.max() / v.min())
    ini = NL + NH + JI + JN - 3
    norm = {}
    for k, x in feats.items():
        x = np.where(np.isfinite(x), x, np.nan)
        n_ = janela(x, JN, lambda v: (v[-1] - v.min()) / (v.max() - v.min())
                    if v.max() > v.min() else 0.0)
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
           "prev": "—", "prev_geral": "—", "top": ["—"] * K, "dia": dia}
    if N - 1 <= ini:
        return res

    def vizinhos(h):
        dist = (h - Z.iloc[-1]).abs().sum(axis=1)
        return pd.DataFrame({"Data": h.index, "Dist.": dist.values,
                             "Rank": dist.rank(method="min").astype(int).values,
                             "Dominante do dia": dom.loc[h.index].values}
                            ).sort_values(["Rank", "Data"], ascending=[True, False])

    def previsao(v):
        top = v["Dominante do dia"].head(K).tolist()
        top += ["—"] * (K - len(top))
        val = [t for t in top if t != "—"]
        return top, (pd.Series(val).mode().iat[0] if val else "—")

    viz = vizinhos(Z.iloc[ini:N - 1])
    vizJ = vizinhos(Z.iloc[max(ini, N - 1 - JANELA):N - 1])
    _, prev_geral = previsao(viz)
    top, prev = previsao(vizJ)

    dia[f"Dist. ({JANELA})"] = vizJ.set_index("Data")["Dist."]
    dia[f"Rank ({JANELA})"] = vizJ.set_index("Data")["Rank"]
    res.update(viz=viz, vizJ=vizJ, top=top, prev=prev, prev_geral=prev_geral, dia=dia)
    return res

def unanime(r):
    t = r["top"]
    return r["vizJ"] is not None and "—" not in t and len(set(t)) == 1

# ================= INTERFACE =================
def mostrar_viz(v, K):
    v = v.head(K).copy()
    v["Data"] = pd.to_datetime(v["Data"]).dt.strftime("%d/%m/%Y")
    v["Dominante do dia"] = v["Dominante do dia"].map(fmt)
    st.dataframe(v[["Rank", "Data", "Dist.", "Dominante do dia"]].round(3),
                 hide_index=True, use_container_width=True)

with st.sidebar:
    escuro = st.toggle("🌙 Tema escuro", value=True)
    st.divider()
    K = st.number_input("Vizinhos (K)", 1, 10, 3)
    if st.button("🔄 Atualizar temporada atual e próximos jogos", use_container_width=True):
        atual.clear(); proximos.clear()

aplicar_tema("escuro" if escuro else "claro")
st.title("📈 Teoria dos Retornos")

fx = proximos()
HOJE = pd.Timestamp.now(tz="America/Sao_Paulo").normalize().tz_localize(None)
ultimo_res = {}

def fx_liga(cod):
    if fx.empty:
        return fx
    p = fx[fx["Div"] == cod]
    ult = ultimo_res.get(cod)
    lim = max(HOJE, ult + pd.Timedelta(days=1)) if ult is not None else HOJE
    return p[p["data"].dt.normalize() >= lim]

def prox_data(cod):
    p = fx_liga(cod)
    return p["data"].min().normalize() if not p.empty else None

ligas, RES, PROX = {}, {}, {}
with st.spinner("Carregando ligas (a 1ª vez demora alguns minutos)..."):
    for cod, nome in CODIGOS.items():
        h = pd.concat([antigas(cod), atual(cod)], ignore_index=True)
        if h.empty or "H" not in h.columns:
            continue
        ultimo_res[cod] = h["data"].max().normalize()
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
        PROX[cod] = prox_data(cod)
    for chave, (series, g, cod, _) in ligas.items():   # calcula uma vez só
        RES[chave] = modelo(g, series, K, PROX[cod])

if not ligas:
    st.error("Não foi possível baixar os dados. Tente novamente mais tarde.")
    st.stop()

def rot_alvo(cod, r):
    pd_ = PROX.get(cod)
    return f"{r['alvo']:%d/%m}" if pd_ is not None and pd_ > r["ultimo"] else "Próx. rodada"

def celula_liga(cod):
    iso, nome_lg = LIGAS[cod]
    return f'<img class="flag" src="https://flagcdn.com/w40/{iso}.png"><b>{nome_lg}</b>'

UNAN = [(ch, ligas[ch][2], ligas[ch][3], r) for ch, r in RES.items() if unanime(r)]
UNAN.sort(key=lambda x: (x[3]["prev"] != x[3]["prev_geral"],
                         list(CODIGOS).index(x[1]), MERCADOS.index(x[2])))

aba0, aba1, aba2, aba3 = st.tabs([f"⭐ Unânimes ({len(UNAN)})", "🔎 Liga",
                                  "🌍 Todas as ligas", "📅 Próximos jogos"])

# ---------- UNÂNIMES ----------
with aba0:
    if not UNAN:
        st.info(f"Nenhuma liga com os {K} vizinhos apontando o mesmo resultado.")
    else:
        fortes = sum(r["prev"] == r["prev_geral"] for *_, r in UNAN)
        st.caption(f"Ligas e mercados em que os **{K} vizinhos** apontam o mesmo resultado. "
                   f"✅ = o histórico completo também concorda ({fortes} de {len(UNAN)}).")
        linhas = []
        for i, (ch, cod, m, r) in enumerate(UNAN):
            pode, nao = acao(m, r["prev"])
            linhas.append((i % 2, [celula_liga(cod), m, f"<b>{fmt_html(r['prev'])}</b>",
                                   viz_html(r, K), "✅" if r["prev"] == r["prev_geral"] else "❌",
                                   pode or "—", nao or "—", rot_alvo(cod, r)]))
        tabela(["Liga", "Mercado", "Unanimidade", "Vizinhos", "Bate c/ histórico?",
                "✅ Pode fazer", "❌ Não pode fazer", "Analisada"], linhas)

        st.subheader("📅 Jogos da rodada (ligas unânimes)")
        cods = {cod for _, cod, _, _ in UNAN}
        if fx.empty:
            st.info("Jogos ainda não publicados.")
        else:
            j = fx[fx["Div"].isin(cods)].copy()
            j = j[j["data"].dt.normalize() == pd.to_datetime(j["Div"].map(PROX))]
            if j.empty:
                st.info("Os jogos dessas ligas ainda não foram publicados.")
            else:
                desc = {}
                for _, cod, m, r in UNAN:
                    desc.setdefault(cod, []).append(f"{m}: {fmt(r['prev'])}")
                j["Liga"] = j["Div"].map(CODIGOS)
                j["Unânime"] = j["Div"].map(lambda c: " | ".join(desc[c]))
                j = j.sort_values("data")
                j["data"] = j["data"].dt.strftime("%d/%m/%Y")
                j = j.rename(columns={"OO": "Odd Over 2,5", "OU": "Odd Under 2,5"})
                st.dataframe(j[["data", "Liga", "HomeTeam", "AwayTeam", "Unânime", "OH", "OD", "OA",
                                "Odd Casa UT", "Odd Vis UT", "Odd Over 2,5", "Odd Under 2,5"]],
                             hide_index=True, use_container_width=True)

# ---------- LIGA ----------
with aba1:
    mercado = st.segmented_control("Mercado", MERCADOS, default=M_UT) or M_UT
    ordem = list(CODIGOS.values())
    opcoes = sorted({l.rsplit(" (", 1)[0] for l, v in ligas.items() if v[3] == mercado},
                    key=ordem.index)
    if not opcoes:
        st.warning("Nenhuma liga disponível para este mercado.")
        st.stop()
    padrao = st.session_state.get("liga_sel")
    padrao = padrao if padrao in opcoes else opcoes[0]
    liga = st.pills("Liga", opcoes, default=padrao) or padrao
    st.session_state["liga_sel"] = liga
    series, g, cod, _ = ligas[f"{liga} ({mercado})"]
    r = RES[f"{liga} ({mercado})"]

    fl = fx_liga(cod)
    jp = fl[fl["data"].dt.normalize() == r["alvo"]] if not fl.empty else fl
    publicado = not jp.empty

    cards(card("Jogos", r["jogos"]), card("Datas", r["N"]),
          card("Último resultado", f"{r['ultimo']:%d/%m/%Y}"),
          card("Data analisada", f"{r['alvo']:%d/%m/%Y}" if publicado else "Próxima rodada"))

    if publicado:
        st.info(f"🎯 Próxima rodada: **{r['alvo']:%d/%m/%Y}** (ainda sem resultado)")
        st.dataframe(jp[["HomeTeam", "AwayTeam", "OH", "OD", "OA",
                         "Odd Casa UT", "Odd Vis UT", "OO", "OU"]],
                     hide_index=True, use_container_width=True)
    else:
        st.warning(f"🎯 Análise da **próxima rodada**, feita com os dados até "
                   f"{r['ultimo']:%d/%m/%Y}. Os jogos e as odds ainda não foram publicados; "
                   "eles aparecem sozinhos quando o site publicar.")

    rot = f"{r['alvo']:%d/%m/%Y}" if publicado else "a próxima rodada"
    if r["vizJ"] is None:
        st.warning("Histórico insuficiente (precisa de mais de 29 datas).")
    else:
        p = r["prev"]
        itens = [card(f"🎯 Previsão para {rot}", fmt_html(p), "prev",
                      f"--c:{COR.get(p, '#64748b')}")]
        pode, nao = acao(mercado, p)
        if pode:
            itens += [card("✅ Pode fazer", pode, "ok"), card("❌ Não pode fazer", nao, "no")]
        cards(*itens)
        if unanime(r):
            st.success(f"⭐ Unanimidade: os {K} vizinhos apontam {fmt(p)}")

        st.subheader(f"Os {K} dias mais parecidos com {rot} ({JANELA} datas anteriores)")
        mostrar_viz(r["vizJ"], K)

        with st.expander(f"Previsão usando todo o histórico: {fmt(r['prev_geral'])}"):
            mostrar_viz(r["viz"], K)

    st.subheader(f"Últimas {JANELA + 1} datas (inclui a analisada)")
    t = r["dia"].tail(JANELA + 1).iloc[::-1].round(3)
    t["Dominante"] = t["Dominante"].map(fmt)
    t.index = t.index.strftime("%d/%m/%Y"); t.index.name = "Data"
    st.dataframe(t, use_container_width=True, height=450)
    st.line_chart(r["acu"])

    # ---------- JOGOS DE CADA DATA ----------
    st.subheader("🔍 Jogos de cada data")
    hist = pd.concat([antigas(cod), atual(cod), fl], ignore_index=True)
    hist["dia"] = hist["data"].dt.normalize()
    datas = list(r["dia"].tail(JANELA + 1).index[::-1])
    top_d = set(pd.to_datetime(r["vizJ"]["Data"].head(K))) if r["vizJ"] is not None else set()

    def rotulo(d):
        if d == datas[0]:
            return f"{d:%d/%m/%Y}  🟢 próxima rodada" if publicado else "🟢 próxima rodada (não publicada)"
        return f"{d:%d/%m/%Y}  ⭐ parecido" if d in top_d else f"{d:%d/%m/%Y}"

    extras = {M_UT: ["Odd Casa UT", "Odd Vis UT", "UH", "UA"],
              M_JT: ["OH", "OD", "OA", "H", "D", "A"],
              M_OV: ["OO", "OU", "O", "U"]}[mercado]
    cols = ["data", "HomeTeam", "AwayTeam", "HTHG", "HTAG", "FTHG", "FTAG"] + extras

    todos = st.toggle(f"Mostrar jogos de todas as {JANELA + 1} datas")
    if todos:
        j = hist[hist["dia"].isin(datas)]
    else:
        escolha = st.selectbox("Data", datas, format_func=rotulo)
        j = hist[hist["dia"] == escolha]
    j = j[[c for c in cols if c in j.columns]].sort_values("data", ascending=False)
    j["data"] = j["data"].dt.strftime("%d/%m/%Y")
    st.caption(f"{len(j)} jogos")
    st.dataframe(j, hide_index=True, use_container_width=True)

# ---------- TODAS AS LIGAS ----------
with aba2:
    st.caption("Passe o mouse sobre as bolinhas para ver a posição, a data e o resultado de cada vizinho.")
    linhas, faixa = [], 0
    for cod, nome in CODIGOS.items():
        chaves = [(m, f"{nome} ({m})") for m in MERCADOS if f"{nome} ({m})" in RES]
        if not chaves:
            continue
        for m, chave in chaves:
            r = RES[chave]
            linhas.append((faixa, [celula_liga(cod), m, f"<b>{fmt_html(r['prev'])}</b>",
                                   fmt_html(r["prev_geral"]), viz_html(r, K),
                                   f"{r['ultimo']:%d/%m}", rot_alvo(cod, r)]))
        faixa = 1 - faixa
    tabela(["Liga", "Mercado", f"Previsão ({JANELA})", "Prev. histórico",
            f"Vizinhos ({K})", "Último", "Analisada"], linhas)

# ---------- PRÓXIMOS JOGOS ----------
with aba3:
    if fx.empty:
        st.info("Nenhum jogo futuro disponível no momento.")
    else:
        prevs = {c: {} for c in CODIGOS}
        for chave, (_, _, cod, m) in ligas.items():
            prevs[cod][m] = RES[chave]["prev"]
        t = fx.copy()
        t["Liga"] = t["Div"].map(CODIGOS)
        t = t[t["data"].dt.normalize() == pd.to_datetime(t["Div"].map(PROX))]
        for m in MERCADOS:
            t[f"Prev. {m}"] = t["Div"].map(lambda c: fmt(prevs.get(c, {}).get(m, "—")))
        t = t.rename(columns={"OO": "Odd Over 2,5", "OU": "Odd Under 2,5"})
        if t.empty:
            st.info("Nenhum jogo sem resultado publicado no momento.")
        else:
            t = t.sort_values("data")
            t["data"] = t["data"].dt.strftime("%d/%m/%Y")
            st.dataframe(t[["data", "Liga", "HomeTeam", "AwayTeam", "OH", "OD", "OA",
                            "Odd Casa UT", "Odd Vis UT", "Odd Over 2,5", "Odd Under 2,5"]
                           + [f"Prev. {m}" for m in MERCADOS]],
                         hide_index=True, use_container_width=True)

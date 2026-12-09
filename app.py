import math
import numpy as np, pandas as pd, streamlit as st

st.set_page_config(page_title="Teoria dos Retornos", layout="wide")
NL, NC, NH, JI, JV, JN = 16, 8, 4, 5, 10, 5

# ================= CONFIGURAÇÃO =================
TEMP_ANTIGAS = ["2122", "2223", "2324", "2425", "2526"]   # baixa 1 vez
TEMP_ATUAL = "2627"                                        # atualiza a cada 6h
CODIGOS = {
    "E0": "Inglaterra 1", "E1": "Inglaterra 2", "E2": "Inglaterra 3",
    "E3": "Inglaterra 4", "EC": "Inglaterra Conference",
    "SC0": "Escócia 1", "SC1": "Escócia 2", "SC2": "Escócia 3", "SC3": "Escócia 4",
    "D1": "Alemanha 1", "D2": "Alemanha 2", "I1": "Itália 1", "I2": "Itália 2",
    "SP1": "Espanha 1", "SP2": "Espanha 2", "F1": "França 1", "F2": "França 2",
    "N1": "Holanda", "B1": "Bélgica", "P1": "Portugal", "T1": "Turquia", "G1": "Grécia",
}
URL = "https://www.football-data.co.uk/mmz4281/{t}/{c}.csv"
URL_FIX = "https://www.football-data.co.uk/fixtures.csv"
MARGEM, FATOR_1T = 0.06, 0.45

# ================= ODD ESTIMADA "VENCE UM TEMPO" =================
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
    for n in nomes:
        if n in df.columns:
            return pd.to_numeric(df[n], errors="coerce")
    return pd.Series(np.nan, index=df.index)

def preparar(df):
    df = df.dropna(subset=["HomeTeam", "AwayTeam"]).copy()
    df["data"] = pd.to_datetime(df["Date"], dayfirst=True, errors="coerce")
    df["OH"], df["OD"], df["OA"] = (col(df, "B365H", "AvgH", "PSH"),
                                    col(df, "B365D", "AvgD", "PSD"),
                                    col(df, "B365A", "AvgA", "PSA"))
    oo, ou = col(df, "Avg>2.5", "B365>2.5", "P>2.5"), col(df, "Avg<2.5", "B365<2.5", "P<2.5")
    df = df.dropna(subset=["data", "OH", "OD", "OA"])
    od = [odds_um_tempo(*v) for v in zip(df.OH, df.OD, df.OA, oo[df.index], ou[df.index])]
    df["Odd Casa UT"] = [o[0] for o in od]; df["Odd Vis UT"] = [o[1] for o in od]
    if "FTR" in df.columns:
        for s, o in (("H", "OH"), ("D", "OD"), ("A", "OA")):
            df[s] = np.where(df["FTR"] == s, 100 * df[o] - 100, -100)
        h2, a2 = df.FTHG - df.HTHG, df.FTAG - df.HTAG
        cv = (df.HTHG > df.HTAG) | (h2 > a2); vv = (df.HTAG > df.HTHG) | (a2 > h2)
        ok = df[["HTHG", "HTAG", "FTHG", "FTAG"]].notna().all(axis=1)
        df["UH"] = np.where(ok, np.where(cv, 100 * df["Odd Casa UT"] - 100, -100), np.nan)
        df["UA"] = np.where(ok, np.where(vv, 100 * df["Odd Vis UT"] - 100, -100), np.nan)
    return df

# ================= DOWNLOAD (3 setores) =================
def baixar(url):
    try:
        d = pd.read_csv(url, encoding="latin-1")
        d.columns = [c.replace("\ufeff", "").strip() for c in d.columns]
        return d
    except Exception:
        return pd.DataFrame()

@st.cache_data(ttl=None, persist="disk", show_spinner=False)      # setor 1
def antigas(cod):
    dfs = [d for d in (baixar(URL.format(t=t, c=cod)) for t in TEMP_ANTIGAS) if not d.empty]
    return preparar(pd.concat(dfs, ignore_index=True)) if dfs else pd.DataFrame()

@st.cache_data(ttl=6 * 3600, show_spinner=False)                  # setor 2
def atual(cod):
    d = baixar(URL.format(t=TEMP_ATUAL, c=cod))
    return preparar(d.dropna(subset=["FTR"])) if "FTR" in d.columns else pd.DataFrame()

@st.cache_data(ttl=6 * 3600, show_spinner=False)                  # setor 3
def proximos():
    d = baixar(URL_FIX)
    return preparar(d[d["Div"].isin(CODIGOS)]) if "Div" in d.columns else pd.DataFrame()

# ---------- Funções do modelo (iguais às da planilha) ----------
def janela(x, n, f, p=None):
    out = np.full(len(x), np.nan)
    for i in range(n - 1, len(x)):
        v = x[i - n + 1:i + 1]
        if not np.isnan(v).any():
            out[i] = f(v, p[i - n + 1:i + 1]) if p is not None else f(v)
    return out

wma = lambda x, p, n: janela(x, n, lambda v, w: (v * w).sum() / w.sum(), p)
slope = lambda x, p, n: janela(x, n, lambda v, w: np.polyfit(w, v, 1)[0], p)

def modelo(g, series, K=3):
    d = g.groupby(g["data"].dt.normalize())[series].sum().sort_index()
    N = len(d); p = np.arange(1, N + 1, dtype=float)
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
    dia = d.copy()
    for s in series:
        dia[s + "acu"] = acus[s]
    dia["Dominante"] = dom
    res = {"N": N, "jogos": len(g), "acu": pd.DataFrame(acus, index=d.index),
           "ultimo": d.index[-1], "viz": None, "prev": "—", "dia": dia}
    if N - 1 <= ini:
        return res
    hist = Z.iloc[ini:N - 1]
    dist = (hist - Z.iloc[-1]).abs().sum(axis=1)
    viz = pd.DataFrame({"Data": hist.index.date, "Dist.": dist.values,
                        "Rank": dist.rank(method="min").astype(int).values,
                        "Resultado dia seguinte": dom.shift(-1).iloc[ini:N - 1].values})
    viz = viz.sort_values("Rank")
    top = [viz.loc[viz.Rank == k, "Resultado dia seguinte"].iloc[0]
           if (viz.Rank == k).any() else "—" for k in range(1, K + 1)]
    res.update(viz=viz, top=top,
               prev=pd.Series([t for t in top if t != "—"]).mode().iat[0]
               if any(t != "—" for t in top) else "—")
    return res

# ================= INTERFACE =================
st.title("📈 Teoria dos Retornos")
with st.sidebar:
    K = st.number_input("Vizinhos (K)", 1, 10, 3)
    if st.button("🔄 Atualizar temporada atual e próximos jogos"):
        atual.clear(); proximos.clear()

ligas = {}
with st.spinner("Carregando ligas (a 1ª vez demora alguns minutos)..."):
    for cod, nome in CODIGOS.items():
        h = pd.concat([antigas(cod), atual(cod)], ignore_index=True)
        if h.empty or "H" not in h.columns:
            continue
        ligas[f"{nome} (1X2)"] = (["H", "D", "A"], h[["data", "H", "D", "A"]].dropna(), cod)
        ut = h[["data", "UH", "UA"]].rename(columns={"UH": "H", "UA": "A"}).dropna()
        ligas[f"{nome} (um tempo)"] = (["H", "A"], ut, cod)

if not ligas:
    st.error("Não foi possível baixar os dados. Tente novamente mais tarde.")
    st.stop()

fx = proximos()
aba1, aba2, aba3 = st.tabs(["🔎 Liga", "🌍 Todas as ligas", "📅 Próximos jogos"])

with aba1:
    mercado = st.radio("Mercado", ["um tempo", "1X2"], horizontal=True)
    opcoes = sorted(l for l in ligas if f"({mercado})" in l)
    lg = st.selectbox("Liga", opcoes)
    series, g, cod = ligas[lg]
    r = modelo(g, series, K)

    c1, c2, c3 = st.columns(3)
    c1.metric("Jogos", r["jogos"]); c2.metric("Datas", r["N"])
    c3.metric("Último dia", r["ultimo"].strftime("%d/%m/%Y"))

    if r["viz"] is None:
        st.warning("Histórico insuficiente (precisa de mais de 28 datas).")
    else:
        nome = {"H": "CASA", "A": "VISITANTE", "D": "EMPATE"}
        p = r["prev"]
        st.success(f"### Previsão para o próximo dia: **{nome.get(p, p)}**")
        if mercado == "um tempo" and p in ("H", "A"):
            pode, nao = (("Back Casa vence um tempo", "Lay Casa vence um tempo") if p == "H"
                         else ("Lay Visit. vence um tempo", "Back Visit. vence um tempo"))
            a, b = st.columns(2)
            a.markdown(f"✅ **Pode fazer:** {pode}")
            b.markdown(f"❌ **Não pode fazer:** {nao}")

        st.subheader(f"Os {K} dias mais parecidos com hoje")
        v = r["viz"].head(K).copy()
        v["Resultado dia seguinte"] = v["Resultado dia seguinte"].map(nome)
        v["Data"] = pd.to_datetime(v["Data"]).dt.strftime("%d/%m/%Y")
        st.dataframe(v[["Rank", "Data", "Dist.", "Resultado dia seguinte"]].round(3),
                     hide_index=True, use_container_width=True)

    st.subheader("Últimas 100 datas")
    t = r["dia"].tail(100).iloc[::-1].round(0)
    t.index = t.index.strftime("%d/%m/%Y"); t.index.name = "Data"
    st.dataframe(t, use_container_width=True, height=450)
    st.line_chart(r["acu"])

with aba2:
    linhas = []
    for nome_lg, (series, g, _) in sorted(ligas.items()):
        r = modelo(g, series, K)
        linhas.append({"Liga": nome_lg, "Datas": r["N"],
                       "Último dia": r["ultimo"].strftime("%d/%m/%Y"),
                       **{f"{i+1}º": t for i, t in enumerate(r.get("top", ["—"] * K))},
                       "Previsão": r["prev"]})
    st.dataframe(pd.DataFrame(linhas), hide_index=True, use_container_width=True)

with aba3:
    if fx.empty:
        st.info("Nenhum jogo futuro disponível no momento.")
    else:
        prevs = {cod: {} for cod in CODIGOS}
        for nome_lg, (series, g, cod) in ligas.items():
            prevs[cod]["1X2" if "1X2" in nome_lg else "UT"] = modelo(g, series, K)["prev"]
        t = fx.copy()
        t["Liga"] = t["Div"].map(CODIGOS)
        t["Prev. 1X2"] = t["Div"].map(lambda c: prevs[c].get("1X2", "—"))
        t["Prev. um tempo"] = t["Div"].map(lambda c: prevs[c].get("UT", "—"))
        st.dataframe(t[["data", "Liga", "HomeTeam", "AwayTeam", "OH", "OD", "OA",
                        "Odd Casa UT", "Odd Vis UT", "Prev. 1X2", "Prev. um tempo"]]
                     .sort_values("data"), hide_index=True, use_container_width=True)

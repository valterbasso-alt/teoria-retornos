import math
import numpy as np, pandas as pd, streamlit as st

st.set_page_config(page_title="Teoria dos Retornos", layout="wide")
NL, NC, NH, JI, JV, JN = 16, 8, 4, 5, 10, 5
JANELA = 101   # datas anteriores usadas na busca (101 + atual = 102)

# ================= CONFIGURAÇÃO =================
TEMP_ANTIGAS = ["2122", "2223", "2324", "2425", "2526"]
TEMP_ATUAL = "2627"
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

M_UT, M_JT, M_OV = "Ganha um dos tempos", "Jogo todo", "Over 2,5"
MERCADOS = [M_UT, M_JT, M_OV]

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

# CORRIGIDO: usa a 1ª odd disponível e completa as vazias com as outras casas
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
def antigas(cod, versao=3):   # CORRIGIDO: versao=3 força recálculo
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

# ================= INTERFACE =================
NOME = {"H": "CASA", "A": "VISITANTE", "D": "EMPATE", "O": "OVER", "U": "UNDER"}

def mostrar_viz(v, K):
    v = v.head(K).copy()
    v["Data"] = pd.to_datetime(v["Data"]).dt.strftime("%d/%m/%Y")
    v["Dominante do dia"] = v["Dominante do dia"].map(NOME)
    st.dataframe(v[["Rank", "Data", "Dist.", "Dominante do dia"]].round(3),
                 hide_index=True, use_container_width=True)

st.title("📈 Teoria dos Retornos")
with st.sidebar:
    K = st.number_input("Vizinhos (K)", 1, 10, 3)
    if st.button("🔄 Atualizar temporada atual e próximos jogos"):
        atual.clear(); proximos.clear()

fx = proximos()

# CORRIGIDO: próxima data = 1ª data do fixtures a partir de HOJE
# e depois do último resultado da liga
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

ligas = {}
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

if not ligas:
    st.error("Não foi possível baixar os dados. Tente novamente mais tarde.")
    st.stop()

aba1, aba2, aba3 = st.tabs(["🔎 Liga", "🌍 Todas as ligas", "📅 Próximos jogos"])

with aba1:
    mercado = st.segmented_control("Mercado", MERCADOS, default=M_UT) or M_UT
    opcoes = sorted(l.rsplit(" (", 1)[0] for l, v in ligas.items() if v[3] == mercado)
    if not opcoes:
        st.warning("Nenhuma liga disponível para este mercado.")
        st.stop()
    padrao = st.session_state.get("liga_sel")
    padrao = padrao if padrao in opcoes else opcoes[0]
    liga = st.pills("Liga", opcoes, default=padrao) or padrao
    st.session_state["liga_sel"] = liga
    lg = f"{liga} ({mercado})"
    series, g, cod, _ = ligas[lg]
    r = modelo(g, series, K, prox_data(cod))

    fl = fx_liga(cod)
    jp = fl[fl["data"].dt.normalize() == r["alvo"]] if not fl.empty else fl
    publicado = not jp.empty

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Jogos", r["jogos"]); c2.metric("Datas", r["N"])
    c3.metric("Último resultado", r["ultimo"].strftime("%d/%m/%Y"))
    c4.metric("Data analisada", r["alvo"].strftime("%d/%m/%Y") if publicado else "Próxima rodada")

    if publicado:
        st.info(f"🎯 Próxima rodada: **{r['alvo']:%d/%m/%Y}** (ainda sem resultado)")
        st.dataframe(jp[["HomeTeam", "AwayTeam", "OH", "OD", "OA",
                         "Odd Casa UT", "Odd Vis UT", "OO", "OU"]],
                     hide_index=True, use_container_width=True)
    else:
        st.warning(f"🎯 Análise da **próxima rodada**, feita com os dados até "
                   f"{r['ultimo']:%d/%m/%Y}. Os jogos e as odds ainda não foram publicados; "
                   "eles aparecem sozinhos quando o site publicar.")

    rot_alvo = f"{r['alvo']:%d/%m/%Y}" if publicado else "a próxima rodada"
    if r["vizJ"] is None:
        st.warning("Histórico insuficiente (precisa de mais de 29 datas).")
    else:
        p = r["prev"]
        st.success(f"### Previsão para {rot_alvo}: **{NOME.get(p, p)}**")
        if mercado == M_UT and p in ("H", "A"):
            pode, nao = (("Back Casa ganha um dos tempos", "Lay Casa ganha um dos tempos") if p == "H"
                         else ("Lay Visit. ganha um dos tempos", "Back Visit. ganha um dos tempos"))
            a, b = st.columns(2)
            a.markdown(f"✅ **Pode fazer:** {pode}")
            b.markdown(f"❌ **Não pode fazer:** {nao}")
        elif mercado == M_OV and p in ("O", "U"):
            pode, nao = (("Back Over 2,5", "Back Under 2,5") if p == "O"
                         else ("Back Under 2,5", "Back Over 2,5"))
            a, b = st.columns(2)
            a.markdown(f"✅ **Pode fazer:** {pode}")
            b.markdown(f"❌ **Não pode fazer:** {nao}")

        st.subheader(f"Os {K} dias mais parecidos com {rot_alvo} ({JANELA} datas anteriores)")
        mostrar_viz(r["vizJ"], K)

        with st.expander(f"Referência: histórico completo → {NOME.get(r['prev_geral'], r['prev_geral'])}"):
            mostrar_viz(r["viz"], K)

    st.subheader(f"Últimas {JANELA + 1} datas (inclui a analisada)")
    t = r["dia"].tail(JANELA + 1).iloc[::-1].round(3)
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

with aba2:
    linhas = []
    for nome_lg, (series, g, cod, _) in sorted(ligas.items()):
        pd_ = prox_data(cod)
        r = modelo(g, series, K, pd_)
        linhas.append({"Liga": nome_lg, "Último resultado": r["ultimo"].strftime("%d/%m/%Y"),
                       "Data analisada": r["alvo"].strftime("%d/%m/%Y") if pd_ is not None
                       and pd_ > r["ultimo"] else "Próxima rodada",
                       **{f"{i+1}º": t for i, t in enumerate(r["top"])},
                       f"Previsão ({JANELA})": r["prev"], "Prev. histórico": r["prev_geral"]})
    st.dataframe(pd.DataFrame(linhas), hide_index=True, use_container_width=True)

with aba3:
    if fx.empty:
        st.info("Nenhum jogo futuro disponível no momento.")
    else:
        prevs = {c: {} for c in CODIGOS}
        for nome_lg, (series, g, cod, m) in ligas.items():
            prevs[cod][m] = modelo(g, series, K, prox_data(cod))["prev"]
        t = fx.copy()
        t["Liga"] = t["Div"].map(CODIGOS)
        mapa = {c: prox_data(c) for c in t["Div"].unique()}
        alvo = pd.to_datetime(t["Div"].map(mapa))
        t = t[t["data"].dt.normalize() == alvo]   # só a próxima data sem resultado de cada liga
        for m in MERCADOS:
            t[f"Prev. {m}"] = t["Div"].map(lambda c: prevs.get(c, {}).get(m, "—"))
        t = t.rename(columns={"OO": "Odd Over 2,5", "OU": "Odd Under 2,5"})
        if t.empty:
            st.info("Nenhum jogo sem resultado publicado no momento.")
        else:
            st.dataframe(t[["data", "Liga", "HomeTeam", "AwayTeam", "OH", "OD", "OA",
                            "Odd Casa UT", "Odd Vis UT", "Odd Over 2,5", "Odd Under 2,5"]
                           + [f"Prev. {m}" for m in MERCADOS]]
                         .sort_values("data"), hide_index=True, use_container_width=True)
            
with st.sidebar.expander("🧪 Fixtures bruto"):
    st.cache_data.clear()
    raw = baixar(URL_FIX)
    st.write("Linhas:", len(raw))
    st.write("Colunas:", list(raw.columns)[:12])
    if "Div" in raw.columns:
        st.write("Ligas:", sorted(raw["Div"].astype(str).str.strip().unique()))
        st.dataframe(raw[raw["Div"].astype(str).str.strip() == "SP2"].head(10),
                     hide_index=True)
    st.write("URL:", URL_FIX)
    st.write("SP2 em CODIGOS?", "SP2" in CODIGOS)
    datas = pd.to_datetime(raw["Date"], dayfirst=True, errors="coerce")
    st.write("Datas lidas:", datas.dt.strftime("%d/%m/%Y").unique().tolist())
    st.write("Hoje (app):", pd.Timestamp.today().strftime("%d/%m/%Y"))


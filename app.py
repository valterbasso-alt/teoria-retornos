import glob, os
import numpy as np, pandas as pd, streamlit as st

st.set_page_config(page_title="Teoria dos Retornos", layout="wide")
NL, NC, NH, JI, JV, JN = 16, 8, 4, 5, 10, 5

# ---------- Leitura ----------
def ler(fonte, nome):
    if nome.lower().endswith(".csv"):
        return pd.read_csv(fonte, encoding="utf-8-sig")
    return pd.read_excel(fonte)

def preparar(df, nome):
    """Retorna lista de (liga, modo, DataFrame com data + retornos por série)."""
    c = {x.lower(): x for x in df.columns}
    base = os.path.splitext(os.path.basename(nome))[0]
    if "odd_casa_vence_um_tempo" in c:  # modo "vence um tempo"
        out = pd.DataFrame({"data": pd.to_datetime(df[c["data"]], dayfirst=True)})
        out["H"] = np.where(df[c["real_casa_venceu_um_tempo"]] == 1,
                            100 * df[c["odd_casa_vence_um_tempo"]] - 100, -100)
        out["A"] = np.where(df[c["real_visit_venceu_um_tempo"]] == 1,
                            100 * df[c["odd_visit_vence_um_tempo"]] - 100, -100)
        return [(f"{base} (um tempo)", ["H", "A"], out)]
    # modo 1X2 (football-data)
    out = pd.DataFrame({"data": pd.to_datetime(df[c["date"]], dayfirst=True)})
    for s, o in (("H", "b365h"), ("D", "b365d"), ("A", "b365a")):
        out[s] = np.where(df[c["ftr"]] == s, 100 * df[c[o]] - 100, -100)
    out["liga"] = df[c["div"]] if "div" in c else base
    return [(f"{lg} (1X2)", ["H", "D", "A"], g.drop(columns="liga"))
            for lg, g in out.groupby("liga")]

# ---------- Funções do modelo ----------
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
            acu = d[s].cumsum().to_numpy(float); acu[0] = np.nan   # U2 vazio
            acus[s] = acu
            hull = wma(2 * wma(acu, p, NC) - wma(acu, p, NL), p, NH)
            prev = np.r_[np.nan, hull[:-1]]
            feats[s + "hull"] = hull
            feats[s + "dist"] = acu / hull
            feats[s + "r"] = (hull - prev) / np.abs(prev)
            feats[s + "inc"] = slope(hull, p, JI)
            feats[s + "dp"] = janela(acu, JV, np.std)
            feats[s + "amp"] = janela(acu, JV, lambda v: v.max() / v.min())
    ini = NL + NH + JI + JN - 3                       # linha 29 da planilha
    norm = {}
    for k, x in feats.items():
        x = np.where(np.isfinite(x), x, np.nan)
        n_ = janela(x, JN, lambda v: (v[-1] - v.min()) / (v.max() - v.min())
                    if v.max() > v.min() else 0.0)
        n_[ini:] = np.nan_to_num(n_[ini:], nan=0.0)   # IFERROR -> 0
        norm[k] = n_
    Z = pd.DataFrame(norm, index=d.index)
    dom = d[series].idxmax(axis=1)                    # empate: ordem H, D, A
    res = {"N": N, "jogos": len(g), "acu": pd.DataFrame(acus, index=d.index),
           "ultimo": d.index[-1], "viz": None, "prev": "—"}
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

# ---------- Interface ----------
st.title("📈 Teoria dos Retornos")
with st.sidebar:
    ups = st.file_uploader("Arquivos das ligas (CSV/XLSX)", type=["csv", "xlsx", "xls"],
                           accept_multiple_files=True)
    K = st.number_input("Vizinhos (K)", 1, 10, 3)

ligas = {}
fontes = [(f, f) for f in glob.glob("dados/*") if f.lower().endswith((".csv", ".xlsx", ".xls"))]
fontes += [(u, u.name) for u in (ups or [])]
for fonte, nome in fontes:
    try:
        for lg, series, g in preparar(ler(fonte, nome), nome):
            ligas[lg] = (series, g.dropna())
    except Exception as e:
        st.sidebar.error(f"{nome}: {e}")

if not ligas:
    st.info("Envie os arquivos na barra lateral ou coloque-os na pasta `dados/`.")
    st.stop()

aba1, aba2 = st.tabs(["🔎 Liga", "🌍 Todas as ligas"])

with aba1:
    lg = st.selectbox("Liga", sorted(ligas))
    series, g = ligas[lg]
    r = modelo(g, series, K)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Jogos (M)", r["jogos"]); c2.metric("Datas (N)", r["N"])
    c3.metric("Último dia", r["ultimo"].strftime("%d/%m/%Y")); c4.metric("Previsão", r["prev"])
    if r["viz"] is None:
        st.warning("Histórico insuficiente (precisa de mais de 28 datas).")
    else:
        st.write("**Top vizinhos:** " + " · ".join(f"{i+1}º → {t}" for i, t in enumerate(r["top"])))
        st.dataframe(r["viz"].head(10), hide_index=True, use_container_width=True)
    st.line_chart(r["acu"])

with aba2:
    linhas = []
    for nome_lg, (series, g) in sorted(ligas.items()):
        r = modelo(g, series, K)
        linhas.append({"Liga": nome_lg, "Datas": r["N"],
                       "Último dia": r["ultimo"].strftime("%d/%m/%Y"),
                       **{f"{i+1}º": t for i, t in enumerate(r.get("top", ["—"] * K))},
                       "Previsão": r["prev"]})
    st.dataframe(pd.DataFrame(linhas), hide_index=True, use_container_width=True)

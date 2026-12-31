import numpy as np, pandas as pd, streamlit as st

N, COM = 10, 0.95  # jogos em casa; comissão de 5%


def _stats(h):
    h = h.dropna(subset=["FTHG", "FTAG", "OH"]).sort_values("data").copy()
    h["CG"] = h["FTHG"] * h["OH"]
    g = h.groupby("HomeTeam")["CG"]
    # shift(1): só jogos anteriores
    h["CG médio"] = g.transform(lambda s: s.shift(1).rolling(N).mean())
    h["CV"] = g.transform(lambda s: s.shift(1).rolling(N).std(ddof=0)) / h["CG médio"]
    return h


def render(carregar, codigos, fx, hoje):
    st.subheader("⚽ Over 2,5: custo do gol")
    c1, c2, c3 = st.columns(3)
    odd_max = c1.number_input("Odd casa máxima", 1.10, 3.00, 1.80, 0.05, key="ov_odd")
    cg_min = c2.number_input("CG médio mínimo", 0.0, 10.0, 3.5, 0.1, key="ov_cg")
    cv_max = c3.number_input("CV máximo", 0.0, 3.0, 0.7, 0.05, key="ov_cv")

    def filtro(d):
        return d[(d["OH"] <= odd_max) & (d["CG médio"] >= cg_min) & (d["CV"] <= cv_max)]

    prox, hist = [], []
    for cod, liga in codigos.items():
        h = carregar(cod)
        if h.empty or "FTHG" not in h.columns:
            continue
        hist.append(filtro(_stats(h)).assign(Liga=liga))

        if fx.empty:
            continue
        p = fx[(fx["Div"] == cod) & (fx["data"].dt.normalize() >= hoje)]
        for r in p.itertuples():
            s = h[(h["HomeTeam"] == r.HomeTeam) & (h["data"] < r.data)]
            s = s.dropna(subset=["FTHG", "OH"]).sort_values("data").tail(N)
            cg = s["FTHG"] * s["OH"]
            if len(cg) < N or cg.mean() == 0:
                continue
            prox.append({"data": r.data, "Liga": liga, "HomeTeam": r.HomeTeam,
                         "AwayTeam": r.AwayTeam, "OH": r.OH, "OO": r.OO,
                         "CG médio": cg.mean(), "CV": cg.std(ddof=0) / cg.mean()})

    nomes = {"data": "Data", "HomeTeam": "Mandante", "AwayTeam": "Visitante",
             "OH": "Odd Casa", "OO": "Odd Over 2,5"}

    def mostrar(d, cols):
        t = d[cols].copy()
        t["data"] = t["data"].dt.strftime("%d/%m/%Y")
        st.dataframe(t.rename(columns=nomes).round(2), hide_index=True,
                     use_container_width=True)

    base = ["data", "Liga", "HomeTeam", "AwayTeam", "OH", "OO", "CG médio", "CV"]
    st.markdown("#### 🎯 Próximos jogos")
    p = filtro(pd.DataFrame(prox)) if prox else pd.DataFrame()
    if p.empty:
        st.info("Nenhum jogo se encaixa.")
    else:
        mostrar(p.sort_values("data"), base)

    st.markdown("#### 📊 Histórico")
    b = pd.concat(hist) if hist else pd.DataFrame()
    b = b.dropna(subset=["OO"]) if not b.empty else b
    if b.empty:
        st.info("Sem jogos para esses filtros.")
        return
    green = b["FTHG"] + b["FTAG"] >= 3
    b["Resultado"] = np.where(green, "GREEN", "RED")
    b["Lucro (u)"] = np.where(green, (b["OO"] - 1) * COM, -1.0)

    k = st.columns(4)
    k[0].metric("Jogos", len(b))
    k[1].metric("Acerto", f"{100 * green.mean():.1f}%")
    k[2].metric("Lucro (u)", f"{b['Lucro (u)'].sum():+.2f}")
    k[3].metric("ROI", f"{100 * b['Lucro (u)'].mean():+.1f}%")

    r = b.groupby("Liga")["Lucro (u)"].agg(["size", "sum", "mean"])
    r.columns = ["Jogos", "Lucro (u)", "ROI %"]
    r["ROI %"] *= 100
    st.dataframe(r.sort_values("ROI %", ascending=False).round(2), use_container_width=True)
    mostrar(b.sort_values("data", ascending=False).head(100),
            base + ["FTHG", "FTAG", "Resultado", "Lucro (u)"])


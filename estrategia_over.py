import numpy as np, pandas as pd, streamlit as st
from estrategia_times import CSS, VERDE, VERM, cor, odd, esc, _sec

N, COM = 10, 0.95  # jogos em casa; comissão de 5%


def _stats(h):
    h = h.dropna(subset=["FTHG", "FTAG", "OH"]).sort_values("data").copy()
    h["CG"] = h["FTHG"] * h["OH"]
    g = h.groupby("HomeTeam")["CG"]
    # shift(1): só jogos anteriores
    h["CGm"] = g.transform(lambda s: s.shift(1).rolling(N).mean())
    h["CV"] = g.transform(lambda s: s.shift(1).rolling(N).std(ddof=0)) / h["CGm"]
    return h


def _kpis(itens):
    st.markdown('<div class="et-kpis">' + "".join(
        f'<div class="et-kpi" style="--c:{c}"><span>{n}</span><b>{v}</b></div>'
        for n, v, c in itens) + '</div>', unsafe_allow_html=True)


def _cards(df, historico=False):
    blocos = []
    for liga, g in df.groupby("Liga", sort=False):
        linhas = []
        for _, r in g.iterrows():
            if historico:
                c = "g" if r["Green"] else "r"
                tag, sub = "GREEN" if r["Green"] else "RED", f'{r["data"]:%Y}'
                fim = (f'<div class="et-lu" style="color:{cor(r["Lucro"])}">'
                       f'{r["Lucro"]:+.2f}</div>')
            else:
                c, tag, sub = "g", r["tag"], esc(r["hora"])
                fim = f'<div class="et-lu et-hide"><small>CV</small>{r["CV"]:.2f}</div>'
            linhas.append(
                f'<div class="et-row {c}">'
                f'<div class="et-dt"><b>{r["data"]:%d/%m}</b><br>{sub}</div>'
                f'<div class="et-tm"><span class="fav">{esc(r["HomeTeam"])}</span><br>'
                f'{esc(r["AwayTeam"])}</div>'
                f'<div class="et-od et-hide"><small>Odd casa</small><b>{odd(r["OH"])}</b></div>'
                f'<div class="et-od"><small>Over 2,5</small><b class="ut">{odd(r["OO"])}</b></div>'
                f'<div class="et-tag {c}">{tag}</div>{fim}</div>')
        blocos.append(f'<div class="et-card"><div class="et-ch">{esc(liga)}'
                      f'<small>{len(g)} jogos</small></div>{"".join(linhas)}</div>')
    st.markdown("".join(blocos), unsafe_allow_html=True)


def render(carregar, codigos, fx, hoje, teoria=None):
    st.markdown(CSS, unsafe_allow_html=True)
    st.markdown('<div class="et-hero"><h2>⚽ Over 2,5: custo do gol</h2></div>',
                unsafe_allow_html=True)
    c1, c2, c3 = st.columns(3)
    odd_max = c1.slider("Odd casa máxima", 1.10, 3.00, 1.80, 0.05, key="ov_odd")
    cg_min = c2.slider("CG médio mínimo", 0.0, 10.0, 3.5, 0.1, key="ov_cg")
    cv_max = c3.slider("CV máximo", 0.0, 3.0, 0.7, 0.05, key="ov_cv")
    ligas = st.multiselect("Ligas", list(codigos), format_func=codigos.get,
                           placeholder="Todas as ligas", key="ov_ligas")

    def filtro(d):
        return d[(d["OH"] <= odd_max) & (d["CGm"] >= cg_min) & (d["CV"] <= cv_max)]

    prox, hist = [], []
    for cod in ligas or list(codigos):
        try:
            h = carregar(cod)
        except Exception as e:
            st.error(f"{cod}: {e}")
            continue
        if h.empty or "FTHG" not in h.columns:
            continue
        hist.append(filtro(_stats(h)).assign(Liga=codigos[cod]))
        if fx.empty:
            continue
        for r in fx[(fx["Div"] == cod) & (fx["data"].dt.normalize() >= hoje)].itertuples():
            s = h[(h["HomeTeam"] == r.HomeTeam) & (h["data"] < r.data)]
            s = s.dropna(subset=["FTHG", "OH"]).sort_values("data").tail(N)
            cg = s["FTHG"] * s["OH"]
            if len(cg) < N or cg.mean() == 0:
                continue
            hora = getattr(r, "Time", "")
            prox.append({"data": r.data, "hora": "" if pd.isna(hora) else hora,
                         "Liga": codigos[cod], "HomeTeam": r.HomeTeam,
                         "AwayTeam": r.AwayTeam, "OH": r.OH, "OO": r.OO,
                         "CGm": cg.mean(), "CV": cg.std(ddof=0) / cg.mean()})

    _sec("🎯 Jogos que se encaixam", "#ec4899")
    p = filtro(pd.DataFrame(prox)) if prox else pd.DataFrame()
    aprov = {codigos[c]: t for c, t in (teoria or {}).items()}
    if not p.empty:
        p = p[p["Liga"].isin(aprov)]
    if p.empty:
        st.info("Nenhum jogo passou nos filtros e na Teoria.")
    else:
        _cards(p.assign(tag=p["Liga"].map(aprov)).sort_values("data"))

    if not hist or not st.toggle("Mostrar resumo e histórico", key="ov_mais"):
        return
    b = pd.concat(hist).dropna(subset=["OO"])
    if b.empty:
        st.info("Sem jogos para esses filtros.")
        return
    b["Green"] = b["FTHG"] + b["FTAG"] >= 3
    b["Lucro"] = np.where(b["Green"], (b["OO"] - 1) * COM, -1.0)
    lu, roi = b["Lucro"].sum(), 100 * b["Lucro"].mean()

    _sec("📊 Resumo histórico", "#60a5fa")
    _kpis([("Jogos", len(b), "#60a5fa"),
           ("Acerto", f'{100 * b["Green"].mean():.1f}%', VERDE),
           ("Lucro (u)", f"{lu:+.2f}", VERDE if lu >= 0 else VERM),
           ("ROI", f"{roi:+.1f}%", VERDE if roi >= 0 else VERM)])

    _sec("🏆 Por liga", "#fbbf24")
    t = b.groupby("Liga")["Lucro"].agg(["size", "sum", "mean"])
    t.columns = ["Jogos", "Lucro (u)", "ROI %"]
    t["ROI %"] *= 100
    st.dataframe(t.sort_values("ROI %", ascending=False).round(2), use_container_width=True)

    _sec("📜 Últimos 60 jogos", "#22c55e")
    _cards(b.sort_values("data", ascending=False).head(60), historico=True)

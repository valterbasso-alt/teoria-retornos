import numpy as np, pandas as pd, streamlit as st


def _apostas(df, odd_max, so_casa):
    """Uma linha por jogo: aposta no favorito para ganhar um dos tempos."""
    need = {"OH", "OA", "UH", "UA", "Odd Casa UT", "Odd Vis UT"}
    if df.empty or not need.issubset(df.columns):
        return pd.DataFrame()
    d = df.dropna(subset=["UH", "UA"]).copy()
    casa = d["OH"] <= d["OA"]
    d["Favorito"] = np.where(casa, d["HomeTeam"], d["AwayTeam"])
    d["Lado"] = np.where(casa, "Casa", "Visit.")
    d["Odd fav."] = np.where(casa, d["OH"], d["OA"])
    d["Odd 1º/2º"] = np.where(casa, d["Odd Casa UT"], d["Odd Vis UT"])
    d["Lucro"] = np.where(casa, d["UH"], d["UA"])
    d = d[d["Odd fav."] <= odd_max]
    if so_casa:
        d = d[d["Lado"] == "Casa"]
    return d


def _resumo(d):
    n = len(d)
    if not n:
        return dict(Jogos=0, Acertos=0, **{"Acerto %": np.nan, "Lucro": 0.0, "ROI %": np.nan})
    ac = int((d["Lucro"] > 0).sum())
    lu = float(d["Lucro"].sum())
    return {"Jogos": n, "Acertos": ac, "Acerto %": 100 * ac / n,
            "Lucro": lu, "ROI %": 100 * lu / (100 * n)}


def render(carregar, codigos):
    st.caption("Aposta no **favorito** (menor odd 1X2) para **ganhar o 1º ou o 2º tempo**. "
               "Stake 100 por jogo. Odds 1º/2º estimadas pelo modelo de Poisson.")

    c1, c2, c3 = st.columns([2, 2, 1])
    with c1:
        odd_max = st.slider("Odd máxima do favorito", 1.10, 3.00, 1.80, 0.05, key="ef_odd")
    with c2:
        ligas_sel = st.multiselect("Ligas", list(codigos), format_func=codigos.get,
                                   placeholder="Todas as ligas", key="ef_ligas")
    with c3:
        so_casa = st.toggle("Só favorito em casa", key="ef_casa")

    cods = ligas_sel or list(codigos)
    partes, linhas = [], []
    for cod in cods:
        try:
            d = _apostas(carregar(cod), odd_max, so_casa)
        except Exception:
            continue
        if d.empty:
            continue
        d = d.assign(Liga=codigos[cod])
        partes.append(d)
        linhas.append({"Liga": codigos[cod], **_resumo(d)})

    if not partes:
        st.info("Sem jogos para esses filtros.")
        return

    tudo = pd.concat(partes, ignore_index=True)
    g = _resumo(tudo)
    cor = "#16a34a" if g["Lucro"] >= 0 else "#dc2626"
    k = st.columns(4)
    k[0].metric("Jogos", g["Jogos"])
    k[1].metric("Acerto", f"{g['Acerto %']:.1f}%")
    k[2].metric("Lucro", f"{g['Lucro']:+,.0f}".replace(",", "."))
    k[3].metric("ROI", f"{g['ROI %']:+.1f}%")

    st.subheader("Por liga")
    tb = pd.DataFrame(linhas).sort_values("ROI %", ascending=False).round(1)
    pinta = lambda v: (f"color:{'#16a34a' if v >= 0 else '#dc2626'}" if pd.notna(v) else "")
    st.dataframe(tb.style.map(pinta, subset=["Lucro", "ROI %"]).format(precision=1),
                 hide_index=True, use_container_width=True)

    st.subheader("Jogos")
    j = tudo.sort_values("data", ascending=False)
    j["Data"] = j["data"].dt.strftime("%d/%m/%Y")
    j["Resultado"] = np.where(j["Lucro"] > 0, "GREEN", "RED")
    cols = ["Data", "Liga", "HomeTeam", "AwayTeam", "Favorito", "Lado",
            "Odd fav.", "Odd 1º/2º", "Resultado", "Lucro"]
    j = j[cols].rename(columns={"HomeTeam": "Mandante", "AwayTeam": "Visitante"})
    cr = {"GREEN": "background-color:#bbf7d0;color:#14532d;font-weight:600",
          "RED": "background-color:#fecaca;color:#7f1d1d;font-weight:600"}
    st.dataframe(j.style.map(lambda x: cr.get(x, ""), subset=["Resultado"])
                 .format({"Odd fav.": "{:.2f}", "Odd 1º/2º": "{:.2f}", "Lucro": "{:+.0f}"}),
                 hide_index=True, use_container_width=True, height=400)


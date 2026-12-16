import numpy as np, pandas as pd, streamlit as st

DESCONTO, F1, F2, STAKE = 0.95, 0.62, 0.68, 100
LADOS = {"Casa": ("OH", "HomeTeam"), "Visit.": ("OA", "AwayTeam")}


def calcular(df):
    """Odd por fatores fixos + green 'ganha um dos tempos' + lucro com 5%."""
    need = ["OH", "OD", "OA", "HTHG", "HTAG", "FTHG", "FTAG"]
    if df.empty or not set(need).issubset(df.columns):
        return pd.DataFrame()
    d = df.dropna(subset=need).copy()
    inv = 1 / d[["OH", "OD", "OA"]]
    juice = inv.sum(axis=1)
    h2, a2 = d.FTHG - d.HTHG, d.FTAG - d.HTAG
    green = {"Casa": (d.HTHG > d.HTAG) | (h2 > a2),
             "Visit.": (d.HTAG > d.HTHG) | (a2 > h2)}
    for lado, (oc, _) in LADOS.items():
        real = inv[oc] / juice
        p1, p2 = real * F1, real * F2
        d[f"Odd {lado}"] = 1 / (p1 + p2 - p1 * p2)
        d[f"Green {lado}"] = green[lado]
        d[f"Lucro {lado}"] = np.where(green[lado],
                                      STAKE * (d[f"Odd {lado}"] * DESCONTO - 1), -STAKE)
    return d


def relatorio(d, liga, min_jogos):
    partes = []
    for lado, (_, tc) in LADOS.items():
        g = d.groupby(tc).agg(Jogos=(f"Lucro {lado}", "size"),
                              Greens=(f"Green {lado}", "sum"),
                              Lucro=(f"Lucro {lado}", "sum"),
                              **{"Odd média": (f"Odd {lado}", "mean")}).reset_index()
        partes.append(g.rename(columns={tc: "Time"}).assign(Lado=lado, Liga=liga))
    r = pd.concat(partes, ignore_index=True)
    r["Acerto %"] = 100 * r.Greens / r.Jogos
    r["ROI %"] = 100 * r.Lucro / (STAKE * r.Jogos)
    r["Status"] = np.select([r.Jogos < min_jogos, r.Lucro > 0],
                            ["⚠️ Amostra insuficiente", "✔️ Lucrativo"], "❌ Não lucrativo")
    return r


def render(carregar, codigos):
    st.caption(f"Estratégia **Ganha um dos tempos** por time · odd = fatores {F1}/{F2} · "
               f"desconto de {100 - DESCONTO * 100:.0f}% · stake {STAKE}.")
    c1, c2, c3, c4 = st.columns([3, 1, 1, 1])
    with c1:
        sel = st.multiselect("Ligas", list(codigos), format_func=codigos.get,
                             placeholder="Todas as ligas", key="es_ligas")
    with c2:
        lado = st.selectbox("Lado", ["Ambos", "Casa", "Visit."], key="es_lado")
    with c3:
        min_j = st.number_input("Mín. jogos", 1, 100, 10, key="es_min")
    with c4:
        so_lucro = st.toggle("Só lucrativos", key="es_lucro")

    tabs, jogos = [], {}
    for cod in sel or list(codigos):
        try:
            d = calcular(carregar(cod))
        except Exception:
            continue
        if not d.empty:
            jogos[cod] = d
            tabs.append(relatorio(d, codigos[cod], min_j))
    if not tabs:
        st.info("Sem dados para esses filtros.")
        return

    r = pd.concat(tabs, ignore_index=True)
    if lado != "Ambos":
        r = r[r.Lado == lado]
    if so_lucro:
        r = r[r.Status == "✔️ Lucrativo"]
    r = r.sort_values("Lucro", ascending=False)

    k = st.columns(4)
    k[0].metric("Times/lados", len(r))
    k[1].metric("Lucrativos", int((r.Status == "✔️ Lucrativo").sum()))
    k[2].metric("Lucro total", f"{r.Lucro.sum():+,.0f}".replace(",", "."))
    k[3].metric("ROI geral", f"{100 * r.Lucro.sum() / (STAKE * r.Jogos.sum()):+.1f}%"
                if r.Jogos.sum() else "—")

    cols = ["Liga", "Time", "Lado", "Jogos", "Greens", "Acerto %",
            "Odd média", "Lucro", "ROI %", "Status"]
    pinta = lambda v: f"color:{'#16a34a' if v >= 0 else '#dc2626'}" if pd.notna(v) else ""
    st.dataframe(r[cols].style.map(pinta, subset=["Lucro", "ROI %"])
                 .format({"Acerto %": "{:.1f}", "Odd média": "{:.2f}",
                          "Lucro": "{:+.0f}", "ROI %": "{:+.1f}"}),
                 hide_index=True, use_container_width=True, height=420)

    # detalhe jogo a jogo de um time
    if not r.empty:
        op = (r.Liga + " · " + r.Time + " · " + r.Lado).tolist()
        esc = st.selectbox("Ver jogos de", op, key="es_det")
        lg, tm, ld = esc.split(" · ")
        cod = next(c for c, n in codigos.items() if n == lg)
        oc, tc = LADOS[ld]
        j = jogos[cod][jogos[cod][tc] == tm].sort_values("data", ascending=False)
        j = j.assign(Data=j.data.dt.strftime("%d/%m/%Y"),
                     Resultado=np.where(j[f"Green {ld}"], "GREEN", "RED"),
                     HT=j.HTHG.astype(int).astype(str) + "x" + j.HTAG.astype(int).astype(str),
                     FT=j.FTHG.astype(int).astype(str) + "x" + j.FTAG.astype(int).astype(str))
        j = j[["Data", "HomeTeam", "AwayTeam", "HT", "FT", oc, f"Odd {ld}",
               "Resultado", f"Lucro {ld}"]].rename(columns={
            "HomeTeam": "Mandante", "AwayTeam": "Visitante", oc: "Odd 1X2",
            f"Odd {ld}": "Odd 1º/2º", f"Lucro {ld}": "Lucro"})
        cr = {"GREEN": "background-color:#bbf7d0;color:#14532d;font-weight:600",
              "RED": "background-color:#fecaca;color:#7f1d1d;font-weight:600"}
        st.dataframe(j.style.map(lambda x: cr.get(x, ""), subset=["Resultado"])
                     .format({"Odd 1X2": "{:.2f}", "Odd 1º/2º": "{:.2f}", "Lucro": "{:+.0f}"}),
                     hide_index=True, use_container_width=True, height=350)
        def render_proximos(df_proximos, odd_max=2.0):
    """Lista os próximos jogos em que o favorito tem odd <= odd_max."""
    st.subheader("🎯 Próximos jogos que se encaixam")
    st.caption(f"Critério: odd do favorito ≤ {odd_max:.2f}")

    if df_proximos is None or len(df_proximos) == 0:
        st.info("Nenhum próximo jogo no banco de dados.")
        return

    # Usa a ordem das colunas da tabela "Próximos jogos":
    # Data, Liga, Mandante, Visitante, Odd Casa, Odd Empate, Odd Fora
    d = df_proximos.iloc[:, :7].copy()
    d.columns = ["Data", "Liga", "Mandante", "Visitante", "OddCasa", "OddEmpate", "OddFora"]
    for c in ["OddCasa", "OddEmpate", "OddFora"]:
        d[c] = pd.to_numeric(d[c].astype(str).str.replace(",", "."), errors="coerce")

    casa_fav = d["OddCasa"] <= d["OddFora"]
    d["Favorito"] = d["Mandante"].where(casa_fav, d["Visitante"])
    d["Odd favorito"] = d["OddCasa"].where(casa_fav, d["OddFora"])
    d["Joga em"] = casa_fav.map({True: "Casa", False: "Fora"})

    sel = d[d["Odd favorito"] <= odd_max]
    if sel.empty:
        st.info("Nenhum jogo se encaixa no critério.")
        return

    st.dataframe(
        sel[["Data", "Liga", "Mandante", "Visitante", "Favorito", "Joga em", "Odd favorito"]]
        .sort_values("Data"),
        hide_index=True, use_container_width=True,
    )


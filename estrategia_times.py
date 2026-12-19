from datetime import timedelta
import numpy as np, pandas as pd, streamlit as st

DESC, MIN_J, D_FAV, D_ZEB = 0.95, 10, 0.15, 0.10
DIAS_RODADA = 3
LADO = {"Casa":   ("HomeTeam", "OH", "OA", "HTHG", "HTAG", "FTHG", "FTAG", "Odd Casa UT"),
        "Visit.": ("AwayTeam", "OA", "OH", "HTAG", "HTHG", "FTAG", "FTHG", "Odd Vis UT")}
FMT = {"Odd fav.": "{:.2f}", "Odd zebra": "{:.2f}", "Odd 1º/2º": "{:.2f}", "Acerto %": "{:.1f}",
       "Lucro (u)": "{:+.2f}", "ROI %": "{:+.1f}", "% gols 1º T": "{:.1f}"}
COLS = {"Teoria": st.column_config.TextColumn("Teoria", width="large"),
        "Motivo": st.column_config.TextColumn("Motivo", width="medium")}


def _teoria(teoria, cod, d):
    """Teoria vale para todos os jogos da rodada da liga (data analisada até +DIAS_RODADA)."""
    for (c, dt), v in teoria.items():
        if c == cod and dt <= d <= dt + timedelta(days=DIAS_RODADA):
            return v
    return "—"


def _jogos(h, lado):
    """Aposta no time do lado informado para ganhar o 1º ou o 2º tempo (green × 0,95)."""
    t, of, oz, gh, zh, gf, zf, ou = LADO[lado]
    d = h.dropna(subset=[gh, zh, gf, zf, ou])
    green = (d[gh] > d[zh]) | ((d[gf] - d[gh]) > (d[zf] - d[zh]))
    return pd.DataFrame({"data": d["data"], "Mandante": d["HomeTeam"], "Visitante": d["AwayTeam"],
                         "Favorito": d[t], "Lado": lado, "Odd fav.": d[of], "Odd zebra": d[oz],
                         "Odd 1º/2º": d[ou], "Green": green,
                         "Lucro": np.where(green, d[ou] * DESC - 1, -1.0)})


def _resumo(d):
    n = len(d)
    if not n:
        return {"Jogos": 0, "Acerto %": np.nan, "Lucro (u)": 0.0, "ROI %": np.nan}
    lu = float(d["Lucro"].sum())
    return {"Jogos": n, "Acerto %": 100 * d["Green"].mean(), "Lucro (u)": lu, "ROI %": 100 * lu / n}


def filtro2(h, time, lado, odd_fav, odd_zeb):
    """Mesma liga, mesmo mando e só jogos do próprio favorito dentro das faixas de odd."""
    d = _jogos(h[h[LADO[lado][0]] == time], lado)
    d = d[d["Odd fav."].between(odd_fav - D_FAV, odd_fav + D_FAV)
          & d["Odd zebra"].between(odd_zeb * (1 - D_ZEB), odd_zeb * (1 + D_ZEB))]
    r = _resumo(d)
    r["Status"] = ("⚠️ Amostra insuficiente" if r["Jogos"] < MIN_J
                   else "✔️ Lucrativo" if r["Lucro (u)"] > 0 else "❌ Não lucrativo")
    return {"Jogos na faixa": r.pop("Jogos"), **r}


def render(carregar, codigos, fx, hoje, odds_fn, teoria=None, aprov_um_tempo=None):
    teoria = teoria or {}
    aprov_um_tempo = aprov_um_tempo or {}
    st.caption("Aposta no **favorito** (menor odd 1X2) para **ganhar o 1º ou o 2º tempo**. "
               "Odds pelo Poisson calibrado por liga · green = odd × 0,95 − 1 · red = −1.")
    c1, c2, c3, c4, c5 = st.columns([2, 3, 2, 2, 2])
    odd_max = c1.slider("Odd máxima do favorito", 1.10, 2.15, 2.00, 0.05, key="ef_odd")
    ligas_sel = c2.multiselect("Ligas", list(codigos), format_func=codigos.get,
                               placeholder="Todas as ligas", key="ef_ligas")
    com_aviso = c3.toggle("Incluir ⚠️ amostra insuficiente", key="ef_amostra")
    so_teoria = c4.toggle("Só aprovados pela Teoria", key="ef_teoria")
    ver_desc = c5.toggle("Mostrar descartados", key="ef_desc")

    prox, hist_ap, por_liga = [], [], []
    for cod in ligas_sel or list(codigos):
        try:
            h = carregar(cod)
            f1 = ((h["HTHG"].sum() + h["HTAG"].sum()) / max(h["FTHG"].sum() + h["FTAG"].sum(), 1)
                  if "HTHG" in h.columns else 0)
        except Exception as e:
            st.error(f"{cod}: {e}")
            continue
        if h.empty:
            continue
        casa = h["OH"] <= h["OA"]
        ap = pd.concat([_jogos(h[casa], "Casa"), _jogos(h[~casa], "Visit.")])
        ap = ap[ap["Odd fav."] <= odd_max].assign(Liga=codigos[cod])
        if not ap.empty:
            hist_ap.append(ap)
            por_liga.append({"Liga": codigos[cod], "% gols 1º T": 100 * f1, **_resumo(ap)})

        if fx.empty:
            continue
        for r in fx[(fx["Div"] == cod) & (fx["data"].dt.normalize() >= hoje)].itertuples():
            lado = "Casa" if r.OH <= r.OA else "Visit."
            of, oz = (r.OH, r.OA) if lado == "Casa" else (r.OA, r.OH)
            time = r.HomeTeam if lado == "Casa" else r.AwayTeam
            uc, uv = odds_fn(r.OH, r.OD, r.OA, r.OO, r.OU, f1=f1)
            prox.append({"_d": r.data, "_odd": of > odd_max,
                         "Data": f"{r.data:%d/%m/%Y}", "Liga": codigos[cod],
                         "Mandante": r.HomeTeam, "Visitante": r.AwayTeam, "Favorito": time,
                         "Lado": lado, "Odd fav.": of, "Odd zebra": oz,
                         "Odd 1º/2º": uc if lado == "Casa" else uv,
                         **filtro2(h, time, lado, of, oz),                     # filtro 2
                         "Teoria": _teoria(teoria, cod, r.data.date())})       # filtro 3

    # ---------- VISÍVEL ----------
    st.subheader("🎯 Próximos jogos que se encaixam")
    pj = pd.DataFrame(prox)
    if pj.empty:
        st.info("Nenhum próximo jogo encontrado.")
    else:
        ok = ["✔️ Lucrativo"] + (["⚠️ Amostra insuficiente"] if com_aviso else [])
        pj["Motivo"] = np.select(
            [pj["_odd"], ~pj["Status"].isin(ok), so_teoria & (pj["Teoria"] == "—")],
            ["Odd fav. acima do máximo", "Status: " + pj["Status"], "Sem aprovação da Teoria"],
            default="")
        pj = pj.sort_values("_d").drop(columns=["_d", "_odd"])
        aprov, desc = pj[pj["Motivo"] == ""].drop(columns="Motivo"), pj[pj["Motivo"] != ""]
        st.caption(f"{len(pj)} jogos analisados · {len(aprov)} aprovados · {len(desc)} descartados")
        if aprov.empty:
            st.info("Nenhum próximo jogo passou nos filtros.")
        else:
            st.dataframe(aprov.style.format(FMT, na_rep="—"), hide_index=True,
                         use_container_width=True, column_config=COLS)
        if ver_desc and not desc.empty:
            st.subheader("🚫 Descartados")
            st.dataframe(desc.style.format(FMT, na_rep="—"), hide_index=True,
                         use_container_width=True, column_config=COLS)

      # ---------- ESCONDIDO ----------
    if not hist_ap or not st.toggle("Mostrar resumo e histórico", key="ef_mais"):
        return

    h = pd.concat(hist_ap)
    st.write("Aprovadas:", aprov_um_tempo)
    st.write("Ligas no histórico:", h["Liga"].unique().tolist())
    st.write("Lados no histórico:", h["Lado"].unique().tolist())

    # Filtro: só ligas aprovadas pela Teoria no 1º/2º e no lado previsto (Casa/Visitante)
    if aprov_um_tempo:
        ok = h.apply(lambda r: r["Liga"] in aprov_um_tempo
                     and aprov_um_tempo[r["Liga"]].startswith(str(r["Lado"])), axis=1)
        h = h[ok]
    if h.empty:
        st.info("Nenhum jogo histórico nas ligas aprovadas pela Teoria (1º/2º).")
        return

    g = _resumo(h)
    k = st.columns(4)
    k[0].metric("Jogos", g["Jogos"]); k[1].metric("Acerto", f"{g['Acerto %']:.1f}%")
    k[2].metric("Lucro (u)", f"{g['Lucro (u)']:+.2f}"); k[3].metric("ROI", f"{g['ROI %']:+.1f}%")

    st.subheader("Por liga")
    tb = pd.DataFrame([{"Liga": l, **_resumo(x)} for l, x in h.groupby("Liga")])
    tb = tb.sort_values("ROI %", ascending=False)
    st.dataframe(tb.style.format(FMT, na_rep="—"), hide_index=True, use_container_width=True)

    st.subheader("Jogos")
    j = h.sort_values("data", ascending=False)
    j["Data"] = j["data"].dt.strftime("%d/%m/%Y")
    j["Resultado"] = np.where(j["Green"], "GREEN", "RED")
    j = j[["Data", "Liga", "Mandante", "Visitante", "Favorito", "Lado",
           "Odd fav.", "Odd 1º/2º", "Resultado", "Lucro"]].reset_index(drop=True)
    cr = {"GREEN": "background-color:#bbf7d0;color:#14532d;font-weight:600",
          "RED": "background-color:#fecaca;color:#7f1d1d;font-weight:600"}
    st.dataframe(j.style.map(lambda x: cr.get(x, ""), subset=["Resultado"])
                 .format({"Odd fav.": "{:.2f}", "Odd 1º/2º": "{:.2f}", "Lucro": "{:+.2f}"}),
                 hide_index=True, use_container_width=True, height=400)

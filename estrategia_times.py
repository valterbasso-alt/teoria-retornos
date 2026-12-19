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

# ---------- SÓ VISUAL ----------
CSS = """
<style>
div[data-testid="stMetric"]{background:#0f172a;border:1px solid #1e293b;border-radius:12px;
  padding:12px 16px;}
div[data-testid="stMetricLabel"] p{font-size:.85rem;color:#94a3b8;}
div[data-testid="stMetricValue"]{font-size:1.6rem;font-weight:700;}
div[data-testid="stDataFrame"]{border:1px solid #1e293b;border-radius:10px;overflow:hidden;}
h3{margin-top:1.2rem !important;}
</style>
"""


def _teoria(teoria, cod, d):
    """Teoria vale para todos os jogos da rodada da liga (data analisada até +DIAS_RODADA).
    Mostra só os itens do mercado 1º/2º (sem FT)."""
    for (c, dt), v in teoria.items():
        if c == cod and dt <= d <= dt + timedelta(days=DIAS_RODADA):
            itens = v if isinstance(v, (list, tuple)) else str(v).split(" · ")
            itens = [str(i) for i in itens if "1º/2º" in str(i)]
            if itens:
                return " · ".join(itens)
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
    st.markdown(CSS, unsafe_allow_html=True)
    with st.expander("ℹ️ Legenda"):
        st.caption("Aposta no **favorito** (menor odd 1X2) para **ganhar o 1º ou o 2º tempo**. "
                   "Odds pelo Poisson calibrado por liga · green = odd × 0,95 − 1 · red = −1.")
    with st.container(border=True):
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
    VERDE = "background-color:#bbf7d0;color:#14532d;font-weight:600"

    def _estilo(df):
        df = df.reset_index(drop=True)
        ok = df["Teoria"].astype(str).str.contains("✅").tolist()
        return (df.style.apply(lambda l: [VERDE if ok[l.name] else ""] * len(l), axis=1)
                .format(FMT, na_rep="—"))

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
        m1, m2, m3 = st.columns(3)
        m1.metric("📋 Analisados", len(pj))
        m2.metric("✅ Aprovados", len(aprov))
        m3.metric("🚫 Descartados", len(desc))
        st.caption("🟩 Linha verde = unânime e bate com o histórico (✅)")
        if aprov.empty:
            st.info("Nenhum próximo jogo passou nos filtros.")
        else:
            st.dataframe(_estilo(aprov), hide_index=True,
                         use_container_width=True, column_config=COLS)
        if ver_desc and not desc.empty:
            st.subheader("🚫 Descartados")
            st.dataframe(_estilo(desc), hide_index=True,
                         use_container_width=True, column_config=COLS)

    # ---------- ESCONDIDO ----------
    st.divider()
    if not hist_ap or not st.toggle("Mostrar resumo e histórico", key="ef_mais"):
        return

    h = pd.concat(hist_ap)

    # Filtro: só ligas aprovadas pela Teoria no 1º/2º e no lado previsto (Casa/Visit.)
    NOME_COD = {
        "Inglaterra - Premier League": "E0", "Inglaterra - Championship": "E1",
        "Inglaterra - League One": "E2", "Inglaterra - League Two": "E3",
        "Inglaterra - National League": "EC", "Escócia - Premiership": "SC0",
        "Escócia - Championship": "SC1", "Escócia - League One": "SC2",
        "Escócia - League Two": "SC3", "Alemanha - Bundesliga": "D1",
        "Alemanha - 2. Bundesliga": "D2", "Itália - Serie A": "I1",
        "Itália - Serie B": "I2", "Espanha - La Liga": "SP1",
        "Espanha - La Liga 2": "SP2", "França - Ligue 1": "F1",
        "França - Ligue 2": "F2", "Holanda - Eredivisie": "N1",
        "Bélgica - Pro League": "B1", "Portugal - Liga Portugal": "P1",
        "Turquia - Süper Lig": "T1", "Grécia - Super League": "G1",
    }
    if aprov_um_tempo:
        def _ok(r):
            cod = NOME_COD.get(r["Liga"])
            return cod in aprov_um_tempo and str(r["Lado"]) in aprov_um_tempo[cod]
        h = h[h.apply(_ok, axis=1)]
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

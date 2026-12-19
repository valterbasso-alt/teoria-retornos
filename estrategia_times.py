from datetime import timedelta
from html import escape as _esc

import numpy as np, pandas as pd, streamlit as st


DESC, MIN_J, D_FAV, D_ZEB = 0.95, 10, 0.15, 0.10
DIAS_RODADA = 3
LADO = {"Casa":   ("HomeTeam", "OH", "OA", "HTHG", "HTAG", "FTHG", "FTAG", "Odd Casa UT"),
        "Visit.": ("AwayTeam", "OA", "OH", "HTAG", "HTHG", "FTAG", "FTHG", "Odd Vis UT")}
FMT = {"Odd fav.": "{:.2f}", "Odd zebra": "{:.2f}", "Odd 1º/2º": "{:.2f}", "Acerto %": "{:.1f}",
       "Lucro (u)": "{:+.2f}", "ROI %": "{:+.1f}", "% gols 1º T": "{:.1f}"}

CSS = """<style>
[data-baseweb="tab-highlight"]{background:#7c5cff!important}
.stSlider [role="slider"]{background:#7c5cff!important;border-color:#7c5cff!important;box-shadow:0 0 0 4px rgba(124,92,255,.2)!important}
.stSlider [data-testid="stThumbValue"]{color:#a78bfa!important;font-weight:700}
div[data-testid="stVerticalBlockBorderWrapper"]:has(.pj-flt){background:var(--surface);border-radius:16px!important;border-color:var(--border)!important;padding:4px 6px}
.pj-flt{font-size:11px;letter-spacing:.1em;text-transform:uppercase;color:var(--muted);font-weight:700;margin-bottom:-6px}
.pj-tt{font-size:22px;font-weight:800;color:var(--text);margin:6px 0 2px}
.pj-sub{font-size:13px;color:var(--muted);margin-bottom:10px}
.pj-kpis{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:14px 0 18px}
.pj-kpi{background:var(--surface);border:1px solid var(--border);border-radius:14px;padding:14px 18px}
.pj-kpi span{display:block;font-size:11px;letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}
.pj-kpi b{display:block;font-size:28px;font-weight:800;margin-top:4px;color:var(--text)}
.pj-g{background:var(--surface);border:1px solid var(--border);border-radius:14px;margin-bottom:14px;overflow:hidden}
.pj-gh{display:flex;justify-content:space-between;padding:12px 16px;font-weight:700;font-size:14px;color:var(--text);border-bottom:1px solid var(--border)}
.pj-gh small{color:var(--muted);font-weight:500}
.pj-r{display:grid;grid-template-columns:64px 1fr 80px 80px 80px 70px 160px;align-items:center;gap:8px;padding:10px 16px;border-left:4px solid transparent;border-bottom:1px solid var(--border)}
.pj-r:last-child{border-bottom:none}
.pj-r:hover{background:var(--hover)}
.pj-r.ok{border-left-color:#22c55e}
.pj-r.dc{opacity:.65}
.pj-dt{font-size:12px;color:var(--muted);line-height:1.35}
.pj-tm{font-size:14px;line-height:1.6;color:var(--text)}
.pj-tm .f{font-weight:700}
.pj-pl{text-align:center}
.pj-pl small{display:block;font-size:10px;color:var(--muted);text-transform:uppercase;margin-bottom:2px}
.pj-pl b{display:inline-block;background:var(--head);border:1px solid var(--border);border-radius:8px;padding:3px 10px;font-size:13px;color:var(--text)}
.pj-st{justify-self:end;font-size:11px;font-weight:700;border-radius:999px;padding:4px 10px;text-align:center}
.pj-st.ok{background:rgba(34,197,94,.15);color:#22c55e}
.pj-st.ap{background:rgba(124,92,255,.15);color:#a78bfa}
.pj-st.dc{background:rgba(239,68,68,.12);color:#f87171}
@media(max-width:800px){.pj-r{grid-template-columns:52px 1fr 64px 110px}.pj-x{display:none}}
</style>"""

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

EXPLICA = """
**Como funciona**

- Apostamos no **favorito** do jogo (o time com a menor odd).
- O mercado é **ganhar o 1º OU o 2º tempo**: basta vencer um dos dois tempos.
- As odds são calculadas pelo **modelo de Poisson**, ajustado para cada liga.

**Como o jogo é aprovado**

1. A odd do favorito tem que estar **abaixo do máximo** escolhido.
2. No histórico, o time precisa ter sido **lucrativo** em jogos parecidos (mesmo mando e odds na mesma faixa).
3. *(Opcional)* A **Teoria dos Retornos** precisa aprovar a liga.

**Conta do lucro:** green = odd × 0,95 − 1 · red = −1
"""


def _teoria(teoria, cod, d):
    for (c, dt), v in teoria.items():
        if c == cod and dt <= d <= dt + timedelta(days=DIAS_RODADA):
            itens = v if isinstance(v, (list, tuple)) else str(v).split(" · ")
            itens = [str(i) for i in itens if "1º/2º" in str(i)]
            if itens:
                return " · ".join(itens)
    return "—"


def _jogos(h, lado):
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
    d = _jogos(h[h[LADO[lado][0]] == time], lado)
    d = d[d["Odd fav."].between(odd_fav - D_FAV, odd_fav + D_FAV)
          & d["Odd zebra"].between(odd_zeb * (1 - D_ZEB), odd_zeb * (1 + D_ZEB))]
    r = _resumo(d)
    r["Status"] = ("⚠️ Amostra insuficiente" if r["Jogos"] < MIN_J
                   else "✔️ Lucrativo" if r["Lucro (u)"] > 0 else "❌ Não lucrativo")
    return {"Jogos na faixa": r.pop("Jogos"), **r}


def _o(v):
    try:
        return "—" if pd.isna(v) else f"{float(v):.2f}"
    except Exception:
        return str(v)


def _cartoes(df):
    blocos = []
    for liga, gl in df.groupby("Liga", sort=False):
        linhas = []
        for _, r in gl.iterrows():
            motivo = str(r.get("Motivo", ""))
            bate = "✅" in str(r.get("Teoria", ""))
            m, v = _esc(str(r["Mandante"])), _esc(str(r["Visitante"]))
            if r["Lado"] == "Casa":
                m = f'<span class="f">{m}</span>'
            else:
                v = f'<span class="f">{v}</span>'
            if motivo:
                cl, selo = "dc", f'<div class="pj-st dc">{_esc(motivo)}</div>'
            elif bate:
                cl, selo = "ok", '<div class="pj-st ok">✅ Bate histórico</div>'
            else:
                cl, selo = "", '<div class="pj-st ap">Aprovado</div>'
            dt = str(r["Data"])
            linhas.append(
                f'<div class="pj-r {cl}">'
                f'<div class="pj-dt">{dt[:5]}<br>{dt[6:]}</div>'
                f'<div class="pj-tm">{m}<br>{v}</div>'
                f'<div class="pj-pl pj-x"><small>Odd fav.</small><b>{_o(r["Odd fav."])}</b></div>'
                f'<div class="pj-pl pj-x"><small>Zebra</small><b>{_o(r["Odd zebra"])}</b></div>'
                f'<div class="pj-pl"><small>1º/2º</small><b>{_o(r["Odd 1º/2º"])}</b></div>'
                f'<div class="pj-pl pj-x"><small>Faixa</small><b>{r.get("Jogos na faixa", "—")}</b></div>'
                f'{selo}</div>')
        blocos.append(f'<div class="pj-g"><div class="pj-gh">{_esc(str(liga))}'
                      f'<small>{len(gl)} jogos</small></div>{"".join(linhas)}</div>')
    st.markdown("".join(blocos), unsafe_allow_html=True)


def render(carregar, codigos, fx, hoje, odds_fn, teoria=None, aprov_um_tempo=None):
    teoria = teoria or {}
    aprov_um_tempo = aprov_um_tempo or {}
    st.markdown(CSS, unsafe_allow_html=True)

    # ---------- TÍTULO + BOTÃO DE EXPLICAÇÃO ----------
    a, b = st.columns([3, 1], vertical_alignment="center")
    a.markdown('<div class="pj-tt">🎯 Favorito ganha um dos tempos</div>'
               '<div class="pj-sub">Próximos jogos que passam nos filtros da estratégia</div>',
               unsafe_allow_html=True)
    with b:
        caixa = st.popover("ℹ️ Entenda a estratégia", use_container_width=True) \
            if hasattr(st, "popover") else st.expander("ℹ️ Entenda a estratégia")
        with caixa:
            st.markdown(EXPLICA)

    # ---------- PAINEL DE FILTROS ----------
    with st.container(border=True):
        st.markdown('<div class="pj-flt">Filtros</div>', unsafe_allow_html=True)
        c1, c2 = st.columns([1, 1.3])
        odd_max = c1.slider("Odd máxima do favorito", 1.10, 2.15, 2.00, 0.05, key="ef_odd")
        ligas_sel = c2.multiselect("Ligas", list(codigos), format_func=codigos.get,
                                   placeholder="Todas as ligas", key="ef_ligas")
        t1, t2, _ = st.columns([1, 1, 1])
        com_aviso = t1.toggle("Incluir amostra pequena", key="ef_amostra")
        so_teoria = t2.toggle("Só aprovados pela Teoria", key="ef_teoria")

    prox, hist_ap = [], []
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
                         **filtro2(h, time, lado, of, oz),
                         "Teoria": _teoria(teoria, cod, r.data.date())})

    # ---------- PRÓXIMOS JOGOS ----------
    pj = pd.DataFrame(prox)
    if pj.empty:
        st.info("Nenhum próximo jogo encontrado.")
    else:
        ok = ["✔️ Lucrativo"] + (["⚠️ Amostra insuficiente"] if com_aviso else [])
        pj["Motivo"] = np.select(
            [pj["_odd"], ~pj["Status"].isin(ok), so_teoria & (pj["Teoria"] == "—")],
            ["Odd acima do máximo", pj["Status"].astype(str), "Sem aprovação da Teoria"],
            default="")
        pj = pj.sort_values("_d").drop(columns=["_d", "_odd"])
        aprov, desc = pj[pj["Motivo"] == ""], pj[pj["Motivo"] != ""]

        st.markdown(
            '<div class="pj-kpis">'
            f'<div class="pj-kpi"><span>Analisados</span><b>{len(pj)}</b></div>'
            f'<div class="pj-kpi"><span>Aprovados</span><b style="color:#22c55e">{len(aprov)}</b></div>'
            f'<div class="pj-kpi"><span>Descartados</span><b>{len(desc)}</b></div>'
            '</div>', unsafe_allow_html=True)

        ver = st.radio("Mostrar", [f"Aprovados {len(aprov)}", f"Descartados {len(desc)}",
                                   f"Todos {len(pj)}"],
                       horizontal=True, label_visibility="collapsed", key="pj_ver")
        alvo = aprov if ver.startswith("Aprov") else desc if ver.startswith("Desc") else pj
        if alvo.empty:
            st.info("Nenhum jogo nesta lista.")
        else:
            _cartoes(alvo)

    # ---------- HISTÓRICO (escondido) ----------
    if not hist_ap or not st.toggle("Mostrar resumo e histórico", key="ef_mais"):
        return
    h = pd.concat(hist_ap)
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

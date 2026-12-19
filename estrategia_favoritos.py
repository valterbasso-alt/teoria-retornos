import html
import numpy as np, pandas as pd, streamlit as st

CSS = """<style>
.ef-kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:8px 0 20px}
.ef-kpi{background:var(--surface);border:1px solid var(--border);border-radius:14px;padding:16px 18px}
.ef-kpi span{display:block;font-size:11px;letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}
.ef-kpi b{display:block;font-size:28px;font-weight:800;margin-top:4px}
.ef-grupo{background:var(--surface);border:1px solid var(--border);border-radius:14px;margin-bottom:16px;overflow:hidden}
.ef-gh{display:flex;justify-content:space-between;padding:12px 16px;font-weight:700;font-size:14px;border-bottom:1px solid var(--border);color:var(--text)}
.ef-gh small{color:var(--muted);font-weight:500}
.ef-row{display:grid;grid-template-columns:64px 1fr 90px 90px 90px 60px;align-items:center;gap:8px;padding:10px 16px;border-left:4px solid transparent;border-bottom:1px solid var(--border)}
.ef-row:last-child{border-bottom:none}
.ef-row:hover{background:var(--hover)}
.ef-row.g{border-left-color:#22c55e}.ef-row.r{border-left-color:#ef4444}
.ef-dt{font-size:12px;color:var(--muted);line-height:1.3}
.ef-tm{font-size:14px;line-height:1.6;color:var(--text)}
.ef-tm .fav{font-weight:700}
.ef-pl{text-align:center}
.ef-pl small{display:block;font-size:10px;color:var(--muted);text-transform:uppercase;margin-bottom:2px}
.ef-pl b{display:inline-block;background:var(--head);border:1px solid var(--border);border-radius:8px;padding:3px 10px;font-size:13px;color:var(--text)}
.ef-st{justify-self:center;font-size:11px;font-weight:700;border-radius:999px;padding:3px 10px}
.ef-st.g{background:rgba(34,197,94,.15);color:#22c55e}.ef-st.r{background:rgba(239,68,68,.15);color:#ef4444}
.ef-lu{text-align:right;font-weight:700;font-size:14px}
.ef-lg{display:grid;grid-template-columns:1fr 70px 80px 80px;gap:8px;padding:10px 16px;border-bottom:1px solid var(--border);font-size:14px;color:var(--text)}
.ef-lg:last-child{border-bottom:none}
.ef-lg.h{font-size:11px;color:var(--muted);text-transform:uppercase;letter-spacing:.06em}
.ef-lg div+div{text-align:right}
@media(max-width:700px){.ef-kpis{grid-template-columns:1fr 1fr}
.ef-row{grid-template-columns:56px 1fr 70px 50px}.ef-hide{display:none}}
</style>"""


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


def _odd(v):
    return "—" if pd.isna(v) else f"{v:.2f}"


def _cor(v):
    return "#22c55e" if v >= 0 else "#ef4444"


def _linha(r):
    ok = r["Lucro"] > 0
    c = "g" if ok else "r"
    h = html.escape(str(r["HomeTeam"]))
    a = html.escape(str(r["AwayTeam"]))
    if r["Lado"] == "Casa":
        h = f'<span class="fav">{h}</span>'
    else:
        a = f'<span class="fav">{a}</span>'
    return (f'<div class="ef-row {c}">'
            f'<div class="ef-dt">{r["data"]:%d/%m}<br>{r["data"]:%Y}</div>'
            f'<div class="ef-tm">{h}<br>{a}</div>'
            f'<div class="ef-pl ef-hide"><small>Odd fav.</small><b>{_odd(r["Odd fav."])}</b></div>'
            f'<div class="ef-pl ef-hide"><small>1º/2º</small><b>{_odd(r["Odd 1º/2º"])}</b></div>'
            f'<div class="ef-st {c}">{"GREEN" if ok else "RED"}</div>'
            f'<div class="ef-lu" style="color:{_cor(r["Lucro"])}">{r["Lucro"]:+.0f}</div>'
            f'</div>')


def render(carregar, codigos):
    st.markdown(CSS, unsafe_allow_html=True)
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

    # ---- cartões do topo ----
    st.markdown(
        '<div class="ef-kpis">'
        f'<div class="ef-kpi"><span>Jogos</span><b>{g["Jogos"]}</b></div>'
        f'<div class="ef-kpi"><span>Acerto</span><b>{g["Acerto %"]:.1f}%</b></div>'
        f'<div class="ef-kpi"><span>Lucro</span><b style="color:{_cor(g["Lucro"])}">'
        f'{g["Lucro"]:+,.0f}</b></div>'.replace(",", ".") +
        f'<div class="ef-kpi"><span>ROI</span><b style="color:{_cor(g["ROI %"])}">'
        f'{g["ROI %"]:+.1f}%</b></div>'
        '</div>', unsafe_allow_html=True)

    # ---- ranking por liga ----
    with st.expander("📊 Desempenho por liga", expanded=False):
        tb = pd.DataFrame(linhas).sort_values("ROI %", ascending=False)
        rows = ['<div class="ef-lg h"><div>Liga</div><div>Jogos</div>'
                '<div>Acerto</div><div>ROI</div></div>']
        for _, r in tb.iterrows():
            roi = r["ROI %"]
            rows.append(f'<div class="ef-lg"><div>{html.escape(r["Liga"])}</div>'
                        f'<div>{int(r["Jogos"])}</div><div>{r["Acerto %"]:.1f}%</div>'
                        f'<div style="color:{_cor(roi)};font-weight:700">{roi:+.1f}%</div></div>')
        st.markdown(f'<div class="ef-grupo">{"".join(rows)}</div>', unsafe_allow_html=True)

    # ---- filtro e quantidade ----
    n_g = int((tudo["Lucro"] > 0).sum())
    n_r = len(tudo) - n_g
    f1, f2 = st.columns([3, 1])
    with f1:
        filtro = st.radio("Mostrar", [f"Todos {len(tudo)}", f"Green {n_g}", f"Red {n_r}"],
                          horizontal=True, label_visibility="collapsed", key="ef_filtro")
    with f2:
        qtd = st.selectbox("Quantidade", [30, 60, 100, 300], key="ef_qtd",
                           label_visibility="collapsed",
                           format_func=lambda x: f"Mostrar {x} jogos")

    j = tudo.sort_values("data", ascending=False)
    if filtro.startswith("Green"):
        j = j[j["Lucro"] > 0]
    elif filtro.startswith("Red"):
        j = j[j["Lucro"] <= 0]
    j = j.head(qtd)

    # ---- jogos agrupados por liga ----
    blocos = []
    for liga, gl in j.groupby("Liga", sort=False):
        corpo = "".join(_linha(r) for _, r in gl.iterrows())
        blocos.append(f'<div class="ef-grupo"><div class="ef-gh">{html.escape(liga)}'
                      f'<small>{len(gl)} jogos</small></div>{corpo}</div>')
    st.markdown("".join(blocos), unsafe_allow_html=True)

# ESTRATEGIA_TIMES v2
import html
import numpy as np, pandas as pd, streamlit as st

CSS = """<style>
.et-hero{background:linear-gradient(135deg,#4f46e5,#7c3aed 60%,#db2777);border-radius:18px;
 padding:22px 26px;margin:6px 0 18px;color:#fff;box-shadow:0 8px 30px rgba(124,58,237,.35)}
.et-hero h2{margin:0;font-size:24px;font-weight:800;color:#fff}
.et-hero p{margin:6px 0 0;opacity:.9;font-size:14px}
.et-kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-bottom:22px}
.et-kpi{background:#14142e;border:1px solid #26264d;border-top:4px solid var(--c);border-radius:14px;padding:16px 18px}
.et-kpi span{font-size:11px;letter-spacing:.1em;text-transform:uppercase;color:#8b8bb0}
.et-kpi b{display:block;font-size:30px;font-weight:800;color:var(--c);margin-top:4px}
.et-sec{display:flex;align-items:center;gap:10px;margin:26px 0 12px;font-size:18px;font-weight:800;color:#e8e8f5}
.et-sec i{width:6px;height:22px;border-radius:4px;background:var(--c);display:inline-block}
.et-card{background:#14142e;border:1px solid #26264d;border-radius:16px;overflow:hidden;margin-bottom:16px}
.et-ch{display:flex;justify-content:space-between;align-items:center;padding:12px 18px;
 background:linear-gradient(90deg,rgba(99,102,241,.25),transparent);font-weight:800;color:#c7d2fe;border-bottom:1px solid #26264d}
.et-ch small{color:#8b8bb0;font-weight:600}
.et-row{display:grid;grid-template-columns:70px 1fr 95px 95px 100px 70px;align-items:center;gap:10px;
 padding:12px 18px;border-bottom:1px solid #1f1f42;border-left:5px solid transparent}
.et-row:last-child{border-bottom:none}.et-row:hover{background:#1a1a3a}
.et-row.g{border-left-color:#22c55e;background:rgba(34,197,94,.05)}
.et-row.r{border-left-color:#ef4444;background:rgba(239,68,68,.05)}
.et-row.ok{border-left-color:#22c55e}.et-row.nt{border-left-color:#475569}
.et-dt{font-size:12px;color:#8b8bb0;line-height:1.35}.et-dt b{color:#e8e8f5;font-size:14px}
.et-tm{font-size:14px;line-height:1.7;color:#9ca3c7}
.et-tm .fav{color:#fff;font-weight:800}.et-tm .fav:before{content:"★ ";color:#fbbf24}
.et-od{text-align:center}.et-od small{display:block;font-size:10px;color:#8b8bb0;text-transform:uppercase}
.et-od b{display:inline-block;margin-top:3px;padding:4px 12px;border-radius:8px;font-size:14px;
 background:#1e1b4b;border:1px solid #4338ca;color:#c7d2fe}
.et-od b.ut{background:#3b0764;border-color:#9333ea;color:#f0abfc}
.et-tag{justify-self:center;font-size:11px;font-weight:800;border-radius:999px;padding:5px 12px;text-align:center}
.et-tag.g{background:#14532d;color:#4ade80}.et-tag.r{background:#7f1d1d;color:#fca5a5}
.et-tag.ok{background:#14532d;color:#4ade80}.et-tag.nt{background:#1e293b;color:#94a3b8}
.et-lu{text-align:right;font-weight:800;font-size:15px}
.et-teo{grid-column:2/-1;font-size:12px;color:#a5b4fc;margin-top:-4px}
.et-lg{display:grid;grid-template-columns:1.4fr 70px 1.4fr 90px;gap:12px;align-items:center;
 padding:11px 18px;border-bottom:1px solid #1f1f42;color:#e8e8f5;font-size:14px}
.et-lg.h{font-size:11px;color:#8b8bb0;text-transform:uppercase;letter-spacing:.08em;background:#101026}
.et-bar{height:8px;border-radius:6px;background:#26264d;overflow:hidden}
.et-bar div{height:100%;border-radius:6px}
@media(max-width:760px){.et-kpis{grid-template-columns:1fr 1fr}
 .et-row{grid-template-columns:56px 1fr 80px 60px}.et-hide{display:none}
 .et-lg{grid-template-columns:1fr 50px 70px}.et-lg .et-hide{display:none}}
</style>"""

VERDE, VERM = "#22c55e", "#ef4444"
cor = lambda v: VERDE if (pd.notna(v) and v >= 0) else VERM
odd = lambda v: "—" if pd.isna(v) else f"{v:.2f}".replace(".", ",")
esc = lambda s: html.escape(str(s))


def _apostas(df, odd_max, so_casa):
    need = {"OH", "OA", "UH", "UA", "Odd Casa UT", "Odd Vis UT", "data"}
    if df is None or df.empty or not need.issubset(df.columns):
        return pd.DataFrame()
    d = df.dropna(subset=["UH", "UA"]).copy()
    casa = d["OH"] <= d["OA"]
    d["Lado"] = np.where(casa, "Casa", "Visit.")
    d["Odd fav."] = np.where(casa, d["OH"], d["OA"])
    d["Odd UT"] = np.where(casa, d["Odd Casa UT"], d["Odd Vis UT"])
    d["Lucro"] = np.where(casa, d["UH"], d["UA"])
    d = d[d["Odd fav."] <= odd_max]
    return d[d["Lado"] == "Casa"] if so_casa else d


def _resumo(d):
    n = len(d)
    if not n:
        return {"Jogos": 0, "Acerto %": np.nan, "Lucro": 0.0, "ROI %": np.nan}
    ac = int((d["Lucro"] > 0).sum()); lu = float(d["Lucro"].sum())
    return {"Jogos": n, "Acerto %": 100 * ac / n, "Lucro": lu, "ROI %": lu / n}


def _times(r, casa):
    h, a = esc(r["HomeTeam"]), esc(r["AwayTeam"])
    if casa:
        h = f'<span class="fav">{h}</span>'
    else:
        a = f'<span class="fav">{a}</span>'
    return f'<div class="et-tm">{h}<br>{a}</div>'


def _sec(titulo, c):
    st.markdown(f'<div class="et-sec" style="--c:{c}"><i></i>{titulo}</div>', unsafe_allow_html=True)


def _proximos(fx, hoje, codigos, odd_max, so_casa, ligas, teoria, aprov):
    _sec("🔴 Próximos jogos", "#ec4899")
    if fx is None or fx.empty or "Odd Casa UT" not in fx.columns:
        st.info("Sem próximos jogos publicados.")
        return
    t = fx[(fx["Div"].isin(ligas)) & (fx["data"].dt.normalize() >= pd.Timestamp(hoje))].copy()
    casa = t["OH"] <= t["OA"]
    t["Lado"] = np.where(casa, "Casa", "Visit.")
    t["Odd fav."] = np.where(casa, t["OH"], t["OA"])
    t["Odd UT"] = np.where(casa, t["Odd Casa UT"], t["Odd Vis UT"])
    t = t[t["Odd fav."] <= odd_max]
    if so_casa:
        t = t[t["Lado"] == "Casa"]
    if t.empty:
        st.info("Nenhum próximo jogo dentro dos filtros.")
        return
    t["hora"] = t["Time"].fillna("") if "Time" in t.columns else ""
    blocos = []
    for cod, g in t.sort_values(["data", "hora"]).groupby("Div", sort=False):
        ap = aprov.get(cod, "")
        linhas = []
        for _, r in g.iterrows():
            ok = bool(ap) and ap.startswith(r["Lado"])
            c = "ok" if ok else "nt"
            teo = teoria.get((cod, r["data"].date()), "")
            linhas.append(
                f'<div class="et-row {c}">'
                f'<div class="et-dt"><b>{r["data"]:%d/%m}</b><br>{esc(r["hora"])}</div>'
                f'{_times(r, r["Lado"] == "Casa")}'
                f'<div class="et-od et-hide"><small>Odd fav.</small><b>{odd(r["Odd fav."])}</b></div>'
                f'<div class="et-od"><small>1º/2º</small><b class="ut">{odd(r["Odd UT"])}</b></div>'
                f'<div class="et-tag {c}">{"✅ APROVADO" if ok else "SEM SINAL"}</div><div></div>'
                + (f'<div class="et-teo">📈 {esc(teo)}</div>' if teo else "") + '</div>')
        blocos.append(f'<div class="et-card"><div class="et-ch">{esc(codigos[cod])}'
                      f'<small>{len(g)} jogos{" · ✅ " + esc(ap) if ap else ""}</small></div>'
                      f'{"".join(linhas)}</div>')
    st.markdown("".join(blocos), unsafe_allow_html=True)


def render(carregar, codigos, fx=None, hoje=None, odds_um_tempo=None,
           teoria=None, aprov_um_tempo=None):
    teoria, aprov = teoria or {}, aprov_um_tempo or {}
    hoje = hoje if hoje is not None else pd.Timestamp.now().normalize()
    st.markdown(CSS, unsafe_allow_html=True)
    st.markdown('<div class="et-hero"><h2>⚽ Favorito ganha um dos tempos</h2></div>',
                unsafe_allow_html=True)
    with st.expander("ℹ️ Legenda"):
        st.markdown("- **★** favorito (menor odd 1X2)\n"
                    "- **Back** no favorito para vencer o 1º **ou** o 2º tempo · stake 100\n"
                    "- **Odd 1º/2º** estimada por Poisson\n"
                    "- **✅ APROVADO** = sinal da Teoria dos Retornos")

    c1, c2, c3 = st.columns([2, 2, 1])
    with c1:
        odd_max = st.slider("Odd máxima do favorito", 1.10, 3.00, 1.80, 0.05, key="et_odd")
    with c2:
        sel = st.multiselect("Ligas", list(codigos), format_func=codigos.get,
                             placeholder="Todas as ligas", key="et_ligas")
    with c3:
        so_casa = st.toggle("Só favorito em casa", key="et_casa")
    ligas = sel or list(codigos)

    partes, rank = [], []
    for cod in ligas:
        try:
            d = _apostas(carregar(cod), odd_max, so_casa)
        except Exception:
            continue
        if not d.empty:
            partes.append(d.assign(Liga=codigos[cod]))
            rank.append({"Liga": codigos[cod], **_resumo(d)})

    if partes:
        tudo = pd.concat(partes, ignore_index=True); g = _resumo(tudo)
        luc = f'{g["Lucro"]:+,.0f}'.replace(",", ".")
        st.markdown(
            '<div class="et-kpis">'
            f'<div class="et-kpi" style="--c:#60a5fa"><span>Jogos</span><b>{g["Jogos"]}</b></div>'
            f'<div class="et-kpi" style="--c:#4ade80"><span>Acerto</span><b>{g["Acerto %"]:.1f}%</b></div>'
            f'<div class="et-kpi" style="--c:{"#fbbf24" if g["Lucro"] >= 0 else VERM}"><span>Lucro</span><b>{luc}</b></div>'
            f'<div class="et-kpi" style="--c:{"#c084fc" if g["ROI %"] >= 0 else VERM}"><span>ROI</span><b>{g["ROI %"]:+.1f}%</b></div>'
            '</div>', unsafe_allow_html=True)

    _proximos(fx, hoje, codigos, odd_max, so_casa, ligas, teoria, aprov)

    if not partes:
        st.info("Sem histórico para esses filtros.")
        return

    _sec("🏆 Ranking por liga", "#fbbf24")
    tb = pd.DataFrame(rank).sort_values("ROI %", ascending=False)
    rows = ['<div class="et-lg h"><div>Liga</div><div>Jogos</div><div class="et-hide">Acerto</div><div>ROI</div></div>']
    for _, r in tb.iterrows():
        a = r["Acerto %"]; ca = VERDE if a >= 60 else ("#eab308" if a >= 50 else VERM)
        rows.append(f'<div class="et-lg"><div><b>{esc(r["Liga"])}</b></div><div>{int(r["Jogos"])}</div>'
                    f'<div class="et-hide"><div class="et-bar"><div style="width:{a:.0f}%;background:{ca}"></div></div>'
                    f'<small style="color:{ca}">{a:.1f}%</small></div>'
                    f'<div style="color:{cor(r["ROI %"])};font-weight:800">{r["ROI %"]:+.1f}%</div></div>')
    st.markdown(f'<div class="et-card">{"".join(rows)}</div>', unsafe_allow_html=True)

    _sec("📜 Histórico de jogos", "#22c55e")
    n_g = int((tudo["Lucro"] > 0).sum())
    f1, f2 = st.columns([3, 1])
    with f1:
        filtro = st.radio("Mostrar", [f"Todos {len(tudo)}", f"🟩 Green {n_g}", f"🟥 Red {len(tudo) - n_g}"],
                          horizontal=True, label_visibility="collapsed", key="et_filtro")
    with f2:
        qtd = st.selectbox("Qtd", [30, 60, 100, 300], key="et_qtd", label_visibility="collapsed",
                           format_func=lambda x: f"Mostrar {x} jogos")
    j = tudo.sort_values("data", ascending=False)
    if "Green" in filtro:
        j = j[j["Lucro"] > 0]
    elif "Red" in filtro:
        j = j[j["Lucro"] <= 0]
    j = j.head(qtd)

    blocos = []
    for liga, gl in j.groupby("Liga", sort=False):
        lu = gl["Lucro"].sum()
        linhas = []
        for _, r in gl.iterrows():
            ok = r["Lucro"] > 0; c = "g" if ok else "r"
            linhas.append(
                f'<div class="et-row {c}">'
                f'<div class="et-dt"><b>{r["data"]:%d/%m}</b><br>{r["data"]:%Y}</div>'
                f'{_times(r, r["Lado"] == "Casa")}'
                f'<div class="et-od et-hide"><small>Odd fav.</small><b>{odd(r["Odd fav."])}</b></div>'
                f'<div class="et-od et-hide"><small>1º/2º</small><b class="ut">{odd(r["Odd UT"])}</b></div>'
                f'<div class="et-tag {c}">{"GREEN" if ok else "RED"}</div>'
                f'<div class="et-lu" style="color:{cor(r["Lucro"])}">{r["Lucro"]:+.0f}</div></div>')
        blocos.append(f'<div class="et-card"><div class="et-ch">{esc(liga)}'
                      f'<small>{len(gl)} jogos · <span style="color:{cor(lu)}">{lu:+.0f}</span></small></div>'
                      f'{"".join(linhas)}</div>')
    st.markdown("".join(blocos), unsafe_allow_html=True)

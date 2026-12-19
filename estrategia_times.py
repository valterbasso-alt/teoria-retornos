from datetime import timedelta
import html

import numpy as np, pandas as pd, streamlit as st


DESC, MIN_J, D_FAV, D_ZEB = 0.95, 10, 0.15, 0.10
DIAS_RODADA = 3
LADO = {"Casa":   ("HomeTeam", "OH", "OA", "HTHG", "HTAG", "FTHG", "FTAG", "Odd Casa UT"),
        "Visit.": ("AwayTeam", "OA", "OH", "HTAG", "HTHG", "FTAG", "FTHG", "Odd Vis UT")}

ST_OK = "✔️ Lucrativo"
ST_POUCO = "🧪 Amostra pequena"
ST_NAO = "❌ Não lucrativo"

# ======================= SÓ VISUAL =======================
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
.et-row{display:grid;grid-template-columns:70px 1fr 95px 95px 120px 80px;align-items:center;gap:10px;
 padding:12px 18px;border-bottom:1px solid #1f1f42;border-left:5px solid transparent}
.et-row:last-child{border-bottom:none}.et-row:hover{background:#1a1a3a}
.et-row.g{border-left-color:#22c55e;background:rgba(34,197,94,.08)}
.et-row.r{border-left-color:#ef4444;background:rgba(239,68,68,.05)}
.et-row.ok{border-left-color:#6366f1}.et-row.nt{border-left-color:#475569}
.et-dt{font-size:12px;color:#8b8bb0;line-height:1.35}.et-dt b{color:#e8e8f5;font-size:14px}
.et-tm{font-size:14px;line-height:1.7;color:#9ca3c7}
.et-tm .fav{color:#fff;font-weight:800}.et-tm .fav:before{content:"★ ";color:#fbbf24}
.et-od{text-align:center}.et-od small{display:block;font-size:10px;color:#8b8bb0;text-transform:uppercase}
.et-od b{display:inline-block;margin-top:3px;padding:4px 12px;border-radius:8px;font-size:14px;
 background:#1e1b4b;border:1px solid #4338ca;color:#c7d2fe}
.et-od b.ut{background:#3b0764;border-color:#9333ea;color:#f0abfc}
.et-tag{justify-self:center;font-size:11px;font-weight:800;border-radius:999px;padding:5px 12px;text-align:center}
.et-tag.g{background:#14532d;color:#4ade80}.et-tag.r{background:#7f1d1d;color:#fca5a5}
.et-tag.ok{background:#1e1b4b;color:#a5b4fc}.et-tag.nt{background:#1e293b;color:#94a3b8}
.et-lu{text-align:right;font-weight:800;font-size:15px}.et-lu small{display:block;font-size:10px;color:#8b8bb0}
.et-teo{grid-column:2/-1;font-size:12px;color:#a5b4fc;margin-top:-4px}
.et-lg{display:grid;grid-template-columns:1.4fr 70px 1.4fr 90px 90px;gap:12px;align-items:center;
 padding:11px 18px;border-bottom:1px solid #1f1f42;color:#e8e8f5;font-size:14px}
.et-lg.h{font-size:11px;color:#8b8bb0;text-transform:uppercase;letter-spacing:.08em;background:#101026}
.et-bar{height:8px;border-radius:6px;background:#26264d;overflow:hidden}
.et-bar div{height:100%;border-radius:6px}
@media(max-width:760px){.et-kpis{grid-template-columns:1fr 1fr}
 .et-row{grid-template-columns:56px 1fr 80px 70px}.et-hide{display:none}
 .et-lg{grid-template-columns:1fr 50px 70px}.et-lg .et-hide{display:none}}
</style>"""

VERDE, VERM = "#22c55e", "#ef4444"
cor = lambda v: VERDE if (pd.notna(v) and v >= 0) else VERM
odd = lambda v: "—" if pd.isna(v) else f"{v:.2f}".replace(".", ",")
esc = lambda s: html.escape(str(s))


def _times(home, away, casa):
    h, a = esc(home), esc(away)
    if casa:
        h = f'<span class="fav">{h}</span>'
    else:
        a = f'<span class="fav">{a}</span>'
    return f'<div class="et-tm">{h}<br>{a}</div>'


def _sec(titulo, c):
    st.markdown(f'<div class="et-sec" style="--c:{c}"><i></i>{titulo}</div>', unsafe_allow_html=True)


def _cards_prox(df, descartado=False):
    blocos = []
    for liga, g in df.groupby("Liga", sort=False):
        linhas = []
        for _, r in g.iterrows():
            uni = "✅" in str(r["Teoria"])
            if descartado:
                c, tag = "r", r["Motivo"]
            elif uni:
                c, tag = "g", "✅ UNÂNIME"
            else:
                c, tag = ("ok" if "Lucrativo" in str(r["Status"]) else "nt"), r["Status"]
            roi = r["ROI %"]
            roi_txt = "—" if pd.isna(roi) else f"{roi:+.1f}%"
            teo = str(r["Teoria"])
            linhas.append(
                f'<div class="et-row {c}">'
                f'<div class="et-dt"><b>{r["_d"]:%d/%m}</b><br>{esc(r["_h"])}</div>'
                f'{_times(r["Mandante"], r["Visitante"], r["Lado"] == "Casa")}'
                f'<div class="et-od et-hide"><small>Odd fav.</small><b>{odd(r["Odd fav."])}</b></div>'
                f'<div class="et-od"><small>1º/2º</small><b class="ut">{odd(r["Odd 1º/2º"])}</b></div>'
                f'<div class="et-tag {c}">{esc(tag)}</div>'
                f'<div class="et-lu et-hide" style="color:{cor(roi)}"><small>ROI faixa · {int(r["Jogos na faixa"])} j</small>{roi_txt}</div>'
                + (f'<div class="et-teo">📈 {esc(teo)}</div>' if teo != "—" else "") + '</div>')
        blocos.append(f'<div class="et-card"><div class="et-ch">{esc(liga)}'
                      f'<small>{len(g)} jogos</small></div>{"".join(linhas)}</div>')
    st.markdown("".join(blocos), unsafe_allow_html=True)
# ===================== FIM SÓ VISUAL =====================


def _teoria(teoria, cod, d):
    """Teoria vale para todos os jogos da rodada da liga (data analisada até +DIAS_RODADA).
    Mostra só os itens do mercado 1º/2º (sem FT)."""
    for (c, dt), v in teoria.items():
        if c == cod and dt <= d <= dt + timedelta(days=DIAS_RODADA):
            if isinstance(v, (list, tuple)):
                itens = [str(i) for i in v]
            else:
                itens = str(v).replace(" · ", " | ").split(" | ")
            itens = [i.strip() for i in itens if "1º/2º" in i]
            if itens:
                return " | ".join(itens)
    return "—"


def _lado_teoria(teo):
    """Lado apontado pela Teoria no 1º/2º: 'Casa', 'Visit.' ou None."""
    t = str(teo)
    c, v = "Casa" in t, "Visit" in t      # pega "Visit." e "Visitante"
    return "Casa" if c and not v else ("Visit." if v and not c else None)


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
    """Mesma liga, mesmo mando e só jogos do próprio time dentro das faixas de odd."""
    d = _jogos(h[h[LADO[lado][0]] == time], lado)
    d = d[d["Odd fav."].between(odd_fav - D_FAV, odd_fav + D_FAV)
          & d["Odd zebra"].between(odd_zeb * (1 - D_ZEB), odd_zeb * (1 + D_ZEB))]
    r = _resumo(d)
    r["Status"] = (ST_POUCO if r["Jogos"] < MIN_J
                   else ST_OK if r["Lucro (u)"] > 0 else ST_NAO)
    return {"Jogos na faixa": r.pop("Jogos"), **r}


def render(carregar, codigos, fx, hoje, odds_fn, teoria=None, aprov_um_tempo=None):
    teoria = teoria or {}
    aprov_um_tempo = aprov_um_tempo or {}
    st.markdown(CSS, unsafe_allow_html=True)
    st.markdown('<div class="et-hero"><h2>⚽ Favorito ganha um dos tempos</h2></div>',
                unsafe_allow_html=True)
    with st.expander("ℹ️ Legenda"):
        st.markdown("Back no lado apontado pela Teoria (ou no favorito, se não houver Teoria) "
                    "para vencer o 1º **ou** o 2º tempo · odds 1º/2º por Poisson calibrado · "
                    "green = odd × 0,95 − 1 · red = −1 · "
                    "✅ = unânime na Teoria dos Retornos · 🧪 = poucos jogos na amostra")

    _, c1, c2, _ = st.columns([1, 2, 3, 1])
    odd_max = c1.slider("Odd máxima do favorito", 1.10, 2.15, 2.00, 0.05, key="ef_odd")
    ligas_sel = c2.multiselect("Ligas", list(codigos), format_func=codigos.get,
                               placeholder="Todas as ligas", key="ef_ligas")
    _, c3, _ = st.columns([1, 5, 1])
    B_AMOSTRA = "🧪 Incluir amostra pequena"
    B_TEORIA = "🎯 Só aprovados pela Teoria"
    B_DESC = "🚫 Mostrar descartados"
    escolhidos = c3.pills("Filtros", [B_AMOSTRA, B_TEORIA, B_DESC],
                          selection_mode="multi", key="ef_filtros",
                          label_visibility="collapsed") or []
    com_aviso = B_AMOSTRA in escolhidos
    so_teoria = B_TEORIA in escolhidos
    ver_desc = B_DESC in escolhidos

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
            teo = _teoria(teoria, cod, r.data.date())
            lado = "Casa" if r.OH <= r.OA else "Visit."      # SEMPRE o favorito
            lado_t = _lado_teoria(teo)                       # lado que a Teoria aponta
            of, oz = (r.OH, r.OA) if lado == "Casa" else (r.OA, r.OH)
            time = r.HomeTeam if lado == "Casa" else r.AwayTeam
            uc, uv = odds_fn(r.OH, r.OD, r.OA, r.OO, r.OU, f1=f1)
            hora = getattr(r, "Time", "")
            prox.append({"_d": r.data, "_odd": of > odd_max, "_h": "" if pd.isna(hora) else hora,
                         "_sem_teo": lado_t is None,
                         "_contra": lado_t is not None and lado_t != lado,
                         "Data": f"{r.data:%d/%m/%Y}", "Liga": codigos[cod],
                         "Mandante": r.HomeTeam, "Visitante": r.AwayTeam, "Favorito": time,
                         "Lado": lado, "Odd fav.": of, "Odd zebra": oz,
                         "Odd 1º/2º": uc if lado == "Casa" else uv,
                         **filtro2(h, time, lado, of, oz),
                         "Teoria": teo})

    # ---------- VISÍVEL ----------
    _sec("🎯 Jogos que se encaixam", "#ec4899")
    pj = pd.DataFrame(prox)

    if pj.empty:
        st.info("Nenhum próximo jogo encontrado.")
    else:
        ok = [ST_OK] + ([ST_POUCO] if com_aviso else [])
        pj["Motivo"] = np.select(
            [pj["_odd"],                      # 1) odd do favorito
             ~pj["Status"].isin(ok),          # 2) favorito lucrativo
             pj["_sem_teo"],                  # 3a) Teoria sem previsão
             pj["_contra"]],                  # 3b) Teoria no lado contrário
            ["Odd do favorito acima do máximo",
             "Status: " + pj["Status"],
             "Teoria sem previsão 1º/2º",
             "Teoria aponta o lado contrário"],
            default="")
        pj = pj.sort_values("_d")

        aprov, desc = pj[pj["Motivo"] == ""], pj[pj["Motivo"] != ""]
        n_uni = int(aprov["Teoria"].astype(str).str.contains("✅").sum())
        st.markdown(
            '<div class="et-kpis">'
            f'<div class="et-kpi" style="--c:#60a5fa"><span>Analisados</span><b>{len(pj)}</b></div>'
            f'<div class="et-kpi" style="--c:#c084fc"><span>Aprovados</span><b>{len(aprov)}</b></div>'
            f'<div class="et-kpi" style="--c:#4ade80"><span>Unânimes ✅</span><b>{n_uni}</b></div>'
            f'<div class="et-kpi" style="--c:#f87171"><span>Descartados</span><b>{len(desc)}</b></div>'
            '</div>', unsafe_allow_html=True)
        with st.expander("🔍 Quantos entram e por quê"):
            st.write(f"**Entram:** {len(aprov)} · **Ficam de fora:** {len(desc)}")
            if not desc.empty:
                st.write(desc["Motivo"].value_counts())
        if aprov.empty:
            st.info("Nenhum próximo jogo passou nos filtros.")
        else:
            _cards_prox(aprov)
        if ver_desc and not desc.empty:
            _sec("🚫 Descartados", "#ef4444")
            _cards_prox(desc, descartado=True)

    # ---------- ESCONDIDO ----------
    if not hist_ap or not st.toggle("Mostrar resumo e histórico", key="ef_mais"):
        return

    h = pd.concat(hist_ap)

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
    _sec("📊 Resumo histórico", "#60a5fa")
    st.markdown(
        '<div class="et-kpis">'
        f'<div class="et-kpi" style="--c:#60a5fa"><span>Jogos</span><b>{g["Jogos"]}</b></div>'
        f'<div class="et-kpi" style="--c:#4ade80"><span>Acerto</span><b>{g["Acerto %"]:.1f}%</b></div>'
        f'<div class="et-kpi" style="--c:{"#fbbf24" if g["Lucro (u)"] >= 0 else VERM}"><span>Lucro (u)</span><b>{g["Lucro (u)"]:+.2f}</b></div>'
        f'<div class="et-kpi" style="--c:{"#c084fc" if g["ROI %"] >= 0 else VERM}"><span>ROI</span><b>{g["ROI %"]:+.1f}%</b></div>'
        '</div>', unsafe_allow_html=True)

    _sec("🏆 Por liga", "#fbbf24")
    tb = pd.DataFrame([{"Liga": l, **_resumo(x)} for l, x in h.groupby("Liga")])
    tb = tb.sort_values("ROI %", ascending=False)
    rows = ['<div class="et-lg h"><div>Liga</div><div>Jogos</div><div class="et-hide">Acerto</div>'
            '<div class="et-hide">Lucro (u)</div><div>ROI</div></div>']
    for _, r in tb.iterrows():
        a = r["Acerto %"]
        ca = VERDE if a >= 60 else ("#eab308" if a >= 50 else VERM)
        rows.append(f'<div class="et-lg"><div><b>{esc(r["Liga"])}</b></div><div>{int(r["Jogos"])}</div>'
                    f'<div class="et-hide"><div class="et-bar"><div style="width:{a:.0f}%;background:{ca}"></div></div>'
                    f'<small style="color:{ca}">{a:.1f}%</small></div>'
                    f'<div class="et-hide" style="color:{cor(r["Lucro (u)"])};font-weight:700">{r["Lucro (u)"]:+.2f}</div>'
                    f'<div style="color:{cor(r["ROI %"])};font-weight:800">{r["ROI %"]:+.1f}%</div></div>')
    st.markdown(f'<div class="et-card">{"".join(rows)}</div>', unsafe_allow_html=True)

    _sec("📜 Jogos", "#22c55e")
    j = h.sort_values("data", ascending=False)
    qtd = st.selectbox("Qtd", [30, 60, 100, 300], key="ef_qtd", label_visibility="collapsed",
                       format_func=lambda x: f"Mostrar {x} jogos")
    j = j.head(qtd)
    blocos = []
    for liga, gl in j.groupby("Liga", sort=False):
        lu = gl["Lucro"].sum()
        linhas = []
        for _, r in gl.iterrows():
            c = "g" if r["Green"] else "r"
            linhas.append(
                f'<div class="et-row {c}">'
                f'<div class="et-dt"><b>{r["data"]:%d/%m}</b><br>{r["data"]:%Y}</div>'
                f'{_times(r["Mandante"], r["Visitante"], r["Lado"] == "Casa")}'
                f'<div class="et-od et-hide"><small>Odd fav.</small><b>{odd(r["Odd fav."])}</b></div>'
                f'<div class="et-od et-hide"><small>1º/2º</small><b class="ut">{odd(r["Odd 1º/2º"])}</b></div>'
                f'<div class="et-tag {c}">{"GREEN" if r["Green"] else "RED"}</div>'
                f'<div class="et-lu" style="color:{cor(r["Lucro"])}">{r["Lucro"]:+.2f}</div></div>')
        blocos.append(f'<div class="et-card"><div class="et-ch">{esc(liga)}'
                      f'<small>{len(gl)} jogos · <span style="color:{cor(lu)}">{lu:+.2f}</span></small></div>'
                      f'{"".join(linhas)}</div>')
    st.markdown("".join(blocos), unsafe_allow_html=True)

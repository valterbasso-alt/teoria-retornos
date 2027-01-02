import pandas as pd, streamlit as st
from estrategia_times import filtro2, ST_OK

MERC = {"Ganha um dos tempos": "Vence um dos Tempos", "Over 2,5": "Over 2,5"}


def render(RES, ligas, codigos, jogos_rodada, carregar, fx, hoje, odds_fn):
    st.subheader("🎲 2 de 3")
    filtro = st.segmented_control("Mostrar", ["Todos", *MERC.values()],
                                  default="Todos", key="d3_merc") or "Todos"
    if fx.empty:
        st.info("Nenhum próximo jogo encontrado.")
        return

    linhas = []
    for chave, (_, _, cod, m) in ligas.items():
        r = RES[chave]
        if m not in MERC or filtro not in ("Todos", MERC[m]) or r["vizJ"] is None:
            continue
        top = r["vizJ"]["Dominante do dia"].head(3).tolist()
        lado = max(set(top), key=top.count)
        if len(top) < 3 or top.count(lado) != 2:
            continue
        if (m == "Over 2,5") != (lado == "O") or lado not in ("H", "A", "O"):
            continue

        rodada = jogos_rodada({cod})
        if rodada.empty:
            continue
        times = set(zip(rodada["HomeTeam"], rodada["AwayTeam"]))
        h = carregar(cod)
        if h.empty or "FTHG" not in h.columns:
            continue
        f1 = ((h["HTHG"].sum() + h["HTAG"].sum()) / max(h["FTHG"].sum() + h["FTAG"].sum(), 1)
              if "HTHG" in h.columns else 0)

        for j in fx[(fx["Div"] == cod) & (fx["data"].dt.normalize() >= hoje)].itertuples():
            if (j.HomeTeam, j.AwayTeam) not in times:
                continue
            base = {"_d": j.data, "Liga": codigos[cod],
                    "Mandante": j.HomeTeam, "Visitante": j.AwayTeam}

            if lado == "O":
                # Over: time da casa, odd até 1,80, CG >= 3,5 e CV <= 0,7
                if not j.OH <= 1.80:
                    continue
                s = h[(h["HomeTeam"] == j.HomeTeam) & (h["data"] < j.data)]
                s = s.dropna(subset=["FTHG", "OH"]).sort_values("data").tail(10)
                cg = s["FTHG"] * s["OH"]
                if len(cg) < 10 or not cg.mean() >= 3.5 or not cg.std(ddof=0) / cg.mean() <= 0.7:
                    continue
                linhas.append({**base, "Aposta": "🟠 Over 2,5", "Odd": j.OO,
                               "Critério": f"CG {cg.mean():.2f} · CV {cg.std(ddof=0) / cg.mean():.2f}"})
            else:
                # Vence um dos tempos: favorito até 2,00 e lucrativo na faixa, no mesmo mando
                mando = "Casa" if j.OH <= j.OA else "Visit."
                of, oz = (j.OH, j.OA) if mando == "Casa" else (j.OA, j.OH)
                if not of <= 2.00 or mando != ("Casa" if lado == "H" else "Visit."):
                    continue
                time = j.HomeTeam if mando == "Casa" else j.AwayTeam
                res = filtro2(h, time, mando, of, oz)
                if res["Status"] != ST_OK:
                    continue
                uc, uv = odds_fn(j.OH, j.OD, j.OA, j.OO, j.OU, f1=f1)
                aposta = "🟢 Casa 1º/2º" if mando == "Casa" else "🔵 Visit. 1º/2º"
                linhas.append({**base, "Aposta": aposta, "Odd": uc if mando == "Casa" else uv,
                               "Critério": f'ROI {res["ROI %"]:+.1f}% · {res["Jogos na faixa"]} jogos'})

    if not linhas:
        st.info("Nenhum jogo 2 de 3 passou nas regras.")
        return
    t = pd.DataFrame(linhas).sort_values(["_d", "Liga"])
    t.insert(0, "Data", t.pop("_d").dt.strftime("%d/%m/%Y"))
    st.caption(f"{len(t)} apostas")
    st.dataframe(t.style.format({"Odd": "{:.2f}"}, na_rep="—"),
                 hide_index=True, use_container_width=True)

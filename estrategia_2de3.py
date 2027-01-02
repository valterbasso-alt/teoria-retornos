import pandas as pd, streamlit as st

# para incluir outro mercado no futuro, basta acrescentar uma linha
MERC = {"Ganha um dos tempos": "Vence um dos Tempos", "Over 2,5": "Over 2,5"}
APOSTA = {("Ganha um dos tempos", "H"): ("🟢 Casa 1º/2º", "Odd Casa UT"),
          ("Ganha um dos tempos", "A"): ("🔵 Visit. 1º/2º", "Odd Vis UT"),
          ("Over 2,5", "O"): ("🟠 Over 2,5", "OO")}


def render(RES, ligas, codigos, jogos_rodada):
    st.subheader("🎲 2 de 3")
    filtro = st.segmented_control("Mostrar", ["Todos", *MERC.values()],
                                  default="Todos", key="d3_merc") or "Todos"
    so_hist = st.toggle("Só os que batem com o histórico", key="d3_hist")

    linhas = []
    for chave, (_, _, cod, m) in ligas.items():
        r = RES[chave]
        if m not in MERC or filtro not in ("Todos", MERC[m]) or r["vizJ"] is None:
            continue
        top = r["vizJ"]["Dominante do dia"].head(3).tolist()
        lado = max(set(top), key=top.count)
        if len(top) < 3 or top.count(lado) != 2 or (m, lado) not in APOSTA:
            continue
        # lucro só dos dias em que deu 2 de 3 para este mesmo lado
        dias = [d for d in r.get("dois", []) if d[0] == lado]
        lucro = sum(d[2] for d in dias)
        if not dias or lucro <= 0:
            continue
        bate = r["prev_geral"] == lado
        if so_hist and not bate:
            continue
        aposta, col_odd = APOSTA[(m, lado)]
        for _, j in jogos_rodada({cod}).iterrows():
            linhas.append({
                "Data": j["data"], "Liga": codigos[cod], "Mandante": j["HomeTeam"],
                "Visitante": j["AwayTeam"], "Aposta": aposta, "Odd": j.get(col_odd),
                "Histórico": "✅ Bate" if bate else "❌ Não bate",
                "Acerto": f"{100 * sum(d[1] for d in dias) / len(dias):.0f}% ({len(dias)} dias)",
                "ROI %": lucro / sum(d[3] for d in dias)})  # stake 100 por jogo
        diag = []
    for chave, (_, _, cod, m) in ligas.items():
        r = RES[chave]
        v = r["vizJ"]
        if m not in MERC or v is None:
            continue
        top = v["Dominante do dia"].head(3).tolist()
        lado = max(set(top), key=top.count)
        dias = [d for d in r.get("dois", []) if d[0] == lado]
        stake = sum(d[3] for d in dias)
        diag.append({"Liga": cod, "Mercado": m, "Lado": lado,
                     "Vezes": top.count(lado), "Dias": len(dias),
                     "ROI %": 100 * sum(d[2] for d in dias) / stake if stake else None,
                     "Jogos": len(jogos_rodada({cod}))})
    st.dataframe(pd.DataFrame(diag).sort_values("ROI %", ascending=False), hide_index=True)


    if not linhas:
        st.info("Nenhum jogo 2 de 3 lucrativo para este filtro.")
        return
    t = pd.DataFrame(linhas).sort_values(["Data", "Liga"]).reset_index(drop=True)
    t["Data"] = t["Data"].dt.strftime("%d/%m/%Y")
    st.caption(f"{len(t)} apostas · linha verde = histórico confirma")
    verde = "background-color:#bbf7d0;color:#14532d;font-weight:600"
    sty = t.style.apply(
        lambda l: [verde if l["Histórico"].startswith("✅") else ""] * len(l), axis=1
    ).format({"Odd": "{:.2f}", "ROI %": "{:+.1f}"}, na_rep="—")
    st.dataframe(sty, hide_index=True, use_container_width=True)

"""Monitor de estrés cambiario y monetario de Bolivia — tablero Streamlit.
Ejecutar:  streamlit run app/streamlit_app.py"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from stress_monitor import data, demo, forecasting as fc, gap as gp, markov as mk  # noqa: E402
from stress_monitor import simulation as sim, stationarity as stat  # noqa: E402
from app.editorial import (  # noqa: E402
    VARIABLES, GOLD, MOSS, PINE, apply_theme, chart, concept_cards, example,
    masthead, model_flow, note, result_card,
)

st.set_page_config(page_title="Monitor de estrés — Bolivia", page_icon="🇧🇴", layout="wide")
COLORS = {0: "#59a892", 1: "#e5ad58", 2: "#e27d8e"}
DISCLAIMER = ("⚠️ **Aviso:** esta herramienta es académica. Informa con probabilidades y escenarios; "
              "**no es asesoría financiera ni una predicción**.")
PAGES = ["Semáforo del sistema", "Brecha cambiaria", "Reservas y depósitos", "Inflación",
         "Simulador de riesgo", "Alertas", "Variables y fuentes", "Metodología"]


# ---------------------------------------------------------------- datos
def get_data():
    m, d = data.load_monthly(), data.load_daily_key()
    col, pdf = data.load_p2p()
    return m, d, col, pdf


def get_gap(m, d, col, pdf, use_demo: bool):
    g = data.build_gap(m, d, col, pdf, external=data.load_external_parallel(),
                       official_tco=data.load_bcb_tco())
    if len(g) < gp.MIN_OBS and use_demo:
        return demo.synthetic_gap(m, d), True
    return g, False


@st.cache_data(show_spinner="Ajustando SARIMA (Box-Jenkins)…")
def get_sarima(m: pd.DataFrame, col: str, steps: int):
    r = fc.full_analysis(m, col, steps=steps)
    return {"y": r["y"], "forecast": r["forecast"], "diag": r["diag"], "anom": r["anom"],
            "order": r["spec"].order, "sorder": r["spec"].seasonal_order}


def get_results():
    p = ROOT / "reports" / "results.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def line(fig, x, y, name, **kw):
    fig.add_trace(go.Scatter(x=x, y=y, name=name, mode="lines", **kw))


def shade_states(fig, states: pd.Series):
    start, cur = states.index[0], int(states.iloc[0])
    for i in range(1, len(states)):
        if int(states.iloc[i]) != cur or i == len(states) - 1:
            fig.add_vrect(x0=start, x1=states.index[i], fillcolor=COLORS[cur], opacity=0.26, line_width=0)
            start, cur = states.index[i], int(states.iloc[i])


# ---------------------------------------------------------------- páginas
def page_semaforo(m, gap_real):
    st.header("Semáforo del sistema")
    concept_cards([
        ("🟢", "Estable", "Índice bajo el percentil inicial. Significa menor presión relativa dentro de esta historia; puede haber otros riesgos."),
        ("🟡", "Tensión", "Índice entre ambos cortes: las señales combinadas son más altas que en la mayoría de meses estables."),
        ("🔴", "Crisis relativa", "Índice en el tramo superior de la muestra. Es una etiqueta estadística, no un diagnóstico oficial de crisis."),
    ])
    model_flow("Cómo nace el semáforo", [
        ("🏦", "RIB + depósitos", "Caída anual de reservas y cambio a 6 meses de la bolivianización neutral."),
        ("🧮", "Índice + cortes", "Estandarizamos ambas señales, promediamos y aplicamos percentiles ajustables."),
        ("🚦", "Estado mensual", "Verde, ámbar o rojo muestran posición relativa frente a toda la historia."),
    ])
    with st.expander("🧸 ¿Qué miden las dos señales?"):
        concept_cards([
            ("🏦", "RIB", "Reservas internacionales brutas: valor de activos externos del BCB. Una caída anual suma presión al índice."),
            ("💰", "Depósitos MN/ME", "MN son bolivianos; ME es moneda extranjera. Su proporción indica en qué moneda se mantienen los saldos."),
            ("🪄", "Bolivianización neutral", "Calculamos el cambio manteniendo fijo el tipo de cambio; así se quita el efecto contable de valoración."),
        ])
        example("Ejemplo de RIB", "Si pasan de 4.000 a 3.600 millones de USD en un año, bajaron cerca del 10 %. Eso aporta presión, pero no revela por qué bajaron.")
    with st.expander("Umbrales de los estados (decisión del analista)"):
        c1, c2 = st.columns(2)
        q1 = c1.slider("Percentil de inicio de **Tensión**", 0.40, 0.80, 0.60, 0.01)
        q2 = c2.slider("Percentil de inicio de **Crisis**", 0.80, 0.97, 0.85, 0.01)
    ci = mk.stress_index(m)
    states = mk.classify(ci["indice"], (q1, q2))
    fit = mk.fit_markov(states)
    cur = int(states.iloc[-1])
    t1, t2 = states.attrs["umbrales"]

    st.markdown("#### Lectura del último mes")
    st.write("El estado resume dónde cae el índice frente a su propia historia. Los componentes **z** indican cuántas desviaciones típicas está cada señal por encima o debajo de su promedio; un valor positivo aporta más presión.")
    a, b, c = st.columns([1.2, 1, 1.6])
    a.markdown(f"<div style='background:{COLORS[cur]};color:#173e47;padding:18px;border-radius:22px;text-align:center;box-shadow:0 12px 26px rgba(45,93,112,.12)'>"
               f"<div style='font-size:14px'>Estado a {states.index[-1]:%b %Y}</div>"
               f"<div style='font-size:34px;font-weight:800'>{mk.ESTADOS[cur]}</div></div>", unsafe_allow_html=True)
    b.metric("Índice de estrés", f"{ci['indice'].iloc[-1]:.2f}")
    b.caption(f"Umbral tensión {t1:.2f} · crisis {t2:.2f}")
    comp = ci.drop(columns="indice").iloc[-1]
    c.markdown("**Qué lo explica** (puntos z; + = más estrés)")
    componentes = comp.rename(index={"reservas": "Caída anual de reservas (RIB)",
                                   "bolivianizacion": "Cambio neutral de bolivianización (depósitos MN/ME)"})
    c.dataframe(componentes.rename("z").round(2).to_frame(), width="stretch")
    result_card("Qué dice el color de hoy",
                f"{mk.ESTADOS[cur]}: índice {ci['indice'].iloc[-1]:.2f}. "
                f"Con estos cortes, tensión empieza en {t1:.2f} y crisis relativa en {t2:.2f}. "
                "El color cambia si mueves los umbrales; es una clasificación de la muestra, no una alerta oficial.")
    st.caption("Los estados son **relativos a la historia 1989-hoy** (percentiles del índice): «Crisis» significa que el índice "
               "está en el tramo más alto de su historia, no es un diagnóstico de crisis. "
               "La brecha se analiza por separado para conservar los mismos componentes en toda la serie.")

    fig = go.Figure(); shade_states(fig, states)
    line(fig, ci.index, ci["indice"], "Índice mensual", line=dict(color="#0c644a", width=3.6))
    fig.add_trace(go.Scatter(x=[ci.index[-1]], y=[ci["indice"].iloc[-1]], name="Último mes",
                             mode="markers", marker=dict(size=14, color="#eab447", line=dict(color=PINE, width=2))))
    fig.add_hline(y=t1, line_color=COLORS[1], line_width=2, line_dash="dash", annotation_text="Inicio tensión")
    fig.add_hline(y=t2, line_color=COLORS[2], line_width=2, line_dash="dash", annotation_text="Inicio crisis")
    fig.update_layout(height=390, margin=dict(l=10, r=10, t=45, b=10), title="Índice de estrés y estados (verde/ámbar/rojo)",
                      yaxis_title="Índice estandarizado")
    note("Cómo leer la serie", "La línea verde intensa es el índice mensual y el punto dorado marca el dato más reciente. El fondo cambia de color según el estado; las líneas punteadas muestran los umbrales ajustables. El índice usa dos señales en toda la historia. P2P significa operaciones entre personas y su brecha se estudia aparte porque no existe para todos los años.")
    chart(st, fig)

    c1, c2 = st.columns(2)
    model_flow("Modelo de Markov · ¿qué pasa después de cada color?", [
        ("📅", "Estados pasados", "Tomamos pares de meses consecutivos: de qué color se pasó a cuál."),
        ("🔁", "Matriz de transición", "Cada fila reparte en probabilidades los siguientes colores observados."),
        ("🔮", "Horizontes", "Calculamos la distribución a 1, 3 y 6 meses bajo probabilidades constantes."),
    ])
    probs = mk.forecast_state_probs(fit.P, cur, (1, 3, 6))
    fb = go.Figure()
    for i, name in enumerate(mk.ESTADOS):
        fb.add_bar(x=[f"{h} mes(es)" for h in probs], y=[probs[h][i] for h in probs], name=name, marker_color=COLORS[i])
    fb.update_layout(barmode="stack", height=320, title="Probabilidad de estar en cada estado", yaxis_tickformat=".0%",
                     margin=dict(l=10, r=10, t=40, b=10))
    chart(c1, fb)
    hm = go.Figure(go.Heatmap(z=fit.P, x=mk.ESTADOS, y=mk.ESTADOS, colorscale=[[0, "#e7eee3"], [1, PINE]], zmin=0, zmax=1,
                              text=np.round(fit.P, 2), texttemplate="%{text}"))
    hm.update_layout(height=320, title="Matriz de transición mensual P (fila = desde)", yaxis_autorange="reversed",
                     margin=dict(l=10, r=10, t=40, b=10))
    chart(c2, hm)
    result_card("Cómo leer Markov",
                f"Desde el estado actual, el modelo asigna {probs[1][0]:.0%} a Estable, "
                f"{probs[1][1]:.0%} a Tensión y {probs[1][2]:.0%} a Crisis relativa dentro de un mes. "
                "Son frecuencias históricas condicionadas al estado, no certezas.")

    st.markdown("#### Qué significan las probabilidades")
    st.write("La letra **π (pi)** de la tabla se llama *distribución estacionaria*: es la proporción teórica de meses en cada estado si las probabilidades de transición no cambiaran durante mucho tiempo. **Permanencia media** estima cuántos meses seguidos duraría un estado. Son resultados del modelo de Markov, no porcentajes garantizados del futuro.")
    tbl = pd.DataFrame({"Estado": mk.ESTADOS, "Largo plazo π (pi)": fit.stationary,
                        "Permanencia media (meses)": fit.sojourn})
    st.dataframe(tbl.style.format({"Largo plazo π (pi)": "{:.1%}", "Permanencia media (meses)": "{:.1f}"}), width="stretch", hide_index=True)
    ind, o2 = mk.test_independence(fit.counts), mk.test_second_order(states)
    st.caption(f"Propiedad de Markov: independencia χ² p={ind['p_valor']:.2g}; orden 1 vs 2 (LR) p={o2['p_valor']:.2g}. "
               "Con p<0,05 en el segundo contraste la cadena de primer orden es una aproximación.")
    st.markdown("**Validación con episodios conocidos**")
    st.write("Comparamos los estados calculados con períodos históricos definidos antes de mirar la tabla. **Bonanza 2006–2013** significa aquí una etapa con mayor entrada de divisas y acumulación de reservas, que sirve como referencia para ver si el índice marca menos tensión. No es una etiqueta estadística creada por Markov. Cada fila indica qué porcentaje de meses del episodio cayó en cada estado.")
    st.dataframe(mk.episode_table(states).style.format({k: "{:.0%}" for k in mk.ESTADOS}), width="stretch", hide_index=True)
    st.markdown("**Robustez a los umbrales**")
    st.write("Esta tabla repite la clasificación con otros cortes. Si el diagnóstico cambia mucho, la lectura del semáforo depende de una elección del analista.")
    st.dataframe(mk.robustness(ci["indice"]).round(2), width="stretch", hide_index=True)
    st.info(DISCLAIMER)


def page_brecha(m, d, gap_df, is_demo):
    st.header("Brecha cambiaria")
    concept_cards([
        ("🤝", "¿Qué es P2P?", "Intercambio entre usuarios. Aquí usamos la mediana de anuncios vinculados a USDT; no son compras ejecutadas ni billetes físicos."),
        ("↔️", "¿Qué es la brecha?", "Diferencia porcentual entre ese precio P2P y la referencia oficial comparable: 100 × (P2P/oficial − 1)."),
        ("🌬️", "¿Qué es disiparse?", "Una desviación de la brecha se reduce con el tiempo. Vida media es el tiempo para reducirla a la mitad bajo AR(1)."),
    ])
    model_flow("Del precio a la pregunta de investigación", [
        ("💬", "Anuncios P2P", "Mediana diaria de precios anunciados para USDT."),
        ("🏛️", "Referencia BCB", "Tipo comparable del BCB para la misma fecha."),
        ("📏", "Brecha porcentual", "Si P2P es Bs 12 y oficial Bs 10, la brecha es 20 %."),
    ])
    with st.expander("🧮 Prueba la fórmula con un ejemplo hipotético"):
        left, right = st.columns(2)
        precio_oficial = left.slider("Referencia oficial del ejemplo (Bs/USD)", 5.0, 20.0, 10.0, 0.1)
        precio_p2p = right.slider("Precio P2P del ejemplo (Bs/USD)", 5.0, 30.0, 12.0, 0.1)
        brecha_ejemplo = 100 * (precio_p2p / precio_oficial - 1)
        result_card("Brecha del ejemplo",
                    f"100 × ({precio_p2p:.1f} ÷ {precio_oficial:.1f} − 1) = {brecha_ejemplo:+.1f} %. "
                    "Estos precios son hipotéticos y solo enseñan cómo funciona la fórmula.")
    st.markdown("#### Tres etapas del tipo de cambio")
    st.write("El gráfico separa la venta fija del Bolsín, el valor referencial publicado entre diciembre de 2025 y mayo de 2026 y el oficial flexible desde junio de 2026. Cada línea procede del Excel semanal del BCB.")
    t = m[["tc_fijo_bolsin", "tc_referencial_venta", "tc_oficial"]]["2022":]
    fig = go.Figure()
    for c, n in zip(t.columns, ["Fijo (Bolsín)", "Referencial (venta)", "Oficial flexible"]):
        fig.add_trace(go.Scatter(x=t.index, y=t[c], name=n, mode="lines+markers"))
    fig.update_layout(height=300, title="Tres regímenes del tipo de cambio (datos oficiales del BCB, Bs/USD)",
                      margin=dict(l=10, r=10, t=40, b=10))
    chart(st, fig)
    if gap_df.empty or len(gap_df) < gp.MIN_OBS:
        st.warning(f"Todavía no hay historial suficiente del dólar paralelo (se necesitan ≥{gp.MIN_OBS} días). "
                   "Para activarlo: `python -m bcb_pipeline collect --loop` (recolector propio) y/o "
                   "`python -m bcb_pipeline import-pdf HISTORICO.pdf` (tabla de activos virtuales del BCB). "
                   "También puedes activar los **datos DEMO** en la barra lateral para ver la pantalla.")
        return
    if is_demo:
        st.error("🧪 **DATOS DEMO SIMULADOS** — no son cotizaciones reales; sirven solo para ver cómo luce la pantalla.")
    else:
        st.caption(f"Fuente del paralelo: **{gap_df['fuente_p2p'].iloc[0]}**; "
                   "oficial diario: BCB (TCO) desde 29-jun-2026. La mediana P2P es un precio anunciado, no una transacción ejecutada.")
    st.markdown("#### Precio observado: P2P y oficial")
    st.write("La línea P2P es la mediana histórica de anuncios de paralelo.bo: un precio central entre varias ofertas, no una operación ejecutada. La oficial combina la referencia mensual y el TCO diario del BCB desde el régimen flexible. Se muestran en Bs por USD de referencia. El PDF de activos virtuales y el recolector DolarApi no se empalman con esta mediana.")
    fig = go.Figure()
    line(fig, gap_df.index, gap_df["oficial"], "Oficial (referencia)"); line(fig, gap_df.index, gap_df["paralelo"], "Paralelo (USDT)")
    fig.update_layout(height=300, title="Oficial vs. paralelo (Bs/USD)", margin=dict(l=10, r=10, t=40, b=10))
    chart(st, fig)
    if is_demo:
        result_card("Vista de ejemplo", "La serie es simulada. Los resultados formales H1, H3 y H5 requieren al menos 30 días de P2P observado y aquí se ocultan.")
        return

    st.markdown("#### H1 · ¿Cuánto tarda en disiparse una brecha?")
    model_flow("H1 · Persistencia de la brecha", [
        ("📆", "Brecha de ayer y hoy", "Usamos días consecutivos de la muestra que elijas."),
        ("🌀", "AR(1) + ADF", "AR(1) mide persistencia φ; ADF comprueba evidencia de retorno a un nivel estable."),
        ("⏳", "Vida media", "Si 0 < φ < 1, indica días para que una desviación se reduzca a la mitad."),
    ])
    scope = st.radio("Muestra para el AR(1)", ["Régimen flexible (desde 29-jun-2026)", "Toda la serie"], horizontal=True)
    g = gap_df["brecha_pct"]
    if scope.startswith("Régimen"):
        g = g[g.index >= data.FECHA_FLEXIBLE]
    r = gp.ar1_gap(g)
    if not r["ok"]:
        st.info(r["motivo"])
    else:
        st.write("Estas cifras se recalculan con la muestra seleccionada. La **brecha media de largo plazo** es el nivel al que apunta el AR(1) bajo sus supuestos; no es una meta oficial.")
        c = st.columns(4)
        c[0].metric("φ (fi: persistencia diaria)", f"{r['phi']:.3f}")
        c[0].caption(f"Margen aproximado: ± {1.96 * r['se_phi']:.3f}")
        c[1].metric("Vida media de la brecha", f"{r['vida_media']:.1f} días" if np.isfinite(r["vida_media"]) else "∞")
        c[2].metric("Brecha media de largo plazo", f"{r['media_larga']:.2f}%")
        c[3].metric("ADF (p)", f"{r['adf']['p_valor']:.3f}", "estacionaria" if r["adf"]["estacionaria_5%"] else "no estacionaria", delta_color="off")
        result_card("Lectura de H1",
                    f"φ = {r['phi']:.3f}; "
                    + (f"la mitad de una desviación tarda unos {r['vida_media']:.1f} días bajo el modelo. "
                       if np.isfinite(r['vida_media']) else "el modelo no da una vida media finita. ")
                    + f"ADF p = {r['adf']['p_valor']:.3g}. La vida media se refiere a una desviación, no a que la brecha total llegue a cero.")
        note("¿Qué es la brecha y banda esperada?", "La línea muestra cada brecha observada. La franja marca un rango habitual alrededor del promedio de largo plazo calculado por el AR(1), usando su variación estimada. No es un límite oficial ni un pronóstico preciso para cada día. Si la línea sale de la franja, el dato es poco habitual para ese modelo; no demuestra una crisis.")
        fg = go.Figure(); lo, hi = r["banda95"]
        fg.add_hrect(y0=lo, y1=hi, fillcolor=MOSS, opacity=0.16, line_width=0)
        line(fg, g.index, g, "Brecha %", line=dict(color=PINE))
        fg.update_layout(height=300, title="Brecha (%) y banda esperada al 95% (AR(1))", margin=dict(l=10, r=10, t=40, b=10))
        chart(st, fg)
    st.markdown("#### H5 · ¿Qué mercado se mueve primero?")
    model_flow("H5 · ¿Qué serie se adelanta?", [
        ("📈", "Retornos diarios", "Cambios relativos de P2P y oficial en días hábiles comunes."),
        ("🔎", "Rezagos + Granger", "Comparamos movimientos desplazados y poder predictivo adicional."),
        ("🧭", "Adelanto observado", "k positivo apunta a P2P antes del oficial; no demuestra causalidad."),
    ])
    ll = gp.lead_lag(gap_df["paralelo"], gap_df["oficial"])
    if ll["ok"]:
        cc = ll["cc"]; fl = go.Figure(go.Bar(x=cc["k"], y=cc["corr"], marker_color=MOSS))
        fl.add_hline(y=cc.attrs["banda95"], line_dash="dash", line_color=GOLD); fl.add_hline(y=-cc.attrs["banda95"], line_dash="dash", line_color=GOLD)
        fl.update_layout(height=260, title="Correlación cruzada de retornos (k>0: el paralelo se adelanta al oficial)", margin=dict(l=10, r=10, t=40, b=10))
        chart(st, fl)
        fwd = ll.get("granger_par→of", {}).get(1)
        rev = ll.get("granger_of→par", {}).get(1)
        lead = ("P2P aparece antes del oficial" if ll["rezago_max"] > 0 else
                "el oficial aparece antes del P2P" if ll["rezago_max"] < 0 else
                "ambas series se mueven el mismo día")
        result_card("Lectura de H5",
                    f"La mayor asociación aparece en k={ll['rezago_max']:+d} día(s) hábil(es), "
                    f"con correlación {ll['corr_max']:.2f}: {lead} en este rezago. "
                    + (f"Granger P2P→oficial p={fwd:.3g}; un p pequeño indica predicción adicional. "
                       if fwd is not None else "")
                    + "El adelanto no demuestra causalidad económica.")
        if fwd is not None and rev is not None:
            st.write("**Resultado H5.** Una correlación alta señala movimientos relacionados al rezago indicado. Un valor p pequeño en Granger indica capacidad predictiva adicional en esta muestra; puede reflejar horarios de publicación u otros factores comunes.")
            st.caption(f"H5: {ll['n']} retornos hábiles, k={ll['rezago_max']}, correlación={ll['corr_max']:.3f}; "
                       f"Granger lag 1 paralelo→oficial p={fwd:.3g}, oficial→paralelo p={rev:.3g}. "
                       "La hora de publicación puede explicar el adelanto; Granger no demuestra causalidad.")
    else:
        st.caption(ll["motivo"])
    st.markdown("#### H3 · ¿Cambió la volatilidad del P2P?")
    model_flow("H3 · Comparar variabilidad", [
        ("〰️", "Retornos P2P", "Cambios diarios de una mediana con metodología comparable."),
        ("⚖️", "Antes vs. después", "Comparamos dispersión a ambos lados del 29 de junio de 2026 con Levene."),
        ("📊", "Razón y valor p", "Razón > 1 señala mayor variabilidad después; p evalúa igualdad de varianzas."),
    ])
    ret = gp.daily_returns(gap_df["paralelo"])
    ret = ret[(ret.index >= "2026-05-04") & (ret.index <= "2026-09-03")]
    vol = gp.volatility_by_regime(ret, str(data.FECHA_FLEXIBLE.date()))
    if vol["ok"]:
        result_card("Lectura de H3",
                    f"La volatilidad diaria pasó de {vol['sd_antes']:.2%} a {vol['sd_despues']:.2%}; "
                    f"razón {vol['razon']:.2f} y Levene p={vol['levene_p']:.3g}. "
                    "Describe una diferencia entre períodos; no atribuye su causa al cambio oficial.")
        st.write("**Resultado H3.** La razón compara la dispersión después frente a antes; mayor que 1 significa más variabilidad. El valor p de Levene evalúa si la diferencia es compatible con varianzas iguales.")
        st.caption(f"H3, mediana P2P con método comparable (4-may a 3-sep-2026): "
                   f"σ diaria antes {vol['sd_antes']:.2%} (n={vol['n_antes']}), "
                   f"después {vol['sd_despues']:.2%} (n={vol['n_despues']}), "
                   f"razón {vol['razon']:.2f}; Levene p={vol['levene_p']:.3g}.")
    else:
        st.info("H3 aún no tiene suficientes retornos diarios comparables antes y después del cambio de régimen.")


def page_reservas(m):
    st.header("Reservas y depósitos")
    concept_cards([
        ("🏦", "RIB", "Valor de divisas, oro monetario y otros activos externos del BCB; no equivale a billetes guardados."),
        ("💰", "Depósitos ME", "Saldos bancarios denominados en moneda extranjera. Su cambio describe el monto, no la causa."),
        ("🪙", "Base monetaria", "Dinero emitido y reservas bancarias en el BCB, expresado en bolivianos."),
    ])
    model_flow("Pronóstico mensual", [
        ("🗓️", "Serie del BCB", "Eliges RIB, depósitos ME, base monetaria o IPC y un horizonte."),
        ("🧩", "SARIMA", "Aprende dependencia entre meses y, si ayuda, patrones de 12 meses."),
        ("📈", "Pronóstico + banda", "La línea es la estimación y la franja un intervalo bajo el modelo."),
    ])
    opts = {"rib": "Reservas internacionales brutas", "depositos_me": "Depósitos en moneda extranjera",
            "base_monetaria": "Base monetaria", "ipc": "IPC"}
    c1, c2 = st.columns([2, 1])
    col = c1.selectbox("Variable", list(opts), format_func=lambda k: opts[k])
    steps = c2.slider("Horizonte (meses)", 3, 18, 12)
    selected = next(item for item in VARIABLES if item[0] == col)
    note(f"{opts[col]} · modelo SARIMA", f"{selected[4]} El gráfico toma el historial mensual del Excel del BCB y ajusta un SARIMA a logaritmos desde 2005. Este modelo usa patrones propios de meses anteriores, diferencias para estabilizar la serie y, si ayuda, una parte estacional de 12 meses. La línea futura es una estimación y la franja muestra un intervalo del 95 % bajo el modelo.")
    r = get_sarima(m, col, steps)
    y, f = np.exp(r["y"]), r["forecast"]
    fig = go.Figure(); h = y.iloc[-96:]
    line(fig, h.index, h, "Observado", line=dict(color=PINE))
    fig.add_trace(go.Scatter(x=list(f.index) + list(f.index[::-1]), y=list(f["sup"]) + list(f["inf"][::-1]),
                             fill="toself", fillcolor="rgba(70,108,80,.2)", line=dict(width=0), name="IC 95%"))
    line(fig, f.index, f["media"], "Pronóstico SARIMA", line=dict(color=GOLD))
    fig.update_layout(height=380, title=f"{data.NOMBRES[col]} — SARIMA{r['order']}x{r['sorder']}", margin=dict(l=10, r=10, t=40, b=10))
    chart(st, fig)
    result_card("Qué proyecta SARIMA",
                f"Para {opts[col].lower()}, el último dato observado es {y.iloc[-1]:,.1f} y la estimación a "
                f"{steps} meses es {f['media'].iloc[-1]:,.1f} ({selected[3]}). "
                "La franja muestra incertidumbre bajo el modelo; cambios de régimen pueden dejarla corta.")
    dg = r["diag"]
    st.write("**Diagnóstico del modelo.** Ljung–Box revisa si aún quedan patrones temporales en los errores; Jarque–Bera examina su forma. Un valor p bajo advierte que los supuestos del pronóstico o de sus intervalos pueden fallar.")
    st.caption(f"Diagnóstico: Ljung-Box p(12)={dg['ljung_box_p_12']:.3f}, p(24)={dg['ljung_box_p_24']:.3f}; Jarque-Bera p={dg['jarque_bera_p']:.3g}. "
               + ("Residuos sin autocorrelación." if dg["residuos_blancos_5%"] else "⚠️ Hay autocorrelación residual: tome los intervalos con cautela."))
    res = get_results()
    if res and col in res["sarima"] and "validacion" in res["sarima"][col]:
        with st.expander("Validación con ventana móvil (últimos 24 orígenes)"):
            st.write("Se simula una decisión tomada en distintos meses del pasado: se pronostica sin mirar meses posteriores y se compara con lo que ocurrió. **MAPE** es error porcentual medio (menor es mejor); **cobertura IC95** es la parte de observaciones que cayó dentro del intervalo del 95 %. Se contrasta con un pronóstico ingenuo y Holt–Winters.")
            v = pd.DataFrame(res["sarima"][col]["validacion"])
            piv = v.pivot_table(index="h", columns="modelo", values="MAPE_%").round(2)
            piv["cobertura IC95 SARIMA"] = v[v.modelo == "sarima"].set_index("h")["cobertura_IC95"].round(2)
            st.dataframe(piv, width="stretch")
            st.caption("MAPE en %. Si el ingenuo (último valor) gana, el modelo no aporta en ese horizonte.")

    if col == "rib":
        st.subheader("Probabilidad de que las reservas crucen un umbral (Monte Carlo, GBM)")
        model_flow("Escenario de reservas", [
            ("🏦", "RIB reciente", "Se estiman variación media y volatilidad mensual históricas."),
            ("🎲", "GBM + Monte Carlo", "Se dibujan muchas trayectorias posibles hasta el mes elegido."),
            ("🎯", "Cruce de umbral", "Se cuenta qué parte termina o pasa alguna vez bajo tu línea de referencia."),
        ])
        example("Ejemplo de umbral", "Si eliges 3.500 millones de USD y seis meses, el simulador cuenta cuántas trayectorias terminan por debajo de 3.500 y cuántas cruzan ese nivel en cualquier mes. Sirve para comparar escenarios cuando cambias plazo o volatilidad; el número 3.500 es una elección para el ejercicio.")
        s0 = float(m["rib"].iloc[-1])
        c1, c2, c3 = st.columns(3)
        th = c1.slider("Umbral (MM USD)", 1500, 5000, 3500, 100)
        hz = c2.slider("Horizonte (meses)", 1, 12, 6)
        sm = c3.slider("Multiplicador de volatilidad", 0.5, 2.0, 1.0, 0.1)
        rs = sim.reserves_simulation(m["rib"], hz, float(th), sigma_mult=sm)
        st.write("**Cómo leer las probabilidades.** La primera mira solo el último mes simulado; la segunda cuenta cualquier cruce durante el trayecto. La segunda puede ser mayor porque incluye cruces temporales.")
        k = st.columns(3)
        k[0].metric("Nivel actual", f"{s0:,.0f}"); k[1].metric("P(terminar bajo el umbral)", f"{rs['p_terminal']:.1%}")
        k[2].metric("P(cruzarlo algún mes)", f"{rs['p_cruce']:.1%}")
        result_card("Cómo leer el escenario",
                    f"Con umbral de {th:,.0f} millones USD y {hz} mes(es), "
                    f"{rs['p_terminal']:.1%} de las trayectorias terminan debajo y {rs['p_cruce']:.1%} lo cruzan alguna vez. "
                    "El umbral es elegido para este ejercicio, no es un mínimo oficial.")
        fan = rs["fan"]; x = list(range(len(fan))); fm = go.Figure()
        fm.add_trace(go.Scatter(x=x + x[::-1], y=list(fan.p95) + list(fan.p5[::-1]), fill="toself", fillcolor="rgba(70,108,80,.15)", line=dict(width=0), name="5–95%"))
        fm.add_trace(go.Scatter(x=x + x[::-1], y=list(fan.p75) + list(fan.p25[::-1]), fill="toself", fillcolor="rgba(70,108,80,.3)", line=dict(width=0), name="25–75%"))
        line(fm, x, fan.p50, "Mediana", line=dict(color=PINE)); fm.add_hline(y=th, line_dash="dash", line_color=GOLD)
        fm.update_layout(height=320, xaxis_title="meses", margin=dict(l=10, r=10, t=30, b=10))
        note("Qué muestra el abanico", "La línea central es la mediana simulada. Las franjas muestran rangos centrales del 50 % y del 90 % de las trayectorias; la línea punteada es el umbral que elegiste.")
        chart(st, fm)
        st.caption(f"GBM con μ={rs['params']['mu']:.2%} y σ={rs['params']['sigma']:.2%} mensuales (últimos {rs['params']['n']} meses). "
                   "Supone retornos independientes y volatilidad constante: es un escenario, no una predicción.")
    if col == "depositos_me":
        with st.expander("⚠️ Efecto de valoración en la bolivianización"):
            st.write("**Bolivianización** es la proporción de depósitos en bolivianos. El gráfico compara el cociente calculado con un tipo de cambio que cambia y con uno fijo de Bs 6,96. Si divergen, parte del movimiento viene de cómo se convierten saldos, no de una decisión nueva de depositar en dólares.")
            t = m["2022":]; fb = go.Figure()
            line(fb, t.index, data.bolivianizacion_tc_vigente(m)["2022":], "A tipo de cambio vigente")
            line(fb, t.index, data.bolivianizacion_tc_fijo(m)["2022":], "A tipo de cambio constante (6,96)")
            fb.update_layout(height=280, margin=dict(l=10, r=10, t=30, b=10)); chart(st, fb)
            st.caption("El BCB convierte los depósitos en bolivianos a USD con el tipo de cambio vigente: al subir de 6,96 a ~12, "
                       "la bolivianización medida al tipo vigente cae por **valoración**, aunque los depósitos en dólares no aumentaron. "
                       "(La cifra oficial del BCB usa otra definición y no se mezcla aquí.)")
    st.info(DISCLAIMER)


def page_inflacion(m):
    st.header("Inflación")
    concept_cards([
        ("🛒", "IPC", "Índice del costo de una canasta de consumo, con base 2016=100. Es un nivel de precios."),
        ("📅", "Inflación 12 meses", "Cambio porcentual del IPC respecto del mismo mes del año anterior."),
        ("🐢", "Si baja la inflación", "Los precios pueden seguir subiendo, pero a menor ritmo. El IPC no tiene que caer."),
    ])
    model_flow("Del dato al pronóstico", [
        ("🛒", "IPC mensual", "Serie observada y patrón de los últimos años."),
        ("🧩", "Descomposición + SARIMA", "Separa tendencia, estación y residuo; después proyecta el nivel."),
        ("🔭", "IPC e inflación", "El IPC proyectado se compara con 12 meses atrás para obtener inflación implícita."),
    ])
    st.write("**Lectura de los primeros gráficos.** A la izquierda está el nivel del IPC; a la derecha su variación interanual. Ambos proceden de las series mensuales del Excel del BCB.")
    s = m["ipc"][m.index >= "2005"]
    c1, c2 = st.columns(2)
    f1 = go.Figure(); line(f1, s.index, s, "IPC", line=dict(color=PINE)); f1.update_layout(height=260, title="IPC", margin=dict(l=10, r=10, t=40, b=10))
    chart(c1, f1)
    f2 = go.Figure(); i12 = m["inflacion_12m"]["2005":]; line(f2, i12.index, i12, "Inflación 12m %")
    f2.update_layout(height=260, title="Inflación a 12 meses (%)", margin=dict(l=10, r=10, t=40, b=10)); chart(c2, f2)
    st.markdown("#### Descomposición de la serie")
    note("Modelo de descomposición multiplicativa", "Separamos el IPC en tendencia de largo plazo, patrón que se repite cada año y variación no explicada. Sirve para ver si hay estacionalidad; no identifica por sí solo la causa económica de la inflación.")
    dec = fc.decompose(s, "multiplicative")
    fd = go.Figure()
    for i, (n, v) in enumerate((("Tendencia", dec.trend), ("Estacional", dec.seasonal), ("Residuo", dec.resid))):
        fd.add_trace(go.Scatter(x=v.index, y=v, name=n, yaxis="y" if i == 0 else f"y{i + 1}"))
    fd.update_layout(height=420, title="Descomposición multiplicativa del IPC",
                     yaxis=dict(domain=[0.68, 1]), yaxis2=dict(domain=[0.35, 0.62]), yaxis3=dict(domain=[0, 0.29]),
                     margin=dict(l=10, r=10, t=40, b=10))
    chart(st, fd)
    st.write("La **fuerza de estacionalidad** resume cuánto de la variación residual se explica por el patrón anual. Un valor cercano a cero sugiere que ese patrón ayuda poco.")
    st.caption(f"Fuerza de la estacionalidad: {fc.seasonal_strength(s):.2f} (≥0,64 sería fuerte). "
               "La inflación boliviana está dominada por la tendencia y los quiebres, no por un ciclo anual.")
    result_card("Patrón anual del IPC",
                f"La fuerza estacional calculada es {fc.seasonal_strength(s):.2f}. "
                "Cuanto más se acerca a cero, menos explica el patrón que se repite cada año.")
    r = get_sarima(m, "ipc", 12)
    f = r["forecast"]["media"]
    full = pd.concat([m["ipc"], f])
    yoy = (full / full.shift(12) - 1).loc[f.index] * 100
    st.subheader("Pronóstico del IPC y su inflación a 12 meses implícita")
    note("SARIMA frente a Holt–Winters", "SARIMA proyecta el IPC a partir de su dependencia temporal y de patrones de 12 meses. Calculamos la inflación implícita comparando cada IPC proyectado con el de un año antes. Holt–Winters suaviza los datos recientes y actualiza nivel, tendencia y patrón anual; sirve como comparación y aquí tuvo mejor error reciente para IPC.")
    st.dataframe(pd.DataFrame({"IPC pronosticado": f.round(2), "IC inf": r["forecast"]["inf"].round(2),
                               "IC sup": r["forecast"]["sup"].round(2), "Inflación 12m implícita %": yoy.round(1)}).head(12), width="stretch")
    result_card("Lectura del pronóstico",
                f"A 12 meses, SARIMA estima un IPC de {f.iloc[-1]:.1f} y una inflación interanual implícita "
                f"de {yoy.iloc[-1]:.1f} %. Son resultados del modelo, sujetos a sus supuestos.")
    st.caption("En la validación reciente, Holt-Winters pronosticó el IPC mejor que SARIMA y los intervalos fueron cortos (quiebre de régimen).")


def page_simulador(m, d, collector):
    st.header("Simulador de riesgo cambiario")
    st.error(DISCLAIMER)
    concept_cards([
        ("💵", "Monto y plazo", "Defines cuántos USD necesitarías y en cuántos días."),
        ("🌊", "Volatilidad", "Mide el tamaño habitual de las variaciones diarias del tipo elegido."),
        ("🎯", "Percentil 95", "Costo que solo el 5 % de escenarios simulados supera bajo estos supuestos."),
    ])
    model_flow("Así se construye el escenario", [
        ("🎚️", "Tus controles", "Monto, tipo inicial, días, deriva y volatilidad."),
        ("🎲", "GBM · Monte Carlo", "20.000 trayectorias matemáticas de precios futuros."),
        ("💸", "Costo en Bs", "Percentiles del costo futuro y diferencia frente al costo de hoy."),
    ])
    st.write("**Modelo GBM y Monte Carlo.** El movimiento browniano geométrico genera 20.000 posibles tipos de cambio futuros. **Deriva** es el cambio promedio diario supuesto; **volatilidad** es el tamaño habitual de los movimientos. El usuario puede tomar esta última del oficial BCB, de su recolector P2P si tiene suficientes días, o fijarla manualmente.")
    c1, c2 = st.columns(2)
    usd = c1.number_input("Monto en dólares (USD)", 100.0, 10_000_000.0, 10_000.0, 500.0)
    days = c2.slider("Plazo (días)", 7, 365, 90)
    fuente = st.radio("Fuente de la volatilidad", ["Oficial BCB desde ago-2026", "P2P propio (recolector)", "Manual"], horizontal=True)
    s0, mu, sig, nota = None, 0.0, None, ""
    if fuente.startswith("Oficial"):
        p = sim.fx_params(data.official_points(m, d))
        if p.get("ok"):
            s0, sig, nota = p["s0"], p["sigma_diario"], f"σ estimada con {p['n']} variaciones diarias del TCO (excluye el salto jun→jul-2026)."
    elif fuente.startswith("P2P"):
        if len(collector) >= gp.MIN_OBS:
            p = sim.fx_params(collector["p2p_venta"].dropna())
            if p.get("ok"):
                s0, sig, nota = p["s0"], p["sigma_diario"], f"σ estimada con {p['n']} días del recolector."
        else:
            st.warning("Aún no hay ≥30 días de datos P2P propios; use otra fuente.")
    if s0 is None:
        s0 = float(data.official_points(m, d).iloc[-1]) if len(data.official_points(m, d)) else 12.0
        sig = st.slider("σ diaria (%)", 0.05, 3.0, 0.5, 0.05) / 100
    c1, c2 = st.columns(2)
    s0 = c1.number_input("Tipo de cambio inicial (Bs/USD)", 5.0, 30.0, float(round(s0, 2)), 0.01)
    mu = c2.slider("Deriva diaria supuesta (%)", -0.20, 0.20, 0.0, 0.01) / 100
    if nota:
        st.caption(nota + " **Rango indicativo; sensible a cambios de régimen.**")
    out = sim.fx_cost_simulation(usd, days, s0, mu, sig)
    st.write("**Cómo leer el resultado.** 'Costo hoy' usa el tipo inicial. La mediana divide los escenarios futuros en dos mitades; el percentil 95 es un costo que solo el 5 % de trayectorias simuladas supera bajo estos supuestos. La diferencia frente a hoy es un riesgo indicativo.")
    k = st.columns(4)
    k[0].metric("Costo hoy (Bs)", f"{out['hoy']:,.0f}")
    k[1].metric("Percentil 5", f"{out['p5']:,.0f}"); k[2].metric("Mediana", f"{out['p50']:,.0f}")
    k[3].metric("Percentil 95", f"{out['p95']:,.0f}", f"{out['var95_extra']:+,.0f} vs hoy", delta_color="inverse")
    result_card("Qué significa el extremo alto",
                f"Con los controles actuales, el costo hoy es Bs {out['hoy']:,.0f}; el percentil 95 "
                f"del costo futuro es Bs {out['p95']:,.0f}. Son escenarios bajo los supuestos elegidos, no cotizaciones.")
    note("Distribución de costos", "Cada barra agrupa simulaciones con costos parecidos al final del plazo. Las líneas punteadas ubican el costo actual y los percentiles 5, 50 y 95. El ancho refleja el supuesto de volatilidad que elegiste.")
    fh = go.Figure(go.Histogram(x=out["sims"], nbinsx=60, marker_color=MOSS))
    for v, n in ((out["p5"], "P5"), (out["p50"], "P50"), (out["p95"], "P95"), (out["hoy"], "Hoy")):
        fh.add_vline(x=v, line_dash="dash", annotation_text=n)
    fh.update_layout(height=320, title=f"Costo en Bs de USD {usd:,.0f} dentro de {days} días (20.000 simulaciones)", margin=dict(l=10, r=10, t=40, b=10))
    chart(st, fh)


def page_alertas(m):
    st.header("Alertas")
    concept_cards([
        ("📆", "Dato atrasado", "El último mes del BCB queda a más de 75 días de hoy."),
        ("🚦", "Cambio de color", "El índice cruza un corte del semáforo de un mes al siguiente."),
        ("✨", "Anomalía SARIMA", "Un dato se aleja de lo esperado más de 2,5 desviaciones típicas del error."),
    ])
    model_flow("De la observación al aviso", [
        ("📚", "Series observadas", "Fecha de actualización, índice y variables mensuales del BCB."),
        ("🔍", "Reglas + SARIMA", "Buscamos retraso, cruce de estado o error inusualmente grande."),
        ("🔔", "Alerta para revisar", "La señal invita a verificar el dato y el contexto; no diagnostica una crisis."),
    ])
    note("¿Qué hace SARIMA en las alertas?", "SARIMA aprende patrones de los meses anteriores de reservas (RIB), depósitos en moneda extranjera, base monetaria e IPC. Estima un valor esperado para cada mes y compara ese valor con el observado. La diferencia se llama residuo o error del modelo. Los primeros 24 meses de residuos del ajuste se excluyen para evitar efectos de inicialización.")
    example("¿De dónde sale 2,5?", "El proyecto eligió 2,5 como regla de aviso; no es una cifra publicada por el BCB ni un número que SARIMA descubrió. A cada error se le resta el promedio de errores y se divide por su desviación típica. Si el resultado tiene magnitud mayor que 2,5, se marca como inusual. Por ejemplo, si un error típico fuese 4 unidades y el error de un mes fuese 11, el puntaje sería aproximadamente 2,75 y aparecería la alerta.")
    rows = []
    ult = m.index.max()
    lag = (pd.Timestamp.today().normalize() - ult).days
    if lag > 75:
        rows.append({"tipo": "Datos", "detalle": f"Último mes disponible: {ult:%b %Y} (hace {lag} días). Revisa la descarga del BCB."})
    ci = mk.stress_index(m); s = mk.classify(ci["indice"])
    if len(s) > 1 and s.iloc[-1] != s.iloc[-2]:
        rows.append({"tipo": "Estado", "detalle": f"Cambio de estado: {mk.ESTADOS[int(s.iloc[-2])]} → {mk.ESTADOS[int(s.iloc[-1])]} en {s.index[-1]:%b %Y}."})
    for col in ("rib", "depositos_me", "base_monetaria", "ipc"):
        a = get_sarima(m, col, 6)["anom"]
        rec = a[a.anomalia & (a.index >= a.index.max() - pd.DateOffset(months=24))]
        for dt_, z in rec["residuo_z"].items():
            rows.append({"tipo": "Anomalía", "detalle": f"{data.NOMBRES.get(col, col)}: residuo z={z:+.1f} en {dt_:%b %Y}"})
    if rows:
        st.write("**Qué significa cada fila.** 'Datos' pide revisar actualización; 'Estado' indica que el índice cruzó un umbral; 'Anomalía' es un error del SARIMA mayor a 2,5 desviaciones típicas en valor absoluto. Una anomalía puede deberse a un cambio real, a una revisión o a limitaciones del modelo.")
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
    else:
        st.success("Sin alertas en la última actualización.")
    st.caption("Anomalía = residuo estandarizado del SARIMA con |z| > 2,5 en los últimos 24 meses (se descartan los primeros 24 meses del ajuste).")


def page_variables(m):
    st.header("Variables y fuentes")
    concept_cards([
        ("🏛️", "BCB", "Excel semanal con historia mensual de reservas, dinero, depósitos, precios y tipos de cambio."),
        ("🤝", "P2P", "Mediana histórica de anuncios vinculados a USDT de paralelo.bo; no se mezcla con otras fuentes."),
        ("🧮", "Series calculadas", "Brecha, retornos, índice y bolivianización neutral se derivan de datos originales."),
    ])
    with st.expander("Diccionario rápido para empezar desde cero"):
        terms = [
            ("BCB", "Banco Central de Bolivia: publica las estadísticas oficiales usadas aquí."),
            ("Bs/USD", "Bolivianos por un dólar de referencia; por ejemplo, Bs 10/USD significa diez bolivianos por dólar."),
            ("MM USD / MM Bs", "Millones de dólares / millones de bolivianos; MM indica millones en estos cuadros."),
            ("RIB / RIN", "Reservas internacionales brutas / netas: valor de activos externos del BCB bajo dos definiciones."),
            ("MN / ME", "Moneda nacional (bolivianos) / moneda extranjera (por ejemplo, dólares)."),
            ("IPC", "Índice de Precios al Consumidor: resume el precio de una canasta de bienes y servicios."),
            ("P2P", "Intercambio entre usuarios; aquí se observa la mediana de anuncios de precios vinculados a USDT."),
            ("USDT", "Activo digital diseñado para seguir el valor del dólar; no es un billete físico."),
            ("TCO", "Tipo de cambio oficial diario publicado por el BCB desde el régimen flexible."),
            ("Umbral", "Valor elegido para preguntar cuántas simulaciones caen por debajo o por encima."),
        ]
        st.dataframe(pd.DataFrame(terms, columns=["Sigla o término", "Significado simple"]), width="stretch", hide_index=True)
    a, b, c = st.columns(3)
    a.markdown('<div class="source-card"><div class="mini-label">Fuente principal</div><strong>BCB · Excel semanal</strong><br>Dinero, depósitos, reservas, precios y tipos de cambio. <a href="https://www.bcb.gob.bo/?q=estad-sticas-semanales">Ver listado oficial</a>.</div>', unsafe_allow_html=True)
    b.markdown('<div class="source-card"><div class="mini-label">Precio P2P</div><strong>paralelo.bo</strong><br>Mediana histórica de anuncios entre usuarios, licencia CC BY 4.0. Precio anunciado, no operación ejecutada. <a href="https://paralelo.bo/metodologia">Ver metodología</a>.</div>', unsafe_allow_html=True)
    c.markdown('<div class="source-card"><div class="mini-label">Oficial diario</div><strong>BCB · TCO</strong><br>CSV diario usado desde el 29 de junio de 2026. <a href="https://www.bcb.gob.bo/grafico_evolutivo/download.php?serie=tipo_de_cambio&amp;format=csv">Ver archivo BCB</a>.</div>', unsafe_allow_html=True)
    st.caption("También se conservan el PDF de activos virtuales del BCB y capturas de DolarApi/Binance. Esas cotizaciones no se mezclan con la mediana histórica P2P en H1, H3 o H5.")

    tab1, tab2, tab3 = st.tabs(["18 variables del Excel", "Series calculadas", "Guía de modelos"])
    with tab1:
        st.write("**Cómo leer el catálogo.** 'Fila BCB' identifica la posición en el formato de Excel validado; si cambia, `check-layout` avisa. 'Meses con dato' cuenta observaciones presentes y no garantiza que la definición económica sea comparable en todo el período.")
        rows = [{"Variable": key, "Grupo": group, "Unidad": unit, "En palabras simples": meaning,
                 "Uso en este proyecto": use, "Fila BCB": row, "Meses con dato": int(m[key].notna().sum())}
                for key, row, group, unit, meaning, use in VARIABLES]
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True, height=570)
        key = st.selectbox("Explicación de una variable", [v[0] for v in VARIABLES],
                           format_func=lambda name: data.NOMBRES.get(name, name.replace("_", " ").capitalize()))
        selected = next(v for v in VARIABLES if v[0] == key)
        note(selected[0].replace("_", " ").capitalize(),
             f"{selected[4]} <br><strong>Unidad:</strong> {selected[3]}. <strong>Fuente:</strong> Excel semanal del BCB, fila {selected[1]}. <strong>Uso:</strong> {selected[5]}")
        st.warning("La fila 95 publica una bolivianización con definición propia del BCB. No se combina con los saldos de las filas 92 y 94 para construir el índice de estrés.")
    with tab2:
        st.write("Estas variables se construyen a partir de las fuentes originales. No son nuevas publicaciones del BCB.")
        derivadas = [
            ("Brecha cambiaria (%)", "100 × (precio P2P / referencia oficial − 1)", "Diferencia relativa entre anuncios P2P y referencia BCB.", "Brecha, AR(1), H1."),
            ("Retorno diario P2P", "Cambio del logaritmo del precio entre días consecutivos", "Movimiento relativo de un día a otro; se evitan huecos largos.", "Volatilidad H3."),
            ("Bolivianización neutral", "Cambio en 6 meses valorando ambos saldos al mismo tipo de cambio", "Quita el efecto contable de convertir bolivianos a USD con un precio distinto.", "Índice de estrés."),
            ("Índice de estrés", "Promedio de dos señales estandarizadas", "Suma presión de reservas y bolivianización neutral, en una escala común.", "Estados y Markov."),
            ("Estado", "Percentiles del índice", "Clasifica cada mes como estable, tensión o crisis relativa.", "Semáforo y matriz."),
            ("Inflación 12m implícita", "IPC previsto / IPC de hace 12 meses − 1", "Variación anual que resultaría del IPC pronosticado.", "Pantalla Inflación."),
        ]
        st.dataframe(pd.DataFrame(derivadas, columns=["Variable", "Cómo se obtiene", "En palabras simples", "Dónde aparece"]),
                     width="stretch", hide_index=True)
        st.info("Los archivos procesados se regeneran desde el Excel. `data/raw/` conserva los originales; `data/processed/` guarda tablas listas para análisis.")
    with tab3:
        st.write("Cada modelo contesta una pregunta concreta. Sus cifras están junto a los gráficos de la pantalla indicada y cambian cuando se actualizan los datos o los controles.")
        models = [
            ("Markov", "¿Con qué frecuencia cambia el estado?", "Cuenta transiciones entre meses y forma una matriz de probabilidades.", "Probabilidad a 1/3/6 meses, permanencia y contraste de orden.", "Semáforo"),
            ("AR(1)", "¿Persiste la brecha P2P?", "Compara la brecha de hoy con la de ayer.", "φ, vida media, media de largo plazo y banda.", "Brecha"),
            ("Levene", "¿Cambió la volatilidad P2P?", "Contrasta la dispersión de retornos antes y después.", "Volatilidades, razón y valor p de H3.", "Brecha"),
            ("Correlación cruzada / Granger", "¿Qué serie se adelanta?", "Compara retornos con rezagos y prueba capacidad predictiva adicional.", "Rezago, correlación y valores p de H5.", "Brecha"),
            ("Descomposición / Holt–Winters", "¿Hay patrón anual y mejora el pronóstico?", "Separa tendencia, estación y residuo; suaviza nivel y estación.", "Fuerza estacional y comparación de errores.", "Inflación"),
            ("SARIMA", "¿Qué nivel podría venir?", "Ajusta dependencia temporal y posible estacionalidad mensual.", "Pronóstico, intervalo, diagnósticos y MAPE.", "Reservas e Inflación"),
            ("Monte Carlo / GBM", "¿Qué rango de escenarios es compatible con los supuestos?", "Simula miles de trayectorias con deriva y volatilidad.", "Percentiles y probabilidades de cruzar un umbral.", "Reservas y Simulador"),
        ]
        model_key = st.selectbox("🔎 Explora un modelo", [row[0] for row in models])
        model_guides = {
            "Markov": [("🏦", "RIB + bolivianización neutral", "Caída anual y cambio a seis meses, estandarizados."),
                       ("🚦", "Índice → estados", "Percentiles producen Estable, Tensión o Crisis relativa; se cuentan transiciones."),
                       ("🔮", "Probabilidades", "Matriz y distribución a 1, 3 y 6 meses; permanencia estimada.")],
            "AR(1)": [("↔️", "Brecha diaria", "Diferencia porcentual entre mediana P2P y oficial comparable."),
                      ("🌀", "AR(1)", "Relaciona la brecha de hoy con la de ayer; estima φ."),
                      ("⏳", "Disipación", "Vida media, media de largo plazo y banda bajo el modelo.")],
            "Levene": [("📈", "Retornos P2P", "Variaciones diarias comparables antes y después del cambio oficial."),
                       ("⚖️", "Levene", "Contrasta la dispersión de los dos períodos."),
                       ("📊", "Volatilidad", "Desviaciones, razón y valor p; no identifica causa.")],
            "Correlación cruzada / Granger": [("↗️", "Retornos comunes", "Cambios P2P y oficial en los mismos días hábiles."),
                                            ("🔎", "Rezagos", "Correlación cruzada y prueba predictiva de Granger."),
                                            ("🧭", "Adelanto", "Rezago, correlación y p; asociación no es causalidad.")],
            "Descomposición / Holt–Winters": [("🛒", "IPC mensual", "Nivel de precios publicado en el Excel BCB."),
                                              ("🧩", "Separar + suavizar", "Tendencia, estación y residuo; Holt–Winters sirve como referencia."),
                                              ("🌦️", "Patrón y error", "Fuerza estacional y desempeño frente al pronóstico SARIMA.")],
            "SARIMA": [("📅", "Serie mensual", "RIB, depósitos ME, base monetaria o IPC."),
                       ("🧩", "SARIMA", "Dependencia temporal, diferencias y posible estación anual."),
                       ("📈", "Pronóstico", "Nivel futuro, intervalo y diagnóstico de errores.")],
            "Monte Carlo / GBM": [("🎚️", "Nivel y supuestos", "RIB o tipo de cambio inicial; plazo, deriva y volatilidad."),
                                  ("🎲", "Trayectorias", "GBM genera muchos caminos matemáticos."),
                                  ("🎯", "Escenarios", "Percentiles y probabilidad de cruzar un umbral elegido.")],
        }
        model_flow(f"Ruta visual · {model_key}", model_guides[model_key])
        st.dataframe(pd.DataFrame(models, columns=["Modelo", "Para qué sirve", "Cómo funciona", "Qué resultado muestra", "Pantalla"]),
                     width="stretch", hide_index=True)
        st.caption("Un valor p pequeño no demuestra causa económica. Los pronósticos y escenarios dependen de la muestra y de los supuestos del modelo.")
    st.info(DISCLAIMER)


def page_metodologia():
    st.header("Metodología")
    model_flow("Mapa de la investigación", [
        ("🏛️", "Fuentes verificadas", "Excel BCB, TCO diario y mediana P2P observada con procedencia separada."),
        ("🧮", "Series y modelos", "Calculamos índice y brecha; ajustamos Markov, AR(1), SARIMA y escenarios."),
        ("💡", "Interpretación", "Leemos estados, persistencia, pronósticos y límites de cada supuesto."),
    ])
    note("Cómo se organiza la investigación", "Primero se obtienen y verifican los Excel del BCB; luego se construyen series mensuales y diarias, se revisan sus propiedades y se ajustan modelos. Las hipótesis H1, H3 y H5 usan P2P observado; los datos DEMO no entran en los resultados académicos.")
    st.markdown("""
| Capítulo | Qué se usa aquí |
|---|---|
| 1-2 Procesos estocásticos | Series como procesos en tiempo discreto; momentos muestrales; prueba ADF |
| 3 Cadenas de Markov | Índice de estrés → 3 estados; matriz de transición; π; permanencia; pruebas de Markov |
| 4 Descomposición y suavizamiento | Descomposición del IPC; Holt-Winters como referencia |
| 5 AR/MA/ARMA, espectral | AR(1) de la brecha (vida media); periodograma de Δlog RIB |
| 6 ARIMA/SARIMA | Box-Jenkins: identificación, estimación, diagnóstico, pronóstico, validación móvil |
| 7 Aplicaciones | GBM y Monte Carlo; detección de anomalías |

**Datos:** BCB Estadísticas Semanales (Excel), [TCO diario BCB](https://www.bcb.gob.bo/grafico_evolutivo/download.php?serie=tipo_de_cambio&format=csv), [mediana P2P histórica de paralelo.bo](https://paralelo.bo/api/v1/historical.csv) (CC BY 4.0), PDF de activos virtuales del BCB y DolarApi (recolector propio). La mediana P2P no equivale a Binance ni al PDF.
**Hallazgo clave:** la caída de la bolivianización medida al tipo de cambio vigente en 2026 es un efecto de valoración, no una fuga hacia el dólar.
**Informe completo:** `reports/INFORME.md` y `reports/INFORME_ACADEMICO.docx`.
""")
    st.write("**Límites para interpretar resultados.** Los estados son relativos a la muestra; Markov de primer orden es una aproximación. SARIMA puede fallar ante cambios de régimen; sus intervalos no siempre tuvieron cobertura nominal. Granger mide utilidad predictiva de rezagos, no causa. El simulador asume una volatilidad estable.")
    st.warning("Limitaciones: pocas observaciones del régimen flexible; índice descriptivo (cuantiles); datos recientes preliminares; modelos gaussianos.")
    st.info(DISCLAIMER)


# ---------------------------------------------------------------- main
def main():
    m, d, col, pdf = get_data()
    apply_theme()
    masthead()
    st.sidebar.title("BOLIVIA · OBSERVATORIO")
    st.sidebar.caption("Monitor de estrés cambiario y monetario")
    page = st.sidebar.radio("Pantalla", PAGES, key="page")
    use_demo = st.sidebar.toggle("Datos DEMO simulados de la brecha", value=False,
                                 help="Solo para ver la pantalla mientras no haya historial P2P real.")
    gap_df, is_demo = get_gap(m, d, col, pdf, use_demo)
    gap_real = gap_df if not is_demo else pd.DataFrame()
    stt = data.data_status(m)
    st.sidebar.caption(f"Cierre mensual BCB **{stt['ultimo_mes']:%b %Y}** · {stt['n_meses']} meses")
    if not d.empty:
        ultimo_dia = d.loc[d["freq"].eq("D"), "date"].max()
        if pd.notna(ultimo_dia):
            st.sidebar.caption(f"Último dato diario en el Excel del BCB **{ultimo_dia:%d/%m/%Y}**")
    st.sidebar.caption(f"Días con paralelo real: **{len(gap_real)}**")
    st.sidebar.caption("Herramienta académica · no es asesoría financiera.")
    {"Semáforo del sistema": lambda: page_semaforo(m, gap_real),
     "Brecha cambiaria": lambda: page_brecha(m, d, gap_df, is_demo),
     "Reservas y depósitos": lambda: page_reservas(m),
     "Inflación": lambda: page_inflacion(m),
     "Simulador de riesgo": lambda: page_simulador(m, d, col),
     "Alertas": lambda: page_alertas(m),
     "Variables y fuentes": lambda: page_variables(m),
     "Metodología": page_metodologia}[page]()


main()

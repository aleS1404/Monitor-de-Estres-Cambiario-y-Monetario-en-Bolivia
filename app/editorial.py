"""Interfaz didáctica de cristal y catálogo de conceptos para el tablero."""
from __future__ import annotations

from html import escape

import plotly.graph_objects as go
import streamlit as st

PINE = "#285d62"
MOSS = "#6b9d9b"
SAGE = "#95bcb0"
GOLD = "#e5a772"
PAPER = "#f5fbfb"
INK = "#253d49"


def apply_theme() -> None:
    st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&family=Nunito:wght@600;700;800;900&display=swap');
:root { color-scheme: light; }
.stApp, [data-testid="stAppViewContainer"] {
    color: #253d49;
    background: radial-gradient(circle at 8% 10%, #d5f3ee 0, transparent 29%),
                radial-gradient(circle at 94% 4%, #f9dbed 0, transparent 28%),
                radial-gradient(circle at 78% 70%, #e2e3ff 0, transparent 32%),
                linear-gradient(145deg, #f6fbff 0%, #eff8f5 100%);
    background-attachment: fixed;
}
[data-testid="stHeader"] { background: rgba(246,251,255,.55); backdrop-filter: blur(16px); }
[data-testid="stSidebar"] {
    background: rgba(245,249,255,.78); backdrop-filter: blur(20px);
    border-right: 1px solid rgba(255,255,255,.92); box-shadow: 8px 0 30px rgba(77,107,139,.07);
}
[data-testid="stSidebar"] [role="radiogroup"] label { border-radius: 16px; padding: 6px 10px; transition: .2s ease; }
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {
    background: rgba(176,226,220,.56); box-shadow: inset 0 0 0 1px rgba(85,164,155,.3);
}
html, body, [class*="css"], [data-testid="stMarkdownContainer"] p, label, button {
    font-family: 'DM Sans', Arial, sans-serif;
}
h1, h2, h3, h4, [data-testid="stMetricLabel"] { font-family: 'Nunito', 'DM Sans', sans-serif !important; color: #254a55 !important; }
h1, h2, h3 { letter-spacing: -.025em; }
h1 { font-weight: 900 !important; }
h2, h3 { font-weight: 800 !important; }
[data-testid="stMetric"], [data-testid="stExpander"], [data-testid="stDataFrame"],
[data-testid="stAlert"], [data-testid="stForm"] {
    background: rgba(255,255,255,.60) !important; border: 1px solid rgba(255,255,255,.94) !important;
    border-radius: 22px !important; box-shadow: 0 12px 30px rgba(69,102,132,.08), inset 0 1px 0 rgba(255,255,255,.95);
    backdrop-filter: blur(18px);
}
[data-testid="stMetric"] { padding: 16px 19px; }
[data-testid="stMetricValue"] { font-family: 'Nunito',sans-serif; color: #255f66; }
[data-testid="stTabs"] button[aria-selected="true"] { color: #226f72 !important; border-bottom-color: #66bdb4 !important; }
div[data-baseweb="select"] > div, div[data-baseweb="input"] > div, [data-testid="stNumberInput"] input {
    border-radius: 14px !important; background: rgba(255,255,255,.7) !important;
}
a { color: #1e7779 !important; }
.edition-masthead {
    position: relative; overflow: hidden; padding: 27px 28px; margin: 0 0 27px;
    border: 1px solid rgba(255,255,255,.94); border-radius: 28px;
    background: linear-gradient(115deg, rgba(255,255,255,.78), rgba(224,249,247,.59) 55%, rgba(248,225,242,.68));
    box-shadow: 0 18px 45px rgba(70,109,135,.11), inset 0 1px 0 white; backdrop-filter: blur(22px);
}
.edition-masthead::after { content: '✦'; position: absolute; right: 2.4rem; top: .3rem; font-size: 6rem; color: rgba(102,189,180,.28); transform: rotate(-16deg); }
.edition-art { position: absolute; right: 3rem; top: 15px; width: 155px; height: 145px; filter: drop-shadow(0 10px 14px rgba(91,145,153,.18)); }
.edition-kicker { color: #288586 !important; text-transform: uppercase; letter-spacing: .17em; font-size: .72rem !important; font-weight: 800; margin: 0 0 .65rem !important; }
.edition-title { color: #254a55; font: 900 clamp(1.8rem,3vw,3rem)/1.12 'Nunito',sans-serif; max-width: min(820px, calc(100% - 165px)); position: relative; z-index: 1; }
.edition-subtitle { color: #55717b !important; font-size: .92rem !important; margin: .7rem 0 0 !important; }
.section-note, .example-card, .source-card, .concept-card, .flow-card, .result-card {
    background: rgba(255,255,255,.63); border: 1px solid rgba(255,255,255,.94); border-radius: 22px;
    box-shadow: 0 12px 30px rgba(69,102,132,.08), inset 0 1px 0 rgba(255,255,255,.92);
    backdrop-filter: blur(18px); color: #31505b;
}
.section-note, .example-card { padding: 16px 19px; margin: 10px 0 17px; font-size: .94rem; line-height: 1.55; }
.section-note { border-left: 4px solid #8fcfc6; }
.example-card { background: rgba(255,239,224,.64); border-left: 4px solid #e7af8b; }
.section-note strong, .example-card strong, .source-card strong { color: #225b62; }
.mini-label { color: #54888d; font-size: .7rem; font-weight: 800; letter-spacing: .1em; text-transform: uppercase; margin-bottom: 5px; }
.source-card { padding: 17px; min-height: 155px; font-size: .9rem; line-height: 1.5; }
.concept-grid { display: grid; grid-template-columns: repeat(3,minmax(0,1fr)); gap: 12px; margin: 12px 0 24px; }
.concept-card { padding: 18px; min-height: 156px; transition: transform .2s ease, box-shadow .2s ease; }
.concept-card:hover, .flow-card:hover { transform: translateY(-4px); box-shadow: 0 17px 34px rgba(69,102,132,.15); }
.concept-card .icon { display: inline-grid; place-items: center; width: 46px; height: 46px; border-radius: 16px; background: linear-gradient(135deg,#d8f4eb,#f9deed); font-size: 1.45rem; margin-bottom: 9px; }
.concept-card h4, .flow-card h4 { margin: 0 0 5px; font: 900 1.02rem 'Nunito',sans-serif; color: #254a55; }
.concept-card p, .flow-card p { font-size: .87rem; line-height: 1.48; margin: 0; color: #4a6570; }
.flow-wrap { margin: 13px 0 25px; }
.flow-heading { font: 800 .75rem 'DM Sans',sans-serif; text-transform: uppercase; letter-spacing: .12em; color: #4e858b; margin-bottom: 9px; }
.flow-grid { display: grid; grid-template-columns: 1fr 30px 1fr 30px 1fr; gap: 7px; align-items: stretch; }
.flow-card { padding: 15px; min-height: 135px; transition: transform .2s ease, box-shadow .2s ease; }
.flow-card .flow-step { font-size: .69rem; text-transform: uppercase; letter-spacing: .12em; font-weight: 800; color: #34898b; margin-bottom: 7px; }
.flow-card .flow-icon { font-size: 1.4rem; float: right; }
.flow-arrow { display: grid; place-items: center; font-size: 1.45rem; color: #57a9a8; font-weight: 800; }
.result-card { padding: 16px 19px; margin: 14px 0 20px; border-left: 4px solid #82bcb5; line-height: 1.5; }
.result-card strong { display: block; font: 900 1rem 'Nunito',sans-serif; color: #225b62; margin-bottom: 4px; }
.result-card p { margin: 0; font-size: .91rem; }
@media (max-width: 850px) {
    .concept-grid { grid-template-columns: 1fr; }
    .concept-card { min-height: 0; }
    .flow-grid { grid-template-columns: 1fr; }
    .flow-card { min-height: 0; }
    .flow-arrow { transform: rotate(90deg); height: 22px; }
    .edition-masthead { padding: 22px; }
    .edition-title { max-width: 100%; }
    .edition-art { display: none; }
}
@media (prefers-reduced-motion: reduce) { .concept-card, .flow-card { transition: none; } }
</style>
""", unsafe_allow_html=True)


def masthead() -> None:
    st.markdown("""
<div class="edition-masthead">
  <p class="edition-kicker">Observatorio académico · DAT 262 · Bolivia</p>
  <div class="edition-title">Monitor de estrés cambiario y monetario ✨</div>
  <p class="edition-subtitle">Una guía visual para leer datos, modelos y escenarios de Bolivia</p>
  <svg class="edition-art" viewBox="0 0 160 150" role="img" aria-label="Ilustración de una nube sonriente con gráfico de líneas">
    <defs><linearGradient id="cloudFill" x2="1" y2="1"><stop stop-color="#fff"/><stop offset="1" stop-color="#c9f1ed"/></linearGradient></defs>
    <circle cx="130" cy="31" r="12" fill="#f9d9eb"/><circle cx="22" cy="38" r="7" fill="#f7d8a5"/>
    <path d="M42 111 C21 110 17 88 29 75 C34 69 42 66 49 67 C51 43 73 31 93 41 C103 46 109 54 111 66 C128 62 143 74 143 91 C143 104 134 113 119 113 Z" fill="url(#cloudFill)" stroke="#82c6c0" stroke-width="3"/>
    <path d="M51 79 L69 70 L85 80 L108 55" fill="none" stroke="#55a9a8" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>
    <circle cx="52" cy="79" r="4" fill="#e8a4b9"/><circle cx="108" cy="55" r="4" fill="#e8a4b9"/>
    <path d="M68 94 q4 -6 8 0 M95 94 q4 -6 8 0" fill="none" stroke="#376a73" stroke-width="2.5" stroke-linecap="round"/>
    <ellipse cx="64" cy="102" rx="6" ry="3" fill="#f6b4c6" opacity=".75"/><ellipse cx="107" cy="102" rx="6" ry="3" fill="#f6b4c6" opacity=".75"/>
    <path d="M82 101 q4 5 9 0" fill="none" stroke="#376a73" stroke-width="2.5" stroke-linecap="round"/>
    <path d="M30 22 l3 7 7 3 -7 3 -3 7 -3 -7 -7 -3 7 -3z" fill="#e6b584"/>
  </svg>
</div>
""", unsafe_allow_html=True)


def note(title: str, body: str) -> None:
    st.markdown(f'<div class="section-note"><strong>{title}</strong><br>{body}</div>', unsafe_allow_html=True)


def example(title: str, body: str) -> None:
    st.markdown(f'<div class="example-card"><strong>{title}</strong><br>{body}</div>', unsafe_allow_html=True)


def concept_cards(items: list[tuple[str, str, str]]) -> None:
    """Tarjetas breves: icono, concepto y definición en lenguaje simple."""
    cards = "".join(
        f'<article class="concept-card"><span class="icon" aria-hidden="true">{escape(icon)}</span>'
        f'<h4>{escape(title)}</h4><p>{escape(body)}</p></article>'
        for icon, title, body in items
    )
    st.markdown(f'<div class="concept-grid">{cards}</div>', unsafe_allow_html=True)


def model_flow(title: str, steps: list[tuple[str, str, str]]) -> None:
    """Dibujo de entradas → modelo → lectura, también legible en móvil."""
    labels = ("01 · Datos", "02 · Modelo", "03 · Lectura")
    cards = []
    for i, (icon, heading, body) in enumerate(steps):
        if i:
            cards.append('<span class="flow-arrow" aria-hidden="true">➜</span>')
        cards.append(f'<article class="flow-card"><span class="flow-icon" aria-hidden="true">{escape(icon)}</span>'
                     f'<div class="flow-step">{labels[i]}</div><h4>{escape(heading)}</h4><p>{escape(body)}</p></article>')
    st.markdown(f'<div class="flow-wrap"><div class="flow-heading">{escape(title)}</div>'
                f'<div class="flow-grid">{"".join(cards)}</div></div>', unsafe_allow_html=True)


def result_card(title: str, body: str) -> None:
    st.markdown(f'<div class="result-card"><strong>✨ {escape(title)}</strong><p>{escape(body)}</p></div>',
                unsafe_allow_html=True)


def chart(container, fig: go.Figure) -> None:
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(255,255,255,.27)",
        font=dict(family="DM Sans, Arial, sans-serif", color=INK, size=12),
        title_font=dict(family="Nunito, DM Sans, sans-serif", color=PINE, size=17),
        colorway=[PINE, GOLD, MOSS, "#a68bd6", "#db9bb7", "#73b2db"],
        legend=dict(bgcolor="rgba(0,0,0,0)"),
        hoverlabel=dict(bgcolor="#faffff", font_color=INK),
    )
    fig.update_xaxes(showgrid=True, gridcolor="rgba(112,162,170,.16)", zerolinecolor="#bdd6d7")
    fig.update_yaxes(showgrid=True, gridcolor="rgba(112,162,170,.16)", zerolinecolor="#bdd6d7")
    container.plotly_chart(fig, width="stretch")


# Las filas corresponden al layout Excel BCB validado en bcb_pipeline/parse.py.
# Descripciones breves para exposición oral; la metodología completa está en el informe académico.
VARIABLES = [
    ("base_monetaria", 8, "Dinero", "Millones de Bs", "Dinero emitido y reservas bancarias en el BCB.", "Pronóstico SARIMA y alertas."),
    ("ipc", 70, "Precios", "Índice (2016=100)", "Precio promedio de una canasta de consumo; el nivel por sí solo no es inflación.", "Descomposición, SARIMA e inflación implícita."),
    ("inflacion_12m", 73, "Precios", "% interanual", "Cuánto subió el IPC frente al mismo mes del año anterior.", "Contexto del poder adquisitivo."),
    ("ahorro_mn", 87, "Depósitos", "Millones de USD del cuadro", "Ahorro en moneda nacional, convertido a USD para el cuadro del BCB.", "Contexto; no entra al índice."),
    ("ahorro_me", 89, "Depósitos", "Millones de USD", "Ahorro mantenido en moneda extranjera.", "Contexto; no entra al índice."),
    ("bolivianizacion_ahorro", 90, "Depósitos", "%", "Parte del ahorro que está en bolivianos según la definición del BCB.", "Contexto; distinto de bolivianización de depósitos."),
    ("depositos_mn", 92, "Depósitos", "Millones de USD del cuadro", "Saldos de depósitos en bolivianos convertidos a USD en el Excel.", "Reconstruir el saldo en Bs y neutralizar valoración."),
    ("depositos_me", 94, "Depósitos", "Millones de USD", "Saldos de depósitos denominados en moneda extranjera.", "SARIMA y bolivianización neutral."),
    ("bolivianizacion_depositos", 95, "Depósitos", "%", "Porcentaje oficial de depósitos en bolivianos, con definición propia del BCB.", "Referencia separada; no se mezcla con filas 92/94."),
    ("rib", 141, "Reservas", "Millones de USD", "Valor de divisas, oro monetario y otros activos externos del BCB; no solo billetes de dólar.", "Índice, SARIMA y escenarios Monte Carlo."),
    ("rin", 158, "Reservas", "Millones de USD", "Reservas netas después de los ajustes de la definición oficial.", "Contexto; no se duplica con RIB en el índice."),
    ("bolsin_sf", 167, "Divisas", "Millones de USD", "Dólares adjudicados al sistema financiero mediante Bolsín.", "Contexto de oferta oficial de divisas."),
    ("ventas_directas_sf", 169, "Divisas", "Millones de USD", "Dólares vendidos directamente al sistema financiero.", "Contexto de oferta oficial de divisas."),
    ("compras_bcb_sf", 171, "Divisas", "Millones de USD", "Dólares comprados por el BCB al sistema financiero.", "Contexto de flujos de divisas."),
    ("tc_fijo_bolsin", 177, "Tipo de cambio", "Bs/USD", "Precio oficial de venta usado en el período de tipo fijo.", "Comparar regímenes y construir referencia histórica."),
    ("tc_oficial", 179, "Tipo de cambio", "Bs/USD", "Cotización oficial flexible publicada en el Excel desde junio de 2026.", "Referencia mensual; el análisis diario usa CSV BCB."),
    ("tc_referencial_venta", 180, "Tipo de cambio", "Bs/USD", "Valor referencial de venta publicado entre diciembre de 2025 y mayo de 2026.", "Describir transición; no se usa para convertir depósitos."),
    ("tcr", 182, "Tipo de cambio", "Índice (dic-2022=100)", "Precio relativo de la moneda frente a socios comerciales, ajustado por inflación.", "Contexto de competitividad; no tiene modelo propio."),
]

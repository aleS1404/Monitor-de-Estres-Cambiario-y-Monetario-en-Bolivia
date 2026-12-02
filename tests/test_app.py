"""Prueba de humo del tablero: cada pantalla debe renderizar sin excepciones."""
from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

PAGES = ["Semáforo del sistema", "Brecha cambiaria", "Reservas y depósitos", "Inflación",
         "Simulador de riesgo", "Alertas", "Variables y fuentes", "Metodología"]


@pytest.fixture(scope="module")
def app():
    at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py"), default_timeout=300)
    at.run()
    return at


@pytest.mark.parametrize("page", PAGES)
def test_pagina_sin_excepciones(app, page):
    app.sidebar.radio[0].set_value(page).run()
    assert not app.exception, [e.value for e in app.exception]


def test_demo_brecha(app):
    app.sidebar.toggle[0].set_value(True)
    app.sidebar.radio[0].set_value("Brecha cambiaria").run()
    assert not app.exception, [e.value for e in app.exception]
    # Si ya existe P2P real suficiente, el interruptor no reemplaza la serie observada.
    if any("DATOS DEMO SIMULADOS" in e.value for e in app.error):
        assert not any("vida media" in m.label.lower() for m in app.metric)
    else:
        assert any("vida media" in m.label.lower() for m in app.metric)
    app.sidebar.toggle[0].set_value(False).run()


def test_catalogo_variables_muestra_las_18_series_bcb(app):
    app.sidebar.radio[0].set_value("Variables y fuentes").run()
    assert not app.exception, [e.value for e in app.exception]
    assert any(len(table.value) == 18 and "Fila BCB" in table.value.columns for table in app.dataframe)

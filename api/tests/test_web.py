"""Pruebas de las páginas HTML: formularios, multimedia, búsqueda, dashboard y errores."""
HTML = {"accept": "text/html"}


def test_paginas_principales(client):
    for ruta in ["/", "/categorias", "/senales", "/revisiones", "/dashboard", "/acerca", "/revisiones/nueva"]:
        r = client.get(ruta, headers=HTML)
        assert r.status_code == 200, ruta
        assert "text/html" in r.headers["content-type"]
        assert 'role="search"' in r.text


def test_formulario_crea_categoria_con_imagen(client, png):
    r = client.post("/categorias/nueva", data={"titulo": "Visión", "descripcion": "Cambios en la vista"},
                    files={"imagen": ("ojo.png", png, "image/png")}, follow_redirects=True)
    assert r.status_code == 200
    assert "Visión" in r.text and "/static/uploads/" in r.text


def test_formulario_muestra_errores(client):
    r = client.post("/categorias/nueva", data={"titulo": "ab"})
    assert r.status_code == 422
    assert "Debe tener al menos 3 caracteres" in r.text


def test_formulario_regla_de_negocio(client):
    r = client.post("/categorias/nueva", data={"titulo": "Orina"})
    assert r.status_code == 409
    assert "Ya existe" in r.text


def test_formulario_senal_y_revision(client):
    r = client.post("/senales/nueva", data={"id": "mareo", "texto": "Mareo al ponerse de pie", "categoria_id": "2",
                                            "variable_dataset": "ane"}, follow_redirects=True)
    assert "Mareo al ponerse de pie" in r.text and "pacientes con ERC" in r.text
    r = client.post("/revisiones/nueva", data={"senales": ["mareo", "respirar"], "nota": "hoy"}, follow_redirects=True)
    assert "Busca atención médica de inmediato" in r.text


def test_eliminar_y_restaurar_desde_html(client):
    r = client.post("/senales/cansancio/eliminar", follow_redirects=True)
    assert "histórico" in r.text
    r = client.get("/senales?estado=inactivo", headers=HTML)
    assert "Cansancio" in r.text


def test_buscador_html(client):
    r = client.get("/buscar?q=orina", headers=HTML)
    assert "Orina con espuma persistente" in r.text


def test_filtros_html(client):
    r = client.get("/senales?urgente=si", headers=HTML)
    assert "Dificultad intensa para respirar" in r.text and "Orinar más veces de noche" not in r.text


def test_dashboard_tiene_graficas(client):
    r = client.get("/dashboard", headers=HTML)
    assert 'class="dona"' in r.text and "<svg" in r.text and "Con ERC" in r.text


def test_error_html_para_navegador_y_json_para_api(client):
    r = client.get("/categorias/999", headers=HTML)
    assert r.status_code == 404 and "<html" in r.text
    r = client.get("/categorias/999", headers={"accept": "application/json"})
    assert r.status_code == 404 and r.json()["detail"]

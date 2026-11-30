"""Pruebas del API JSON: CRUD, relaciones, reglas del negocio, búsqueda, dataset y errores."""


def test_listar_categorias_con_total_de_senales(client):
    r = client.get("/api/categorias/")
    assert r.status_code == 200
    orina = next(c for c in r.json() if c["titulo"] == "Orina")
    assert orina["total_senales"] == 2


def test_crud_categoria(client):
    r = client.post("/api/categorias/", json={"titulo": "Piel", "descripcion": "Cambios en la piel"})
    assert r.status_code == 201
    cid = r.json()["id"]
    assert client.get(f"/api/categorias/{cid}").json()["titulo"] == "Piel"
    r = client.put(f"/api/categorias/{cid}", json={"descripcion": "Picazón o resequedad"})
    assert r.json()["descripcion"] == "Picazón o resequedad"
    assert client.delete(f"/api/categorias/{cid}").json()["estado"] == "inactivo"
    assert cid in [c["id"] for c in client.get("/api/categorias/?estado=inactivo").json()]
    assert client.patch(f"/api/categorias/{cid}/restaurar").json()["estado"] == "activo"


def test_no_se_repite_el_titulo(client):
    r = client.post("/api/categorias/", json={"titulo": "orina"})
    assert r.status_code == 409


def test_no_se_elimina_categoria_con_senales_activas(client):
    r = client.delete("/api/categorias/1")
    assert r.status_code == 409
    assert "señales activas" in r.json()["detail"]


def test_no_se_edita_un_registro_inactivo(client):
    client.delete("/api/senales/orina_noche")
    r = client.put("/api/senales/orina_noche", json={"texto": "Otro texto válido"})
    assert r.status_code == 409


def test_crud_senal_y_relacion_con_categoria(client):
    r = client.post("/api/senales/", json={"id": "orina_oscura", "texto": "Orina muy oscura", "categoria_id": 1})
    assert r.status_code == 201
    assert r.json()["categoria"] == "Orina"
    r = client.put("/api/senales/orina_oscura", json={"urgente": True})
    assert r.json()["urgente"] is True
    assert client.delete("/api/senales/orina_oscura").json()["estado"] == "inactivo"
    assert client.patch("/api/senales/orina_oscura/restaurar").json()["estado"] == "activo"


def test_senal_solo_en_categoria_activa(client):
    cid = client.post("/api/categorias/", json={"titulo": "Temporal"}).json()["id"]
    client.delete(f"/api/categorias/{cid}")
    r = client.post("/api/senales/", json={"id": "prueba", "texto": "Señal de prueba", "categoria_id": cid})
    assert r.status_code == 409


def test_validacion_del_id_y_textos(client):
    r = client.post("/api/senales/", json={"id": "Mal Id", "texto": "ab", "categoria_id": 0})
    assert r.status_code == 422
    campos = {e["campo"] for e in r.json()["detail"]}
    assert {"id", "texto", "categoria_id"} <= campos


def test_textos_basura_se_limpian(client):
    r = client.post("/api/categorias/", json={"titulo": "   Ojos    y   vista  "})
    assert r.json()["titulo"] == "Ojos y vista"


def test_revision_calcula_nivel_urgente(client):
    r = client.post("/api/revisiones/", json={"senales": ["hinchazon", "respirar"], "nota": "prueba"})
    assert r.status_code == 201
    assert r.json()["nivel"] == "urgente"


def test_revision_nivel_consulta_y_ninguno(client):
    assert client.post("/api/revisiones/", json={"senales": ["hinchazon"]}).json()["nivel"] == "consulta"
    assert client.post("/api/revisiones/", json={"senales": []}).json()["nivel"] == "ninguno"


def test_revision_rechaza_senales_inactivas(client):
    r = client.post("/api/revisiones/", json={"senales": ["picazon", "no_existe"]})
    assert r.status_code == 422
    assert "picazon" in r.json()["detail"]


def test_editar_y_eliminar_revision(client):
    rid = client.post("/api/revisiones/", json={"senales": ["cansancio"]}).json()["id"]
    r = client.put(f"/api/revisiones/{rid}", json={"senales": ["confusion"], "nota": "empeoró"})
    assert r.json()["nivel"] == "urgente"
    assert client.delete(f"/api/revisiones/{rid}").json()["estado"] == "inactivo"
    assert client.patch(f"/api/revisiones/{rid}/restaurar").json()["estado"] == "activo"


def test_filtrar_senales(client):
    urgentes = client.get("/api/senales/?urgente=true").json()
    assert urgentes and all(x["urgente"] for x in urgentes)
    de_orina = client.get("/api/senales/?categoria_id=1").json()
    assert {x["id"] for x in de_orina} == {"orina_espuma", "orina_noche"}


def test_filtrar_revisiones_por_nivel(client):
    r = client.get("/api/revisiones/?nivel=urgente").json()
    assert r and all(x["nivel"] == "urgente" for x in r)


def test_buscar_sin_tildes(client):
    r = client.get("/api/buscar?q=hinchazon").json()
    assert any(x["id"] == "hinchazon" for x in r["senales"])
    assert r["revisiones"]
    assert any(c["titulo"] == "Hinchazón y cansancio" for c in r["categorias"])


def test_buscar_exige_dos_letras(client):
    assert client.get("/api/buscar?q=a").status_code == 422


def test_dataset_externo(client):
    d = client.get("/api/dataset").json()
    assert d["resumen"] == {"total": 400, "con_erc": 250, "sin_erc": 150}
    edema = next(c for c in d["comparacion"] if c["variable"] == "pe")
    assert edema["con_erc"] > edema["sin_erc"]


def test_senal_enriquecida_con_hallazgo(client):
    x = client.get("/api/senales/hinchazon").json()
    assert "pacientes con ERC" in x["hallazgo"]


def test_estadisticas(client):
    e = client.get("/api/estadisticas").json()
    assert e["total_revisiones"] == sum(e["por_nivel"].values())
    assert e["senales_mas_marcadas"][0]["veces"] >= e["senales_mas_marcadas"][-1]["veces"]


def test_subir_imagen(client, png):
    r = client.post("/api/senales/hinchazon/imagen", files={"imagen": ("foto.png", png, "image/png")})
    assert r.status_code == 200
    assert r.json()["imagen"].startswith("/static/uploads/")


def test_rechaza_archivo_que_no_es_imagen(client):
    r = client.post("/api/categorias/1/imagen", files={"imagen": ("foto.png", b"no soy imagen", "image/png")})
    assert r.status_code == 422


def test_errores_404_y_422_en_json(client):
    assert client.get("/api/categorias/999").json() == {"detail": "La categoría 999 no existe."}
    assert client.get("/api/categorias/abc").status_code == 422
    assert client.get("/api/senales/no_existe").status_code == 404

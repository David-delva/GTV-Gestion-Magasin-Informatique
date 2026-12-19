from tests.conftest import creer_materiel

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 100
WEBP = b"RIFF\x00\x00\x00\x00WEBPVP8 " + b"\x00" * 50


def _envoyer(client, headers, mid, donnees, mime="image/png"):
    return client.post(f"/api/magasin/materiels/{mid}/images", content=donnees,
                       headers={**headers, "Content-Type": mime})


def test_ajout_liste_lecture_suppression(client, magasinier, racine):
    m = creer_materiel(client, magasinier)
    for donnees, ext in ((PNG, "png"), (JPG, "jpg"), (WEBP, "webp")):
        r = _envoyer(client, magasinier, m["id"], donnees)
        assert r.status_code == 201, r.text
        assert r.json()["nom"].endswith(f".{ext}")
    images = client.get(f"/api/magasin/materiels/{m['id']}/images", headers=magasinier).json()
    assert len(images) == 3
    nom = images[0]["nom"]
    r = client.get(f"/api/magasin/materiels/{m['id']}/images/{nom}", headers=magasinier)
    assert r.status_code == 200 and r.content == PNG and r.headers["content-type"] == "image/png"
    # Stockage dans le dossier de données (R11)
    assert (racine / "files" / "magasin" / "photos" / str(m["id"]) / nom).is_file()
    assert client.delete(f"/api/magasin/materiels/{m['id']}/images/{nom}", headers=magasinier).status_code == 204
    assert len(client.get(f"/api/magasin/materiels/{m['id']}/images", headers=magasinier).json()) == 2


def test_format_refuse(client, admin):
    m = creer_materiel(client, admin)
    r = _envoyer(client, admin, m["id"], b"%PDF-1.4 faux", "image/png")
    assert r.status_code == 400 and "JPEG" in r.json()["detail"]
    assert _envoyer(client, admin, m["id"], b"").status_code == 400


def test_taille_max(client, admin):
    m = creer_materiel(client, admin)
    r = _envoyer(client, admin, m["id"], PNG + b"\x00" * (5 * 1024 * 1024))
    assert r.status_code == 413


def test_nombre_max(client, admin):
    m = creer_materiel(client, admin)
    for _ in range(10):
        assert _envoyer(client, admin, m["id"], PNG).status_code == 201
    assert _envoyer(client, admin, m["id"], PNG).status_code == 400


def test_droits(client, admin, chef):
    m = creer_materiel(client, admin)
    assert _envoyer(client, chef, m["id"], PNG).status_code == 403
    nom = _envoyer(client, admin, m["id"], PNG).json()["nom"]
    assert client.get(f"/api/magasin/materiels/{m['id']}/images/{nom}", headers=chef).status_code == 200
    assert client.delete(f"/api/magasin/materiels/{m['id']}/images/{nom}", headers=chef).status_code == 403
    assert client.get(f"/api/magasin/materiels/{m['id']}/images/{nom}").status_code == 401


def test_nom_invalide_et_materiel_inconnu(client, admin):
    m = creer_materiel(client, admin)
    for nom in ("..%2F..%2F.secret", "abc.png", "x" * 32 + ".exe"):
        assert client.get(f"/api/magasin/materiels/{m['id']}/images/{nom}", headers=admin).status_code == 404
    assert _envoyer(client, admin, 9999, PNG).status_code == 404


def test_suppression_materiel_supprime_images(client, admin, racine):
    m = creer_materiel(client, admin)
    _envoyer(client, admin, m["id"], PNG)
    assert client.delete(f"/api/magasin/materiels/{m['id']}", headers=admin).status_code == 204
    assert not (racine / "files" / "magasin" / "photos" / str(m["id"])).exists()

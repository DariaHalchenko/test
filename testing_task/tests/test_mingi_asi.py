import os
import sys
import tempfile
import pathlib
import pytest
import importlib.util


@pytest.fixture()
def klient():
    # Seadistame ajutise andmefaili iga testi jaoks
    tempdir = tempfile.TemporaryDirectory()
    andmefail = os.path.join(tempdir.name, "andmed_test.txt")
    os.environ["DATA_FILE_PATH"] = andmefail

    # Laeme rakenduse otse failirajalt, vältimaks importimise tõrkeid
    juur = pathlib.Path(__file__).resolve().parents[1]
    app_py = juur / "app.py"
    spec = importlib.util.spec_from_file_location("app", str(app_py))
    moodul = importlib.util.module_from_spec(spec)
    sys.modules["app"] = moodul
    assert spec and spec.loader
    spec.loader.exec_module(moodul)
    app = getattr(moodul, "rakendus")
    app.config.update({"TESTING": True, "WTF_CSRF_ENABLED": False, "SECRET_KEY": "test-saladus"})

    with app.test_client() as client:
        yield client


def logi_sisse(klient):
    return klient.post(
        "/login",
        data={"kasutajanimi": os.environ.get("APP_USERNAME", "admin"), "parool": os.environ.get("APP_PASSWORD", "salasona")},
        follow_redirects=True,
    )


def test_sisselogimine_onnestub(klient):
    vastus = logi_sisse(klient)
    assert vastus.status_code == 200
    assert "Sisselogimine õnnestus." in vastus.get_data(as_text=True)


def test_sisestus_salvestub_faili(klient):
    # Logime sisse
    logi_sisse(klient)

    # Saadame sisu
    sisu = "see on testirida"
    vastus = klient.post("/", data={"sisu": sisu}, follow_redirects=True)
    assert vastus.status_code == 200
    assert "Andmed on salvestatud." in vastus.get_data(as_text=True)

    # Kontrollime, et fail loodi ja sisaldab sisu
    andmefail = os.environ["DATA_FILE_PATH"]
    assert pathlib.Path(andmefail).exists()
    tekst = pathlib.Path(andmefail).read_text(encoding="utf-8")
    assert sisu in tekst


def test_sisselogimine_ebaonnestub_vale_parooliga(klient):
    vastus = klient.post(
        "/login",
        data={"kasutajanimi": "admin", "parool": "vale_parool"},
        follow_redirects=True,
    )
    assert vastus.status_code == 200
    assert "Vale kasutajanimi või parool." in vastus.get_data(as_text=True)


def test_ligipaus_avalehele_suunab_loginile(klient):
    vastus = klient.get("/", follow_redirects=True)
    assert vastus.status_code == 200
    assert "Palun logi esmalt sisse." in vastus.get_data(as_text=True)
    assert "Logi sisse" in vastus.get_data(as_text=True)


def test_valjalogimine_tühjendab_sessiooni(klient):
    logi_sisse(klient)
    
    vastus = klient.get("/")
    assert vastus.status_code == 200
    
    vastus = klient.post("/logout", follow_redirects=True)
    assert vastus.status_code == 200
    assert "Oled välja logitud." in vastus.get_data(as_text=True)
    
    assert "Logi sisse" in vastus.get_data(as_text=True)
    
    vastus = klient.get("/", follow_redirects=True)
    assert "Palun logi esmalt sisse." in vastus.get_data(as_text=True)


def test_tyhi_sisestus_annab_veateate(klient):
    logi_sisse(klient)
    
    vastus = klient.post("/", data={"sisu": ""}, follow_redirects=True)
    assert vastus.status_code == 200
    assert "Sisestus ei tohi olla tühi." in vastus.get_data(as_text=True)
    
    andmefail = os.environ["DATA_FILE_PATH"]
    if pathlib.Path(andmefail).exists():
        tekst = pathlib.Path(andmefail).read_text(encoding="utf-8")
        assert tekst == "" or not tekst  


def test_naita_aega_kuvab_kinnituseteate(klient):
    logi_sisse(klient)
    
    vastus = klient.post("/", data={"tegevus": "aeg"}, follow_redirects=True)
    assert vastus.status_code == 200
    tekst = vastus.get_data(as_text=True)
    assert "Praegune aeg:" in tekst
    import re
    assert re.search(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", tekst)


def test_juhuarv_on_oiges_vahemikus(klient):
    logi_sisse(klient)
    
    vastus = klient.post("/", data={"tegevus": "juhuarv"}, follow_redirects=True)
    assert vastus.status_code == 200
    tekst = vastus.get_data(as_text=True)
    assert "Juhuarv (1..1000):" in tekst
    
    import re
    match = re.search(r"Juhuarv \(1\.\.1000\): (\d+)", tekst)
    assert match
    arv = int(match.group(1))
    assert 1 <= arv <= 1000


def test_puhasta_fail_tyhjendab_andmefaili(klient):
    logi_sisse(klient)
    
    klient.post("/", data={"sisu": "test sisu"}, follow_redirects=True)
    
    vastus = klient.post("/", data={"tegevus": "puhasta"}, follow_redirects=True)
    assert vastus.status_code == 200
    assert "Andmefail tühjendatud." in vastus.get_data(as_text=True)
    
    andmefail = os.environ["DATA_FILE_PATH"]
    assert pathlib.Path(andmefail).exists()
    tekst = pathlib.Path(andmefail).read_text(encoding="utf-8")
    assert tekst == ""


def test_laadi_fail_tagastab_allalaadimise(klient):
    logi_sisse(klient)
    
    klient.post("/", data={"sisu": "test sisu allalaadimiseks"}, follow_redirects=True)
    
    vastus = klient.post("/", data={"tegevus": "laadi"}, follow_redirects=False)
    assert vastus.status_code == 302 
    
    vastus = klient.get("/laadi")
    assert vastus.status_code == 200
    assert vastus.headers.get("Content-Type").startswith("text/plain")
    assert "attachment" in vastus.headers.get("Content-Disposition", "")
    assert "test sisu allalaadimiseks" in vastus.get_data(as_text=True)


def test_viimased_5_rida_kuvab_oigesti(klient):
    logi_sisse(klient)
    
    for i in range(7):
        klient.post("/", data={"sisu": f"rida {i+1}"}, follow_redirects=True)
    
    vastus = klient.post("/", data={"tegevus": "viimased5"}, follow_redirects=True)
    assert vastus.status_code == 200
    tekst = vastus.get_data(as_text=True)
    assert "Viimased 5 rida:" in tekst
    
    assert "rida 3" in tekst
    assert "rida 4" in tekst
    assert "rida 5" in tekst
    assert "rida 6" in tekst
    assert "rida 7" in tekst
    assert "rida 1" not in tekst
    assert "rida 2" not in tekst


def test_viimase_teksti_pikkus_naeb_oigesti(klient):
    logi_sisse(klient)
    
    sisu = "Test tekst 123"
    klient.post("/", data={"sisu": sisu}, follow_redirects=True)
    
    vastus = klient.post("/", data={"tegevus": "pikkus"}, follow_redirects=True)
    assert vastus.status_code == 200
    tekst = vastus.get_data(as_text=True)
    assert f"Viimase sisestuse pikkus: {len(sisu)} märki" in tekst


def test_poora_viimane_tekst_poorab_oigesti(klient):
    logi_sisse(klient)
    
    sisu = "abc123"
    klient.post("/", data={"sisu": sisu}, follow_redirects=True)
    
    vastus = klient.post("/", data={"tegevus": "poorap"}, follow_redirects=True)
    assert vastus.status_code == 200
    tekst = vastus.get_data(as_text=True)
    assert f"Viimase sisestuse pööratud: {sisu[::-1]}" in tekst


def test_sha256_viimasest_kuvab_oige_rasi(klient):
    logi_sisse(klient)
    
    sisu = "test tekst sha jaoks"
    klient.post("/", data={"sisu": sisu}, follow_redirects=True)
    
    vastus = klient.post("/", data={"tegevus": "sha256"}, follow_redirects=True)
    assert vastus.status_code == 200
    tekst = vastus.get_data(as_text=True)
    
    import re
    match = re.search(r"Viimase sisestuse SHA-256: ([a-f0-9]{64})", tekst)
    assert match
    
    import hashlib
    oodatud_rasi = hashlib.sha256(sisu.encode("utf-8")).hexdigest()
    assert match.group(1) == oodatud_rasi


def test_lylita_tume_reziim_vahetab_klassi(klient):
    logi_sisse(klient)
    
    vastus = klient.get("/")
    assert vastus.status_code == 200
    tekst = vastus.get_data(as_text=True)
    assert 'class=""' in tekst or 'class="tume"' not in tekst
    
    vastus = klient.post("/", data={"tegevus": "tume"}, follow_redirects=True)
    assert vastus.status_code == 200
    tekst = vastus.get_data(as_text=True)
    assert "Tume režiim on nüüd sees." in tekst
    assert 'class="tume"' in tekst
    
    vastus = klient.post("/", data={"tegevus": "tume"}, follow_redirects=True)
    assert vastus.status_code == 200
    tekst = vastus.get_data(as_text=True)
    assert "Tume režiim on nüüd väljas." in tekst
    assert 'class=""' in tekst


def test_kuva_kasutaja_info_naeb_andmeid(klient):
    logi_sisse(klient)
    
    vastus = klient.post("/", data={"tegevus": "kasutaja"}, follow_redirects=True)
    assert vastus.status_code == 200
    tekst = vastus.get_data(as_text=True)
    assert "Kasutaja: admin" in tekst
    assert "IP:" in tekst


def test_viimase_teksti_pikkus_arvestab_viimast(klient):
    logi_sisse(klient)
    
    klient.post("/", data={"sisu": "esimene"}, follow_redirects=True)
    klient.post("/", data={"sisu": "teine"}, follow_redirects=True)
    klient.post("/", data={"sisu": "kolmas tekst"}, follow_redirects=True)
    
    vastus = klient.post("/", data={"tegevus": "pikkus"}, follow_redirects=True)
    assert vastus.status_code == 200
    tekst = vastus.get_data(as_text=True)
    assert "Viimase sisestuse pikkus: 12 märki" in tekst


def test_viimased_5_rida_naeb_vaiksemalt_kui_5(klient):
    logi_sisse(klient)
    
    klient.post("/", data={"sisu": "rida 1"}, follow_redirects=True)
    klient.post("/", data={"sisu": "rida 2"}, follow_redirects=True)
    klient.post("/", data={"sisu": "rida 3"}, follow_redirects=True)
    
    vastus = klient.post("/", data={"tegevus": "viimased5"}, follow_redirects=True)
    assert vastus.status_code == 200
    tekst = vastus.get_data(as_text=True)
    assert "Viimased 5 rida:" in tekst
    assert "rida 1" in tekst
    assert "rida 2" in tekst
    assert "rida 3" in tekst


def test_puuduva_faili_korral_luuakse_uus(klient):
    logi_sisse(klient)
    
    andmefail = os.environ["DATA_FILE_PATH"]
    if pathlib.Path(andmefail).exists():
        pathlib.Path(andmefail).unlink()
    
    vastus = klient.post("/", data={"sisu": "uus sisu"}, follow_redirects=True)
    assert vastus.status_code == 200
    assert "Andmed on salvestatud." in vastus.get_data(as_text=True)
    
    assert pathlib.Path(andmefail).exists()
    tekst = pathlib.Path(andmefail).read_text(encoding="utf-8")
    assert "uus sisu" in tekst


def test_utf8_kodeering_toetab_erikoode(klient):
    logi_sisse(klient)
    
    sisu = "Tere õäöü! привет"
    vastus = klient.post("/", data={"sisu": sisu}, follow_redirects=True)
    assert vastus.status_code == 200
    assert "Andmed on salvestatud." in vastus.get_data(as_text=True)
    
    andmefail = os.environ["DATA_FILE_PATH"]
    tekst = pathlib.Path(andmefail).read_text(encoding="utf-8")
    assert sisu in tekst


def test_laadi_fail_ilma_sessioonita_suunab_loginile(klient):
    
    vastus = klient.get("/laadi", follow_redirects=True)
    assert vastus.status_code == 200
    assert "Palun logi esmalt sisse." in vastus.get_data(as_text=True)
    assert "Logi sisse" in vastus.get_data(as_text=True)


def test_avaleht_sisaldab_koiki_nuppe(klient):
    logi_sisse(klient)
    
    vastus = klient.get("/")
    assert vastus.status_code == 200
    tekst = vastus.get_data(as_text=True)
    
    assert "Saada" in tekst
    assert "Näita aega" in tekst
    assert "Juhuarv" in tekst
    assert "Puhasta fail" in tekst
    assert "Laadi fail" in tekst
    assert "Viimased 5 rida" in tekst
    assert "Viimase teksti pikkus" in tekst
    assert "Pööra viimane tekst" in tekst
    assert "SHA-256 viimasest" in tekst
    assert "Lülita tume režiim" in tekst
    assert "Kuva kasutaja info" in tekst


def test_sisselogimine_seab_sessiooni_muutuja(klient):
    with klient.session_transaction() as sess:
        assert not sess.get("on_sisse_logitud", False)
    
    logi_sisse(klient)
    
    with klient.session_transaction() as sess:
        assert sess.get("on_sisse_logitud") is True


def test_vale_tegevus_annab_veateate(klient):
    logi_sisse(klient)
    
    klient.post("/", data={"sisu": "algne sisu"}, follow_redirects=True)
    andmefail = os.environ["DATA_FILE_PATH"]
    algne_sisu = pathlib.Path(andmefail).read_text(encoding="utf-8")
    
    vastus = klient.post("/", data={"tegevus": "mitteeolev_tegevus"}, follow_redirects=True)
    assert vastus.status_code == 200
    assert "Tundmatu tegevus." in vastus.get_data(as_text=True)
    
    uus_sisu = pathlib.Path(andmefail).read_text(encoding="utf-8")
    assert algne_sisu == uus_sisu


def test_csrf_puudumine_testireziimis_toetatud(klient):
    logi_sisse(klient)
    
    vastus = klient.post("/", data={"sisu": "test ilma csrf"}, follow_redirects=True)
    assert vastus.status_code == 200
    assert "Andmed on salvestatud." in vastus.get_data(as_text=True)

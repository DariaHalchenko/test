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



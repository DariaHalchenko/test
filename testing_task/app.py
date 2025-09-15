from __future__ import annotations

import os
import random
import hashlib
from datetime import datetime
from functools import wraps
from typing import Callable

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash,
    send_file,
)


# Rakenduse seadistus
# - Muutujad ja kommentaarid on eesti keeles, nagu kasutaja soovis
rakendus = Flask(__name__)
rakendus.secret_key = os.environ.get("FLASK_SECRET_KEY", "arendus-saladus")

# Sisselogimise vaikimisi andmed (saab üle kirjutada keskkonnamuutujatega)
LUBATUD_KASUTAJANIMI = os.environ.get("APP_USERNAME", "admin")
LUBATUD_PAROOL = os.environ.get("APP_PASSWORD", "salasona")

# Fail kuhu sisestatud andmed salvestatakse
ANDMEFAILI_TEE = os.environ.get(
    "DATA_FILE_PATH",
    os.path.join(os.path.dirname(__file__), "andmed.txt"),
)


def vajab_sisselogimist(vaade: Callable) -> Callable:
    """Dekoraator, mis nõuab, et kasutaja oleks sisse logitud."""

    @wraps(vaade)
    def mähis(*args, **kwargs):
        if not session.get("on_sisse_logitud"):
            flash("Palun logi esmalt sisse.", "hoiatus")
            return redirect(url_for("sisselogimine"))
        return vaade(*args, **kwargs)

    return mähis


@rakendus.route("/login", methods=["GET", "POST"])
def sisselogimine():
    """Sisselogimise leht ja vormi menetlus."""
    if request.method == "POST":
        kasutajanimi = request.form.get("kasutajanimi", "").strip()
        parool = request.form.get("parool", "")

        if kasutajanimi == LUBATUD_KASUTAJANIMI and parool == LUBATUD_PAROOL:
            session["on_sisse_logitud"] = True
            session["kasutajanimi"] = kasutajanimi
            flash("Sisselogimine õnnestus.", "kinnitus")
            return redirect(url_for("avaleht"))

        flash("Vale kasutajanimi või parool.", "viga")

    return render_template("login.html")


@rakendus.route("/logout", methods=["POST"])
@vajab_sisselogimist
def valjalogimine():
    """Kasutaja välja logimine."""
    session.clear()
    flash("Oled välja logitud.", "kinnitus")
    return redirect(url_for("sisselogimine"))


def kirjuta_andmefaili(kasutajanimi: str, sisu: str) -> None:
    """Lisab rea andmefaili koos ajatempliga."""
    ajatempel = datetime.now().isoformat(timespec="seconds")
    rida = f"[{ajatempel}] {kasutajanimi}: {sisu}\n"
    with open(ANDMEFAILI_TEE, "a", encoding="utf-8") as f:
        f.write(rida)


def loe_viimased_read(mitu: int) -> list[str]:
    """Loeb andmefailist viimased N rida (kui fail puudub, tagastab tühja)."""
    if not os.path.exists(ANDMEFAILI_TEE):
        return []
    with open(ANDMEFAILI_TEE, "r", encoding="utf-8") as f:
        read = f.readlines()
    return [r.strip("\n") for r in read[-mitu:]]


@rakendus.route("/", methods=["GET", "POST"])
@vajab_sisselogimist
def avaleht():
    """Avaleht koos sisestusväljaga ja nupuga \"Saada\"."""
    if request.method == "POST":
        # 1) Vorm "Saada" sisuga
        if "sisu" in request.form and not request.form.get("tegevus"):
            sisu = request.form.get("sisu", "").strip()
            if not sisu:
                flash("Sisestus ei tohi olla tühi.", "viga")
                return redirect(url_for("avaleht"))

            kasutajanimi = session.get("kasutajanimi", "tundmatu")
            try:
                kirjuta_andmefaili(kasutajanimi, sisu)
                session["viimane_sisu"] = sisu
                flash("Andmed on salvestatud.", "kinnitus")
            except Exception as tõrge:  # pragma: no cover - lihtsuse huvides
                flash(f"Salvestamisel tekkis viga: {tõrge}", "viga")

            return redirect(url_for("avaleht"))

        # 2) Tegevusnupud
        tegevus = request.form.get("tegevus")
        if tegevus:
            if tegevus == "aeg":
                flash(f"Praegune aeg: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", "kinnitus")
            elif tegevus == "juhuarv":
                juhuarv = random.randint(1, 1000)
                flash(f"Juhuarv (1..1000): {juhuarv}", "kinnitus")
            elif tegevus == "puhasta":
                open(ANDMEFAILI_TEE, "w", encoding="utf-8").close()
                flash("Andmefail tühjendatud.", "kinnitus")
            elif tegevus == "viimased5":
                read = loe_viimased_read(5)
                if read:
                    flash("Viimased 5 rida:\n" + "\n".join(read), "kinnitus")
                else:
                    flash("Andmefail on tühi.", "hoiatus")
            elif tegevus == "pikkus":
                sisu = session.get("viimane_sisu", "")
                flash(f"Viimase sisestuse pikkus: {len(sisu)} märki", "kinnitus")
            elif tegevus == "poorap":
                sisu = session.get("viimane_sisu", "")
                flash(f"Viimase sisestuse pööratud: {sisu[::-1]}", "kinnitus")
            elif tegevus == "sha256":
                sisu = session.get("viimane_sisu", "")
                räsi = hashlib.sha256(sisu.encode("utf-8")).hexdigest()
                flash(f"Viimase sisestuse SHA-256: {räsi}", "kinnitus")
            elif tegevus == "tume":
                praegu = bool(session.get("tume", False))
                session["tume"] = not praegu
                seis = "sees" if session["tume"] else "väljas"
                flash(f"Tume režiim on nüüd {seis}.", "kinnitus")
            elif tegevus == "kasutaja":
                kasutajanimi = session.get("kasutajanimi", "tundmatu")
                ip = request.headers.get("X-Forwarded-For", request.remote_addr)
                flash(f"Kasutaja: {kasutajanimi}, IP: {ip}", "kinnitus")
            elif tegevus == "laadi":
                # Suuname eraldi allalaadimise teele
                return redirect(url_for("laadi_andmefail"))
            else:
                flash("Tundmatu tegevus.", "viga")
            return redirect(url_for("avaleht"))

    return render_template("index.html", tume=bool(session.get("tume", False)))


@rakendus.route("/laadi", methods=["GET"])
@vajab_sisselogimist
def laadi_andmefail():
    """Laeb alla andmefaili kui see on olemas, muidu loob tühja ja laeb alla."""
    if not os.path.exists(ANDMEFAILI_TEE):
        open(ANDMEFAILI_TEE, "w", encoding="utf-8").close()
    return send_file(ANDMEFAILI_TEE, as_attachment=True, download_name="andmed.txt", mimetype="text/plain; charset=utf-8")


if __name__ == "__main__":
    # Käivita arenduse server
    port = int(os.environ.get("PORT", "5000"))
    rakendus.run(host="127.0.0.1", port=port, debug=True)



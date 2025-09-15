## Lihtne Flask veebirakendus

Funktsionaalsus:
- Sisselogimine (`/login`)
- Sisestusvälja vorm avalehel ja nupp "Saada"
- Kõik saadetud andmed salvestatakse UTF-8 tekstifaili `andmed.txt`

Vaikekonto: kasutajanimi `admin`, parool `salasona`.

### Käivitamine

1. Loo virtuaalkeskkond ja paigalda sõltuvused:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

2. (Valikuline) määra muutujad:

```bash
export FLASK_SECRET_KEY="muu-saladus"
export APP_USERNAME="admin"
export APP_PASSWORD="salasona"
export DATA_FILE_PATH="$(pwd)/andmed.txt"
```

3. Käivita rakendus:

```bash
python app.py
```

4. Ava brauseris: `http://127.0.0.1:5000/login`


# testing_task

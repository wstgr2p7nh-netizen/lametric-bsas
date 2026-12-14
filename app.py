import base64
from datetime import date, datetime
from io import BytesIO
from zoneinfo import ZoneInfo
from flask import Flask, jsonify
from PIL import Image, ImageDraw, ImageFont
import requests

app = Flask(__name__)

TZ_BA = ZoneInfo("America/Argentina/Buenos_Aires")

FERIADOS_AR = [
    (date(2026, 12, 25), "NAVIDAD"),
    (date(2027, 1, 1), "ANO NUEVO"),
    (date(2027, 2, 8), "CARNAVAL"),
    (date(2027, 2, 9), "CARNAVAL"),
    (date(2027, 3, 24), "MEMORIA"),
    (date(2027, 4, 2), "MALVINAS"),
    (date(2027, 5, 1), "TRABAJADOR"),
    (date(2027, 5, 25), "REVOLUCION DE MAYO"),
    (date(2027, 6, 20), "BELGRANO"),
    (date(2027, 7, 9), "INDEPENDENCIA"),
    (date(2027, 12, 8), "INMACULADA"),
    (date(2027, 12, 25), "NAVIDAD"),
]

DIAS_ES = ["LUNES", "MARTES", "MIERCOLES", "JUEVES", "VIERNES", "SABADO", "DOMINGO"]
DIAS_CORTO_ES = ["LUN", "MAR", "MIE", "JUE", "VIE", "SAB", "DOM"]
MESES_CORTO_ES = {
    1: "ENE", 2: "FEB", 3: "MAR", 4: "ABR", 5: "MAY", 6: "JUN",
    7: "JUL", 8: "AGO", 9: "SEP", 10: "OCT", 11: "NOV", 12: "DIC"
}

CODIGOS_LLUVIA_TORMENTA = {51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82, 95, 96, 99}
CODIGOS_NUBLADO = {1, 2, 3, 45, 48}
UMBRAL_PROB_LLUVIA = 30  # Solo muestra el frame si >= 30%


def _img_a_data_uri(frames_img: list[Image.Image], mime: str, duration_ms: int = 350) -> str:
    buf = BytesIO()
    if len(frames_img) == 1:
        frames_img[0].save(buf, format="PNG")
    else:
        frames_img[0].save(
            buf,
            format="GIF",
            save_all=True,
            append_images=frames_img[1:],
            duration=duration_ms,
            loop=0,
            disposal=2,
        )
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def _formatear_dias_faltantes(dias: int) -> str:
    if dias <= 0:
        return "(HOY)"
    if dias == 1:
        return "(1 DIA)"
    return f"({dias} DIAS)"


def icon_calendario_dia_b64(dia_numero: int) -> str:
    img = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 1, 7, 7], outline=(210, 220, 245, 255))
    d.rectangle([1, 1, 6, 2], fill=(235, 55, 55, 255))

    texto = str(dia_numero)
    font = ImageFont.load_default()
    bbox = d.textbbox((0, 0), texto, font=font)
    w = bbox[2] - bbox[0]
    h = bbox[3] - bbox[1]
    x = max(1, (8 - w) // 2)
    y = max(3, 3 + (5 - h) // 2)
    d.text((x, y), texto, fill=(255, 255, 255, 255), font=font)

    return _img_a_data_uri([img], "image/png")


def icon_clima_animado_b64(categoria: str) -> str:
    frames = []
    for paso in range(2):
        img = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)

        if categoria == "tormenta":
            d.rectangle([1, 1, 6, 3], fill=(120, 130, 150, 255))
            if paso == 0:
                d.line([(4, 3), (3, 5), (5, 5), (3, 7)], fill=(255, 230, 40, 255))
            else:
                d.line([(4, 3), (3, 5), (5, 5), (4, 7)], fill=(255, 255, 140, 255))
        elif categoria == "lluvia":
            d.rectangle([1, 1, 6, 3], fill=(165, 180, 205, 255))
            offset = 0 if paso == 0 else 1
            d.line([(2, 4 + offset), (1, 6 + offset)], fill=(80, 185, 255, 255))
            d.line([(5, 4 + offset), (4, 6 + offset)], fill=(80, 185, 255, 255))
        elif categoria == "nublado":
            shift = 0 if paso == 0 else 1
            d.ellipse([1 + shift, 2, 5 + shift, 5], fill=(195, 205, 220, 255))
            d.ellipse([3, 3, 6, 6], fill=(160, 175, 195, 255))
        else:
            d.ellipse([2, 2, 5, 5], fill=(255, 205, 0, 255))
            if paso == 0:
                d.point([(0, 0), (7, 0), (0, 7), (7, 7)], fill=(255, 225, 60, 255))
            else:
                d.point([(3, 0), (4, 0), (3, 7), (4, 7), (0, 3), (7, 4)], fill=(255, 225, 60, 255))

        frames.append(img)

    return _img_a_data_uri(frames, "image/gif", duration_ms=350)


def icon_termometro_b64() -> str:
    img = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle([3, 1, 4, 5], outline=(220, 225, 240, 255))
    d.ellipse([2, 4, 5, 7], fill=(240, 80, 70, 255))
    d.line([(3, 3), (3, 6)], fill=(240, 80, 70, 255))
    return _img_a_data_uri([img], "image/png")


def icon_feriado_b64() -> str:
    f1 = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
    d1 = ImageDraw.Draw(f1)
    d1.rectangle([1, 3, 6, 7], fill=(225, 50, 50, 255))
    d1.line([(4, 3), (4, 7)], fill=(255, 215, 0, 255))
    d1.line([(1, 5), (6, 5)], fill=(255, 215, 0, 255))
    d1.point([(3, 1), (4, 1)], fill=(255, 215, 0, 255))

    f2 = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
    d2 = ImageDraw.Draw(f2)
    d2.rectangle([1, 3, 6, 7], fill=(225, 50, 50, 255))
    d2.line([(4, 3), (4, 7)], fill=(255, 240, 120, 255))
    d2.line([(1, 5), (6, 5)], fill=(255, 240, 120, 255))
    d2.point([(2, 1), (5, 1)], fill=(255, 240, 120, 255))

    return _img_a_data_uri([f1, f2], "image/gif", duration_ms=400)


def _categoria_wmo(code: int) -> str:
    if code in {95, 96, 99}:
        return "tormenta"
    if code in CODIGOS_LLUVIA_TORMENTA:
        return "lluvia"
    if code in CODIGOS_NUBLADO:
        return "nublado"
    return "sol"


def _etiqueta_clima_es(categoria: str) -> str:
    return {
        "tormenta": "TORMENTA",
        "lluvia": "LLUVIA",
        "nublado": "NUBLADO",
        "sol": "DESPEJADO",
    }.get(categoria, "DESPEJADO")


def obtener_clima_buenos_aires(hoy: date) -> dict:
    url = (
        "https://api.open-meteo.com/v1/forecast"
        "?latitude=-34.6037&longitude=-58.3816"
        "&current=temperature_2m,weather_code"
        "&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max"
        "&timezone=America/Argentina/Buenos_Aires"
    )
    resp = requests.get(url, timeout=10)
    resp.raise_for_status()
    data = resp.json()

    temp = round(data["current"]["temperature_2m"])
    code_actual = int(data["current"]["weather_code"])
    cat_actual = _categoria_wmo(code_actual)
    estado_actual = _etiqueta_clima_es(cat_actual)

    daily = data.get("daily", {})
    fechas = daily.get("time", [])
    codigos = daily.get("weather_code", [])
    maximos = daily.get("temperature_2m_max", [])
    minimos = daily.get("temperature_2m_min", [])
    probs_lluvia = daily.get("precipitation_probability_max", [])

    extremos_hoy = ""
    if maximos and minimos:
        t_min = round(minimos[0])
        t_max = round(maximos[0])
        extremos_hoy = f"MIN {t_min}° MAX {t_max}°"

    prob_lluvia_hoy_texto = ""
    if probs_lluvia and probs_lluvia[0] is not None:
        prob_hoy = round(float(probs_lluvia[0]))
        if prob_hoy >= UMBRAL_PROB_LLUVIA:
            prob_lluvia_hoy_texto = f"PROB LLUVIA {prob_hoy}%"

    prox_lluvia_texto = "SIN LLUVIA"
    for f_str, c_dia in zip(fechas, codigos):
        if int(c_dia) in CODIGOS_LLUVIA_TORMENTA:
            dt_dia = date.fromisoformat(f_str)
            dias_faltan = (dt_dia - hoy).days
            dia_corto = DIAS_CORTO_ES[dt_dia.weekday()]
            detalle = _formatear_dias_faltantes(dias_faltan)
            prox_lluvia_texto = f"LLUVIA: {dia_corto} {dt_dia.day} {detalle}"
            break

    return {
        "temp": temp,
        "estado_actual": estado_actual,
        "categoria_actual": cat_actual,
        "extremos_hoy": extremos_hoy,
        "prob_lluvia_hoy_texto": prob_lluvia_hoy_texto,
        "prox_lluvia_texto": prox_lluvia_texto,
    }


def obtener_proximo_feriado(hoy: date) -> str:
    for f_date, nombre in sorted(FERIADOS_AR, key=lambda item: item[0]):
        dias = (f_date - hoy).days
        if dias >= 0:
            mes_corto = MESES_CORTO_ES[f_date.month]
            detalle = _formatear_dias_faltantes(dias)
            return f"{f_date.day:02d} {mes_corto} {nombre} {detalle}"
    return "SIN FERIADOS"


@app.get("/")
@app.get("/lametric")
def endpoint_lametric():
    ahora = datetime.now(TZ_BA)
    hoy = ahora.date()
    clima = obtener_clima_buenos_aires(hoy)
    feriado_txt = obtener_proximo_feriado(hoy)

    frames = [
        {
            "text": f"{DIAS_ES[hoy.weekday()]} {hoy.day}",
            "icon": icon_calendario_dia_b64(hoy.day),
        },
        {
            "text": f"{clima['temp']}° {clima['estado_actual']}",
            "icon": icon_clima_animado_b64(clima["categoria_actual"]),
        },
    ]

    if clima["extremos_hoy"]:
        frames.append({
            "text": clima["extremos_hoy"],
            "icon": icon_termometro_b64(),
        })

    if clima["prob_lluvia_hoy_texto"]:
        frames.append({
            "text": clima["prob_lluvia_hoy_texto"],
            "icon": icon_clima_animado_b64("lluvia"),
        })

    frames.extend([
        {
            "text": clima["prox_lluvia_texto"],
            "icon": icon_clima_animado_b64("lluvia"),
        },
        {
            "text": feriado_txt,
            "icon": icon_feriado_b64(),
        },
    ])

    return jsonify({"frames": frames})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)

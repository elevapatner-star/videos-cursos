#!/usr/bin/env python3
"""Vídeos verticales a partir de JSON. No toca hacer_video.py ni semana.json."""
import argparse, asyncio, json, os, subprocess, tempfile, textwrap
from datetime import datetime
from zoneinfo import ZoneInfo
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 24
FUENTES = "/usr/share/fonts/truetype/dejavu/"
VERDE, ROJO, AMARILLO = "#3ddc84", "#ff5c5c", "#ffd23f"
ESTADOS = {"open": VERDE, "closed": ROJO, "filtered": AMARILLO}

def F(tam, mono=False):
    return ImageFont.truetype(FUENTES + ("DejaVuSansMono.ttf" if mono else "DejaVuSans-Bold.ttf"), tam)

def texto(d, y, t, tam, color="white", ancho=24):
    for linea in textwrap.wrap(t, ancho):
        d.text((W / 2, y), linea, font=F(tam), fill=color, anchor="ma")
        y += int(tam * 1.3)
    return y

def caja(d, xy, fondo="#111a2b", borde=None):
    d.rounded_rectangle(xy, 24, fill=fondo, outline=borde, width=4)

# Cada escena recibe p (avance de 0 a 1) y revela elementos poco a poco
def visibles(items, p):
    return items[:max(1, min(len(items), int(p * 1.4 * len(items)) + 1))]

def titulo(d, e, p, c):
    texto(d, 620, e["texto"], 92, ancho=17)

def lista(d, e, p, c):
    texto(d, 300, e["titulo"], 68)
    for i, item in enumerate(visibles(e["items"], p)):
        y = 560 + i * 170
        caja(d, (70, y, 1010, y + 140), borde=c["acento"])
        d.text((110, y + 70), f"{i+1}. {item}", font=F(40), fill="white", anchor="lm")

def terminal(d, e, p, c):
    caja(d, (50, 450, 1030, 1300), "#05080d", "#2b3a55")
    for i, col in enumerate([ROJO, AMARILLO, VERDE]):
        d.ellipse((90 + i*50, 485, 120 + i*50, 515), fill=col)
    for i, linea in enumerate(visibles(e["lineas"], p)):
        col = next((v for k, v in ESTADOS.items() if f" {k}" in linea), "#d6e2f0")
        d.text((85, 580 + i * 62), linea, font=F(34, True), fill=col)

def red(d, e, p, c):
    texto(d, 300, e["titulo"], 64)
    d.ellipse((410, 560, 670, 820), outline=c["acento"], width=8)
    d.text((540, 690), "TU PC", font=F(44), fill="white", anchor="mm")
    for i, (puerto, estado) in enumerate(visibles(e["puertos"], p)):
        x, y = 70 + (i % 2) * 490, 1000 + (i // 2) * 180
        d.line((540, 820, x + 225, y), fill=ESTADOS[estado], width=5)
        caja(d, (x, y, x + 450, y + 130), borde=ESTADOS[estado])
        d.text((x + 225, y + 65), f"{puerto}  {estado}", font=F(36), fill=ESTADOS[estado], anchor="mm")

def tabla(d, e, p, c):
    texto(d, 300, e["titulo"], 64)
    filas = visibles(e["filas"], p)
    ancho = 940 // len(e["filas"][0])
    for f, fila in enumerate(filas):
        for k, val in enumerate(fila):
            x, y = 70 + k * ancho, 560 + f * 110
            d.rectangle((x, y, x + ancho, y + 110), fill=c["acento"] if f == 0 else "#ffffff", outline="#9aa8b5", width=2)
            d.text((x + ancho / 2, y + 55), str(val), font=F(38), fill="white" if f == 0 else "#111111", anchor="mm")
    if e.get("formula") and p > 0.7:
        caja(d, (70, 1220, 1010, 1330), borde=AMARILLO)
        d.text((540, 1275), e["formula"], font=F(48, True), fill=AMARILLO, anchor="mm")

def barras(d, e, p, c):
    texto(d, 300, e["titulo"], 64)
    tope = max(v for _, v in e["datos"])
    ancho = 900 // len(e["datos"])
    for i, (nombre, v) in enumerate(e["datos"]):
        x, alto = 90 + i * ancho, 650 * v / tope * min(1, p * 2)
        d.rectangle((x + 15, 1250 - alto, x + ancho - 15, 1250), fill=c["acento"])
        d.text((x + ancho / 2, 1290), nombre, font=F(36), fill="white", anchor="mm")

def cta(d, e, p, c):
    if c.get("limpio"):
        y = texto(d, 330, e["texto"], 76, ancho=20)
        d.text((540, y + 50), e["precio"], font=F(46), fill=VERDE, anchor="mm")
        d.text((110, 700), "Comentarios", font=F(34), fill=GRIS)
        for i, (quien, dice) in enumerate([("Andrés", "¿Sirve si empiezo de cero?"), ("Tú", c["palabra"])]):
            if i == 1 and p < 0.3: break
            y = 770 + i * 190
            caja(d, (90, y, 990, y + 160), "#121418", CIAN if i else None)
            d.text((130, y + 28), quien, font=F(30), fill=GRIS)
            escrito = dice[:int((p - 0.3) * 18)] if i else dice
            d.text((130, y + 80), escrito, font=F(48 if i else 38), fill="white")
        if p > 0.6:
            caja(d, (130, 1200, 950, 1340), c["acento"])
            d.text((540, 1245), f"Comenta {c['palabra']}", font=F(58), fill="white", anchor="mm")
            d.text((540, 1308), "y te paso el link", font=F(34), fill="white", anchor="mm")
        return
    y = texto(d, 500, e["texto"], 72, ancho=20)
    caja(d, (130, y + 80, 950, y + 310), c["acento"])
    texto(d, y + 110, "Comenta", 48)
    texto(d, y + 185, c["palabra"], 80)
    texto(d, y + 350, "y te paso el link", 48)

CIAN, GRIS = "#67d8ef", "#8b8f98"

def mezcla(color, a):
    """Aparición suave sobre fondo negro."""
    a = max(0, min(1, a))
    return tuple(int(int(color.lstrip("#")[i:i+2], 16) * a) for i in (0, 2, 4))

def centrado(d, y, lineas, p, tam=72):
    for i, (t, color) in enumerate(lineas):
        for l in textwrap.wrap(t, int(1650 // tam)):
            d.text((540, y), l, font=F(tam), fill=mezcla(color, (p - i * 0.2) * 6), anchor="ma")
            y += int(tam * 1.3)
    return y

def marco(d):
    d.rounded_rectangle((45, 440, 1035, 1400), 70, outline="#3a3f4a", width=8)
    d.rounded_rectangle((440, 462, 640, 500), 19, fill="#3a3f4a")

def fila(d, y, nombre, detalle, color="white", fondo="#121418"):
    caja(d, (100, y, 980, y + 130), fondo)
    d.text((140, y + 22), nombre, font=F(40), fill=color)
    d.text((140, y + 80), detalle, font=F(28), fill=GRIS)

def app(d, e, p, c):
    """Lo que pasa en la app del router: toca, clave o protegido."""
    centrado(d, 210, [(e["titulo"][0], "#ffffff"), (e["titulo"][1], CIAN)], 1, 70)
    marco(d)
    if e["paso"] == "toca":
        for i, n in enumerate(["Celular de mamá", "Portátil", "Televisor"]):
            fila(d, 540 + i * 150, n, "de la casa")
        tocado = p > 0.5
        fila(d, 990, "Desconocido", "¿es de tu casa?", ROJO, "#4a171c" if tocado else "#2a1012")
        k = min(1, p * 2)  # el dedo sube hasta la fila
        x, y = 860 - 160 * k, 1340 - 285 * k
        d.ellipse((x - 38, y - 38, x + 38, y + 38), fill="#d9dde4")
        if tocado:
            r = 45 + (p - 0.5) * 220
            if r < 130: d.ellipse((x - r, y - r, x + r, y + r), outline=CIAN, width=6)
    elif e["paso"] == "clave":
        d.text((110, 570), "Nueva clave del wifi", font=F(40), fill="white")
        caja(d, (100, 650, 980, 780), borde=CIAN)
        d.text((140, 715), "•" * int(min(1, p * 2) * 16), font=F(60), fill="white", anchor="lm")
        apagado = p > 0.65
        caja(d, (100, 860, 980, 1010))
        d.text((140, 935), "WPS", font=F(46), fill="white", anchor="lm")
        d.rounded_rectangle((780, 895, 930, 975), 40, fill="#3a3f4a" if apagado else VERDE)
        x = 785 if apagado else 855
        d.ellipse((x, 900, x + 70, 970), fill="white")
        caja(d, (250, 1130, 830, 1250), "#1677ff" if p < 0.85 else VERDE)
        d.text((540, 1190), "Guardar" if p < 0.85 else "Guardado ✓", font=F(46), fill="white", anchor="mm")
    else:
        d.ellipse((400, 560, 680, 840), fill=VERDE)
        d.text((540, 700), "✓", font=F(190), fill="black", anchor="mm")
        d.text((540, 920), "Red protegida", font=F(68), fill=VERDE, anchor="mm")
        for i, n in enumerate(["Celular de mamá", "Portátil", "Televisor"]):
            if p > 0.2 + i * 0.15:
                d.text((540, 1040 + i * 90), f"{n}  ✓", font=F(40), fill="white", anchor="mm")

COL = {"v": VERDE, "r": ROJO, "a": AMARILLO, "c": "#6cb6ff", "g": "#8b95a5", "w": "#e6edf3", "m": "#c39bff"}
NODOS = [("ROUTER", 540, 215, "c"), ("WEB LAB", 250, 340, "v"), ("CORREO", 830, 340, "a"),
         ("PC LAB", 250, 510, "v"), ("FTP VIEJO", 830, 510, "r"), ("SEÑUELO", 540, 600, "m")]

def ventana(d, y, alto, nombre):
    caja(d, (30, y, 1050, y + alto), "#161b22")
    for i, col in enumerate([ROJO, AMARILLO, VERDE]):
        d.ellipse((55 + i * 34, y + 18, 75 + i * 34, y + 38), fill=col)
    d.text((180, y + 28), nombre, font=F(26), fill="#8b95a5", anchor="lm")

def lab(d, e, p, c):
    """Monitor de red, título, terminal que escribe y alertas en vivo."""
    ventana(d, 90, 600, "Monitorización del laboratorio")
    for i, (n, x, y, col) in enumerate(NODOS[1:e["nodos"]], 1):
        d.line((540, 215, x, y), fill="#2f6b45", width=4)
        k = (c["t"] * 0.8 + i * 0.23) % 1
        px, py = 540 + (x - 540) * k, 215 + (y - 215) * k
        d.ellipse((px - 9, py - 9, px + 9, py + 9), fill=COL["c"])
    for i, (n, x, y, col) in enumerate(NODOS):
        color = COL[col] if i < e["nodos"] else "#4a5260"
        caja(d, (x - 105, y - 36, x + 105, y + 36), "#0d1117", color)
        d.text((x, y), n, font=F(28), fill=color, anchor="mm")
    alarma = e.get("intruso") and p > 0.55
    borde = ROJO if alarma else COL["c"]
    caja(d, (30, 715, 1050, 880), "#0d1117", borde)
    d.text((540, 768), e["titulo"], font=F(54), fill="white", anchor="mm")
    d.text((540, 837), e["sub"], font=F(32), fill=AMARILLO, anchor="mm")
    ventana(d, 905, 500, "Terminal")
    escrito = e["cmd"][:int(len(e["cmd"]) * min(1, p * 3.3))]
    d.text((60, 975), "$ " + escrito + "_", font=F(32, True), fill="white")
    for i, (linea, col) in enumerate(e["salida"]):
        if p > 0.35 + i * 0.09:
            d.text((60, 1040 + i * 54), linea, font=F(29, True), fill=COL[col])
    ventana(d, 1430, 340, "Alertas en vivo")
    for i, (hora, texto_, col) in enumerate(e["alertas"][-4:]):
        d.text((60, 1505 + i * 58), hora, font=F(28, True), fill=COL["g"])
        d.text((250, 1505 + i * 58), texto_, font=F(30), fill=COL[col])
    if alarma:
        caja(d, (90, 300, 990, 500), "#4a0f12" if int(c["t"] * 6) % 2 else "#2e0a0c", ROJO)
        d.text((540, 365), "INTRUSO DETECTADO", font=F(66), fill="white", anchor="mm")
        d.text((540, 445), "192.168.1.77 abrió claves.txt", font=F(34), fill="#ffb4b4", anchor="mm")

def panel(d, e, p, c):
    """Título, terminal o rejilla de puertos, y consejo. Estilo azul."""
    borde = ROJO if e.get("alerta") else COL["c"]
    d.text((540, 130), e["paso"], font=F(34), fill=COL["c"], anchor="mm")
    caja(d, (30, 185, 1050, 410), "#0d1117", borde)
    d.text((540, 265), e["titulo"], font=F(66 if len(e["titulo"]) < 20 else 52), fill="white", anchor="mm")
    d.text((540, 355), e["sub"], font=F(36), fill=AMARILLO, anchor="mm")
    if e.get("puertos"):
        for i, (num, nom) in enumerate(e["puertos"]):
            x, y = 40 + (i % 3) * 340, 470 + (i // 3) * 215
            on = p * 1.5 * len(e["puertos"]) >= i
            col = [COL["c"], VERDE, AMARILLO, COL["m"]][i % 4] if on else "#3a4150"
            caja(d, (x, y, x + 320, y + 190), "#161b22", col)
            d.text((x + 160, y + 70), num, font=F(62, True), fill=col, anchor="mm")
            d.text((x + 160, y + 145), nom, font=F(34), fill="white" if on else col, anchor="mm")
    else:
        ventana(d, 450, 760, "Terminal")
        y = 530
        for i, (linea, col) in enumerate(e["salida"]):
            if p * 1.5 * len(e["salida"]) >= i:
                d.text((55, y), linea, font=F(29, True), fill=COL[col])
            y += 62
    caja(d, (30, 1365, 1050, 1530), "#161b22", borde)
    lineas = textwrap.wrap(e["tip"], 44)
    for i, l in enumerate(lineas):
        d.text((540, 1447 + (i - (len(lineas) - 1) / 2) * 56), l, font=F(38), fill="white", anchor="mm")

def wifi(d, e, p, c):
    centrado(d, 230, [(e["titulo"][0], "#ffffff"), (e["titulo"][1], CIAN)], 1, 62)
    marco(d)
    caja(d, (80, 540, 1000, 1330), "#121418")
    d.text((130, 590), e["red"], font=F(50), fill="white")
    d.text((130, 660), "Red protegida · WPA2", font=F(32), fill=VERDE)
    for i, (nombre, ip) in enumerate(e["equipos"]):
        y = 750 + i * 130
        d.ellipse((130, y, 214, y + 84), fill="#22262e")
        d.text((172, y + 42), nombre[0], font=F(36), fill=CIAN, anchor="mm")
        d.text((245, y), nombre, font=F(42), fill="white")
        d.text((245, y + 54), ip, font=F(28), fill=GRIS)
        d.text((950, y + 28), f"{0.3 + i * 0.8 + (int(p * 12) % 3) * 0.1:.1f} MB/s", font=F(28), fill=GRIS, anchor="ra")
    if p >= 0.45:
        late = int((p - 0.45) * 12) % 2
        caja(d, (100, 1150, 980, 1310), "#3a1216" if late else "#2a1012", ROJO)
        d.text((140, 1175), "Desconocido", font=F(52), fill=ROJO)
        d.text((140, 1245), e["alerta"], font=F(30), fill=ROJO)
        d.text((940, 1185), f"{8 + (int(p * 20) % 9) / 10:.1f} MB/s", font=F(36), fill=ROJO, anchor="ra")

def frase(d, e, p, c):
    for i in range(3):  # ondas de wifi que se encienden
        r = 90 + i * 85
        encendida = int(p * 9) % 3 >= i
        d.arc((540 - r, 600 - r, 540 + r, 600 + r), 225, 315, fill=CIAN if encendida else "#26313a", width=26)
    d.ellipse((512, 572, 568, 628), fill=CIAN)
    centrado(d, 780, e["lineas"], p, 80)

def pasos(d, e, p, c):
    d.text((100, 520), e["titulo"], font=F(66), fill="white")
    for i, (t, detalle) in enumerate(e["items"]):
        if p < i * 0.4: continue
        y = 700 + i * 230
        d.ellipse((100, y, 180, y + 80), fill=CIAN)
        d.text((140, y + 40), str(i + 1), font=F(44), fill="black", anchor="mm")
        d.text((215, y), t, font=F(44), fill="white")
        d.text((215, y + 66), detalle, font=F(30), fill=GRIS)

ESCENAS = dict(panel=panel, lab=lab, app=app, wifi=wifi, frase=frase, pasos=pasos, titulo=titulo, lista=lista, terminal=terminal, red=red, tabla=tabla, barras=barras, cta=cta)

def fotograma(e, p, t, c, sub):
    img = Image.new("RGB", (W, H), c["fondo"])
    d = ImageDraw.Draw(img)
    if c.get("limpio"):
        ESCENAS[e["tipo"]](d, e, p, c)
        k = 1 if e["tipo"] in ("lab", "panel") else min(1, c["seg"] / 0.25)  # aparece subiendo
        if k < 1:
            movida = Image.new("RGB", (W, H), "black")
            movida.paste(img, (0, int(90 * (1 - k) ** 2)))
            img = Image.blend(Image.new("RGB", (W, H), "black"), movida, k)
            d = ImageDraw.Draw(img)
        d.rectangle((0, 0, int(W * t / c["total"]), 10), fill=CIAN)
        if e["tipo"] in ("wifi", "app"):
            palabras = sub.split()
            x = 540 - d.textlength(sub, font=F(44)) / 2
            activa = min(len(palabras) - 1, int(c["avance"] * len(palabras)))
            for j, w in enumerate(palabras):
                d.text((x, 1450), w, font=F(44), fill=CIAN if j == activa else "white")
                x += d.textlength(w + " ", font=F(44))
        if e["tipo"] in ("lab", "panel"):
            d.text((540, 1830), c["marca"], font=F(30), fill="#8b95a5", anchor="mm")
            return img
        d.text((540, 1650), c["marca"], font=F(30), fill="#5b5f68", anchor="mm")
        return img
    for x in range(0, W, 90): d.line((x, 0, x, H), fill=c["rejilla"])
    for y in range(int(t * 30) % 90, H, 90): d.line((0, y, W, y), fill=c["rejilla"])
    d.rectangle((0, 0, int(W * t / c["total"]), 12), fill=c["acento"])
    d.text((W / 2, 170), c["marca"], font=F(34), fill=c["acento"], anchor="mm")
    ESCENAS[e["tipo"]](d, e, p, c)
    y = 1430
    for linea in textwrap.wrap(sub, 26):
        d.text((W / 2, y), linea, font=F(50), fill=AMARILLO, anchor="ma", stroke_width=5, stroke_fill="black")
        y += 68
    return img

def ff(*args):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *args], check=True)

async def voz(txt, nombre, ruta):
    import edge_tts
    await edge_tts.Communicate(txt, nombre, rate="+15%").save(ruta)

def duracion(ruta):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
                 "format=duration", "-of", "csv=p=0", ruta]))

SONIDOS = {
    "pop": "aevalsrc='0.25*sin(2*PI*(420*t+1500*t*t))*exp(-18*t)':d=0.25:s=48000",
    "pshim": "aevalsrc='0.45*sin(2*PI*(1200*t-900*t*t))*exp(-6*t)+0.2*(random(0)-0.5)*exp(-18*t)':d=0.6:s=48000",
    "tin": "aevalsrc='0.3*sin(2*PI*1568*t)*exp(-7*t)':d=0.5:s=48000",
}

def efecto(e, dur):
    """pshim cuando aparece algo rojo, tin en el cierre."""
    if e["tipo"] == "wifi":
        return "pshim", dur * 0.45
    if e["tipo"] == "cta":
        return "tin", 0
    if e["tipo"] == "panel":
        return ("pshim" if e.get("alerta") else "pop"), 0
    if e["tipo"] == "lab":
        if e.get("intruso"): return "pshim", dur * 0.55
        return ("tin" if e.get("fin") else "pop"), 0
    if e["tipo"] == "app":
        return {"toca": ("pop", dur * 0.5), "clave": ("pop", dur * 0.65), "protegido": ("tin", 0)}[e["paso"]]
    if e["tipo"] in ("frase", "pasos"):
        return "pop", 0
    items = e.get("lineas") or e.get("puertos") or []
    for i, item in enumerate(items):
        if " closed" in str(item) or "'closed'" in str(item):
            return "pshim", dur * i / (1.4 * len(items))
    return None, 0

def render(video, curso, sin_voz):
    with tempfile.TemporaryDirectory() as tmp:
        audios, durs = [], []
        for i, e in enumerate(video["escenas"]):
            a = f"{tmp}/{i}.wav"
            if sin_voz:
                dur = max(2.5, len(e["voz"].split()) / 2.6)
                ff("-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono", "-t", str(dur), a)
            else:
                mp3 = f"{tmp}/{i}.mp3"
                asyncio.run(voz(e["voz"], curso["voz"], mp3))
                corte = "silenceremove=start_periods=1:start_threshold=-45dB"
                ff("-i", mp3, "-af", f"{corte},areverse,{corte},areverse,silenceremove=stop_periods=-1:stop_duration=0.3:stop_threshold=-45dB", "-ar", "48000", "-ac", "1", f"{tmp}/{i}_c.wav")
                dur = duracion(f"{tmp}/{i}_c.wav") + 0.15
                ff("-i", f"{tmp}/{i}_c.wav", "-af", "apad", "-t", str(dur), a)
            frames = round(dur * FPS)
            ff("-i", a, "-af", "apad", "-t", str(frames / FPS), f"{tmp}/{i}_ok.wav")
            final = f"{tmp}/{i}_ok.wav"
            nombre, t = efecto(e, frames / FPS)
            if nombre:
                final = f"{tmp}/{i}_fx.wav"
                ff("-i", f"{tmp}/{i}_ok.wav", "-f", "lavfi", "-i", SONIDOS[nombre], "-filter_complex",
                   f"[1]adelay={int(t * 1000)}:all=1[s];[0][s]amix=inputs=2:duration=first:normalize=0", final)
            audios.append(final); durs.append(frames)
        with open(f"{tmp}/lista.txt", "w") as f:
            f.writelines(f"file '{a}'\n" for a in audios)
        ff("-f", "concat", "-safe", "0", "-i", f"{tmp}/lista.txt", f"{tmp}/voz.wav")

        curso = {**curso, "total": sum(durs) / FPS}
        os.makedirs("salida", exist_ok=True)
        salida = f"salida/{video['fecha']}_{video['curso']}.mp4"
        proc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo",
            "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", f"{tmp}/voz.wav",
            "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-af", "loudnorm=I=-15:TP=-1.5", "-ar", "48000",
            "-shortest", salida], stdin=subprocess.PIPE)
        n = 0
        for e, frames in zip(video["escenas"], durs):
            palabras = e["voz"].split()
            trozos = [" ".join(palabras[j:j+5]) for j in range(0, len(palabras), 4)]
            for k in range(frames):
                p = k / frames
                curso["t"] = n / FPS
                curso["seg"], curso["avance"] = k / FPS, (p * len(trozos)) % 1
                img = fotograma(e, p, n / FPS, curso, trozos[int(p * len(trozos))])
                proc.stdin.write(img.tobytes()); n += 1
        proc.stdin.close()
        if proc.wait(): raise SystemExit("FFmpeg falló")
        print(f"Listo: {salida} ({n / FPS:.1f} s)")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--fecha", default=datetime.now(ZoneInfo("America/Bogota")).date().isoformat())
    ap.add_argument("--todos", action="store_true")
    ap.add_argument("--sin-voz", action="store_true")
    a = ap.parse_args()
    cursos = json.load(open("cursos.json", encoding="utf-8"))
    videos = json.load(open("contenido/semana_pro.json", encoding="utf-8"))["videos"]
    elegidos = [v for v in videos if a.todos or v["fecha"] == a.fecha]
    if not elegidos: raise SystemExit(f"No hay vídeo para {a.fecha}")
    for v in elegidos:
        render(v, cursos[v["curso"]], a.sin_voz)
        if v.get("descripcion"):
            with open(f"salida/{v['fecha']}_{v['curso']}.txt", "w", encoding="utf-8") as f:
                f.write(v["descripcion"])

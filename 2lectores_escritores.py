"""
    LA BIBLIOTECA MÁGICA — Lectores y Escritores 
    Concepto: Sincronización con Semáforos (SO)  

CONTROLES:
  ESPACIO  →  Pausar / Reanudar
  R        →  Reiniciar
  ↑ / ↓   →  Velocidad
  ESC      →  Salir
"""

import pygame
import threading
import random
import time
import sys
import math
"""
══════════════════════════════════════════════════
  PANTALLA Y FPS
══════════════════════════════════════════════════
"""
ANCHO, ALTO = 900, 850
FPS         = 60

NEGRO      = (  10,  10,  15)
GRIS_OSC   = (  28,  28,  38)
GRIS_MED   = (  55,  55,  72)
GRIS_CLAR  = ( 140, 140, 160)
BLANCO     = ( 230, 230, 240)

VERDE      = (  50, 200, 120)
VERDE_OSC  = (  20,  90,  50)
ROJO       = ( 230,  80,  60)
ROJO_OSC   = ( 100,  30,  20)
AMARILLO   = ( 240, 190,  40)
AMARILLO_OSC=(  90,  70,  10)
AZUL       = (  70, 140, 240)
AZUL_OSC   = (  20,  50, 110)
MORADO     = ( 160,  80, 240)
NARANJA    = ( 240, 130,  40)


# ESTADO COMPARTIDO DE LA SIMULACIÓN

base_de_datos      = "Cuento Inicial"
lectores_dentro    = 0
total_escrituras   = 0
mutex              = threading.Semaphore(1)
db_acceso          = threading.Semaphore(1)
pausado            = False
velocidad          = 1.0
mensajes           = []          # burbujas de texto flotantes
msg_lock           = threading.Lock()


#  PERSONAJES
EMOJIS_LECTOR   = ["👦", "👧", "🧒"]
EMOJIS_ESCRITOR = ["🧙"]
NOMBRES_LECTOR  = ["Ana", "Luis", "Mia"]
NOMBRES_ESCRITOR= ["Escritor"]

# Posiciones destino de la mesa (dentro de la biblioteca)
MESA_SLOTS = [(360, 310), (430, 310), (500, 310)]

#  CLASE PERSONAJE
class Personaje:
    # Estados internos
    IDLE      = "idle"       # descansando afuera
    CAMINANDO = "walking"    # se mueve hacia la biblioteca
    LEYENDO   = "reading"    # sentado leyendo
    ESCRIBIENDO="writing"    # escribiendo en la pizarra
    ESPERANDO = "waiting"    # bloqueado en la puerta
    SALIENDO  = "leaving"    # camina de vuelta

    def __init__(self, pid, tipo, emoji, nombre, inicio_xy):
        self.pid       = pid
        self.tipo      = tipo        # "lector" | "escritor"
        self.emoji     = emoji
        self.nombre    = nombre
        self.estado    = self.IDLE
        self.x         = float(inicio_xy[0])
        self.y         = float(inicio_xy[1])
        self.home_xy   = inicio_xy
        self.target_xy = inicio_xy
        self.progreso  = 0.0        # 0-1 para barra de acción
        self.burbuja   = ""         # texto flotante encima
        self.tick_burbuja = 0       # cuántos frames muestra la burbuja
        self.angulo    = 0.0        # para animación de salto/bounce

    def mover(self, dt):
        tx, ty = self.target_xy
        dx, dy = tx - self.x, ty - self.y
        dist   = math.hypot(dx, dy)
        speed  = 180 * velocidad     # px por segundo
        if dist > 2:
            paso = min(speed * dt, dist)
            self.x += dx / dist * paso
            self.y += dy / dist * paso
        else:
            self.x, self.y = tx, ty

    def hablar(self, texto, frames=120):
        self.burbuja      = texto
        self.tick_burbuja = frames

    def en_destino(self):
        return math.hypot(self.target_xy[0] - self.x,
                          self.target_xy[1] - self.y) < 3

# ══════════════════════════════════════════════════
#  CREAR PERSONAJES
# ══════════════════════════════════════════════════
# Posiciones de espera (fuera de la biblioteca, abajo)
HOMES_LECTORES  = [(100, 510), (200, 530), (300, 510)]
HOMES_ESCRITORES= [(800, 510)]
PUERTA_ESPERA   = [(360, 430), (430, 430), (500, 430), (600, 430)]

personajes: list[Personaje] = []
for i in range(3):
    personajes.append(Personaje(i, "lector",
                                EMOJIS_LECTOR[i],
                                NOMBRES_LECTOR[i],
                                HOMES_LECTORES[i]))
for i in range(1):
    personajes.append(Personaje(3 + i, "escritor",
                                EMOJIS_ESCRITOR[i],
                                NOMBRES_ESCRITOR[i],
                                HOMES_ESCRITORES[i]))

# ══════════════════════════════════════════════════
#  HILO LECTOR
# ══════════════════════════════════════════════════
def hilo_lector(pid: int):
    global lectores_dentro
    p = personajes[pid]

    while True:
        while pausado:
            time.sleep(0.05)

        # 1) Descansar 
        p.estado   = Personaje.IDLE
        p.target_xy= p.home_xy
        p.progreso = 0.0
        p.hablar(" descansando")
        pausa = random.uniform(2, 5) / velocidad
        t0 = time.time()
        while time.time() - t0 < pausa:
            p.progreso = (time.time() - t0) / pausa
            time.sleep(0.05)
            while pausado: time.sleep(0.05)

        # 2) Caminar a la puerta
        p.estado    = Personaje.CAMINANDO
        p.target_xy = PUERTA_ESPERA[pid]
        p.hablar("voy a leer!")
        while not p.en_destino():
            time.sleep(0.05)
            while pausado: time.sleep(0.05)

        # 3) Pedir mutex (cerrojo de entrada)
        p.estado = Personaje.ESPERANDO
        p.hablar("pido llave…")
        mutex.acquire()
        lectores_dentro += 1
        if lectores_dentro == 1:
            p.hablar("soy el primero, ¡cierro al escritor!")
            db_acceso.acquire()
        mutex.release()

        # 4) Entrar y leer
        p.estado    = Personaje.LEYENDO
        p.target_xy = MESA_SLOTS[pid]
        p.hablar("leyendo…")
        while not p.en_destino():
            time.sleep(0.05)
            while pausado: time.sleep(0.05)

        duracion = random.uniform(2, 4) / velocidad
        t0 = time.time()
        while time.time() - t0 < duracion:
            p.progreso = (time.time() - t0) / duracion
            time.sleep(0.05)
            while pausado: time.sleep(0.05)

        # 5) Salir
        p.estado    = Personaje.SALIENDO
        p.target_xy = PUERTA_ESPERA[pid]
        p.hablar("terminé de leer")
        mutex.acquire()
        lectores_dentro -= 1
        if lectores_dentro == 0:
            p.hablar("soy el unico, ¡abro al escritor!")
            db_acceso.release()
        mutex.release()

        while not p.en_destino():
            time.sleep(0.05)
            while pausado: time.sleep(0.05)

        p.progreso = 0.0

#  HILO ESCRITOR
def hilo_escritor(pid_escritor: int):
    global base_de_datos, total_escrituras
    p = personajes[3 + pid_escritor]

    while True:
        while pausado:
            time.sleep(0.05)

        # 1) Descansar
        p.estado    = Personaje.IDLE
        p.target_xy = p.home_xy
        p.progreso  = 0.0
        p.hablar("💤 preparando idea…")
        pausa = random.uniform(4, 8) / velocidad
        t0 = time.time()
        while time.time() - t0 < pausa:
            p.progreso = (time.time() - t0) / pausa
            time.sleep(0.05)
            while pausado: time.sleep(0.05)

        # 2) Caminar a la puerta
        p.estado    = Personaje.CAMINANDO
        p.target_xy = PUERTA_ESPERA[3]
        p.hablar("voy a escribir!")
        while not p.en_destino():
            time.sleep(0.05)
            while pausado: time.sleep(0.05)

        # 3) Esperar acceso exclusivo
        p.estado = Personaje.ESPERANDO
        p.hablar("espero a que salgan todos…")
        db_acceso.acquire()

        # 4) Entrar y escribir en la pizarra
        p.estado    = Personaje.ESCRIBIENDO
        p.target_xy = (560, 300)   # pizarra
        p.hablar("¡solo yo puedo estar aquí!")
        while not p.en_destino():
            time.sleep(0.05)
            while pausado: time.sleep(0.05)

        duracion = random.uniform(2, 4) / velocidad
        t0 = time.time()
        while time.time() - t0 < duracion:
            p.progreso = (time.time() - t0) / duracion
            time.sleep(0.05)
            while pausado: time.sleep(0.05)

        temas = ["Dragones", "Lunas", "Unicornios",
                 "Cohetes", "Océanos", "Magia", "Rayos"]
        base_de_datos   = random.choice(temas)
        total_escrituras += 1

        # 5) Salir
        db_acceso.release()
        p.estado    = Personaje.SALIENDO
        p.target_xy = PUERTA_ESPERA[3]
        p.hablar("¡listo, escribí un nuevo cuento!")
        while not p.en_destino():
            time.sleep(0.05)
            while pausado: time.sleep(0.05)
        p.progreso = 0.0

#  DIBUJO HELPERS
def draw_roundrect(surf, color, rect, r=12, border=0, bcol=None):
    pygame.draw.rect(surf, color, rect, border_radius=r)
    if border:
        pygame.draw.rect(surf, bcol or color, rect, border, border_radius=r)

def draw_barra(surf, rect, pct, color, bg=(50,50,70)):
    x, y, w, h = rect
    pygame.draw.rect(surf, bg, rect, border_radius=h//2)
    if pct > 0:
        pygame.draw.rect(surf, color,
                         (x, y, max(h, int(w * min(pct,1))), h),
                         border_radius=h//2)

def txt(surf, font, texto, pos, color=BLANCO, anchor="topleft"):
    s = font.render(str(texto), True, color)
    r = s.get_rect(**{anchor: pos})
    surf.blit(s, r)
    return r

#  DIBUJO — BIBLIOTECA (fondo escenario)
def draw_biblioteca(surf, fonts):
    # Edificio
    bib_rect = (240, 140, 420, 310)
    draw_roundrect(surf, (35, 30, 55), bib_rect, r=16)
    draw_roundrect(surf, (0,0,0,0), bib_rect, r=16, border=3, bcol=(100, 80, 160))

    # Techo triangular
    pts = [(240,140),(450,60),(660,140)]
    pygame.draw.polygon(surf, (55, 40, 90), pts)
    pygame.draw.polygon(surf, (100, 80, 160), pts, 3)

    # Título de la biblioteca
    txt(surf, fonts["titulo_bib"],
        "BIBLIOTECA MÁGICA", (450, 80), BLANCO, anchor="center")

    # Puerta
    draw_roundrect(surf, (20,15,35), (410, 380, 80, 70), r=8)
    draw_roundrect(surf, (0,0,0), (410, 380, 80, 70), r=8, border=2, bcol=(150,120,200))
    txt(surf, fonts["small"], "Puerta", (450, 410), anchor="center")

    # Mesa interior
    draw_roundrect(surf, (60, 45, 80), (330, 300, 220, 30), r=6)
    txt(surf, fonts["small"], "MESA DE LECTURA", (440, 307), GRIS_CLAR, anchor="center")

    # Pizarra
    draw_roundrect(surf, (30, 60, 40), (530, 220, 120, 80), r=6)
    draw_roundrect(surf, (0,0,0), (530, 220, 120, 80), r=6, border=2, bcol=VERDE_OSC)
    txt(surf, fonts["small"], "PIZARRA", (590, 228), VERDE, anchor="center")
    txt(surf, fonts["burbuja"], base_de_datos, (590, 255), AMARILLO, anchor="center")

    # Ventanas decorativas
    for wx in [270, 590]:
        draw_roundrect(surf, (50, 80, 120), (wx, 170, 50, 50), r=6)
        draw_roundrect(surf, (0,0,0), (wx, 170, 50, 50), r=6, border=2, bcol=(70,120,200))
        txt(surf, fonts["small"], "Ventana", (wx+25, 193), anchor="center")

    # Estante de libros
    draw_roundrect(surf, (45, 35, 60), (255, 240, 100, 110), r=4)
    libros = ["1","2","3","4","5","6"]
    for i, lb in enumerate(libros):
        txt(surf, fonts["small"], lb, (263 + (i%3)*30, 250 + (i//3)*40), anchor="center")

    # Suelo / camino
    pygame.draw.line(surf, GRIS_MED, (0, 460), (ANCHO, 460), 2)
    txt(surf, fonts["tiny"], "— zona de espera —",
        (ANCHO//2, 465), GRIS_MED, anchor="center")

#  DIBUJO — PERSONAJE
def draw_personaje(surf, fonts, p: Personaje, dt):
    p.mover(dt)
    p.angulo += dt * 4 if p.estado in (Personaje.LEYENDO, Personaje.ESCRIBIENDO) else 0

    x, y = int(p.x), int(p.y)

    # Color de sombra según estado
    color_map = {
        Personaje.IDLE:       GRIS_MED,
        Personaje.CAMINANDO:  AZUL,
        Personaje.ESPERANDO:  AMARILLO,
        Personaje.LEYENDO:    VERDE,
        Personaje.ESCRIBIENDO:ROJO,
        Personaje.SALIENDO:   AZUL_OSC,
    }
    c = color_map.get(p.estado, GRIS_MED)

    # Sombra
    pygame.draw.ellipse(surf, (0,0,0), (x-22, y+18, 44, 14))

    # Bounce suave cuando está activo
    offset_y = 0
    if p.estado in (Personaje.LEYENDO, Personaje.ESCRIBIENDO):
        offset_y = int(math.sin(p.angulo) * 4)

    # Círculo de fondo (estado)
    pygame.draw.circle(surf, c, (x, y - 2 + offset_y), 26)
    pygame.draw.circle(surf, BLANCO, (x, y - 2 + offset_y), 26, 2)

    # Emoji
    es = fonts["emoji"]
    ei = es.render(p.emoji, True, BLANCO)
    surf.blit(ei, ei.get_rect(center=(x, y - 4 + offset_y)))

    # Barra de progreso debajo
    if p.progreso > 0 and p.estado not in (Personaje.IDLE, Personaje.SALIENDO):
        draw_barra(surf, (x-24, y+28, 48, 7), p.progreso, c)

    # Nombre
    txt(surf, fonts["nombre"], p.nombre, (x, y + 40), BLANCO, anchor="center")

    # Burbuja de texto
    if p.tick_burbuja > 0:
        p.tick_burbuja -= 1
        alpha = min(255, p.tick_burbuja * 4)
        bs    = fonts["burbuja"].render(p.burbuja, True, NEGRO)
        bw, bh = bs.get_width() + 14, bs.get_height() + 8
        bx, by = x - bw//2, y - 68 + offset_y
        bubble_surf = pygame.Surface((bw, bh), pygame.SRCALPHA)
        pygame.draw.rect(bubble_surf, (*AMARILLO, alpha), (0,0,bw,bh), border_radius=8)
        bubble_surf.blit(bs, (7, 4))
        surf.blit(bubble_surf, (bx, by))
        # colita
        pygame.draw.polygon(surf, AMARILLO,
                            [(x-6, by+bh), (x+6, by+bh), (x, by+bh+10)])


#  PANEL LATERAL — explicación en tiempo real
def draw_panel(surf, fonts):
    px, py, pw, ph = 0, 0, 230, ALTO
    draw_roundrect(surf, GRIS_OSC, (px, py, pw, ph), r=0)
    pygame.draw.line(surf, GRIS_MED, (pw, 0), (pw, ALTO), 2)

    # ─ Título
    txt(surf, fonts["panel_titulo"], "¿QUÉ PASA?", (pw//2, 18), AMARILLO, anchor="center")

    # ─ Semáforos
    y = 52
    txt(surf, fonts["label"], "SEMÁFOROS", (12, y), GRIS_CLAR)
    y += 22

    sem_mutex_val = 1 if mutex._value > 0 else 0
    sem_db_val    = 1 if db_acceso._value > 0 else 0

    for nombre, val, desc in [
        ("mutex", sem_mutex_val, "protege el contador"),
        ("db_acceso", sem_db_val, "llave de la biblioteca"),
    ]:
        col = VERDE if val == 1 else ROJO
        icn = "Estado (Disponible):" if val == 1 else "Estado (Ocupado):"
        draw_roundrect(surf, (40,40,55), (8, y, pw-16, 52), r=8)
        txt(surf, fonts["sem_nombre"], f"{icn} {nombre}", (16, y+6), col)
        txt(surf, fonts["tiny"], f"valor = {val}  ({'libre' if val==1 else 'ocupado'})", (16, y+24), GRIS_CLAR)
        txt(surf, fonts["tiny"], desc, (16, y+38), GRIS_MED)
        y += 60

    # ─ Contador lectores
    y += 6
    draw_roundrect(surf, (40,40,55), (8, y, pw-16, 50), r=8)
    txt(surf, fonts["label"], "lectores_dentro", (16, y+6), GRIS_CLAR)
    col2 = VERDE if lectores_dentro > 0 else GRIS_MED
    txt(surf, fonts["contador"], str(lectores_dentro), (pw//2, y+30), col2, anchor="center")
    y += 58

    # ─ Pizarra / BD
    draw_roundrect(surf, (40,40,55), (8, y, pw-16, 50), r=8)
    txt(surf, fonts["label"], "pizarra dice:", (16, y+6), GRIS_CLAR)
    txt(surf, fonts["burbuja"], base_de_datos, (pw//2, y+32), AMARILLO, anchor="center")
    y += 58

    # ─ Total escrituras
    draw_roundrect(surf, (40,40,55), (8, y, pw-16, 36), r=8)
    txt(surf, fonts["tiny"], f" escrituras totales: {total_escrituras}", (16, y+11), BLANCO)
    y += 44

    # ─ Leyenda estados
    y += 6
    txt(surf, fonts["label"], "ESTADOS", (12, y), GRIS_CLAR)
    y += 20
    leyenda = [
        (GRIS_MED,  "Descansando"),
        (AZUL,      "Caminando"),
        (AMARILLO,  "Esperando llave"),
        (VERDE,     "Leyendo"),
        (ROJO,      "Escribiendo"),
    ]
    for col, label in leyenda:
        pygame.draw.circle(surf, col, (20, y+9), 8)
        txt(surf, fonts["tiny"], label, (34, y+2), BLANCO)
        y += 22

    # ─ Explicación conceptual (scrolling simple)
    y += 10
    pygame.draw.line(surf, GRIS_MED, (8, y), (pw-8, y), 1)
    y += 8
    txt(surf, fonts["label"], "¿POR QUÉ?", (12, y), AMARILLO)
    y += 18
    concepto = [
        "Varios niños pueden leer",
        "al mismo tiempo (no se",
        "molestan entre sí).",
        "",
        "Pero si el Escritor quiere",
        "escribir, espera a que",
        "todos salgan primero.",
        "",
        "Así nadie lee algo que",
        "está siendo cambiado.",
        "",
        "En tu PC pasa igual",
        "con archivos y memoria.",
    ]
    for linea in concepto:
        txt(surf, fonts["tiny"], linea, (12, y), GRIS_CLAR)
        y += 16

    # ─ Controles
    pygame.draw.line(surf, GRIS_MED, (8, ALTO-95), (pw-8, ALTO-95), 1)
    controles = [
        ("ESPACIO", "pausar/reanudar"),
        ("↑ / ↓",  f"velocidad: {velocidad:.1f}x"),
        ("R",       "reiniciar"),
        ("ESC",     "salir"),
    ]
    cy = ALTO - 88
    for tecla, accion in controles:
        draw_roundrect(surf, GRIS_MED, (10, cy, 48, 16), r=4)
        txt(surf, fonts["tiny"], tecla, (34, cy+2), NEGRO, anchor="center")
        txt(surf, fonts["tiny"], accion, (66, cy+2), GRIS_CLAR)
        cy += 20

#  INDICADOR DE PAUSA
def draw_pausa(surf, fonts):
    overlay = pygame.Surface((ANCHO, ALTO), pygame.SRCALPHA)
    overlay.fill((0,0,0,120))
    surf.blit(overlay, (0,0))
    txt(surf, fonts["titulo_bib"], "PAUSADO", (ANCHO//2, ALTO//2), AMARILLO, anchor="center")
    txt(surf, fonts["label"], "Presiona ESPACIO para continuar",
        (ANCHO//2, ALTO//2+50), BLANCO, anchor="center")


#  INICIAR HILOS
def iniciar_hilos():
    global lectores_dentro, total_escrituras, base_de_datos
    lectores_dentro   = 0
    total_escrituras  = 0
    base_de_datos     = "Cuento Inicial"
    for i in range(3):
        t = threading.Thread(target=hilo_lector, args=(i,), daemon=True)
        t.start()
    for i in range(1):
        t = threading.Thread(target=hilo_escritor, args=(i,), daemon=True)
        t.start()

#  MAIN
def main():
    global pausado, velocidad

    pygame.init()
    screen = pygame.display.set_mode((ANCHO, ALTO))
    pygame.display.set_caption("La Biblioteca Mágica — Lectores y Escritores")
    clock = pygame.time.Clock()

    # ── Fuentes ──
    def F(size, bold=False):
        return pygame.font.SysFont("segoeui, arial, helvetica", size, bold=bold)

    fonts = {
        "titulo_bib":  F(22, bold=True),
        "panel_titulo":F(15, bold=True),
        "label":       F(12, bold=True),
        "sem_nombre":  F(13, bold=True),
        "contador":    F(28, bold=True),
        "burbuja":     F(12),
        "nombre":      F(12, bold=True),
        "small":       F(13),
        "tiny":        F(11),
        "emoji":       F(20),
    }

    # Fondo 
    bg = pygame.Surface((ANCHO, ALTO))
    for row in range(ALTO):
        t = row / ALTO
        r = int(10 + 8*t)
        g = int(8  + 5*t)
        b = int(18 + 12*t)
        pygame.draw.line(bg, (r,g,b), (0,row), (ANCHO,row))

    iniciar_hilos()

    prev_time = time.time()

    while True:
        now  = time.time()
        dt   = min(now - prev_time, 0.05)
        prev_time = now

        # ── Eventos ──
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit(); sys.exit()
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    pygame.quit(); sys.exit()
                if event.key == pygame.K_SPACE:
                    pausado = not pausado
                if event.key == pygame.K_UP:
                    velocidad = min(4.0, round(velocidad + 0.5, 1))
                if event.key == pygame.K_DOWN:
                    velocidad = max(0.5, round(velocidad - 0.5, 1))
                if event.key == pygame.K_r:
                    # Reinicio simple: resetear posiciones de personajes
                    for p in personajes:
                        p.x, p.y   = p.home_xy
                        p.target_xy= p.home_xy
                        p.estado   = Personaje.IDLE
                        p.progreso = 0.0

        # ── Render ──
        screen.blit(bg, (0,0))

        # Escenario (desplazado a la derecha del panel)
        draw_biblioteca(screen, fonts)

        # Personajes
        if not pausado:
            for p in personajes:
                draw_personaje(screen, fonts, p, dt)
        else:
            for p in personajes:
                draw_personaje(screen, fonts, p, 0)

        # Panel lateral (siempre encima)
        draw_panel(screen, fonts)

        #Pausa
        if pausado:
            draw_pausa(screen, fonts)

        pygame.display.flip()
        clock.tick(FPS)


if __name__ == "__main__":
    main()

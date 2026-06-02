"""
    FILOSOFOS COMENSALES - VISUALIZACION GRAFICA
    Sistemas Operativos - Pygame + Threads

CONTROLES:
ESPACIO -> Iniciar simulacion
R       -> Reiniciar
ESC     -> Salir
"""

import pygame
import threading
import time
import random
import math
import sys

"""
CONFIGURACION
En esta configuracion se tomo por que se de la mejor manera
"""
WIDTH = 900
HEIGHT = 700
FPS = 60

CANTIDAD_FILOSOFOS = 5
RAFAGA_COMER = 3
TOTAL_TIEMPO_COMER = 12
MAXIMO_INTENTOS_FALLIDOS = 10

# ESTADOS

ESTADO_FILOSOFANDO = "F"
ESTADO_HAMBRIENTO = "H"
ESTADO_COMIENDO = "C"
ESTADO_SATISFECHO = "S"
ESTADO_MUERTO = "M"

# COLORES

BG = (25, 25, 35)

BLANCO = (240, 240, 240)
GRIS = (120, 120, 120)
AZUL = (80, 140, 255)
NARANJA = (255, 160, 50)
VERDE = (50, 220, 100)
ROJO = (255, 70, 70)

MESA = (70, 70, 80)

# VARIABLES GLOBALES

estadoFilosofo = []
tenedores = []
threads = []
simulacion_iniciada = False

# POSICIONES

CENTER_X = 350
CENTER_Y = 330

RADIO_MESA = 120
RADIO_FILOSOFOS = 220
RADIO_TENEDORES = 160

# ORDEN PERFECTO EN CIRCULO
ANGULOS = [-90, -18, 54, 126, 198]

# FUNCIONES DE TENEDORES

def agarrarTenedores(id_filosofo):

    tenedor_izq = tenedores[id_filosofo]
    tenedor_der = tenedores[(id_filosofo - 1) % CANTIDAD_FILOSOFOS]

    tenedor_izq.acquire()

    if tenedor_der.acquire(blocking=False):
        return True
    else:
        tenedor_izq.release()
        return False


def liberarTenedores(id_filosofo):

    tenedores[id_filosofo].release()
    tenedores[(id_filosofo - 1) % CANTIDAD_FILOSOFOS].release()


# HILO FILOSOFO

def iniciarSimulacion(id_filosofo):

    intentos_fallidos = 0
    tiempo_comiendo = 0

    while tiempo_comiendo < TOTAL_TIEMPO_COMER:

        if agarrarTenedores(id_filosofo):

            intentos_fallidos = 0

            estadoFilosofo[id_filosofo] = ESTADO_COMIENDO

            tiempo_comer = min(
                RAFAGA_COMER,
                TOTAL_TIEMPO_COMER - tiempo_comiendo
            )

            tiempo_comiendo += tiempo_comer
            print(f"[+] Filosofo {id_filosofo+1} comiendo")
            time.sleep(tiempo_comer)
            liberarTenedores(id_filosofo)
            estadoFilosofo[id_filosofo] = ESTADO_FILOSOFANDO
            tiempo_filosofar = random.uniform(1, 4)
            print(f"[*] Filosofo {id_filosofo+1} pensando ({tiempo_filosofar:.2f}s)")
            time.sleep(tiempo_filosofar)

        else:

            estadoFilosofo[id_filosofo] = ESTADO_HAMBRIENTO

            intentos_fallidos += 1

            if intentos_fallidos >= MAXIMO_INTENTOS_FALLIDOS:

                estadoFilosofo[id_filosofo] = ESTADO_MUERTO

                print(f"[-] Filosofo {id_filosofo+1} murio de hambre")

                return

            print(f"[ ] Filosofo {id_filosofo+1} esperando tenedores")

            time.sleep(random.uniform(0.5, 2))

    estadoFilosofo[id_filosofo] = ESTADO_SATISFECHO

    print(f"[✓] Filosofo {id_filosofo+1} satisfecho")


# FUNCIONES GRAFICAS


def posicion_circular(cx, cy, radio, angulo):

    rad = math.radians(angulo)

    x = cx + radio * math.cos(rad)
    y = cy + radio * math.sin(rad)

    return int(x), int(y)


def color_estado(estado):

    if estado == ESTADO_FILOSOFANDO:
        return AZUL

    if estado == ESTADO_HAMBRIENTO:
        return NARANJA

    if estado == ESTADO_COMIENDO:
        return VERDE

    if estado == ESTADO_SATISFECHO:
        return BLANCO

    if estado == ESTADO_MUERTO:
        return ROJO

    return GRIS


def texto_estado(estado):

    if estado == ESTADO_FILOSOFANDO:
        return "Pensando"

    if estado == ESTADO_HAMBRIENTO:
        return "Hambriento"

    if estado == ESTADO_COMIENDO:
        return "Comiendo"

    if estado == ESTADO_SATISFECHO:
        return "Satisfecho"

    if estado == ESTADO_MUERTO:
        return "Muerto"

    return "?"


# PYGAME

pygame.init()
pygame.font.init()

screen = pygame.display.set_mode((WIDTH, HEIGHT))

pygame.display.set_caption(
    "Filosofos Comensales"
)

clock = pygame.time.Clock()

font = pygame.font.SysFont("Arial", 22, bold=True)
font_small = pygame.font.SysFont("Arial", 15)

# INICIALIZAR

estadoFilosofo = (
    CANTIDAD_FILOSOFOS * [ESTADO_FILOSOFANDO]
)

for _ in range(CANTIDAD_FILOSOFOS):
    tenedores.append(threading.RLock())

# LOOP PRINCIPAL

while True:

    clock.tick(FPS)

    # EVENTOS

    for event in pygame.event.get():

        if event.type == pygame.QUIT:
            pygame.quit()
            sys.exit()

        if event.type == pygame.KEYDOWN:

            if event.key == pygame.K_ESCAPE:
                pygame.quit()
                sys.exit()

            # INICIAR
            if event.key == pygame.K_SPACE:

                if not simulacion_iniciada:

                    simulacion_iniciada = True

                    threads.clear()

                    for i in range(CANTIDAD_FILOSOFOS):

                        hilo = threading.Thread(
                            target=iniciarSimulacion,
                            args=(i,),
                            daemon=True
                        )

                        threads.append(hilo)

                    for hilo in threads:
                        hilo.start()

            # REINICIAR
            if event.key == pygame.K_r:

                simulacion_iniciada = False

                estadoFilosofo = (
                    CANTIDAD_FILOSOFOS *
                    [ESTADO_FILOSOFANDO]
                )

                tenedores.clear()

                for _ in range(CANTIDAD_FILOSOFOS):
                    tenedores.append(threading.RLock())

    # FONDO

    screen.fill(BG)

    # TITULO

    titulo = font.render(
        "Problema de los Filosofos Comensales",
        True,
        BLANCO
    )

    screen.blit(titulo, (20, 20))

    subtitulo = font_small.render(
        "Cada filosofo necesita agarrar los dos tenedores a su izquierda y derecha para comer",
        True,
        GRIS
    )

    screen.blit(subtitulo, (20, 55))

    # MESA

    pygame.draw.circle(
        screen,
        MESA,
        (CENTER_X, CENTER_Y),
        RADIO_MESA
    )

    pygame.draw.circle(
        screen,
        BLANCO,
        (CENTER_X, CENTER_Y),
        RADIO_MESA,
        3
    )

    # TENEDORES ORDENADOS

    for i in range(CANTIDAD_FILOSOFOS):

        angulo_actual = ANGULOS[i]
        angulo_siguiente = ANGULOS[(i + 1) % CANTIDAD_FILOSOFOS]

        # AJUSTAR ULTIMO TENEDOR
        if i == CANTIDAD_FILOSOFOS - 1:
            angulo_siguiente += 360

        angulo_tenedor = (
            angulo_actual + angulo_siguiente
        ) / 2

        if angulo_tenedor >= 360:
            angulo_tenedor -= 360

        fx, fy = posicion_circular(
            CENTER_X,
            CENTER_Y,
            RADIO_TENEDORES,
            angulo_tenedor
        )

        color_tenedor = GRIS

        if tenedores[i]._is_owned():
            color_tenedor = VERDE

        # TENEDOR
        pygame.draw.circle(
            screen,
            color_tenedor,
            (fx, fy),
            12
        )

        pygame.draw.circle(
            screen,
            BLANCO,
            (fx, fy),
            12,
            2
        )

        # NUMERO DEL TENEDOR
        texto_tenedor = font_small.render(
            f"{i+1}",
            True,
            BLANCO
        )

        screen.blit(
            texto_tenedor,
            (
                fx - texto_tenedor.get_width() // 2,
                fy - texto_tenedor.get_height() // 2
            )
        )

    # FILOSOFOS ORDENADOS

    for i in range(CANTIDAD_FILOSOFOS):

        px, py = posicion_circular(
            CENTER_X,
            CENTER_Y,
            RADIO_FILOSOFOS,
            ANGULOS[i]
        )

        estado = estadoFilosofo[i]

        color = color_estado(estado)

        # FILOSOFO
        pygame.draw.circle(
            screen,
            color,
            (px, py),
            42
        )

        pygame.draw.circle(
            screen,
            BLANCO,
            (px, py),
            42,
            3
        )

        # NUMERO FILOSOFO
        numero = font.render(
            f"{i+1}",
            True,
            BLANCO
        )

        screen.blit(
            numero,
            (
                px - numero.get_width() // 2,
                py - numero.get_height() // 2
            )
        )

        # ESTADO
        estado_texto = font_small.render(
            texto_estado(estado),
            True,
            BLANCO
        )

        screen.blit(
            estado_texto,
            (
                px - estado_texto.get_width() // 2,
                py + 52
            )
        )

    # PANEL DERECHO

    pygame.draw.rect(
        screen,
        (40, 40, 50),
        (700, 20, 260, 650),
        border_radius=10
    )

    titulo_panel = font.render(
        "Estados",
        True,
        BLANCO
    )

    screen.blit(titulo_panel, (770, 40))

    y = 100

    for i in range(CANTIDAD_FILOSOFOS):

        txt = font_small.render(
            f"Filosofo {i+1}: "
            f"{texto_estado(estadoFilosofo[i])}",
            True,
            color_estado(estadoFilosofo[i])
        )

        screen.blit(txt, (730, y))

        y += 60

    # CONTROLES

    controles = font_small.render(
        "ESPACIO = iniciar | R = reiniciar | ESC = salir",
        True,
        GRIS
    )

    screen.blit(controles, (20, 660))

    pygame.display.flip()
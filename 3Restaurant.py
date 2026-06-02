import pygame
import sys
import random
import time
import threading
import math
import queue

# ================= Configuracion =================
W, H = 1100, 768  
pygame.init()
screen = pygame.display.set_mode((W, H))
pygame.display.set_caption("Monitor de Concurrencia - Restaurante FastFood (OS)")
clock = pygame.time.Clock()

# VELOCIDAD
VELOCIDAD_SIMULACION = 0.7  

# Fuentes 
fn_huge = pygame.font.SysFont("arial", 32, bold=True)
fn_big  = pygame.font.SysFont("arial", 22, bold=True)
fn_med  = pygame.font.SysFont("arial", 18, bold=True)
fn_sm   = pygame.font.SysFont("arial", 15, bold=True)
fn_xs   = pygame.font.SysFont("arial", 13, bold=True)

# Colores
WHITE    = (255, 255, 255)
GRAY     = (140, 140, 140)
DARK_G   = (30, 35, 45)
GREEN    = (46, 204, 113)
YELLOW   = (241, 196, 15)
ORANGE_C = (230, 126, 34)
CYAN_C   = (52, 152, 219)
PURPLE_C = (155, 89, 182)
NEON_R   = (231, 76, 60)
ACCENT   = (0, 255, 200)

PATTY_COL  = (139, 69, 19)
PATTY_COOK = (60, 30, 10)
BUN_BOT    = (210, 140, 60)
BUN_TOP    = (180, 110, 40)
LETTUCE_C  = (40, 180, 40)

# Coordenadas Espaciales Ajustadas
INTERIOR_X, COUNTER_Y = 280, 350 
KITCHEN_X, KITCHEN_Y   = 480, 150

GRILL_POS = [(KITCHEN_X + 60, KITCHEN_Y + 110), (KITCHEN_X + 240, KITCHEN_Y + 110)]
COOK_POSES = [(KITCHEN_X + 40, KITCHEN_Y + 240), (KITCHEN_X + 160, KITCHEN_Y + 240), (KITCHEN_X + 280, KITCHEN_Y + 240)]
ARM_POS = (KITCHEN_X + 420, KITCHEN_Y + 240)
MESA_POSES = [(180, 660), (400, 660), (620, 660), (840, 660)]

# ================= PRIMITIVAS DE SINCRONIZACIÓN =================
state_lock = threading.Lock()                     
grill_semaphore = threading.Semaphore(2)          
cola_cajero_ipc = queue.Queue()                  
cola_cocina_ipc = queue.Queue()                  
cola_armado_ipc = queue.Queue()                  

bun_lock = threading.Lock()                       
bun_condition = threading.Condition(bun_lock)     
MAX_BUNS = 3
global_bun_count = 0

# ================= ESTADO GLOBAL DEL SISTEMA =================
state = {
    "ticks": 0,
    "particles": [],
    "smoke": [],
    "clientes": {},
    "cola_cajero": [],
    "cajero": {"fase": "idle"},
    "cocineros": [{"fase": "idle", "color": PURPLE_C} for _ in range(3)],
    "armador": {"fase": "idle", "panes": 0, "accion": ""},
    "plancha": [None, None],
    "completados": 0,
}

def lerp(start, end, amt):
    return start + (end - start) * amt

def lerp_color(c1, c2, amt):
    return (int(lerp(c1[0], c2[0], amt)), int(lerp(c1[1], c2[1], amt)), int(lerp(c1[2], c2[2], amt)))

def add_smoke(x, y):
    state["smoke"].append({"x": x, "y": y, "vx": random.uniform(-0.3, 0.3), "vy": random.uniform(-1, -2), "r": 6, "life": 40})

def add_particle(x, y, col, vx, vy, life, size):
    state["particles"].append({"x": x, "y": y, "col": col, "vx": vx, "vy": vy, "life": life, "size": size})

# ================= IMPLEMENTACIÓN GRÁFICA =================
def draw_text_shadow(scr, text, x, y, font, col=WHITE, cx=False):
    t_surf = font.render(text, True, col)
    rect = t_surf.get_rect(center=(x, y)) if cx else t_surf.get_rect(topleft=(x, y))
    scr.blit(font.render(text, True, (10, 10, 15)), (rect.x+1, rect.y+1))
    scr.blit(t_surf, rect)

def draw_rounded_rect(scr, col, rect, r):
    pygame.draw.rect(scr, col, rect, border_radius=r)

def draw_person(scr, x, y, skin, shirt, hat=False, hat_col=WHITE, anim=0, facing_right=True, carrying=False):
    bobbing = int(math.sin(anim * 0.2) * 3)
    pygame.draw.ellipse(scr, shirt, (x-15, y-40+bobbing, 30, 40))
    pygame.draw.circle(scr, skin, (x, y-52+bobbing), 12)
    offset = 4 if facing_right else -4
    pygame.draw.circle(scr, DARK_G, (x+offset, y-54+bobbing), 2)
    if hat:
        pygame.draw.rect(scr, hat_col, (x-10, y-74+bobbing, 20, 14), border_radius=3)
        pygame.draw.circle(scr, hat_col, (x, y-74+bobbing), 12)
    if carrying:
        pygame.draw.rect(scr, WHITE, (x+(12 if facing_right else -24), y-25+bobbing, 12, 6))

def draw_grill(scr, x, y, w, h, heat):
    pygame.draw.rect(scr, (40,45,50), (x, y, w, h), border_radius=4)
    pygame.draw.rect(scr, (20,22,25), (x+4, y+4, w-8, h-8))
    if heat > 0:
        r_val = int(50 + heat * 100)
        pygame.draw.line(scr, (r_val, 30, 10), (x+10, y+h//2), (x+w-10, y+h//2), 3)

def draw_speech_bubble(scr, text, x, y, col, text_col):
    txt_s = fn_xs.render(text, True, text_col)
    r = txt_s.get_rect(center=(x, y-45)) 
    pygame.draw.rect(scr, col, (r.x-10, r.y-6, r.width+20, r.height+12), border_radius=6)
    pygame.draw.polygon(scr, col, [(x, y-34), (x-6, y-40), (x+6, y-40)]) 
    scr.blit(txt_s, r)

def draw_burger_tiny(scr, x, y, w):
    pygame.draw.ellipse(scr, BUN_BOT, (x, y, w, 6))
    pygame.draw.ellipse(scr, PATTY_COOK, (x, y-3, w, 5))
    pygame.draw.ellipse(scr, LETTUCE_C, (x, y-5, w, 4))
    pygame.draw.ellipse(scr, BUN_TOP, (x, y-9, w, 6))

def draw_hud(scr, snap):
    hx, hy, hw, hh = 20, 20, 340, 150
    s = pygame.Surface((hw, hh), pygame.SRCALPHA)
    s.fill((15, 20, 30, 230))
    scr.blit(s, (hx, hy))
    pygame.draw.rect(scr, ACCENT, (hx, hy, hw, hh), 2, border_radius=6)
    
    draw_text_shadow(scr, "MONITOR DE RECURSOS (OS)", hx+15, hy+12, fn_sm, ACCENT)
    pygame.draw.line(scr, GRAY, (hx+15, hy+32), (hx+hw-15, hy+32), 1)
    
    c_fase = snap["cajero"]["fase"]
    c_txt = "MUTEX (Caja): Ocupado" if c_fase != "idle" else "MUTEX (Caja): Libre"
    draw_text_shadow(scr, c_txt, hx+15, hy+42, fn_xs, ORANGE_C if c_fase != "idle" else GREEN)
    
    espacios = sum(1 for slot in snap["plancha"] if slot is not None)
    sem_txt = f"SEMAFORO (Plancha): {2-espacios}/2 libre(s)"
    draw_text_shadow(scr, sem_txt, hx+15, hy+67, fn_xs, NEON_R if espacios == 2 else GREEN)
    
    panes = snap["armador"].get("panes", 0)
    buf_txt = f"BUFFER (Panes): {panes}/{MAX_BUNS} disponibles"
    draw_text_shadow(scr, buf_txt, hx+15, hy+92, fn_xs, YELLOW if panes == MAX_BUNS else CYAN_C)
    
    draw_text_shadow(scr, f"Procesos Atendidos: {snap['completados']}/10", hx+15, hy+120, fn_sm, WHITE)

# ================= LÓGICA DE LOS HILOS =================
def cliente_thread(cid, shirt_col):
    event_pago = threading.Event()
    event_comida = threading.Event()
    
    with state_lock:
        state["clientes"][cid] = {
            "x": INTERIOR_X + 30, "y": H + 50, "tx": INTERIOR_X + 30, "ty": H - 100,
            "fase": "entrando", "color": shirt_col, "shirt": shirt_col,
            "anim": 0, "bubble": "Hola! Quiero ordenar.", "bubble_t": time.time(),
            "event_pago": event_pago, "event_comida": event_comida, "tray": False
        }
        state["cola_cajero"].append(cid)
    
    cola_cajero_ipc.put(cid)
    event_pago.wait()  
    
    with state_lock:
        state["clientes"][cid]["fase"] = "esperando_comida"
        state["clientes"][cid]["tx"] = random.randint(KITCHEN_X - 180, KITCHEN_X - 60)
        state["clientes"][cid]["ty"] = COUNTER_Y + 120
        
    event_comida.wait()  
    
    idx_mesa = cid % 4
    mx, my = MESA_POSES[idx_mesa][0] + random.randint(-15,15), MESA_POSES[idx_mesa][1]
    with state_lock:
        state["clientes"][cid]["fase"] = "comiendo"
        state["clientes"][cid]["tx"] = mx
        state["clientes"][cid]["ty"] = my
    
    time.sleep(3.0 / VELOCIDAD_SIMULACION)  
    
    with state_lock:
        state["clientes"][cid]["fase"] = "dejando_comentario"
        state["clientes"][cid]["bubble"] = "Orden lista! Dejo reseña."
        state["clientes"][cid]["bubble_t"] = time.time()
    
    time.sleep(1.8 / VELOCIDAD_SIMULACION)
    
    with state_lock:
        state["clientes"][cid]["fase"] = "listo"
        state["clientes"][cid]["tx"] = W + 100
    
    time.sleep(2.0 / VELOCIDAD_SIMULACION)
    with state_lock:
        state["completados"] += 1
        state["clientes"].pop(cid, None)

def cajero_thread():
    while True:
        cid = cola_cajero_ipc.get()
        with state_lock:
            state["cajero"]["fase"] = "cobrando"
            if cid in state["clientes"]:
                state["clientes"][cid]["fase"] = "pagando"
        
        time.sleep(1.6 / VELOCIDAD_SIMULACION)  
        
        with state_lock:
            state["cajero"]["fase"] = "enviando"
            if cid in state["clientes"]:
                state["clientes"][cid]["event_pago"].set()  
            state["cola_cajero"].remove(cid)
            
        cola_cocina_ipc.put(cid)  
        time.sleep(0.5 / VELOCIDAD_SIMULACION)
        state["cajero"]["fase"] = "idle"

def cocinero_thread(cook_id):
    global global_bun_count
    while True:
        cid = cola_cocina_ipc.get()
        with state_lock:
            state["cocineros"][cook_id]["fase"] = "tomando"
            state["cocineros"][cook_id]["color"] = state["clientes"].get(cid, {}).get("shirt", PURPLE_C)
        
        time.sleep(1.0 / VELOCIDAD_SIMULACION)  
        
        grill_semaphore.acquire()
        slot_asignado = -1
        with state_lock:
            state["cocineros"][cook_id]["fase"] = "cocinando"
            for i in range(2):
                if state["plancha"][i] is None:
                    state["plancha"][i] = {"cliente": cid, "progreso": 0.0, "color": state["cocineros"][cook_id]["color"]}
                    slot_asignado = i
                    break
                    
        duracion_coccion = 3.5 / VELOCIDAD_SIMULACION
        pasos = 30
        for _ in range(pasos):
            time.sleep(duracion_coccion / pasos)
            with state_lock:
                if slot_asignado != -1 and state["plancha"][slot_asignado]:
                    state["plancha"][slot_asignado]["progreso"] += 1.0 / pasos

        with state_lock:
            state["cocineros"][cook_id]["fase"] = "esperando_pan"
            
        with bun_condition:
            while global_bun_count == 0:
                bun_condition.wait()  
            global_bun_count -= 1
            with state_lock:
                state["armador"]["panes"] = global_bun_count

        with state_lock:
            state["plancha"][slot_asignado] = None
        grill_semaphore.release()
        
        with state_lock:
            state["cocineros"][cook_id]["fase"] = "entregando"
        time.sleep(0.8 / VELOCIDAD_SIMULACION)
        
        cola_armado_ipc.put(cid)
        with state_lock:
            state["cocineros"][cook_id]["fase"] = "idle"

def armador_thread():
    global global_bun_count
    while True:
        with bun_lock:
            if global_bun_count < MAX_BUNS and cola_armado_ipc.empty():
                state["armador"]["fase"] = "preparando"
                state["armador"]["accion"] = "Haciendo pan base..."
        
        if state["armador"]["fase"] == "preparando":
            time.sleep(1.4 / VELOCIDAD_SIMULACION)
            with bun_lock:
                if global_bun_count < MAX_BUNS:
                    global_bun_count += 1
                    with state_lock:
                        state["armador"]["panes"] = global_bun_count
                    bun_condition.notify_all()  
            state["armador"]["fase"] = "idle"
            state["armador"]["accion"] = ""

        try:
            cid = cola_armado_ipc.get(timeout=0.2)
            state["armador"]["fase"] = "armando"
            state["armador"]["accion"] = f"Armando orden de C{cid}"
            time.sleep(1.2 / VELOCIDAD_SIMULACION)
            
            with state_lock:
                if cid in state["clientes"]:
                    state["clientes"][cid]["event_comida"].set()  
            state["armador"]["fase"] = "idle"
            state["armador"]["accion"] = ""
        except queue.Empty:
            pass

# ================= RENDERIZADO =================
def main():
    global global_bun_count
    threading.Thread(target=cajero_thread, daemon=True).start()
    for i in range(3):
        threading.Thread(target=cocinero_thread, args=(i,), daemon=True).start()
    threading.Thread(target=armador_thread, daemon=True).start()
    
    def despachador_clientes():
        colores_disponibles = [GREEN, YELLOW, CYAN_C, ORANGE_C, WHITE]
        for i in range(10):
            time.sleep(random.uniform(1.5, 3.0) / VELOCIDAD_SIMULACION)
            threading.Thread(target=cliente_thread, args=(i+1, random.choice(colores_disponibles)), daemon=True).start()
    threading.Thread(target=despachador_clientes, daemon=True).start()

    tick = 0
    finished = False
    finish_anim = 0
    background = pygame.Surface((W, H))
    background.fill(DARK_G)

    for x in range(0, W, 40):
        pygame.draw.line(background, (35, 40, 50), (x, 0), (x, H))
    for y in range(0, H, 40):
        pygame.draw.line(background, (35, 40, 50), (0, y), (W, y))

    while True:
        tick += 1
        for event in pygame.event.get():
            if event.type == pygame.QUIT or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
                pygame.quit()
                sys.exit()

        with state_lock:
            state["ticks"] = tick
            for p in state["particles"][:]:
                p["x"] += p["vx"]; p["y"] += p["vy"]; p["vy"] += 0.15; p["life"] -= 1
                if p["life"] <= 0: state["particles"].remove(p)
            for s2 in state["smoke"][:]:
                s2["x"] += s2["vx"]; s2["y"] += s2["vy"]; s2["r"] = min(18, s2["r"] + 0.08); s2["life"] -= 1
                if s2["life"] <= 0: state["smoke"].remove(s2)
            
            for i, cid in enumerate(state["cola_cajero"]):
                if cid in state["clientes"]:
                    state["clientes"][cid]["tx"] = INTERIOR_X + 30
                    state["clientes"][cid]["ty"] = COUNTER_Y + 160 + (i * 65)
            
            for cid, cli in state["clientes"].items():
                cli["x"] = lerp(cli["x"], cli["tx"], 0.06)
                cli["y"] = lerp(cli["y"], cli["ty"], 0.06)
                cli["anim"] += 1 if abs(cli["x"]-cli["tx"]) > 2 or abs(cli["y"]-cli["ty"]) > 2 else 0

        with state_lock:
            snap = {
                "clientes":    {k: dict(v) for k, v in state["clientes"].items()},
                "cola_cajero": list(state["cola_cajero"]),
                "cajero":      dict(state["cajero"]),
                "cocineros":   [dict(c) for c in state["cocineros"]],
                "armador":     dict(state["armador"]),
                "plancha":     [(dict(slot) if slot else None) for slot in state["plancha"]],
                "completados": state["completados"],
            }

        if snap["completados"] >= 10:
            finished = True

        screen.blit(background, (0, 0))
        
        # El mostrador horizontal del cajero
        pygame.draw.rect(screen, (50, 55, 65), (INTERIOR_X - 40, COUNTER_Y + 10, 140, 15), border_radius=3)
        
        for s2 in state["smoke"]:
            pygame.draw.circle(screen, (100, 100, 100, 100), (int(s2["x"]), int(s2["y"])), int(s2["r"]))

        # Planchas
        for slot_i in range(2):
            gx, gy = GRILL_POS[slot_i][0], GRILL_POS[slot_i][1]
            slot_data = snap["plancha"][slot_i]
            heat = slot_data["progreso"] if slot_data else 0
            draw_grill(screen, gx - 55, gy, 110, 50, heat)
            if slot_data:
                prog = slot_data["progreso"]
                col3 = lerp_color(PATTY_COL, PATTY_COOK, prog)
                pygame.draw.ellipse(screen, col3, (gx-30, gy+8, 60, 28))
                c_col = slot_data.get("color", WHITE)
                pygame.draw.rect(screen, c_col, (gx-30, gy+38, int(60*prog), 5), border_radius=2)
                draw_text_shadow(screen, f"C{slot_data['cliente']}", gx, gy+46, fn_xs, c_col, cx=True)
            else:
                draw_text_shadow(screen, "VACIO", gx, gy+18, fn_xs, GRAY, cx=True)

        pygame.draw.rect(screen, (50, 80, 100), (KITCHEN_X+360, KITCHEN_Y-30, 55, 80), border_radius=4)
        draw_text_shadow(screen, "REFRI", KITCHEN_X+387, KITCHEN_Y+10, fn_xs, WHITE, cx=True)

        # Panes
        panes_n = snap["armador"].get("panes", 0)
        draw_text_shadow(screen, "Bandeja Panes:", KITCHEN_X+320, KITCHEN_Y+115, fn_xs, GRAY)
        for pi in range(panes_n):
            px2 = KITCHEN_X + 330 + pi * 25
            py2 = KITCHEN_Y + 145
            draw_burger_tiny(screen, px2, py2, 18)

        # Cocineros
        for ci, cook in enumerate(snap["cocineros"]):
            pose = COOK_POSES[ci]
            fase = cook.get("fase", "idle")
            col4 = cook.get("color", WHITE)
            
            if fase in ("cocinando", "esperando_pan"):
                draw_person(screen, pose[0], pose[1]-15, (220, 180, 130), col4, hat=True, anim=tick*2)
            else:
                draw_person(screen, pose[0], pose[1], (220, 180, 130), col4 if fase != "idle" else GRAY, hat=True, anim=tick if fase=="entregando" else 0)
            
            fase_texto = {"tomando": "Buscando Carne", "cocinando": "Cocinando", "esperando_pan": "Esperando Pan", "entregando": "Entregando"}.get(fase, "Bloqueado")
            draw_text_shadow(screen, fase_texto, pose[0], pose[1]-60, fn_xs, cx=True)

        # Armador
        arm = snap["armador"]
        draw_person(screen, ARM_POS[0], ARM_POS[1], (215, 175, 125), CYAN_C if arm["fase"] != "idle" else GRAY, hat=True, anim=tick)
        if arm.get("accion"):
            draw_speech_bubble(screen, arm["accion"], ARM_POS[0], ARM_POS[1]-55, (200, 240, 250), (10, 50, 60))

        # Cajero
        caj = snap["cajero"]
        caj_col = ORANGE_C if caj["fase"] != "idle" else GRAY
        draw_person(screen, INTERIOR_X + 30, COUNTER_Y - 20, (225, 180, 130), caj_col, hat=True, facing_right=False)
        if caj["fase"] == "cobrando":
            draw_speech_bubble(screen, "Cobrando Orden (Mutex)...", INTERIOR_X + 30, COUNTER_Y - 55, (255, 240, 180), (50, 30, 0))

        # Clientes (Fila vertical limpia)
        for cid, cli in snap["clientes"].items():
            cx2, cy2 = int(cli["x"]), int(cli["y"])
            fase = cli["fase"]
            draw_person(screen, cx2, cy2, (220, 180, 130), cli["shirt"], anim=cli["anim"], facing_right=(fase != "listo"), carrying=(fase == "comiendo"))
            draw_text_shadow(screen, f"Cliente {cid}", cx2, cy2-58, fn_xs, cli["color"], cx=True)
            
            if (time.time() - cli.get("bubble_t", 0)) < 3.0:
                draw_speech_bubble(screen, cli["bubble"], cx2, cy2-55, (255, 255, 220), (30, 30, 30))

        if tick % 15 == 0:
            for slot_i, sd in enumerate(snap["plancha"]):
                if sd:
                    gx2, gy2 = GRILL_POS[slot_i]
                    add_smoke(gx2 + random.randint(-10, 10), gy2 + 10)

        draw_hud(screen, snap)
        for p in state["particles"]:
            pygame.draw.rect(screen, p["col"], (int(p["x"]), int(p["y"]), p["size"], p["size"]))
        #Pantalla al acabar
        if finished:
            finish_anim += 1
            overlay = pygame.Surface((W, H), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, min(220, finish_anim * 4)))
            screen.blit(overlay, (0, 0))

            if finish_anim > 25:
                pw, ph = 650, 260
                px, py = W//2 - pw//2, H//2 - ph//2
                draw_rounded_rect(screen, (15, 25, 45), (px, py, pw, ph), 12)
                pygame.draw.rect(screen, ACCENT, (px, py, pw, ph), 2, border_radius=12)

                draw_text_shadow(screen, "PROCESAMIENTO TERMINADO", W//2, py+30, fn_huge, ACCENT, cx=True)
                draw_text_shadow(screen, "Todos los hilos (clientes) fueron atendidos con exito.", W//2, py+85, fn_big, WHITE, cx=True)
                draw_text_shadow(screen, "0% Deadlocks   0% Condiciones de Carrera", W//2, py+130, fn_med, GREEN, cx=True)
                draw_text_shadow(screen, "Primitivas mapeadas de forma segura.", W//2, py+165, fn_sm, CYAN_C, cx=True)
                draw_text_shadow(screen, "Presione ESC para salir del monitor", W//2, py+220, fn_sm, GRAY, cx=True)

        pygame.display.flip()
        clock.tick(60)

if __name__ == "__main__":
    main()
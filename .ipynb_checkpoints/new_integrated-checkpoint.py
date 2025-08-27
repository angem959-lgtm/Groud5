
import pygame
import sys
import random
import math
import os
import json

pygame.init()
WIDTH, HEIGHT = 800, 400
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("橫向射擊遊戲：闖關版")
clock = pygame.time.Clock()

# ---------- 檔案與資產路徑 ----------
ASSET_DIR = "."
FALLBACK_DIR = "/mnt/data"  # 雲端此環境的備援

def load_image_try(*names, size=None, fallback_color=(200, 0, 0, 0)):
    for name in names:
        try:
            img = pygame.image.load(name).convert_alpha()
            if size:
                img = pygame.transform.scale(img, size)
            return img
        except Exception:
            continue
    # fallback colored block
    surf = pygame.Surface(size if size else (40, 40), pygame.SRCALPHA)
    surf.fill(fallback_color)
    return surf

# ---------- 音效 ----------
shoot_sound = pygame.mixer.Sound("Sound/shoot4.mp3")  # 你要準備一個 wav/mp3 檔
shoot_sound.set_volume(0.4)  # 音量 (0~1)
enemy_dead_sound = pygame.mixer.Sound("Sound/enemy die.mp3")  # 準備一個敵人死亡音效
enemy_dead_sound.set_volume(0.5)  # 可調整音量

# ---------- 顏色 ----------
WHITE=(255,255,255); BLACK=(0,0,0); RED=(255,0,0); GREEN=(0,255,0); YELLOW=(255,255,0)

font = pygame.font.SysFont(None, 24)
big_font = pygame.font.SysFont(None, 56)

# ---------- 遊戲狀態 ----------
STATE_PLAYING="playing"
STATE_SHOP="shop"
STATE_LEVEL_INTRO="level_intro"
STATE_GAME_OVER="game_over"
STATE_VICTORY="victory"
STATE_OPENING_1="opening1"
STATE_OPENING_2="opening2"

# ---------- 玩家 ----------
player = pygame.Rect(50, HEIGHT-60, 40, 40)
PLAYER_MAX_HP=10
player_speed_base=5
player_hp=PLAYER_MAX_HP
player_exp=0
player_gold=0
bullet_speed_base=7
bullet_double=False; bullet_double_timer=0
bullet_fast=False; bullet_fast_timer=0

# ---------- 容器 ----------
bullets=[]; enemy_bullets=[]; enemies=[]; items=[]
enemy_spawn_timer=0

# ---------- 圖像資產 ----------
player_img = load_image_try("hero.png", os.path.join(FALLBACK_DIR,"hero.png"), size=(70,70))

# 每一關不同小怪圖
ENEMY_IMAGES = {
    1: load_image_try("原始人.png", os.path.join(FALLBACK_DIR,"原始人.png"), size=(70,70)),
    2: load_image_try("荷蘭人.png", os.path.join(FALLBACK_DIR,"荷蘭人.png"), size=(70,70)),
    3: load_image_try("日本人.png", os.path.join(FALLBACK_DIR,"日本人.png"), size=(70,70)),
}
# 每一關不同 Boss（同圖放大）
BOSS_IMAGES = {
    1: load_image_try("原始人.png", os.path.join(FALLBACK_DIR,"原始人.png"), size=(170,170)),
    2: load_image_try("荷蘭人.png", os.path.join(FALLBACK_DIR,"荷蘭人.png"), size=(180,180)),
    3: load_image_try("日本人.png", os.path.join(FALLBACK_DIR,"日本人.png"), size=(190,190)),
}
# 每一關不同背景（若沒檔就用色塊）
BG_IMAGES = {
    1: load_image_try("bg_level1.png", os.path.join(FALLBACK_DIR,"bg_level1.png"), size=(WIDTH,HEIGHT), fallback_color=(120,90,60,255)),
    2: load_image_try("bg_level2.png", os.path.join(FALLBACK_DIR,"bg_level2.png"), size=(WIDTH,HEIGHT), fallback_color=(120,170,210,255)),
    3: load_image_try("bg_level3.png", os.path.join(FALLBACK_DIR,"bg_level3.png"), size=(WIDTH,HEIGHT), fallback_color=(230,200,200,255)),
}

# 道具圖
item_images = {}
for k, fn in {"heal":"Image/power/heal.png","speed":"Image/power/speed.png","double":"Image/power/double.png","exp":"Image/power/exp.png"}.items():
    try:
        item_images[k] = pygame.transform.scale(pygame.image.load(fn).convert_alpha(), (20,20))
    except Exception:
        s = pygame.Surface((20,20), pygame.SRCALPHA); s.fill((230,230,230,180)); item_images[k]=s

# ---------- Boss ----------
boss=None
boss_alive=False

# ---------- 闖關、時代、存檔 ----------
ERA_NAMES = {1:"Old", 2:"Dutch", 3:"Japanese"}
level=1; MAX_LEVEL=3; level_intro_timer=0

def level_params(lv):
    params={
        1: {"enemy_hp":30,"spawn_cd":60,"enemy_speed":2.0,"enemy_bullet_chance":0.010,"boss_hp":220},
        2: {"enemy_hp":40,"spawn_cd":50,"enemy_speed":2.4,"enemy_bullet_chance":0.014,"boss_hp":280},
        3: {"enemy_hp":55,"spawn_cd":40,"enemy_speed":2.8,"enemy_bullet_chance":0.018,"boss_hp":340},
    }
    return params.get(lv, params[3])

SAVE_PATH="savegame.json"
def save_game(max_unlocked, gold=0):
    try:
        with open(SAVE_PATH,"w",encoding="utf-8") as f:
            json.dump({"max_unlocked":int(max_unlocked),"gold":int(gold)}, f)
        return True
    except Exception as e:
        print("存檔失敗:", e); return False

def load_game():
    if not os.path.exists(SAVE_PATH):
        return {"max_unlocked":1,"gold":0}
    try:
        with open(SAVE_PATH,"r",encoding="utf-8") as f:
            d=json.load(f)
        return {"max_unlocked":int(d.get("max_unlocked",1)),"gold":int(d.get("gold",0))}
    except Exception as e:
        print("讀檔失敗:", e); return {"max_unlocked":1,"gold":0}

save_data = load_game()

# ---------- 工具函式 ----------
def reset_player():
    global player_hp, player_exp
    player.x, player.y = 50, HEIGHT-60
    player_hp = PLAYER_MAX_HP
    player_exp = 0

def clear_entities():
    bullets.clear(); enemy_bullets.clear(); enemies.clear(); items.clear()

def start_level(lv):
    global level, game_state, level_intro_timer, boss, boss_alive
    level = lv
    clear_entities(); reset_player()
    boss = None; boss_alive=False
    level_intro_timer = 90
    game_state = STATE_LEVEL_INTRO

def spawn_enemy():
    y = random.choice([HEIGHT-60, HEIGHT-160, HEIGHT-260])
    vy = random.choice([-1,0,1])
    return {"rect": pygame.Rect(WIDTH, y, 40, 40), "hp": level_params(level)["enemy_hp"], "vy": vy}

def spawn_boss():
    hp = level_params(level)["boss_hp"]
    vy = random.choice([-2,-1,1,2])
    return {"rect": pygame.Rect(WIDTH-240, HEIGHT//2-90, 170, 170), "hp": hp, "timer": 0, "vy": vy}

def draw_hp_bar(x, y, current, max_value, width=100, height=10):
    pygame.draw.rect(screen, RED, (x, y, width, height))
    r = max(0, current/max_value)
    pygame.draw.rect(screen, GREEN, (x, y, int(width*r), height))

def spawn_enemy_bullet(x, y, vx, vy, size=8):
    enemy_bullets.append({"rect": pygame.Rect(x, y, size, size), "vx": vx, "vy": vy})

def boss_attack_pattern(b):
    t = b["timer"]; bx, by = b["rect"].centerx, b["rect"].centery
    if level == 1:
        if t % 18 == 0: spawn_enemy_bullet(bx-20, by, -6, 0, size=12)
    elif level == 2:
        if t % 36 == 0:
            for vy in (-2,0,2): spawn_enemy_bullet(bx-20, by, -6.5, vy, size=10)
    elif level == 3:
        if t % 30 == 0:
            for ang_deg in (-30,-15,0,15,30):
                ang = math.radians(ang_deg)
                vx = -7 * math.cos(ang); vy = 7 * math.sin(ang)
                spawn_enemy_bullet(bx-20, by, vx, vy, size=10)

def handle_shop_keydown(key):
    global bullet_fast, bullet_fast_timer, bullet_double, bullet_double_timer, player_hp, player_gold, game_state
    if key == pygame.K_1 and player_gold >= 200:
        bullet_fast=True; bullet_fast_timer=300; player_gold -= 200
    elif key == pygame.K_2 and player_gold >= 300:
        bullet_double=True; bullet_double_timer=300; player_gold -= 300
    elif key == pygame.K_3 and player_gold >= 150:
        player_hp = min(PLAYER_MAX_HP, player_hp+3); player_gold -= 150
    elif key == pygame.K_ESCAPE:
        game_state = STATE_PLAYING

def next_level_or_victory():
    global level, game_state, save_data
    if level >= MAX_LEVEL:
        game_state = STATE_VICTORY
    else:
        level += 1
        if save_data.get("max_unlocked",1) < level:
            save_data["max_unlocked"] = level
            save_data["gold"] = player_gold
            save_game(level, player_gold)
        start_level(level)

def reset_full_game():
    global level, player_gold, bullet_double, bullet_double_timer, bullet_fast, bullet_fast_timer, game_state
    level=1; player_gold=0
    bullet_double=False; bullet_double_timer=0
    bullet_fast=False; bullet_fast_timer=0
    start_level(level)


# ---------- 遊戲開始 ----------
game_state = STATE_OPENING_1
start_level(1)  # 預載參數，但不直接進入 playing（狀態被覆蓋為 opening1）

while True:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            pygame.quit(); sys.exit()

        if event.type == pygame.KEYDOWN:
            if game_state == STATE_PLAYING:
                if event.key == pygame.K_SPACE:
                    shoot_sound.play()
                    b = pygame.Rect(player.right, player.centery-5, 10, 10)
                    bullets.append(b)
                    if bullet_double:
                        b2 = pygame.Rect(player.right, player.centery+10, 10, 10)
                        bullets.append(b2)
                elif event.key == pygame.K_s:
                    game_state = STATE_SHOP
                elif event.key == pygame.K_F5:
                    # 以當前已解鎖最高關為準存檔
                    mx = max(save_data.get("max_unlocked",1), level)
                    if save_game(mx, player_gold):
                        save_data["max_unlocked"] = mx; save_data["gold"] = player_gold
                elif event.key == pygame.K_F9:
                    save_data = load_game()
            elif game_state == STATE_SHOP:
                handle_shop_keydown(event.key)
            elif game_state in (STATE_GAME_OVER, STATE_VICTORY):
                if event.key == pygame.K_r: reset_full_game()
                elif event.key in (pygame.K_q, pygame.K_ESCAPE): pygame.quit(); sys.exit()
            elif game_state == STATE_OPENING_2:
                if event.key == pygame.K_c:
                    # 讀取存檔繼續（從已解鎖最高）
                    save_data = load_game()
                    start_level(max(1, min(save_data.get("max_unlocked",1), MAX_LEVEL)))
                else:
                    start_level(1)

    # ---------- 更新 ----------
    if game_state == STATE_LEVEL_INTRO:
        level_intro_timer -= 1
        if level_intro_timer <= 0:
            game_state = STATE_PLAYING

    if game_state == STATE_OPENING_1:
        opening_timer += 1
        if fall_y < HEIGHT//2 - 20:
            fall_y += 4
        else:
            swirl_r = min(120, swirl_r + 2.2)
        if opening_timer > 240:
            game_state = STATE_OPENING_2

    if game_state == STATE_PLAYING:
        keys = pygame.key.get_pressed()
        spd = player_speed_base
        if keys[pygame.K_LEFT] and player.left > 0: player.x -= spd
        if keys[pygame.K_RIGHT] and player.right < WIDTH: player.x += spd
        if keys[pygame.K_UP] and player.top > 0: player.y -= spd
        if keys[pygame.K_DOWN] and player.bottom < HEIGHT: player.y += spd

        # 玩家子彈
        sp = bullet_speed_base*(2 if bullet_fast else 1)
        for b in bullets[:]:
            b.x += sp
            if b.right > WIDTH: bullets.remove(b)

        # 生成小怪
        enemy_spawn_timer += 1
        if not boss_alive:
            if enemy_spawn_timer > level_params(level)["spawn_cd"] and boss is None:
                enemies.append(spawn_enemy()); enemy_spawn_timer = 0

        # 小怪移動與射擊
        for e in enemies[:]:
            e["rect"].x -= int(level_params(level)["enemy_speed"])
            e["rect"].y += e["vy"]
            if e["rect"].top <= 0 or e["rect"].bottom >= HEIGHT: e["vy"] *= -1
            if random.random() < level_params(level)["enemy_bullet_chance"]:
                spawn_enemy_bullet(e["rect"].x, e["rect"].centery, -5, 0, size=8)
            if e["rect"].right < 0: enemies.remove(e)

        # 敵方子彈
        for eb in enemy_bullets[:]:
            eb["rect"].x += eb["vx"]; eb["rect"].y += eb["vy"]
            if eb["rect"].colliderect(player):
                player_hp -= 1; enemy_bullets.remove(eb)
                if player_hp <= 0: game_state = STATE_GAME_OVER
            elif eb["rect"].right < 0 or eb["rect"].left > WIDTH or eb["rect"].bottom < 0 or eb["rect"].top > HEIGHT:
                enemy_bullets.remove(eb)

        # 玩家碰撞
        for e in enemies[:]:
            if player.colliderect(e["rect"]):
                player_hp -= 1; enemies.remove(e)
                if player_hp <= 0: game_state = STATE_GAME_OVER

        # 子彈打小怪
        for b in bullets[:]:
            for e in enemies[:]:
                if b.colliderect(e["rect"]):
                    bullets.remove(b); e["hp"] -= 10
                    if e["hp"] <= 0:
                        enemy_dead_sound.play(); enemies.remove(e); player_gold += 100
                        if random.random() < 0.8:
                            drop = random.choice(["heal","exp","speed","double"])
                            items.append({"rect": pygame.Rect(e["rect"].x, e["rect"].y, 20, 20), "type": drop})
                    break

        # 道具處理
        for it in items[:]:
            if player.colliderect(it["rect"]):
                if it["type"] == "heal": player_hp = min(PLAYER_MAX_HP, player_hp+2)
                elif it["type"] == "exp": player_exp += 10
                elif it["type"] == "speed": bullet_fast=True; bullet_fast_timer=300
                elif it["type"] == "double": bullet_double=True; bullet_double_timer=300
                items.remove(it)
        for it in items[:]:
            it["rect"].y += 1
            if it["rect"].top > HEIGHT: items.remove(it)

        if bullet_fast:
            bullet_fast_timer -= 1
            if bullet_fast_timer <= 0: bullet_fast = False
        if bullet_double:
            bullet_double_timer -= 1
            if bullet_double_timer <= 0: bullet_double = False

        # Boss 出現
        if player_exp >= 20 and boss is None:
            boss = spawn_boss(); boss_alive = True

        if boss:
            boss["timer"] += 1
            if boss["rect"].x > WIDTH - 240: boss["rect"].x -= 1
            boss["rect"].y += boss["vy"]
            if boss["rect"].top <= 0 or boss["rect"].bottom >= HEIGHT: boss["vy"] *= -1
            boss_attack_pattern(boss)

            for b in bullets[:]:
                if b.colliderect(boss["rect"]):
                    bullets.remove(b); boss["hp"] -= 5
                    if boss["hp"] <= 0:
                        boss=None; boss_alive=False
                        player_gold += 1000; player_exp += 50
                        # 破關解鎖 + 存檔
                        current_unlocked = save_data.get("max_unlocked",1)
                        if current_unlocked < min(level+1, MAX_LEVEL):
                            save_data["max_unlocked"] = min(level+1, MAX_LEVEL)
                            save_data["gold"] = player_gold
                            save_game(save_data["max_unlocked"], save_data["gold"])
                        next_level_or_victory()
                        break

    # ---------- 繪製 ----------
    # 背景
    screen.blit(BG_IMAGES.get(level, list(BG_IMAGES.values())[0]), (0,0))

    if game_state in (STATE_PLAYING, STATE_SHOP, STATE_LEVEL_INTRO):
        # 玩家與 HUD
        screen.blit(player_img, player)
        pygame.draw.rect(screen, BLACK, (8,8,124,16), 1)
        pygame.draw.rect(screen, RED, (10,10,120,12))
        pygame.draw.rect(screen, GREEN, (10,10, int(120*player_hp/PLAYER_MAX_HP), 12))
        screen.blit(font.render(f"EXP: {player_exp}", True, WHITE), (10, 30))
        screen.blit(font.render(f"Gold: {player_gold}", True, WHITE), (10, 50))
        screen.blit(font.render(f"Level: {level}/{MAX_LEVEL} - {ERA_NAMES.get(level,'')}", True, WHITE), (10, 70))

        # 小怪
        for e in enemies:
            screen.blit(ENEMY_IMAGES.get(level, list(ENEMY_IMAGES.values())[0]), e["rect"].topleft)
            draw_hp_bar(e["rect"].x, e["rect"].y-10, e["hp"], level_params(level)["enemy_hp"], 40, 5)

        # 玩家子彈
        for b in bullets: pygame.draw.rect(screen, WHITE, b)

        # 敵彈
        for eb in enemy_bullets: pygame.draw.rect(screen, YELLOW, eb["rect"])

        # 道具
        for it in items:
            img=item_images.get(it["type"])
            if img: screen.blit(img, it["rect"])

        # Boss
        if boss:
            screen.blit(BOSS_IMAGES.get(level, list(BOSS_IMAGES.values())[0]), boss["rect"].topleft)
            draw_hp_bar(300, 20, boss["hp"], level_params(level)["boss_hp"], 220, 15)
            screen.blit(font.render(f"BOSS - {ERA_NAMES.get(level,'')}", True, BLACK), (300, 0))

        if game_state == STATE_LEVEL_INTRO:
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((255,255,255,180)); screen.blit(overlay, (0,0))
            intro1 = big_font.render(f"Level {level} - {ERA_NAMES.get(level,'')}", True, BLACK)
            intro2 = font.render("按任意鍵後開始（自動 1.5s）  遊戲中：F5 存、F9 讀", True, BLACK)
            screen.blit(intro1, (WIDTH//2 - intro1.get_width()//2, HEIGHT//2 - 50))
            screen.blit(intro2, (WIDTH//2 - intro2.get_width()//2, HEIGHT//2 + 10))

    # 商店
    if game_state == STATE_SHOP:
        shop_text = big_font.render("[SHOP]", True, WHITE)
        screen.blit(shop_text, (WIDTH//2 - shop_text.get_width()//2, 20))
        shop_items = [
            {"img": pygame.transform.scale(item_images["double"], (60,60)), "name":"Double", "price":300, "key":"1"},
            {"img": pygame.transform.scale(item_images["speed"], (60,60)), "name":"Speed", "price":200, "key":"2"},
            {"img": pygame.transform.scale(item_images["heal"], (60,60)), "name":"Heal +3", "price":150, "key":"3"},
        ]
        y0 = 90
        for i, it in enumerate(shop_items):
            card = pygame.Rect(WIDTH//2 - 180, y0 + i*100, 360, 90)
            pygame.draw.rect(screen, (230,230,230), card, border_radius=12)
            pygame.draw.rect(screen, BLACK, card, 2, border_radius=12)
            screen.blit(it["img"], (card.x+15, card.y+15))
            name_t = font.render(f"{it['key']}. {it['name']}", True, BLACK)
            price_t = font.render(f"{it['price']} $$", True, (120,70,0))
            screen.blit(name_t, (card.x+90, card.y+25))
            screen.blit(price_t, (card.x+90, card.y+50))
        exit_t = font.render("(ESC)   F5:Save  F9:Load", True, BLACK)
        screen.blit(exit_t, (WIDTH//2 - exit_t.get_width()//2, y0 + len(shop_items)*100 + 20))

    # Game Over / Victory
    if game_state == STATE_GAME_OVER:
        over = big_font.render("Game Over", True, RED)
        screen.blit(over, (WIDTH//2 - over.get_width()//2, HEIGHT//2 - 40))
        screen.blit(font.render("R:restart   Q:leave", True, BLACK), (WIDTH//2 - 100, HEIGHT//2 + 10))
    if game_state == STATE_VICTORY:
        vic = big_font.render("Victory!", True, GREEN)
        screen.blit(vic, (WIDTH//2 - vic.get_width()//2, HEIGHT//2 - 60))
        screen.blit(font.render(f"Money：{player_gold}", True, BLACK), (WIDTH//2 - 100, HEIGHT//2 - 10))
        screen.blit(font.render("R:restart   Q:leave", True, BLACK), (WIDTH//2 - 100, HEIGHT//2 + 30))

    # 開場動畫 1 & 2
    if game_state == STATE_OPENING_1:
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((0,0,0,160)); screen.blit(overlay, (0,0))
        # 時光洞：同心圓
        cx, cy = WIDTH//2 + 140, HEIGHT//2 - 10
        for i in range(6):
            rr = int(min(120, swirl_r) * (1 - i*0.12))
            if rr > 0: pygame.draw.circle(screen, (180,180,255), (cx,cy), rr, 2)
        # 主角掉落
        screen.blit(pygame.transform.scale(player_img, (64,64)), (WIDTH//2 - 32, fall_y))

    if game_state == STATE_OPENING_2:
        panel = pygame.Surface((WIDTH-120, HEIGHT-120)); panel.fill((245,245,245))
        pygame.draw.rect(panel, BLACK, panel.get_rect(), 3)
        screen.blit(panel, (60,60))
        title = big_font.render("Bring him back！", True, BLACK)
        screen.blit(title, (WIDTH//2 - title.get_width()//2, 80))
        gap = 220; y0 = 170
        for i, lv in enumerate((1,2,3)):
            label = font.render(f"Level {lv}：{ERA_NAMES.get(lv,'')}", True, BLACK)
            screen.blit(label, (120 + i*gap, y0))
            screen.blit(pygame.transform.scale(ENEMY_IMAGES[lv], (60,60)), (130 + i*gap, y0+30))
        tip1 = font.render(" C to load", True, BLACK)
        tip2 = font.render("Pass Level 1 to unlock Level 2；F5 save、F9 load。", True, BLACK)
        screen.blit(tip1, (WIDTH//2 - tip1.get_width()//2, HEIGHT - 120))
        screen.blit(tip2, (WIDTH//2 - tip2.get_width()//2, HEIGHT - 90))

    pygame.display.flip()
    clock.tick(60)

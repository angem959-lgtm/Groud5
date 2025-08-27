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
ASSET_FALLBACK_DIR = "/mnt/data"  # 在本執行環境可用；若在你的電腦可改為專案資料夾
def load_image_try(*names):
    """嘗試多個路徑載圖，第一個成功即回傳"""
    for name in names:
        try:
            img = pygame.image.load(name).convert_alpha()
            return img
        except Exception:
            continue
    raise FileNotFoundError(f"找不到圖片：{names}")

def load_sound_try(*names):
    for name in names:
        try:
            s = pygame.mixer.Sound(name)
            return s
        except Exception:
            continue
    # 沒有音效也不致命：回傳一個靜音的替身
    class _Silent:
        def play(self): pass
        def set_volume(self, v): pass
    return _Silent()

# ---------- 音效 ----------
shoot_sound = load_sound_try("Sound/shoot4.mp3", os.path.join(ASSET_FALLBACK_DIR, "shoot4.mp3"))
shoot_sound.set_volume(0.4)
enemy_dead_sound = load_sound_try("Sound/enemy die.mp3", os.path.join(ASSET_FALLBACK_DIR, "enemy die.mp3"))
enemy_dead_sound.set_volume(0.5)

# ---------- 背景 ----------
try:
    bg_image = pygame.image.load("Image/background.png").convert()
    bg_image = pygame.transform.scale(bg_image, (WIDTH, HEIGHT))
except Exception:
    # 退而求其次：用純色背景
    bg_image = pygame.Surface((WIDTH, HEIGHT))
    bg_image.fill((30, 120, 180))

# ---------- 顏色 ----------
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
RED   = (255, 0, 0)
BLUE  = (0, 0, 255)
GREEN = (0, 255, 0)
YELLOW = (255, 255, 0)
PURPLE = (110, 60, 180)

font = pygame.font.SysFont(None, 24)
big_font = pygame.font.SysFont(None, 56)

# ---------- 遊戲狀態 ----------
STATE_PLAYING = "playing"
STATE_SHOP = "shop"
STATE_LEVEL_INTRO = "level_intro"
STATE_GAME_OVER = "game_over"
STATE_VICTORY = "victory"
# 新增：開場與任務說明
STATE_OPENING_1 = "opening1"   # 掉進時光洞動畫
STATE_OPENING_2 = "opening2"   # 任務說明畫面

# ---------- 玩家 ----------
player = pygame.Rect(50, HEIGHT - 60, 40, 40)
PLAYER_MAX_HP = 10
player_speed_base = 5
player_hp = PLAYER_MAX_HP
player_exp = 0
player_gold = 0
bullet_speed_base = 7
bullet_double = False
bullet_double_timer = 0
bullet_fast = False
bullet_fast_timer = 0

# ---------- 容器 ----------
bullets = []
enemy_bullets = []
enemies = []
enemy_spawn_timer = 0
items = []

# ---------- 道具圖 ----------
item_images = {}
def scale20(img): return pygame.transform.scale(img, (20, 20))
for k, fname in {
    "heal": "Image/power/heal.png",
    "speed": "Image/power/speed.png",
    "double": "Image/power/double.png",
    "exp": "Image/power/exp.png",
}.items():
    try:
        item_images[k] = scale20(pygame.image.load(fname).convert_alpha())
    except Exception:
        # 若找不到，畫簡單顏色塊替代
        surf = pygame.Surface((20, 20), pygame.SRCALPHA)
        surf.fill((200, 200, 200, 200))
        pygame.draw.rect(surf, (0,0,0), (0,0,20,20), 1)
        item_images[k] = surf

shop_images = {k: item_images[k] for k in ("speed","double","heal")}

# ---------- 角色圖 ----------
player_img = load_image_try("hero.png", os.path.join(ASSET_FALLBACK_DIR, "hero.png"))
player_img = pygame.transform.scale(player_img, (70, 70))
enemy_img = load_image_try("enemy.png", os.path.join(ASSET_FALLBACK_DIR, "enemy.png"))
enemy_img = pygame.transform.scale(enemy_img, (70, 70))
boss_img = load_image_try("boss.png", os.path.join(ASSET_FALLBACK_DIR, "boss.png"))
boss_img = pygame.transform.scale(boss_img, (150, 150))

# ---------- Boss ----------
boss = None
boss_alive = False

# ---------- 闖關 ----------
# 時代名稱
ERA_NAMES = {
    1: "原古時代",
    2: "荷蘭統治時代",
    3: "日治時代",
}
level = 1
MAX_LEVEL = 3
level_intro_timer = 0

# ---------- 存檔系統 ----------
SAVE_PATH = "savegame.json"

def save_game(max_unlocked, gold=0):
    data = {"max_unlocked": int(max_unlocked), "gold": int(gold)}
    try:
        with open(SAVE_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f)
        return True
    except Exception as e:
        print("存檔失敗:", e)
        return False

def load_game():
    if not os.path.exists(SAVE_PATH):
        return {"max_unlocked": 1, "gold": 0}
    try:
        with open(SAVE_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict): raise ValueError("格式錯誤")
        return {"max_unlocked": int(data.get("max_unlocked", 1)), "gold": int(data.get("gold", 0))}
    except Exception as e:
        print("讀檔失敗:", e)
        return {"max_unlocked": 1, "gold": 0}

save_data = load_game()

game_state = STATE_OPENING_1  # 先播放開場

# ---------- 參數 ----------
def level_params(lv):
    params = {
        1: {"enemy_hp": 30, "spawn_cd": 60, "enemy_speed": 2, "enemy_bullet_chance": 0.010,
            "boss_hp": 200},
        2: {"enemy_hp": 40, "spawn_cd": 50, "enemy_speed": 2.4, "enemy_bullet_chance": 0.014,
            "boss_hp": 260},
        3: {"enemy_hp": 55, "spawn_cd": 40, "enemy_speed": 2.8, "enemy_bullet_chance": 0.018,
            "boss_hp": 320},
    }
    return params.get(lv, params[3])

def reset_player():
    global player, player_hp, player_exp
    player.x, player.y = 50, HEIGHT - 60
    player_hp = PLAYER_MAX_HP
    player_exp = 0

def clear_entities():
    bullets.clear()
    enemy_bullets.clear()
    enemies.clear()
    items.clear()

def start_level(lv):
    global level, game_state, level_intro_timer, boss, boss_alive
    level = lv
    clear_entities()
    reset_player()
    boss = None
    boss_alive = False
    level_intro_timer = 90
    game_state = STATE_LEVEL_INTRO

def spawn_enemy():
    enemy_y_positions = [HEIGHT - 60, HEIGHT - 160, HEIGHT - 260]
    y = random.choice(enemy_y_positions)
    vy = random.choice([-1, 0, 1])
    return {"rect": pygame.Rect(WIDTH, y, 40, 40), "hp": level_params(level)["enemy_hp"], "vy": vy}

def spawn_boss():
    hp = level_params(level)["boss_hp"]
    vy = random.choice([-2, -1, 1, 2])
    return {"rect": pygame.Rect(WIDTH - 200, HEIGHT // 2 - 60, 120, 120),
            "hp": hp, "timer": 0, "phase": 0, "vy": vy}

def draw_hp_bar(x, y, current, max_value, width=100, height=10):
    pygame.draw.rect(screen, RED, (x, y, width, height))
    ratio = max(0, current / max_value)
    pygame.draw.rect(screen, GREEN, (x, y, width * ratio, height))

def spawn_enemy_bullet(x, y, vx, vy, size=8):
    enemy_bullets.append({"rect": pygame.Rect(x, y, size, size), "vx": vx, "vy": vy})

def boss_attack_pattern(boss):
    t = boss["timer"]
    bx = boss["rect"].centerx
    by = boss["rect"].centery

    if level == 1:
        if t % 15 == 0:
            spawn_enemy_bullet(bx - 20, by, -6, 0, size=12)

    elif level == 2:
        if t % 38 == 0:
            for vy in (-2, 0, 2):
                spawn_enemy_bullet(bx - 20, by, -6.5, vy, size=10)

    elif level == 3:
        if t % 32 == 0:
            for ang_deg in (-30, -15, 0, 15, 30):
                ang = math.radians(ang_deg)
                vx = -6.5 * math.cos(ang)
                vy = 6.5 * math.sin(ang)
                spawn_enemy_bullet(bx - 20, by, vx, vy, size=10)
        if t % 90 == 45:
            px, py = player.centerx, player.centery
            dx, dy = px - bx, py - by
            dist = math.hypot(dx, dy) + 1e-5
            spd = 7.5
            spawn_enemy_bullet(bx - 20, by, spd * dx / dist * -1, spd * dy / dist, size=12)

def handle_shop_keydown(key):
    global bullet_fast, bullet_fast_timer, bullet_double, bullet_double_timer
    global player_hp, player_gold, game_state
    if key == pygame.K_1 and player_gold >= 200:
        bullet_fast = True
        bullet_fast_timer = 300
        player_gold -= 200
    elif key == pygame.K_2 and player_gold >= 300:
        bullet_double = True
        bullet_double_timer = 300
        player_gold -= 300
    elif key == pygame.K_3 and player_gold >= 150:
        player_hp = min(PLAYER_MAX_HP, player_hp + 3)
        player_gold -= 150
    elif key == pygame.K_ESCAPE:
        game_state = STATE_PLAYING

def next_level_or_victory():
    global level, game_state, save_data
    if level >= MAX_LEVEL:
        game_state = STATE_VICTORY
    else:
        level += 1
        # 解鎖下一關並自動存檔
        if save_data.get("max_unlocked", 1) < level:
            save_data["max_unlocked"] = level
            save_data["gold"] = player_gold
            save_game(save_data["max_unlocked"], save_data["gold"])
        start_level(level)

def reset_full_game():
    global level, player_gold, bullet_double, bullet_double_timer, bullet_fast, bullet_fast_timer
    global game_state
    level = 1
    player_gold = 0
    bullet_double = False
    bullet_double_timer = 0
    bullet_fast = False
    bullet_fast_timer = 0
    start_level(level)

# ---------- 開場動畫參數 ----------
opening_timer = 0
fall_y = -80
swirl_ang = 0.0
swirl_r = 0.0

# ---------- 主迴圈 ----------
start_level(1)  # 預先載入參數（不直接進入關卡）
game_state = STATE_OPENING_1

while True:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            pygame.quit()
            sys.exit()

        if event.type == pygame.KEYDOWN:
            if game_state == STATE_PLAYING:
                if event.key == pygame.K_SPACE:
                    shoot_sound.play()
                    bullet = pygame.Rect(player.right, player.centery - 5, 10, 10)
                    bullets.append(bullet)
                    if bullet_double:
                        bullet2 = pygame.Rect(player.right, player.centery + 10, 10, 10)
                        bullets.append(bullet2)
                elif event.key == pygame.K_s:
                    game_state = STATE_SHOP
                elif event.key == pygame.K_F5:
                    # 手動存檔（以已解鎖最高關卡寫入）
                    max_unlocked = max(save_data.get("max_unlocked", 1), level)
                    if save_game(max_unlocked, player_gold):
                        save_data["max_unlocked"] = max_unlocked
                        save_data["gold"] = player_gold
                elif event.key == pygame.K_F9:
                    save_data = load_game()
            elif game_state == STATE_SHOP:
                handle_shop_keydown(event.key)
            elif game_state in (STATE_GAME_OVER, STATE_VICTORY):
                if event.key == pygame.K_r:
                    reset_full_game()
                elif event.key in (pygame.K_q, pygame.K_ESCAPE):
                    pygame.quit()
                    sys.exit()
            elif game_state == STATE_OPENING_2:
                if event.key == pygame.K_c:
                    # 讀檔繼續（若已解鎖更後面）
                    save_data = load_game()
                    start_level(max(1, min(save_data.get("max_unlocked", 1), MAX_LEVEL)))
                else:
                    # 新遊戲直接從第一關開始
                    start_level(1)

    # ---------- 狀態更新 ----------
    if game_state == STATE_LEVEL_INTRO:
        level_intro_timer -= 1
        if level_intro_timer <= 0:
            game_state = STATE_PLAYING

    if game_state == STATE_OPENING_1:
        # 小動畫：主角從上方掉下 → 被時間漩渦吸入
        opening_timer += 1
        fall_speed = 4
        if fall_y < HEIGHT//2 - 20:
            fall_y += fall_speed
        else:
            swirl_r = min(120, swirl_r + 2.5)
            swirl_ang += 0.2
        # 自動轉到說明畫面
        if opening_timer > 240:
            game_state = STATE_OPENING_2

    if game_state == STATE_PLAYING:
        keys = pygame.key.get_pressed()
        spd = player_speed_base
        if keys[pygame.K_LEFT] and player.left > 0:
            player.x -= spd
        if keys[pygame.K_RIGHT] and player.right < WIDTH:
            player.x += spd
        if keys[pygame.K_UP] and player.top > 0:
            player.y -= spd
        if keys[pygame.K_DOWN] and player.bottom < HEIGHT:
            player.y += spd

        # 玩家子彈
        speed = bullet_speed_base * (2 if bullet_fast else 1)
        for bullet in bullets[:]:
            bullet.x += speed
            if bullet.right > WIDTH:
                bullets.remove(bullet)

        # 生成小怪
        enemy_spawn_timer += 1
        if not boss_alive:
            if enemy_spawn_timer > level_params(level)["spawn_cd"] and boss is None:
                enemies.append(spawn_enemy())
                enemy_spawn_timer = 0

        # 小怪移動
        for enemy in enemies[:]:
            enemy["rect"].x -= int(level_params(level)["enemy_speed"])
            enemy["rect"].y += enemy["vy"]
            if enemy["rect"].top <= 0 or enemy["rect"].bottom >= HEIGHT:
                enemy["vy"] *= -1

            if random.random() < level_params(level)["enemy_bullet_chance"]:
                spawn_enemy_bullet(enemy["rect"].x, enemy["rect"].centery, -5, 0, size=8)
            if enemy["rect"].right < 0:
                enemies.remove(enemy)

        # 敵方子彈
        for eb in enemy_bullets[:]:
            eb["rect"].x += eb["vx"]
            eb["rect"].y += eb["vy"]
            if eb["rect"].colliderect(player):
                player_hp -= 1
                enemy_bullets.remove(eb)
                if player_hp <= 0:
                    game_state = STATE_GAME_OVER
            elif eb["rect"].right < 0 or eb["rect"].left > WIDTH or eb["rect"].bottom < 0 or eb["rect"].top > HEIGHT:
                enemy_bullets.remove(eb)

        # 玩家與小怪碰撞
        for enemy in enemies[:]:
            if player.colliderect(enemy["rect"]):
                player_hp -= 1
                enemies.remove(enemy)
                if player_hp <= 0:
                    game_state = STATE_GAME_OVER

        # 子彈打小怪
        for bullet in bullets[:]:
            for enemy in enemies[:]:
                if bullet.colliderect(enemy["rect"]):
                    bullets.remove(bullet)
                    enemy["hp"] -= 10
                    if enemy["hp"] <= 0:
                        enemy_dead_sound.play()
                        enemies.remove(enemy)
                        player_gold += 100
                        if random.random() < 0.8:
                            drop_type = random.choice(["heal", "exp", "speed", "double"])
                            items.append({"rect": pygame.Rect(enemy["rect"].x, enemy["rect"].y, 20, 20), "type": drop_type})
                    break

        # 道具
        for item in items[:]:
            if player.colliderect(item["rect"]):
                if item["type"] == "heal":
                    player_hp = min(PLAYER_MAX_HP, player_hp + 2)
                elif item["type"] == "exp":
                    player_exp += 10
                elif item["type"] == "speed":
                    bullet_fast = True
                    bullet_fast_timer = 300
                elif item["type"] == "double":
                    bullet_double = True
                    bullet_double_timer = 300
                items.remove(item)
        for item in items[:]:
            item["rect"].y += 1
            if item["rect"].top > HEIGHT:
                items.remove(item)

        # Buff 倒數
        if bullet_fast:
            bullet_fast_timer -= 1
            if bullet_fast_timer <= 0:
                bullet_fast = False
        if bullet_double:
            bullet_double_timer -= 1
            if bullet_double_timer <= 0:
                bullet_double = False

        # Boss 出現
        if player_exp >= 20 and boss is None:
            boss = spawn_boss()
            boss_alive = True

        if boss:
            boss["timer"] += 1
            if boss["rect"].x > WIDTH - 220:
                boss["rect"].x -= 1
            boss["rect"].y += boss["vy"]
            if boss["rect"].top <= 0 or boss["rect"].bottom >= HEIGHT:
                boss["vy"] *= -1

            boss_attack_pattern(boss)

            for bullet in bullets[:]:
                if bullet.colliderect(boss["rect"]):
                    bullets.remove(bullet)
                    boss["hp"] -= 5
                    if boss["hp"] <= 0:
                        boss = None
                        boss_alive = False
                        player_gold += 1000
                        player_exp += 50
                        # 破關解鎖 + 存檔
                        current_unlocked = save_data.get("max_unlocked", 1)
                        if current_unlocked < min(level + 1, MAX_LEVEL):
                            save_data["max_unlocked"] = min(level + 1, MAX_LEVEL)
                            save_data["gold"] = player_gold
                            save_game(save_data["max_unlocked"], save_data["gold"])
                        next_level_or_victory()
                        break

    # ---------- 繪製 ----------
    screen.blit(bg_image, (0, 0))

    # 正式遊戲與商店/關卡簡介的共通 HUD
    if game_state in (STATE_PLAYING, STATE_SHOP, STATE_LEVEL_INTRO):
        screen.blit(player_img, player)
        draw_hp_bar(10, 10, player_hp, PLAYER_MAX_HP, 120, 12)
        screen.blit(font.render(f"EXP: {player_exp}", True, WHITE), (10, 30))
        screen.blit(font.render(f"Gold: {player_gold}", True, WHITE), (10, 50))
        screen.blit(font.render(f"Level: {level}/{MAX_LEVEL} - {ERA_NAMES.get(level,'')}", True, WHITE), (10, 70))

        for enemy in enemies:
            screen.blit(enemy_img, enemy["rect"].topleft)
            draw_hp_bar(enemy["rect"].x, enemy["rect"].y - 10, enemy["hp"], level_params(level)["enemy_hp"], 40, 5)

        for bullet in bullets:
            pygame.draw.rect(screen, WHITE, bullet)

        for eb in enemy_bullets:
            pygame.draw.rect(screen, YELLOW, eb["rect"])

        for item in items:
            screen.blit(item_images[item["type"]], item["rect"])

        if boss:
            screen.blit(boss_img, boss["rect"].topleft)
            draw_hp_bar(300, 20, boss["hp"], level_params(level)["boss_hp"], 220, 15)
            screen.blit(font.render(f"BOSS - Lv{level}", True, BLACK), (300, 0))

        if game_state == STATE_LEVEL_INTRO:
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((255, 255, 255, 180))
            screen.blit(overlay, (0, 0))
            intro1 = big_font.render(f"Level {level} - {ERA_NAMES.get(level,'')}", True, BLACK)
            intro2 = font.render("按一下就開始！(自動 1.5 秒)", True, BLACK)
            screen.blit(intro1, (WIDTH // 2 - intro1.get_width() // 2, HEIGHT // 2 - 50))
            screen.blit(intro2, (WIDTH // 2 - intro2.get_width() // 2, HEIGHT // 2 + 10))

    # 商店
    if game_state == STATE_SHOP:
        shop_text = big_font.render("[SHOP]", True, WHITE)
        screen.blit(shop_text, (WIDTH // 2 - shop_text.get_width() // 2, 20))
        shop_items = [
            {"img": shop_images["double"], "name": "Double", "price": 300, "key": "1"},
            {"img": shop_images["speed"], "name": "Speed", "price": 200, "key": "2"},
            {"img": shop_images["heal"], "name": "Heal +3", "price": 150, "key": "3"},
        ]
        y_base = 90
        for i, item in enumerate(shop_items):
            card_rect = pygame.Rect(WIDTH // 2 - 180, y_base + i * 100, 360, 90)
            pygame.draw.rect(screen, (230, 230, 230), card_rect, border_radius=12)
            pygame.draw.rect(screen, BLACK, card_rect, 2, border_radius=12)
            img = pygame.transform.scale(item["img"], (60, 60))
            screen.blit(img, (card_rect.x + 15, card_rect.y + 15))
            name_text = font.render(f"{item['key']}. {item['name']}", True, BLACK)
            price_text = font.render(f"{item['price']} $$", True, (120, 70, 0))
            screen.blit(name_text, (card_rect.x + 90, card_rect.y + 25))
            screen.blit(price_text, (card_rect.x + 90, card_rect.y + 50))
        exit_text = font.render("(ESC 離開)   F5:存檔  F9:讀檔", True, BLACK)
        screen.blit(exit_text, (WIDTH // 2 - exit_text.get_width() // 2, y_base + len(shop_items) * 100 + 20))

    # Game Over / 勝利
    if game_state == STATE_GAME_OVER:
        over = big_font.render("Game Over", True, RED)
        screen.blit(over, (WIDTH // 2 - over.get_width() // 2, HEIGHT // 2 - 40))
        screen.blit(font.render("R:restart   Q:leave", True, BLACK), (WIDTH // 2 - 100, HEIGHT // 2 + 10))

    if game_state == STATE_VICTORY:
        vic = big_font.render("Victory!", True, GREEN)
        screen.blit(vic, (WIDTH // 2 - vic.get_width() // 2, HEIGHT // 2 - 60))
        screen.blit(font.render(f"最終金幣：{player_gold}", True, BLACK), (WIDTH // 2 - 100, HEIGHT // 2 - 10))
        screen.blit(font.render("R:restart   Q:leave", True, BLACK), (WIDTH // 2 - 100, HEIGHT // 2 + 30))

    # 開場動畫 1：掉進時光洞
    if game_state == STATE_OPENING_1:
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 180))
        screen.blit(overlay, (0, 0))

        # 畫時間漩渦
        cx, cy = WIDTH//2 + 140, HEIGHT//2 - 10
        for i in range(6):
            rr = int(swirl_r * (1 - i*0.12))
            if rr > 0:
                pygame.draw.circle(screen, (180, 180, 255), (cx, cy), rr, 2)

        # 主角從上方掉下
        hero = pygame.transform.scale(player_img, (64, 64))
        screen.blit(hero, (WIDTH//2 - 32, fall_y))

        # 文字說明
        t1 = big_font.render("某天，他不小心跌進『時光洞』……", True, WHITE)
        t2 = font.render("（接下來的旅程，將跨越不同時代）", True, WHITE)
        screen.blit(t1, (WIDTH//2 - t1.get_width()//2, 40))
        screen.blit(t2, (WIDTH//2 - t2.get_width()//2, 90))

    # 開場動畫 2：任務說明
    if game_state == STATE_OPENING_2:
        panel = pygame.Surface((WIDTH-120, HEIGHT-120))
        panel.fill((245, 245, 245))
        pygame.draw.rect(panel, BLACK, panel.get_rect(), 3)
        screen.blit(panel, (60, 60))

        title = big_font.render("任務：打敗各時代的敵人，帶他回到現代！", True, BLACK)
        screen.blit(title, (WIDTH//2 - title.get_width()//2, 80))

        # 三時代圖示
        gap = 220
        y0 = 170
        for i, lv in enumerate((1,2,3)):
            label = font.render(f"Level {lv}：{ERA_NAMES.get(lv,'')}", True, BLACK)
            screen.blit(label, (120 + i*gap, y0))
            # 敵人示意
            screen.blit(pygame.transform.scale(enemy_img, (60,60)), (130 + i*gap, y0+30))

        tip1 = font.render("按任意鍵開始新遊戲；按 C 讀取存檔（若已解鎖）", True, BLACK)
        tip2 = font.render("遊戲中：F5 存檔、F9 讀檔。必須通過 Level 1 才能解鎖 Level 2。", True, BLACK)
        screen.blit(tip1, (WIDTH//2 - tip1.get_width()//2, HEIGHT - 120))
        screen.blit(tip2, (WIDTH//2 - tip2.get_width()//2, HEIGHT - 90))

    pygame.display.flip()
    clock.tick(60)

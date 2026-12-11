
import pygame
import math
from pathlib import Path

pygame.init()

WIDTH, HEIGHT = 1600, 900
FPS = 60

screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Fantasy Game")
clock = pygame.time.Clock()


# ЗАГРУЗКА ФАЙЛОВ

def load_animation(folder, size, required=True):
    paths = sorted(Path(folder).glob("*.png"))

    if not paths:
        if required:
            raise FileNotFoundError(
                f"В папке {folder} нет PNG-файлов"
            )
        return []

    return [
        pygame.transform.scale(
            pygame.image.load(str(path)).convert_alpha(),
            size
        )
        for path in paths
    ]


def load_image(path, size):
    return pygame.transform.scale(
        pygame.image.load(path).convert_alpha(),
        size
    )


def load_background(path):
    return pygame.transform.scale(
        pygame.image.load(path).convert(),
        (WIDTH, HEIGHT)
    )


def load_item(folder, filename):
    frames = load_animation(
        folder, (64, 64), required=False
    )

    if frames:
        return frames

    if Path(filename).is_file():
        return [load_image(filename, (64, 64))]

    raise FileNotFoundError(
        f"Не найден предмет: {folder} или {filename}"
    )


def load_magic_animation():
    folders = [
        "magic",
        "magic/purple_fireball",
        "magic/fireball",
        "magic/attack"
    ]

    for folder in folders:
        frames = load_animation(
            folder, (85, 85), required=False
        )
        if frames:
            return frames

    for filename in (
        "magic/purple_fireball.png",
        "magic/fireball.png",
        "magic/orb.png"
    ):
        if Path(filename).is_file():
            return [load_image(filename, (85, 85))]

    raise FileNotFoundError(
        "Не найдены анимации магического шара"
    )


def make_font(size):
    path = Path("font/OpenSans-SemiBold.ttf")
    return pygame.font.Font(
        str(path) if path.exists() else None,
        size
    )


font = make_font(24)
small_font = make_font(19)
title_font = make_font(32)
big_font = make_font(48)


# МУЗЫКА

MUSIC_VOLUME = 0.35

music_files = {
    "menu": "music/menu.mp3",
    "level0": "music/level0.mp3",
    "level1": "music/level1.mp3",
    "level2": "music/level2.mp3",
    "level3": "music/level3.mp3",
    "death": "music/death.mp3",
    "victory": "music/victory.mp3"
}

music_enabled = pygame.mixer.get_init() is not None
current_music = None

if not music_enabled:
    try:
        pygame.mixer.init()
        music_enabled = True
    except pygame.error as error:
        print("Звук недоступен:", error)


def play_music(name, loops=-1, force=False):
    global current_music

    if not music_enabled:
        return

    path = music_files.get(name)

    if path is None or not Path(path).is_file():
        print(f"Не найден музыкальный файл: {path}")
        return

    if (
        not force
        and current_music == name
        and pygame.mixer.music.get_busy()
    ):
        return

    try:
        pygame.mixer.music.stop()
        pygame.mixer.music.load(path)
        pygame.mixer.music.set_volume(MUSIC_VOLUME)
        pygame.mixer.music.play(loops)
        current_music = name
    except pygame.error as error:
        print(f"Ошибка музыки {name}: {error}")


def play_level_music(level):
    play_music(f"level{level}", -1, force=True)


def pause_music():
    if music_enabled:
        pygame.mixer.music.pause()


def resume_music():
    if music_enabled:
        pygame.mixer.music.unpause()


def stop_music():
    global current_music

    if music_enabled:
        pygame.mixer.music.stop()

    current_music = None


# ГЛАВНОЕ МЕНЮ

menu_anim = [
    load_image(
        f"menu_frames/frame_{i:03}.png",
        (WIDTH, HEIGHT)
    )
    for i in range(24)
]

menu_count = 0.0
play_button_rect = pygame.Rect(
    380, 350, 840, 200
)


# ФОНЫ

backgrounds = [
    load_background("images/bg.png"),
    load_background("images/bg1.png"),
    load_background("images/bg2.png"),
    load_background("images/bg3.png")
]


# ОКНО ВЫХОДА

exit_menu = load_image(
    "images/exit_menu.png",
    (1100, 650)
)

exit_menu_rect = exit_menu.get_rect(
    center=(800, 450)
)

yes_rect = pygame.Rect(830, 485, 300, 110)
no_rect = pygame.Rect(480, 485, 300, 110)

overlay = pygame.Surface(
    (WIDTH, HEIGHT), pygame.SRCALPHA
)
overlay.fill((0, 0, 0, 160))

exit_warning = False
paused_screen = None
pause_started = 0


# ИГРОК

PLAYER_SIZE = (500, 500)

player_anim = {}

for name in (
    "idle", "walk", "jump", "attack",
    "hit", "death", "crouch",
    "crouch_walk", "run"
):
    player_anim[name] = load_animation(
        name,
        PLAYER_SIZE,
        required=name not in ("hit", "death", "run")
    )

if not player_anim["run"]:
    player_anim["run"] = player_anim["walk"]

if not player_anim["hit"]:
    player_anim["hit"] = [player_anim["idle"][0]] * 4

if not player_anim["death"]:
    player_anim["death"] = [player_anim["idle"][0]] * 8

player_speeds = {
    "idle": 0.15,
    "walk": 0.20,
    "run": 0.25,
    "jump": 0.35,
    "attack": 0.12,
    "hit": 0.20,
    "death": 0.15,
    "crouch": 0.12,
    "crouch_walk": 0.16
}

player_x = 0.0
player_y = 245.0

WALK_SPEED = 5
RUN_SPEED = 8
CROUCH_SPEED = 2

player_state = "idle"
player_frame = 0.0

facing_right = True
is_crouching = False

player_hp = 5
player_max_hp = 5
player_invulnerable = 0

player_dead = False
player_death_finished = False
attack_hit = False

is_jump = False
jump_count = 9
jump_anim_count = 0.0


# МАНЕКЕН

DUMMY_SIZE = (180, 240)

dummy_idle = pygame.transform.flip(
    load_image(
        "dummy/idle/idle.png",
        DUMMY_SIZE
    ),
    True, False
)

dummy_hit = [
    pygame.transform.flip(image, True, False)
    for image in load_animation(
        "dummy/hit", DUMMY_SIZE
    )
]

dummy_break = [
    pygame.transform.flip(image, True, False)
    for image in load_animation(
        "dummy/break", DUMMY_SIZE
    )
]

dummy_x, dummy_y = 850, 520
dummy_hp = 3
dummy_state = "idle"
dummy_frame = 0.0
dummy_destroyed = False


# СКЕЛЕТ

SKELETON_SIZE = (500, 500)

skeleton_anim = {
    name: load_animation(
        f"skeleton/{name}",
        SKELETON_SIZE
    )
    for name in (
        "idle", "walk", "attack", "hit", "death"
    )
}

skeleton_speeds = {
    "idle": 0.12,
    "walk": 0.20,
    "attack": 0.13,
    "hit": 0.19,
    "death": 0.13
}

skeleton_x = 1150.0
skeleton_y = 375.0

skeleton_hp = 4
skeleton_state = "idle"
skeleton_frame = 0.0
skeleton_facing_right = False

skeleton_cooldown = 50
skeleton_attack_used = False
skeleton_dead = False


# МАГ

MAGE_SIZE = (500, 500)

mage_anim = {
    name: load_animation(
        f"mage/{name}",
        MAGE_SIZE,
        required=name == "idle"
    )
    for name in (
        "idle", "walk", "attack", "hit", "death"
    )
}

for name in ("walk", "attack", "hit", "death"):
    if not mage_anim[name]:
        mage_anim[name] = mage_anim["idle"]

mage_speeds = {
    "idle": 0.12,
    "walk": 0.17,
    "attack": 0.16,
    "hit": 0.20,
    "death": 0.13
}

magic_anim = load_magic_animation()

mage_x = 1050.0
mage_y = 425.0

mage_hp = 6
mage_state = "idle"
mage_frame = 0.0

mage_facing_right = False
mage_cooldown = 80
mage_fired = False
mage_dead = False

projectiles = []

MAGE_ATTACK_DISTANCE = 540
MAGE_RETREAT_DISTANCE = 245
MAGE_RETREAT_SPEED = 1.5
MAGIC_BALL_HEIGHT = 225


# ФИНАЛЬНЫЙ БОСС

BOSS_SIZE = (500, 500)

boss_anim = {
    name: load_animation(
        f"boss/{name}",
        BOSS_SIZE,
        required=name in ("idle", "fly")
    )
    for name in (
        "idle", "fly", "attack", "hit", "death"
    )
}

for name in ("attack", "hit", "death"):
    if not boss_anim[name]:
        boss_anim[name] = boss_anim["idle"]

boss_speeds = {
    "idle": 0.11,
    "fly": 0.18,
    "attack": 0.16,
    "hit": 0.22,
    "death": 0.13
}

key_anim = load_item(
    "items/key", "items/key.png"
)

potion_anim = load_item(
    "items/potion", "items/potion.png"
)

boss_fireballs = load_animation(
    "boss_magic", (85, 85), required=False
)

if not boss_fireballs:
    boss_fireballs = load_animation(
        "boss_magic/fireball",
        (85, 85),
        required=False
    )

if (
    not boss_fireballs
    and Path("boss_magic/fireball.png").is_file()
):
    boss_fireballs = [
        load_image(
            "boss_magic/fireball.png",
            (85, 85)
        )
    ]

if not boss_fireballs:
    boss_fireballs = magic_anim

boss_fireballs_down = [
    pygame.transform.rotate(image, -90)
    for image in boss_fireballs
]

boss_x = 1000.0
boss_y = 0.0

boss_hp = 6
boss_max_hp = 6

boss_state = "fly"
boss_frame = 0.0
boss_facing_right = False
boss_dead = False

boss_shielded = True
boss_vulnerable_timer = 0

boss_attack_cooldown = 90
boss_attack_fired = False
boss_attacks_since_key = 0
boss_attacks_to_key = 1

boss_hover_clock = 0.0
boss_projectiles = []

key_active = False
key_x = 0.0
key_y = 585.0
key_frame = 0.0

potion_active = False
potion_x = 0.0
potion_y = 585.0
potion_frame = 0.0
potion_cooldown = 0

boss_message = ""
boss_message_until = 0

game_completed = False


# УРОВНИ

current_level = 0
game_started = False

loading = False
loading_start = 0
loading_time = 2000
next_level = 1

LEVEL1_BARRIER_X = 1500
LEVEL2_BARRIER_X = 1450

LEVEL2_PLAYER_Y = 320
LEVEL2_MAGE_Y = 425

LEVEL3_PLAYER_Y = 225
LEVEL3_BOSS_Y = 0

mage_warning_until = 0
level2_exit_reached = False

restart_button = pygame.Rect(
    600, 510, 400, 90
)


# ХИТБОКСЫ

def player_body():
    if (
        is_crouching
        and not is_jump
        and not player_dead
    ):
        return pygame.Rect(
            int(player_x + 180),
            int(player_y + 300),
            140, 170
        )

    return pygame.Rect(
        int(player_x + 180),
        int(player_y + 150),
        140, 320
    )


def dummy_body():
    return pygame.Rect(
        dummy_x + 35,
        dummy_y + 25,
        110, 190
    )


def skeleton_body():
    return pygame.Rect(
        int(skeleton_x + 155),
        int(skeleton_y + 130),
        170, 330
    )


def mage_body():
    return pygame.Rect(
        int(mage_x + 155),
        int(mage_y + 130),
        170, 330
    )


def boss_body():
    return pygame.Rect(
        int(boss_x + 150),
        int(boss_y + 150),
        200, 280
    )


def sword_rect():
    if facing_right:
        return pygame.Rect(
            int(player_x + 320),
            int(player_y + 200),
            180, 180
        )

    return pygame.Rect(
        int(player_x),
        int(player_y + 200),
        180, 180
    )


# ТЕКСТ И ПАНЕЛИ

def label_center(
    message,
    y,
    color=(255, 255, 255),
    used_font=None
):
    image = (used_font or font).render(
        message, True, color
    )

    screen.blit(
        image,
        image.get_rect(
            center=(WIDTH // 2, y)
        )
    )


panel_cache = {}


def panel(x, y, w, h, alpha=180):
    key = (w, h, alpha)

    if key not in panel_cache:
        surface = pygame.Surface(
            (w, h), pygame.SRCALPHA
        )
        surface.fill((15, 20, 35, alpha))
        panel_cache[key] = surface

    screen.blit(
        panel_cache[key],
        (x, y)
    )


def draw_health():
    pygame.draw.rect(
        screen,
        (35, 30, 45),
        (30, 30, 220, 24)
    )

    pygame.draw.rect(
        screen,
        (220, 50, 70),
        (
            30, 30,
            int(220 * player_hp / player_max_hp),
            24
        )
    )

    screen.blit(
        font.render(
            f"HP: {player_hp}/{player_max_hp}",
            True, "white"
        ),
        (30, 65)
    )


def health_over_head(x, y, width, hp, maximum):
    if hp <= 0:
        return

    bx = int(x + 250 - width / 2)
    by = int(y + 45)

    pygame.draw.rect(
        screen,
        (35, 30, 45),
        (bx, by, width, 14),
        border_radius=5
    )

    pygame.draw.rect(
        screen,
        (220, 50, 70),
        (
            bx, by,
            int(width * hp / maximum),
            14
        ),
        border_radius=5
    )


# ПОДСКАЗКИ

def draw_tutorial():
    panel(250, 30, 1100, 210)

    label_center(
        "УРОВЕНЬ 0 - ОБУЧЕНИЕ",
        58,
        (255, 210, 130),
        title_font
    )

    label_center(
        "Уничтожь манекен и доберись до выхода!",
        115
    )

    controls = [
        "A - Влево",
        "D - Вправо",
        "SPACE - Прыжок",
        "J - Удар мечом",
        "ESC - Выход"
    ]

    for i, value in enumerate(controls):
        image = font.render(
            value, True, (255, 220, 150)
        )

        rect = image.get_rect(
            center=(
                int(250 + (i + 0.5) * 1100 / 5),
                180
            )
        )

        screen.blit(image, rect)


def draw_level1_tutorial():
    panel(450, 120, 700, 115, 170)

    label_center(
        "УРОВЕНЬ 1 - БИТВА СО СКЕЛЕТОМ",
        145,
        (255, 210, 130),
        font
    )

    message = (
        "СКЕЛЕТ ПОБЕЖДЁН! ПРОХОД ОТКРЫТ!"
        if skeleton_dead
        else "ПОБЕДИ СКЕЛЕТА, ЧТОБЫ ОТКРЫТЬ ПРОХОД!"
    )

    label_center(
        message, 180, used_font=small_font
    )

    label_center(
        "A/D - ДВИЖЕНИЕ    S - ПРИСЕСТЬ    J - УДАР",
        215,
        (255, 220, 150),
        small_font
    )


def draw_level2_tutorial():
    panel(450, 120, 700, 115, 170)

    label_center(
        "УРОВЕНЬ 2 - ТЁМНЫЙ МАГ",
        145,
        (255, 210, 130),
        font
    )

    message = (
        "МАГ ПОБЕЖДЁН! ПРОХОД ОТКРЫТ!"
        if mage_dead
        else "УКЛОНЯЙСЯ ОТ ШАРОВ И ПОБЕДИ МАГА!"
    )

    label_center(
        message, 180, used_font=small_font
    )

    label_center(
        "A/D - ДВИЖЕНИЕ    S - ПРИСЕСТЬ    J - УДАР",
        215,
        (255, 220, 150),
        small_font
    )


def draw_level3_tutorial():
    panel(415, 92, 770, 122, 165)

    label_center(
        "УРОВЕНЬ 3 - ФИНАЛЬНЫЙ БОСС",
        115,
        (255, 210, 130),
        font
    )

    if boss_shielded:
        message = (
            "СОБЕРИ КЛЮЧ, ЧТОБЫ БОСС СПУСТИЛСЯ К ТЕБЕ!"
        )
    else:
        message = (
            "БОСС СПУСТИЛСЯ! УСПЕЙ УДАРИТЬ ЕГО!"
        )

    label_center(
        message, 153, used_font=small_font
    )

    label_center(
        "SHIFT - БЕГ    S - ПРИСЕСТЬ    SPACE - ПРЫЖОК    J - УДАР",
        191,
        (255, 220, 150),
        small_font
    )


def draw_boss_ui():
    width = 460
    x = (WIDTH - width) // 2

    pygame.draw.rect(
        screen,
        (35, 30, 45),
        (x, 25, width, 20),
        border_radius=5
    )

    pygame.draw.rect(
        screen,
        (205, 45, 75),
        (
            x, 25,
            int(width * boss_hp / boss_max_hp),
            20
        ),
        border_radius=5
    )

    label_center(
        f"ПОВЕЛИТЕЛЬ ТЬМЫ  {boss_hp}/{boss_max_hp} HP",
        64,
        (255, 220, 180),
        small_font
    )


def draw_boss_notice():
    if pygame.time.get_ticks() < boss_message_until:
        panel(325, 260, 950, 94, 195)

        label_center(
            boss_message,
            307,
            (255, 215, 130),
            title_font
        )


def draw_warning():
    if (
        pygame.time.get_ticks() < mage_warning_until
        and not mage_dead
    ):
        panel(375, 275, 850, 100, 205)

        label_center(
            "СНАЧАЛА ПОБЕДИ ТЁМНОГО МАГА!",
            325,
            (255, 110, 135),
            title_font
        )


def draw_victory():
    panel(270, 295, 1060, 110, 185)

    label_center(
        "ВЫ ПРОШЛИ УРОВЕНЬ!",
        330,
        (255, 220, 120),
        title_font
    )

    label_center(
        "МОЖЕТЕ ПРОХОДИТЬ ДАЛЬШЕ",
        380
    )


def draw_ending():
    screen.blit(overlay, (0, 0))

    label_center(
        "ТЫ ПОБЕДИЛ ТЬМУ!",
        345,
        (255, 220, 120),
        big_font
    )

    label_center(
        "ИГРА ПРОЙДЕНА",
        415,
        used_font=title_font
    )

    pygame.draw.rect(
        screen,
        (120, 65, 170),
        restart_button,
        border_radius=15
    )

    label_center(
        "НАЧАТЬ ЗАНОВО",
        554,
        used_font=title_font
    )


def draw_death_screen():
    screen.blit(overlay, (0, 0))

    label_center(
        "ТЫ ПОГИБ!",
        380,
        (255, 210, 160),
        big_font
    )

    pygame.draw.rect(
        screen,
        (120, 65, 170),
        restart_button,
        border_radius=15
    )

    label_center(
        "НАЧАТЬ ЗАНОВО",
        554,
        used_font=title_font
    )


# МАНЕКЕН

def update_dummy():
    global dummy_frame, dummy_state, dummy_destroyed

    if dummy_state == "gone":
        return

    if dummy_state == "idle":
        frame = dummy_idle

    else:
        frames = (
            dummy_hit
            if dummy_state == "hit"
            else dummy_break
        )

        frame = frames[
            min(int(dummy_frame), len(frames) - 1)
        ]

        dummy_frame += (
            0.30 if dummy_state == "hit" else 0.20
        )

        if dummy_frame >= len(frames):
            dummy_frame = 0

            if dummy_state == "hit":
                dummy_state = (
                    "break" if dummy_hp == 0 else "idle"
                )

            else:
                dummy_state = "gone"
                dummy_destroyed = True

    screen.blit(frame, (dummy_x, dummy_y))


# УРОН

def damage_player():
    global player_hp, player_invulnerable
    global player_state, player_frame
    global player_dead, player_death_finished

    if player_dead or player_invulnerable > 0:
        return

    player_hp = max(0, player_hp - 1)
    player_invulnerable = 65
    player_frame = 0

    player_state = (
        "death" if player_hp == 0 else "hit"
    )

    if player_hp == 0:
        player_dead = True
        player_death_finished = False

        # ОДИН ЗВУК ПРОИГРЫША
        play_music("death", loops=0, force=True)

    elif current_level == 3 and player_hp <= 2:
        spawn_potion()


def damage_skeleton():
    global skeleton_hp, skeleton_state, skeleton_frame

    if (
        skeleton_hp <= 0
        or skeleton_state in ("hit", "death", "gone")
    ):
        return

    skeleton_hp -= 1
    skeleton_frame = 0

    skeleton_state = (
        "death" if skeleton_hp == 0 else "hit"
    )


def damage_mage():
    global mage_hp, mage_state, mage_frame

    if (
        mage_hp <= 0
        or mage_state in ("hit", "death", "gone")
    ):
        return

    mage_hp -= 1
    mage_frame = 0

    mage_state = (
        "death" if mage_hp == 0 else "hit"
    )


# ПОВЕДЕНИЕ СКЕЛЕТА

def update_skeleton():
    global skeleton_x, skeleton_frame
    global skeleton_state, skeleton_dead
    global skeleton_cooldown, skeleton_attack_used
    global skeleton_facing_right

    if skeleton_state == "gone":
        return

    if skeleton_state in ("hit", "death"):
        state = skeleton_state
        skeleton_frame += skeleton_speeds[state]

        if skeleton_frame >= len(skeleton_anim[state]):
            skeleton_frame = 0

            if state == "death":
                skeleton_state = "gone"
                skeleton_dead = True
            else:
                skeleton_state = "idle"

        return

    if player_dead:
        skeleton_state = "idle"
        skeleton_frame = (
            skeleton_frame + skeleton_speeds["idle"]
        ) % len(skeleton_anim["idle"])
        return

    distance = (
        player_body().centerx
        - skeleton_body().centerx
    )

    skeleton_facing_right = distance > 0

    if skeleton_cooldown > 0:
        skeleton_cooldown -= 1

    if skeleton_state == "attack":
        skeleton_frame += skeleton_speeds["attack"]

        if (
            not skeleton_attack_used
            and skeleton_frame
            >= len(skeleton_anim["attack"]) / 2
        ):
            body = skeleton_body()

            hitbox = pygame.Rect(
                (
                    body.right
                    if skeleton_facing_right
                    else body.left - 135
                ),
                body.centery - 80,
                135, 160
            )

            if hitbox.colliderect(player_body()):
                damage_player()

            skeleton_attack_used = True

        if skeleton_frame >= len(
            skeleton_anim["attack"]
        ):
            skeleton_frame = 0
            skeleton_state = "idle"
            skeleton_cooldown = 55

        return

    if abs(distance) <= 260:
        if skeleton_cooldown <= 0:
            skeleton_state = "attack"
            skeleton_frame = 0
            skeleton_attack_used = False
            return

        next_state = "idle"

    else:
        step = 2 if distance > 0 else -2

        next_x = max(
            0, min(1150, skeleton_x + step)
        )

        next_body = skeleton_body().move(
            int(round(next_x - skeleton_x)), 0
        )

        if not next_body.colliderect(player_body()):
            skeleton_x = next_x
            next_state = "walk"
        else:
            next_state = "idle"

    if next_state != skeleton_state:
        skeleton_state = next_state
        skeleton_frame = 0

    skeleton_frame = (
        skeleton_frame + skeleton_speeds[skeleton_state]
    ) % len(skeleton_anim[skeleton_state])


def draw_skeleton():
    if skeleton_state == "gone":
        return

    frames = skeleton_anim[skeleton_state]

    image = frames[
        min(int(skeleton_frame), len(frames) - 1)
    ]

    if not skeleton_facing_right:
        image = pygame.transform.flip(
            image, True, False
        )

    screen.blit(
        image,
        (int(skeleton_x), int(skeleton_y))
    )

    health_over_head(
        skeleton_x, skeleton_y,
        150, skeleton_hp, 4
    )


# ПОВЕДЕНИЕ МАГА

def update_mage():
    global mage_x, mage_state, mage_frame
    global mage_dead, mage_cooldown
    global mage_fired, mage_facing_right

    if mage_state == "gone":
        return

    if mage_state in ("hit", "death"):
        state = mage_state
        mage_frame += mage_speeds[state]

        if mage_frame >= len(mage_anim[state]):
            mage_frame = 0

            if state == "death":
                mage_state = "gone"
                mage_dead = True
                projectiles.clear()
            else:
                mage_state = "idle"

        return

    if player_dead:
        mage_state = "idle"
        mage_frame = (
            mage_frame + mage_speeds["idle"]
        ) % len(mage_anim["idle"])
        return

    distance = (
        player_body().centerx
        - mage_body().centerx
    )

    mage_facing_right = distance > 0

    if mage_cooldown > 0:
        mage_cooldown -= 1

    if mage_state == "attack":
        mage_frame += mage_speeds["attack"]

        if (
            not mage_fired
            and mage_frame
            >= len(mage_anim["attack"]) / 2
        ):
            body = mage_body()

            direction = (
                1 if mage_facing_right else -1
            )

            projectiles.append({
                "x": float(
                    body.centerx + direction * 120
                ),
                "y": float(
                    player_y + MAGIC_BALL_HEIGHT
                ),
                "direction": direction,
                "frame": 0.0
            })

            mage_fired = True

        if mage_frame >= len(mage_anim["attack"]):
            mage_frame = 0
            mage_state = "idle"

            mage_cooldown = (
                90 if mage_hp > 2 else 55
            )

        return

    if mage_cooldown <= 0:
        mage_state = "attack"
        mage_frame = 0
        mage_fired = False
        return

    step = 0

    if abs(distance) < MAGE_RETREAT_DISTANCE:
        step = (
            -MAGE_RETREAT_SPEED
            if distance > 0
            else MAGE_RETREAT_SPEED
        )

    elif abs(distance) > MAGE_ATTACK_DISTANCE:
        step = (
            MAGE_RETREAT_SPEED
            if distance > 0
            else -MAGE_RETREAT_SPEED
        )

    if step:
        next_x = max(
            0, min(1100, mage_x + step)
        )

        next_body = mage_body().move(
            int(round(next_x - mage_x)), 0
        )

        if not next_body.colliderect(player_body()):
            mage_x = next_x
            next_state = "walk"
        else:
            next_state = "idle"

    else:
        next_state = "idle"

    if next_state != mage_state:
        mage_state = next_state
        mage_frame = 0

    mage_frame = (
        mage_frame + mage_speeds[mage_state]
    ) % len(mage_anim[mage_state])


# СНАРЯДЫ МАГА

def update_projectiles():
    if player_dead:
        return

    for ball in projectiles[:]:
        ball["x"] += (
            ball["direction"]
            * (8 if mage_hp > 2 else 10)
        )

        ball["frame"] = (
            ball["frame"] + 0.22
        ) % len(magic_anim)

        rect = pygame.Rect(
            int(ball["x"] - 30),
            int(ball["y"] - 30),
            60, 60
        )

        if rect.colliderect(player_body()):
            damage_player()
            projectiles.remove(ball)

        elif (
            ball["x"] < -100
            or ball["x"] > WIDTH + 100
        ):
            projectiles.remove(ball)


def draw_mage():
    if mage_state == "gone":
        return

    frames = mage_anim[mage_state]

    image = frames[
        min(int(mage_frame), len(frames) - 1)
    ]

    if not mage_facing_right:
        image = pygame.transform.flip(
            image, True, False
        )

    screen.blit(
        image,
        (int(mage_x), int(mage_y))
    )

    health_over_head(
        mage_x, mage_y, 150, mage_hp, 6
    )


def draw_projectiles():
    for ball in projectiles:
        image = magic_anim[int(ball["frame"])]

        if ball["direction"] < 0:
            image = pygame.transform.flip(
                image, True, False
            )

        screen.blit(
            image,
            (
                int(ball["x"] - 42),
                int(ball["y"] - 42)
            )
        )


# СООБЩЕНИЯ БОССА

def boss_notice(message, duration=1700):
    global boss_message, boss_message_until

    boss_message = message
    boss_message_until = (
        pygame.time.get_ticks() + duration
    )


# КЛЮЧ

def spawn_key():
    global key_active, key_x, key_y, key_frame

    if key_active or boss_dead:
        return

    key_x = max(
        100,
        min(
            WIDTH - 140,
            player_body().centerx + 180
        )
    )

    key_y = LEVEL3_PLAYER_Y + 360
    key_frame = 0
    key_active = True

    boss_notice(
        "ПОЯВИЛСЯ КЛЮЧ! ПОДБЕРИ ЕГО!"
    )


# ЗЕЛЬЕ ЗДОРОВЬЯ

def spawn_potion():
    global potion_active, potion_x, potion_y
    global potion_frame, potion_cooldown

    if (
        potion_active
        or potion_cooldown > 0
        or player_dead
    ):
        return

    potion_x = max(
        95,
        min(
            WIDTH - 130,
            player_body().centerx - 190
        )
    )

    potion_y = LEVEL3_PLAYER_Y + 360
    potion_frame = 0
    potion_active = True
    potion_cooldown = 420

    boss_notice(
        "МАЛО ЗДОРОВЬЯ! ПОДБЕРИ ЗЕЛЬЕ!"
    )


# УРОН БОССУ

def boss_take_damage():
    global boss_hp, boss_state, boss_frame
    global boss_shielded, boss_vulnerable_timer
    global boss_attack_cooldown
    global boss_attacks_since_key, boss_attacks_to_key

    if (
        boss_shielded
        or boss_state in ("hit", "death", "gone")
    ):
        return

    boss_hp -= 1
    boss_frame = 0

    boss_vulnerable_timer = 0
    boss_shielded = True

    boss_attacks_since_key = 0
    boss_attacks_to_key = (
        2 if boss_attacks_to_key == 1 else 1
    )

    boss_attack_cooldown = 85

    if boss_hp <= 0:
        boss_hp = 0
        boss_state = "death"
        boss_projectiles.clear()

        boss_notice(
            "ФИНАЛЬНЫЙ УДАР!", 2500
        )

    else:
        boss_state = "hit"
        boss_notice(
            "ПОПАДАНИЕ! БОСС СНОВА ВЗЛЕТАЕТ!"
        )


# ПОВЕДЕНИЕ БОССА

def update_boss():
    global boss_x, boss_y, boss_frame
    global boss_state, boss_dead, game_completed
    global boss_facing_right
    global boss_attack_cooldown, boss_attack_fired
    global boss_attacks_since_key
    global boss_hover_clock
    global boss_shielded, boss_vulnerable_timer
    global key_active, key_frame
    global potion_active, potion_frame
    global potion_cooldown, player_hp

    if boss_state == "gone":
        return

    if potion_cooldown > 0:
        potion_cooldown -= 1

    # ПОДБОР ЗЕЛЬЯ

    if potion_active:
        potion_frame = (
            potion_frame + 0.15
        ) % len(potion_anim)

        potion_rect = pygame.Rect(
            int(potion_x),
            int(potion_y),
            64, 64
        )

        if potion_rect.colliderect(player_body()):
            player_hp = min(
                player_max_hp,
                player_hp + 2
            )

            potion_active = False
            boss_notice("+2 HP!")

    # ПОДБОР КЛЮЧА

    if key_active and boss_shielded:
        key_frame = (
            key_frame + 0.15
        ) % len(key_anim)

        key_rect = pygame.Rect(
            int(key_x),
            int(key_y),
            64, 64
        )

        if key_rect.colliderect(player_body()):
            key_active = False
            boss_shielded = False

            boss_vulnerable_timer = 270
            boss_attack_cooldown = 90

            boss_state = "fly"
            boss_frame = 0

            boss_projectiles.clear()

            boss_notice(
                "БОСС СПУСКАЕТСЯ! УСПЕЙ УДАРИТЬ!",
                2300
            )

    # АНИМАЦИЯ ПОПАДАНИЯ И СМЕРТИ

    if boss_state in ("death", "hit"):
        old_state = boss_state
        boss_frame += boss_speeds[old_state]

        if boss_frame >= len(boss_anim[old_state]):
            boss_frame = 0

            if old_state == "death":
                boss_state = "gone"
                boss_dead = True
                game_completed = True

                boss_projectiles.clear()

                # ОДИН РАЗ ВКЛЮЧАЕМ МУЗЫКУ ПОБЕДЫ
                play_music(
                    "victory",
                    loops=0,
                    force=True
                )

            else:
                boss_state = "fly"

        return

    if player_dead:
        boss_frame = (
            boss_frame + boss_speeds["idle"]
        ) % len(boss_anim["idle"])
        return

    # ПОВОРОТ К ИГРОКУ

    boss_facing_right = (
        player_body().centerx
        > boss_body().centerx
    )

    # СПУСК ПОСЛЕ КЛЮЧА

    if not boss_shielded:
        boss_vulnerable_timer -= 1

        target_x = max(
            60,
            min(1100, player_x + 255)
        )

        boss_x += max(
            -5,
            min(5, target_x - boss_x)
        )

        boss_y += max(
            -5,
            min(5, 245 - boss_y)
        )

        boss_state = "fly"

        boss_frame = (
            boss_frame + boss_speeds["fly"]
        ) % len(boss_anim["fly"])

        if boss_vulnerable_timer <= 0:
            boss_shielded = True
            boss_attacks_since_key = 0
            boss_attack_cooldown = 70

            boss_notice(
                "БОСС УЛЕТЕЛ! ДОЖДИСЬ НОВОГО КЛЮЧА!"
            )

        return

    # ПОЛЁТ БОССА

    boss_hover_clock += 0.045

    target_x = max(
        60,
        min(
            1100,
            player_body().centerx - 200
        )
    )

    boss_x += max(
        -3.3,
        min(3.3, target_x - boss_x)
    )

    target_y = (
        20 + 20 * math.sin(boss_hover_clock)
    )

    boss_y += (
        target_y - boss_y
    ) * 0.075

    if key_active:
        boss_state = "fly"

        boss_frame = (
            boss_frame + boss_speeds["fly"]
        ) % len(boss_anim["fly"])

        return

    # АТАКА БОССА

    if boss_state == "attack":
        boss_frame += boss_speeds["attack"]

        if (
            not boss_attack_fired
            and boss_frame
            >= len(boss_anim["attack"]) / 2
        ):
            body = boss_body()

            start_x = float(body.centerx)
            start_y = float(boss_y + 315)

            dx = (
                player_body().centerx - start_x
            )

            dy = max(
                150,
                player_body().centery - start_y
            )

            vx = max(
                -3.2,
                min(3.2, dx / (dy / 8.3))
            )

            boss_projectiles.append({
                "x": start_x,
                "y": start_y,
                "vx": vx,
                "vy": 8.3,
                "frame": 0.0
            })

            boss_attack_fired = True

        if boss_frame >= len(boss_anim["attack"]):
            boss_state = "fly"
            boss_frame = 0

            boss_attack_cooldown = (
                85 if boss_hp > 3 else 65
            )

            boss_attacks_since_key += 1

            if (
                boss_attacks_since_key
                >= boss_attacks_to_key
            ):
                spawn_key()

        return

    boss_attack_cooldown -= 1

    if boss_attack_cooldown <= 0:
        boss_state = "attack"
        boss_frame = 0
        boss_attack_fired = False

    else:
        boss_state = "fly"

        boss_frame = (
            boss_frame + boss_speeds["fly"]
        ) % len(boss_anim["fly"])


# СНАРЯДЫ БОССА

def update_boss_projectiles():
    if player_dead or game_completed:
        return

    for ball in boss_projectiles[:]:
        ball["x"] += ball["vx"]
        ball["y"] += ball["vy"]

        ball["frame"] = (
            ball["frame"] + 0.20
        ) % len(boss_fireballs_down)

        rect = pygame.Rect(
            int(ball["x"] - 24),
            int(ball["y"] - 24),
            48, 48
        )

        if rect.colliderect(player_body()):
            damage_player()
            boss_projectiles.remove(ball)

        elif (
            ball["y"] > HEIGHT + 80
            or ball["x"] < -80
            or ball["x"] > WIDTH + 80
        ):
            boss_projectiles.remove(ball)


# ОТРИСОВКА БОССА

def draw_boss():
    if boss_state != "gone":
        frames = boss_anim[boss_state]

        image = frames[
            min(int(boss_frame), len(frames) - 1)
        ]

        if not boss_facing_right:
            image = pygame.transform.flip(
                image, True, False
            )

        screen.blit(
            image,
            (int(boss_x), int(boss_y))
        )

    for ball in boss_projectiles:
        image = boss_fireballs_down[
            int(ball["frame"])
        ]

        rect = image.get_rect(
            center=(
                int(ball["x"]),
                int(ball["y"])
            )
        )

        screen.blit(image, rect)

    if key_active:
        image = key_anim[int(key_frame)]

        screen.blit(
            image,
            (int(key_x), int(key_y))
        )

    if potion_active:
        image = potion_anim[int(potion_frame)]

        screen.blit(
            image,
            (int(potion_x), int(potion_y))
        )


# СБРОС ИГРОКА

def reset_player(x, y):
    global player_x, player_y
    global player_hp, player_invulnerable
    global player_state, player_frame
    global player_dead, player_death_finished
    global is_jump, jump_count, jump_anim_count
    global facing_right, attack_hit, is_crouching

    player_x = float(x)
    player_y = float(y)

    player_hp = player_max_hp
    player_invulnerable = 0

    player_state = "idle"
    player_frame = 0.0

    player_dead = False
    player_death_finished = False

    is_jump = False
    jump_count = 9
    jump_anim_count = 0

    facing_right = True
    attack_hit = False
    is_crouching = False


# ЗАПУСК УРОВНЕЙ

def start_level(level):
    global current_level, loading
    global game_completed

    global dummy_hp, dummy_state
    global dummy_frame, dummy_destroyed

    global skeleton_x, skeleton_y, skeleton_hp
    global skeleton_state, skeleton_frame
    global skeleton_dead, skeleton_cooldown
    global skeleton_attack_used
    global skeleton_facing_right

    global mage_x, mage_y, mage_hp
    global mage_state, mage_frame
    global mage_dead, mage_cooldown
    global mage_fired, mage_facing_right
    global mage_warning_until
    global level2_exit_reached

    global boss_x, boss_y, boss_hp
    global boss_state, boss_frame
    global boss_dead, boss_facing_right
    global boss_shielded, boss_vulnerable_timer
    global boss_attack_cooldown
    global boss_attack_fired
    global boss_attacks_since_key
    global boss_attacks_to_key
    global boss_hover_clock

    global key_active, key_frame
    global potion_active, potion_frame
    global potion_cooldown
    global boss_message_until

    current_level = level
    loading = False
    game_completed = False

    if level == 0:
        reset_player(0, 245)

        dummy_hp = 3
        dummy_state = "idle"
        dummy_frame = 0
        dummy_destroyed = False

    elif level == 1:
        reset_player(0, 235)

        skeleton_x = 1150.0
        skeleton_y = 375.0

        skeleton_hp = 4
        skeleton_state = "idle"
        skeleton_frame = 0

        skeleton_dead = False
        skeleton_facing_right = False

        skeleton_cooldown = 50
        skeleton_attack_used = False

    elif level == 2:
        reset_player(0, LEVEL2_PLAYER_Y)

        mage_x = 1050.0
        mage_y = LEVEL2_MAGE_Y

        mage_hp = 6
        mage_state = "idle"
        mage_frame = 0

        mage_dead = False
        mage_facing_right = False
        mage_cooldown = 80
        mage_fired = False

        mage_warning_until = 0
        level2_exit_reached = False

        projectiles.clear()

    elif level == 3:
        reset_player(0, LEVEL3_PLAYER_Y)

        boss_x = 1000.0
        boss_y = float(LEVEL3_BOSS_Y)

        boss_hp = boss_max_hp
        boss_state = "fly"
        boss_frame = 0

        boss_dead = False
        boss_facing_right = False

        boss_shielded = True
        boss_vulnerable_timer = 0

        boss_attack_cooldown = 80
        boss_attack_fired = False

        boss_attacks_since_key = 0
        boss_attacks_to_key = 1
        boss_hover_clock = 0

        key_active = False
        key_frame = 0

        potion_active = False
        potion_frame = 0
        potion_cooldown = 0

        boss_message_until = 0
        boss_projectiles.clear()

    # МУЗЫКА ТЕКУЩЕГО УРОВНЯ
    play_level_music(level)


# ПЕРЕХОД МЕЖДУ УРОВНЯМИ

def begin_loading(level):
    global loading, next_level, loading_start

    loading = True
    next_level = level
    loading_start = pygame.time.get_ticks()


# СТОЛКНОВЕНИЯ С ВРАГАМИ

def block_player_by_enemy(old_x):
    global player_x

    if (
        current_level == 1
        and skeleton_state not in ("death", "gone")
    ):
        enemy = skeleton_body()

    elif (
        current_level == 2
        and mage_state not in ("death", "gone")
    ):
        enemy = mage_body()

    else:
        return

    body = player_body()

    if not body.colliderect(enemy):
        return

    old_body = body.move(
        int(old_x - player_x), 0
    )

    if (
        old_body.right <= enemy.left
        or body.centerx <= enemy.centerx
    ):
        player_x += enemy.left - body.right

    else:
        player_x += enemy.right - body.left


# ЗАПУСК МУЗЫКИ МЕНЮ

play_music("menu", loops=-1, force=True)


# ОСНОВНОЙ ЦИКЛ

running = True

while running:

    for event in pygame.event.get():

        if event.type == pygame.QUIT:
            running = False

        elif event.type == pygame.KEYDOWN:

            if event.key == pygame.K_ESCAPE:

                if not exit_warning:
                    paused_screen = screen.copy()
                    pause_started = pygame.time.get_ticks()
                    exit_warning = True
                    pause_music()

                else:
                    exit_warning = False
                    resume_music()

                    if loading:
                        loading_start += (
                            pygame.time.get_ticks()
                            - pause_started
                        )

            elif not exit_warning:

                if (
                    event.key == pygame.K_j
                    and game_started
                    and not loading
                    and not player_dead
                    and not game_completed
                    and not pygame.key.get_pressed()[pygame.K_s]
                    and player_state not in (
                        "attack", "hit", "death"
                    )
                ):
                    player_state = "attack"
                    player_frame = 0
                    attack_hit = False

                elif (
                    event.key == pygame.K_r
                    and (
                        player_death_finished
                        or game_completed
                    )
                ):
                    if game_completed:
                        start_level(0)
                    else:
                        start_level(current_level)

        elif (
            event.type == pygame.MOUSEBUTTONDOWN
            and event.button == 1
        ):

            if exit_warning:

                if yes_rect.collidepoint(event.pos):
                    running = False

                elif no_rect.collidepoint(event.pos):
                    exit_warning = False
                    resume_music()

                    if loading:
                        loading_start += (
                            pygame.time.get_ticks()
                            - pause_started
                        )

            elif (
                not game_started
                and play_button_rect.collidepoint(event.pos)
            ):
                game_started = True
                start_level(0)

            elif (
                (
                    player_death_finished
                    or game_completed
                )
                and restart_button.collidepoint(event.pos)
            ):
                if game_completed:
                    start_level(0)
                else:
                    start_level(current_level)

    # ОКНО ВЫХОДА

    if exit_warning:
        if paused_screen is not None:
            screen.blit(paused_screen, (0, 0))

        screen.blit(overlay, (0, 0))
        screen.blit(exit_menu, exit_menu_rect)

    # ГЛАВНОЕ МЕНЮ

    elif not game_started:
        screen.blit(
            menu_anim[int(menu_count)],
            (0, 0)
        )

        menu_count = (
            menu_count + 0.20
        ) % len(menu_anim)

    # ЭКРАН ЗАГРУЗКИ

    elif loading:
        screen.fill((20, 20, 35))

        label_center(
            "ЗАГРУЗКА...",
            450,
            used_font=big_font
        )

        if (
            pygame.time.get_ticks() - loading_start
            >= loading_time
        ):
            start_level(next_level)

    # ИГРА

    else:
        screen.blit(
            backgrounds[current_level],
            (0, 0)
        )

        keys = pygame.key.get_pressed()

        controls_enabled = (
            not player_dead
            and not game_completed
            and player_state != "hit"
        )

        old_x = player_x
        moving = False

        is_crouching = (
            controls_enabled
            and keys[pygame.K_s]
            and not is_jump
            and player_state != "attack"
        )

        # ПРЫЖОК

        if controls_enabled:

            if not is_jump:
                if (
                    keys[pygame.K_SPACE]
                    and not is_crouching
                ):
                    is_jump = True
                    jump_count = 9
                    jump_anim_count = 0

            elif jump_count >= -9:

                if jump_count > 0:
                    player_y -= (
                        jump_count ** 2
                    ) / 1.2
                else:
                    player_y += (
                        jump_count ** 2
                    ) / 1.2

                jump_count -= 1

                jump_anim_count = min(
                    jump_anim_count
                    + player_speeds["jump"],
                    len(player_anim["jump"]) - 1
                )

            else:
                is_jump = False
                jump_count = 9
                jump_anim_count = 0

            # ДВИЖЕНИЕ

            if (
                keys[pygame.K_d]
                or keys[pygame.K_RIGHT]
            ):
                if is_crouching:
                    speed = CROUCH_SPEED

                elif (
                    keys[pygame.K_LSHIFT]
                    or keys[pygame.K_RSHIFT]
                ):
                    speed = RUN_SPEED

                else:
                    speed = WALK_SPEED

                player_x += speed
                facing_right = True
                moving = True

            elif (
                keys[pygame.K_a]
                or keys[pygame.K_LEFT]
            ):
                if is_crouching:
                    speed = CROUCH_SPEED

                elif (
                    keys[pygame.K_LSHIFT]
                    or keys[pygame.K_RSHIFT]
                ):
                    speed = RUN_SPEED

                else:
                    speed = WALK_SPEED

                player_x -= speed
                facing_right = False
                moving = True

        player_x = max(0, player_x)

        # СТОЛКНОВЕНИЯ

        block_player_by_enemy(old_x)

        if (
            current_level == 0
            and not dummy_destroyed
        ):
            if player_body().colliderect(
                dummy_body()
            ):
                if player_x > old_x:
                    player_x += (
                        dummy_body().left
                        - player_body().right
                    )

                elif player_x < old_x:
                    player_x += (
                        dummy_body().right
                        - player_body().left
                    )

        if (
            current_level == 1
            and not skeleton_dead
            and player_body().right > LEVEL1_BARRIER_X
        ):
            player_x -= (
                player_body().right
                - LEVEL1_BARRIER_X
            )

        if (
            current_level == 2
            and not mage_dead
            and player_body().right > LEVEL2_BARRIER_X
        ):
            if moving and player_x > old_x:
                mage_warning_until = (
                    pygame.time.get_ticks() + 1700
                )

            player_x -= (
                player_body().right
                - LEVEL2_BARRIER_X
            )

        player_x = min(player_x, WIDTH - 320)

        # УДАР МЕЧОМ

        if player_state == "attack":
            active = (
                len(player_anim["attack"]) * 0.35
                <= player_frame
                <= len(player_anim["attack"]) * 0.80
            )

            if active and not attack_hit:

                if (
                    current_level == 0
                    and dummy_state == "idle"
                    and sword_rect().colliderect(
                        dummy_body()
                    )
                ):
                    dummy_hp -= 1
                    dummy_state = "hit"
                    dummy_frame = 0
                    attack_hit = True

                elif (
                    current_level == 1
                    and sword_rect().colliderect(
                        skeleton_body()
                    )
                    and skeleton_state not in (
                        "hit", "death", "gone"
                    )
                ):
                    damage_skeleton()
                    attack_hit = True

                elif (
                    current_level == 2
                    and sword_rect().colliderect(
                        mage_body()
                    )
                    and mage_state not in (
                        "hit", "death", "gone"
                    )
                ):
                    damage_mage()
                    attack_hit = True

                elif (
                    current_level == 3
                    and not boss_shielded
                    and sword_rect().colliderect(
                        boss_body()
                    )
                    and boss_state not in (
                        "hit", "death", "gone"
                    )
                ):
                    boss_take_damage()
                    attack_hit = True

        # СОСТОЯНИЕ ИГРОКА

        elif player_state not in ("hit", "death"):

            if is_jump:
                next_state = "jump"

            elif is_crouching:
                next_state = (
                    "crouch_walk" if moving else "crouch"
                )

            elif (
                moving
                and (
                    keys[pygame.K_LSHIFT]
                    or keys[pygame.K_RSHIFT]
                )
            ):
                next_state = "run"

            elif moving:
                next_state = "walk"

            else:
                next_state = "idle"

            if next_state != player_state:
                player_state = next_state
                player_frame = 0

        # ОТРИСОВКА ИГРОКА

        frames = player_anim[player_state]

        index = min(
            int(player_frame),
            len(frames) - 1
        )

        image = frames[index]

        if not facing_right:
            image = pygame.transform.flip(
                image, True, False
            )

        screen.blit(
            image,
            (int(player_x), int(player_y))
        )

        if player_state == "jump":
            player_frame = jump_anim_count

        elif (
            player_state != "death"
            or not player_death_finished
        ):
            player_frame += (
                player_speeds[player_state]
            )

        if player_frame >= len(frames):

            if player_state == "death":
                player_frame = len(frames) - 1
                player_death_finished = True

            elif player_state in ("hit", "attack"):
                player_state = "idle"
                player_frame = 0

            else:
                player_frame = 0

        # УРОВЕНЬ 0

        if current_level == 0:
            update_dummy()

            if not dummy_destroyed:
                text_hp = font.render(
                    f"МАНЕКЕН: {dummy_hp}/3 HP",
                    True,
                    (255, 220, 150)
                )

                screen.blit(
                    text_hp,
                    (dummy_x - 20, dummy_y - 65)
                )

            else:
                label_center(
                    "МАНЕКЕН УНИЧТОЖЕН! ПУТЬ ОТКРЫТ!",
                    300,
                    (255, 220, 120)
                )

            draw_tutorial()

            if dummy_destroyed and player_x >= 1200:
                begin_loading(1)

            elif not dummy_destroyed:
                player_x = min(player_x, 1200)

        # УРОВЕНЬ 1

        elif current_level == 1:
            update_skeleton()
            draw_skeleton()

            draw_health()
            draw_level1_tutorial()

            if skeleton_dead and not player_dead:
                draw_victory()

            if (
                skeleton_dead
                and player_x >= 1240
                and not player_dead
            ):
                begin_loading(2)

        # УРОВЕНЬ 2

        elif current_level == 2:
            update_mage()
            update_projectiles()

            draw_mage()
            draw_projectiles()

            draw_health()
            draw_level2_tutorial()
            draw_warning()

            if mage_dead and not player_dead:
                draw_victory()

                if player_body().right >= WIDTH - 5:
                    level2_exit_reached = True

            if (
                level2_exit_reached
                and not loading
                and not player_dead
            ):
                begin_loading(3)

        # УРОВЕНЬ 3

        elif current_level == 3:

            if not game_completed:
                update_boss()
                update_boss_projectiles()

            draw_boss()
            draw_health()
            draw_boss_ui()

            if not game_completed:
                draw_level3_tutorial()
                draw_boss_notice()

            else:
                draw_ending()

        if (
            current_level in (1, 2, 3)
            and player_invulnerable > 0
        ):
            player_invulnerable -= 1

        if player_death_finished:
            draw_death_screen()

    pygame.display.flip()
    clock.tick(FPS)

stop_music()
pygame.quit()

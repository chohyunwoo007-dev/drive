import pygame
import sys
import math
import random
import time
import array

# 초기화 (사운드 믹서 포함)
pygame.mixer.pre_init(44100, -16, 1, 512)
pygame.init()

# 화면 설정
WIDTH, HEIGHT = 800, 900
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("맛드라이브: 반응속도 탁구")
clock = pygame.time.Clock()

# 색상 정의
BG_COLOR = (25, 30, 40)
TABLE_COLOR = (20, 90, 160)
LINE_COLOR = (240, 240, 240)
NET_COLOR = (200, 200, 200)
BALL_COLOR = (255, 165, 0)
DRIVE_BALL_COLOR = (255, 60, 40)   # 드라이브 공 색상 (빨강)
PLAYER_COLOR = (220, 50, 50)
AI_COLOR = (40, 40, 40)
TEXT_COLOR = (255, 255, 255)
GOLD = (255, 215, 0)
GREEN = (50, 255, 100)
RED_WARN = (255, 90, 90)
BLUE_BTN = (40, 120, 210)
ORANGE_BTN = (220, 130, 30)
RED_BTN = (200, 50, 50)

# 폰트 설정
font_large = pygame.font.SysFont("malgungothic", 48, bold=True)
font_mid = pygame.font.SysFont("malgungothic", 28, bold=True)
font_small = pygame.font.SysFont("malgungothic", 20)

# --- 사운드 합성 함수 ---
def make_sound(freq_start, freq_end, duration_ms, volume=0.4):
    sample_rate = 44100
    n_samples = int(sample_rate * duration_ms / 1000)
    buf = array.array('h')
    for i in range(n_samples):
        t = i / n_samples
        freq = freq_start + (freq_end - freq_start) * (t ** 0.5)
        env = (1 - t) ** 2
        val = int(volume * 32767 * env * math.sin(2 * math.pi * freq * i / sample_rate))
        buf.append(val)
    return pygame.mixer.Sound(buffer=buf)

snd_hit = make_sound(520, 220, 70, 0.35)        # 일반 타격 "톡!"
snd_drive = make_sound(850, 180, 120, 0.5)      # 강한 드라이브 "딱!"
snd_ai_drive = make_sound(700, 140, 140, 0.45)  # AI 드라이브
snd_bounce = make_sound(300, 120, 50, 0.25)     # 테이블 바운드
snd_score = make_sound(500, 900, 200, 0.35)     # 득점
snd_lose = make_sound(320, 140, 250, 0.35)      # 실점

# 탁구대 크기 및 위치
TABLE_W, TABLE_H = 500, 700
TABLE_X = (WIDTH - TABLE_W) // 2
TABLE_Y = (HEIGHT - TABLE_H) // 2

# 난이도 설정값 (ai_drive_chance: AI가 드라이브를 걸 확률)
DIFFICULTIES = {
    "easy":   {"name": "초급", "ai_speed": 3.8, "ai_power": (7, 9),   "ai_spin": 0.05, "ai_drive_chance": 0.20, "color": BLUE_BTN},
    "normal": {"name": "중급", "ai_speed": 5.8, "ai_power": (9, 12),  "ai_spin": 0.14, "ai_drive_chance": 0.40, "color": ORANGE_BTN},
    "hard":   {"name": "고급", "ai_speed": 8.2, "ai_power": (11, 15), "ai_spin": 0.25, "ai_drive_chance": 0.65, "color": RED_BTN},
}

btn_easy = pygame.Rect(WIDTH // 2 - 140, HEIGHT // 2 - 40, 280, 65)
btn_normal = pygame.Rect(WIDTH // 2 - 140, HEIGHT // 2 + 45, 280, 65)
btn_hard = pygame.Rect(WIDTH // 2 - 140, HEIGHT // 2 + 130, 280, 65)

game_state = "menu"
current_diff = "normal"

player_score = 0
ai_score = 0
serve_turn = "player"
points_played = 0
winner_text = ""

hit_window_start = 0
feedback_text = ""
feedback_color = TEXT_COLOR
feedback_timer = 0
combo = 0

class Paddle:
    def __init__(self, x, y, color):
        self.x = x
        self.y = y
        self.w = 90
        self.h = 18
        self.color = color
        self.vx = 0
        self.vy = 0
        self.prev_x = x
        self.prev_y = y

    def update_velocity(self):
        self.vx = self.x - self.prev_x
        self.vy = self.y - self.prev_y
        self.prev_x = self.x
        self.prev_y = self.y

    def draw(self, surface):
        rect = pygame.Rect(self.x - self.w // 2, self.y - self.h // 2, self.w, self.h)
        pygame.draw.rect(surface, self.color, rect, border_radius=8)
        pygame.draw.rect(surface, (255, 255, 255), rect, 2, border_radius=8)

class Ball:
    def __init__(self):
        self.reset("player")

    def reset(self, server):
        self.x = WIDTH // 2
        self.z = 30
        self.vx = 0
        self.vy = 0
        self.vz = 0
        self.spin = 0
        self.radius = 12
        self.in_play = False
        self.last_hitter = None
        self.is_drive = False  # 현재 공이 드라이브인지 여부
        self.trail = []        # 드라이브 잔상 효과
        self.y = (TABLE_Y + TABLE_H - 60) if server == "player" else (TABLE_Y + 60)

    def draw(self, surface):
        # 드라이브일 때 잔상 그리기
        if self.is_drive and self.in_play:
            for i, (tx, ty, tz) in enumerate(self.trail):
                alpha = int(120 * (i / len(self.trail))) if len(self.trail) > 0 else 0
                r = max(3, int(self.radius * (i / len(self.trail))))
                trail_surf = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
                pygame.draw.circle(trail_surf, (255, 60, 40, alpha), (r, r), r)
                surface.blit(trail_surf, (int(tx) - r, int(ty - tz) - r))

        # 그림자
        shadow_r = max(4, int(self.radius - self.z * 0.1))
        pygame.draw.ellipse(surface, (10, 40, 80), (self.x - shadow_r, self.y - shadow_r // 2 + 10, shadow_r * 2, shadow_r))

        # 공 본체 (드라이브면 빨간색, 일반이면 주황색)
        color = DRIVE_BALL_COLOR if self.is_drive else BALL_COLOR
        draw_r = int(self.radius + self.z * 0.12)
        draw_y = int(self.y - self.z)
        pygame.draw.circle(surface, color, (int(self.x), draw_y), draw_r)
        if self.is_drive:
            pygame.draw.circle(surface, GOLD, (int(self.x), draw_y), draw_r, 2)
        pygame.draw.circle(surface, (255, 240, 200), (int(self.x - draw_r * 0.3), int(draw_y - draw_r * 0.3)), max(2, draw_r // 3))

player = Paddle(WIDTH // 2, TABLE_Y + TABLE_H - 40, PLAYER_COLOR)
ai = Paddle(WIDTH // 2, TABLE_Y + 40, AI_COLOR)
ball = Ball()

def show_feedback(text, color):
    global feedback_text, feedback_color, feedback_timer
    feedback_text = text
    feedback_color = color
    feedback_timer = 55

def start_game(diff_key):
    global current_diff, game_state, player_score, ai_score, points_played, serve_turn, combo
    current_diff = diff_key
    player_score = 0
    ai_score = 0
    points_played = 0
    serve_turn = "player"
    combo = 0
    ball.reset("player")
    game_state = "playing"

def score_point(scorer, custom_msg=None):
    global player_score, ai_score, points_played, serve_turn, game_state, winner_text, combo
    if scorer == "player":
        player_score += 1
        snd_score.play()
        show_feedback(custom_msg or "득점! (+1)", GREEN)
    else:
        ai_score += 1
        combo = 0
        snd_lose.play()
        show_feedback(custom_msg or "실점...", RED_WARN)

    points_played += 1

    if player_score >= 11 and player_score - ai_score >= 2:
        game_state = "gameover"
        winner_text = "플레이어 승리!"
    elif ai_score >= 11 and ai_score - player_score >= 2:
        game_state = "gameover"
        winner_text = "AI 승리!"

    if player_score >= 10 and ai_score >= 10:
        serve_turn = "ai" if serve_turn == "player" else "player"
    elif points_played % 2 == 0:
        serve_turn = "ai" if serve_turn == "player" else "player"

    ball.reset(serve_turn)

def draw_table():
    pygame.draw.rect(screen, TABLE_COLOR, (TABLE_X, TABLE_Y, TABLE_W, TABLE_H))
    pygame.draw.rect(screen, LINE_COLOR, (TABLE_X, TABLE_Y, TABLE_W, TABLE_H), 4)
    pygame.draw.line(screen, LINE_COLOR, (WIDTH // 2, TABLE_Y), (WIDTH // 2, TABLE_Y + TABLE_H), 2)
    pygame.draw.rect(screen, NET_COLOR, (TABLE_X - 15, HEIGHT // 2 - 4, TABLE_W + 30, 8))
    pygame.draw.line(screen, (100, 100, 100), (TABLE_X - 15, HEIGHT // 2), (TABLE_X + TABLE_W + 15, HEIGHT // 2), 2)

def draw_button(rect, text, color, hover):
    draw_color = tuple(min(255, c + 30) for c in color) if hover else color
    pygame.draw.rect(screen, draw_color, rect, border_radius=12)
    pygame.draw.rect(screen, TEXT_COLOR, rect, 3, border_radius=12)
    txt_surf = font_mid.render(text, True, TEXT_COLOR)
    screen.blit(txt_surf, (rect.centerx - txt_surf.get_width() // 2, rect.centery - txt_surf.get_height() // 2))

ai_serve_delay = 0

while True:
    clock.tick(60)
    mx, my = pygame.mouse.get_pos()

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            pygame.quit()
            sys.exit()

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if game_state == "menu":
                if btn_easy.collidepoint(mx, my):
                    snd_hit.play()
                    start_game("easy")
                elif btn_normal.collidepoint(mx, my):
                    snd_hit.play()
                    start_game("normal")
                elif btn_hard.collidepoint(mx, my):
                    snd_hit.play()
                    start_game("hard")

            elif game_state == "gameover":
                game_state = "menu"

            elif game_state == "playing":
                if not ball.in_play and serve_turn == "player":
                    ball.in_play = True
                    ball.last_hitter = "player"
                    ball.is_drive = False
                    ball.vy = -10
                    ball.vx = (mx - WIDTH // 2) * 0.04
                    ball.vz = 5
                    ball.spin = player.vx * 0.02
                    snd_hit.play()
                    show_feedback("서브!", TEXT_COLOR)
                elif ball.in_play and ball.last_hitter == "ai" and ball.y > HEIGHT // 2 + 100:
                    dist = math.hypot(ball.x - player.x, ball.y - player.y)
                    if dist < 125:
                        rt = int((time.time() - hit_window_start) * 1000) if hit_window_start > 0 else 500
                        was_ai_drive = ball.is_drive
                        power = 16 if was_ai_drive else (15 if rt < 350 else 12.5)
                        ball.vy = -power
                        ball.vx = (ball.x - player.x) * 0.18 + player.vx * 0.25
                        ball.spin = player.vx * 0.04
                        ball.vz = 6
                        ball.last_hitter = "player"
                        ball.is_drive = True  # 플레이어 드라이브 활성화
                        combo += 1
                        snd_drive.play()
                        if was_ai_drive:
                            show_feedback(f"카운터 드라이브! {rt}ms", GOLD)
                        elif rt < 300:
                            show_feedback(f"PERFECT 드라이브! {rt}ms", GOLD)
                        else:
                            show_feedback(f"FAST 드라이브! {rt}ms", GREEN)
                        hit_window_start = 0

    if game_state == "playing":
        diff_cfg = DIFFICULTIES[current_diff]

        player.x = max(TABLE_X - 40, min(TABLE_X + TABLE_W + 40, mx))
        player.y = max(HEIGHT // 2 + 80, min(HEIGHT - 40, my))
        player.update_velocity()

        if not ball.in_play and serve_turn == "ai":
            ai_serve_delay += 1
            ai.x += (WIDTH // 2 - ai.x) * 0.1
            if ai_serve_delay > 55:
                ball.in_play = True
                ball.last_hitter = "ai"
                ball.is_drive = False
                ball.vy = random.uniform(*diff_cfg["ai_power"])
                ball.vx = random.uniform(-3.5, 3.5)
                ball.spin = random.uniform(-diff_cfg["ai_spin"], diff_cfg["ai_spin"])
                ball.vz = 5
                ai_serve_delay = 0
                hit_window_start = time.time()
                snd_hit.play()

        if ball.in_play:
            # 잔상 기록
            if ball.is_drive:
                ball.trail.append((ball.x, ball.y, ball.z))
                if len(ball.trail) > 8:
                    ball.trail.pop(0)
            else:
                ball.trail.clear()

            ball.vx += ball.spin
            ball.x += ball.vx
            ball.y += ball.vy
            ball.z += ball.vz
            ball.vz -= 0.35

            if ball.z <= 0:
                ball.z = 0
                ball.vz = abs(ball.vz) * 0.72
                if ball.vz > 1.5:
                    snd_bounce.play()
                if ball.last_hitter == "ai" and ball.y > HEIGHT // 2 and hit_window_start == 0:
                    hit_window_start = time.time()

            # 플레이어 라켓 충돌 판정
            if ball.last_hitter == "ai" and abs(ball.y - player.y) < 22 and abs(ball.x - player.x) < player.w // 2 + ball.radius:
                if ball.is_drive:
                    # AI가 드라이브로 쳤는데 클릭(맞드라이브)을 안 하고 그냥 댔을 때 -> 튕겨 나가며 실점
                    score_point("ai", "블록 실패! 드라이브로 치세요!")
                else:
                    # 일반 공은 자동 리턴 가능
                    ball.vy = -max(10, abs(ball.vy) * 1.05 + abs(player.vy) * 0.2)
                    ball.vx = (ball.x - player.x) * 0.15 + player.vx * 0.2
                    ball.spin = player.vx * 0.03
                    ball.vz = 5.5
                    ball.last_hitter = "player"
                    ball.is_drive = False
                    hit_window_start = 0
                    snd_hit.play()
                    show_feedback("GOOD!", TEXT_COLOR)

            # AI 이동 및 타격
            target_x = ball.x if ball.vy < 0 else WIDTH // 2
            ai_spd = diff_cfg["ai_speed"]
            if ai.x < target_x - 10:
                ai.x += ai_spd
            elif ai.x > target_x + 10:
                ai.x -= ai_spd
            ai.x = max(TABLE_X, min(TABLE_X + TABLE_W, ai.x))

            if ball.last_hitter == "player" and abs(ball.y - ai.y) < 22 and abs(ball.x - ai.x) < ai.w // 2 + ball.radius:
                # 일정 확률로 AI가 드라이브 공격 시전
                ai_does_drive = random.random() < diff_cfg["ai_drive_chance"]
                ball.is_drive = ai_does_drive
                base_power = random.uniform(*diff_cfg["ai_power"])
                ball.vy = base_power * 1.25 if ai_does_drive else base_power
                ball.vx = (ball.x - ai.x) * 0.15 + random.uniform(-3, 3)
                ball.spin = random.uniform(-diff_cfg["ai_spin"] * 1.5, diff_cfg["ai_spin"] * 1.5) if ai_does_drive else random.uniform(-diff_cfg["ai_spin"], diff_cfg["ai_spin"])
                ball.vz = 5.5
                ball.last_hitter = "ai"
                hit_window_start = 0
                if ai_does_drive:
                    snd_ai_drive.play()
                    show_feedback("상대 드라이브! 클릭하세요!", RED_WARN)
                else:
                    snd_hit.play()

            # 아웃 / 득실 판정
            if ball.y > HEIGHT:
                score_point("ai")
            elif ball.y < 0:
                score_point("player")
            elif ball.x < TABLE_X - 80 or ball.x > TABLE_X + TABLE_W + 80:
                score_point("ai" if ball.last_hitter == "player" else "player")

    # 화면 그리기
    screen.fill(BG_COLOR)
    draw_table()

    if game_state == "menu":
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 170))
        screen.blit(overlay, (0, 0))

        title = font_large.render("맛드라이브 탁구", True, GOLD)
        sub = font_mid.render("난이도를 선택하세요", True, TEXT_COLOR)
        screen.blit(title, (WIDTH // 2 - title.get_width() // 2, 200))
        screen.blit(sub, (WIDTH // 2 - sub.get_width() // 2, 280))

        draw_button(btn_easy, "초급 (EASY)", BLUE_BTN, btn_easy.collidepoint(mx, my))
        draw_button(btn_normal, "중급 (NORMAL)", ORANGE_BTN, btn_normal.collidepoint(mx, my))
        draw_button(btn_hard, "고급 (HARD)", RED_BTN, btn_hard.collidepoint(mx, my))

    else:
        player.draw(screen)
        ai.draw(screen)
        ball.draw(screen)

        score_txt = font_large.render(f"{ai_score}  :  {player_score}", True, TEXT_COLOR)
        screen.blit(score_txt, (WIDTH // 2 - score_txt.get_width() // 2, 20))

        diff_label = font_small.render(f"난이도: {DIFFICULTIES[current_diff]['name']}", True, (180, 200, 220))
        screen.blit(diff_label, (30, 25))

        serve_str = "서브: 나 (클릭)" if serve_turn == "player" else "서브: AI"
        serve_surf = font_small.render(serve_str, True, GOLD)
        screen.blit(serve_surf, (WIDTH // 2 - serve_surf.get_width() // 2, 75))

        info_surf = font_small.render("빨간 공(상대 드라이브)은 꼭 클릭해서 맞드라이브로 받아치세요!", True, (255, 200, 150))
        screen.blit(info_surf, (WIDTH // 2 - info_surf.get_width() // 2, HEIGHT - 30))

        if feedback_timer > 0:
            fb_surf = font_mid.render(feedback_text, True, feedback_color)
            screen.blit(fb_surf, (WIDTH // 2 - fb_surf.get_width() // 2, HEIGHT // 2 - 80))
            feedback_timer -= 1

        if game_state == "gameover":
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 180))
            screen.blit(overlay, (0, 0))
            win_surf = font_large.render(winner_text, True, GOLD)
            restart_surf = font_mid.render("클릭하여 난이도 선택으로 돌아가기", True, TEXT_COLOR)
            screen.blit(win_surf, (WIDTH // 2 - win_surf.get_width() // 2, HEIGHT // 2 - 40))
            screen.blit(restart_surf, (WIDTH // 2 - restart_surf.get_width() // 2, HEIGHT // 2 + 30))

    pygame.display.flip()

# -*- coding: utf-8 -*-
"""
斜抛运动小游戏（忽略空气阻力，仅受重力）
- 固定发射点、随机目标点（距离较远）
- 手动调节抛射角（与水平面夹角）和初速度
- 竖直长条形障碍物，撞到即失败
- 目标：让小物体经过目标点；成功后随机生成新目标
- 每次生成的关卡都保证至少存在一条可行轨迹（角度与初速度的组合不唯一）
操作：↑/↓ 调角度，←/→ 调初速度，空格发射，R 换一个新目标
"""

import math
import random
import sys

try:
    import pygame
except ImportError:
    print("缺少 pygame，请先执行: python -m pip install pygame")
    sys.exit(1)

# ---------------- 常量 ----------------
WIDTH, HEIGHT = 1100, 620
GROUND_Y = 540                 # 地面（画布坐标，y 向下）
PX_PER_M = 40.0                # 像素/米 缩放
G = 9.8                        # 重力加速度 m/s^2

LAUNCH_POS = (80.0, GROUND_Y)  # 固定发射点（在地面）
TARGET_R = 14                  # 目标点半径（像素）
HIT_TOL = 16                   # 命中判定容差（像素）

ANGLE_MIN, ANGLE_MAX = 5, 85   # 角度范围（度）
SPEED_MIN, SPEED_MAX = 2, 60   # 初速度范围（m/s）
MAX_STEP = 0.05                # 碰撞检测时小球每步最多移动的距离（米），须小于障碍物最小宽度 8px = 0.2m

# 依次尝试 Windows / macOS / Linux 上常见的中文字体，都没有时才用 arial（中文会显示成方块）
FONTS = ("microsoftyahei,simhei,pingfangsc,hiraginosansgb,stheitimedium,"
         "notosanscjksc,wenquanyimicrohei,wenquanyizenhei,droidsansfallback,arial")

BG      = (245, 247, 250)
GROUND  = (90, 80, 70)
LAUNCH_C= (50, 90, 160)
TARGET_C= (220, 80, 70)
OBST_C  = (110, 110, 120)
BALL_C  = (230, 140, 40)
FAIL_TRAJ_C = (200, 90, 90)  # 上一次失败轨迹的颜色
TEXT_C  = (40, 40, 45)
OK_C    = (40, 160, 80)
BAD_C   = (200, 50, 50)


# ---------------- 物理工具（物理坐标：y 向上，地面为 0） ----------------
def to_phys(px, py):
    """画布坐标 -> 物理坐标（米）"""
    return (px / PX_PER_M, (GROUND_Y - py) / PX_PER_M)


def to_canvas(x, y):
    """物理坐标（米）-> 画布坐标"""
    return (x * PX_PER_M, GROUND_Y - y * PX_PER_M)


def required_speed(angle_deg, tx, ty):
    """以 angle_deg 击中物理坐标 (tx,ty) 所需的初速度，无解返回 None"""
    lx, ly = to_phys(*LAUNCH_POS)
    dx, dy = tx - lx, ty - ly
    th = math.radians(angle_deg)
    denom = 2 * math.cos(th) ** 2 * (dx * math.tan(th) - dy)
    if denom <= 1e-9:
        return None
    v2 = G * dx * dx / denom
    return math.sqrt(v2) if v2 > 0 else None


def traj_point(lx, ly, v, angle_deg, t):
    th = math.radians(angle_deg)
    return (lx + v * math.cos(th) * t,
            ly + v * math.sin(th) * t - 0.5 * G * t * t)


def trajectory_hits_obstacle(v, angle_deg, obstacle):
    """判断整条轨迹是否撞到立于地面的障碍物（obstacle 为物理坐标矩形 x,y,w,h）

    直接用轨迹方程 y(x) 判断，不必逐点模拟：抛物线向上凸，
    在障碍物所占的 [ox, ox+ow] 区间内，最低点一定在区间的某一端。
    """
    lx, ly = to_phys(*LAUNCH_POS)
    ox, _, ow, oh = obstacle
    th = math.radians(angle_deg)

    def height(x):
        dx = x - lx
        return ly + dx * math.tan(th) - G * dx * dx / (2 * (v * math.cos(th)) ** 2)

    if height(ox) <= 0:    # 到达障碍物之前就已落地
        return False
    return min(height(ox), height(ox + ow)) <= oh


def find_working_solutions(target, obstacle):
    """找出所有既能命中目标又不撞障碍的 (角度, 初速度) 组合，证明关卡可解"""
    tx, ty = to_phys(*target)
    sols = []
    for deg in range(ANGLE_MIN, ANGLE_MAX + 1):
        v = required_speed(deg, tx, ty)
        if v is None or not SPEED_MIN <= v <= SPEED_MAX:
            continue
        if not trajectory_hits_obstacle(v, deg, obstacle):
            sols.append((deg, v))
    return sols


# ---------------- 关卡生成 ----------------
def new_level():
    """随机生成目标点与障碍物，保证至少存在一条可行轨迹"""
    lx, _ = LAUNCH_POS
    for _ in range(200):
        tx = random.randint(560, 1000)             # 目标较远
        target = (float(tx), float(GROUND_Y - TARGET_R))
        # 障碍物：竖直长条，立于地面，避开目标
        ow = random.uniform(8, 16)
        oh = random.uniform(30, 130)
        ox = random.uniform(lx + 120, tx - 60 - ow)
        obstacle = (ox / PX_PER_M, 0.0, ow / PX_PER_M, oh / PX_PER_M)
        if find_working_solutions(target, obstacle):
            return target, obstacle
    # 兜底：极矮障碍，几乎必然可解
    tx = random.randint(600, 980)
    target = (float(tx), float(GROUND_Y - TARGET_R))
    obstacle = ((lx + 200) / PX_PER_M, 0.0, 10 / PX_PER_M, 20 / PX_PER_M)
    return target, obstacle


# ---------------- 游戏 ----------------
class Game:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("斜抛运动小游戏")
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont(FONTS, 20)
        self.big = pygame.font.SysFont(FONTS, 34, bold=True)
        self.angle = 45.0
        self.speed = 22.0
        self.attempts = 0
        self.success = 0
        self.message = "调整角度与初速度，空格发射！"
        self.msg_color = TEXT_C
        self.flying = False
        self.won = False        # 已命中，正在等待生成新目标
        self.ball_t = 0.0
        self.ball = None        # (v, angle)
        self.trail = []
        self.failed_trail = []  # 上一次失败尝试的轨迹（只保留这一条）
        self.next_level()

    def next_level(self):
        self.target, self.obstacle = new_level()
        self.sols = find_working_solutions(self.target, self.obstacle)
        self.flying = False
        self.won = False
        pygame.time.set_timer(pygame.USEREVENT, 0)  # 取消尚未触发的换关定时器
        self.ball = None
        self.trail = []
        self.failed_trail = []

    def fire(self):
        if self.flying or self.won:
            return
        self.failed_trail = []  # 新一次尝试开始后，之前的失败轨迹不再显示
        self.attempts += 1
        self.flying = True
        self.ball_t = 0.0
        self.ball = (self.speed, self.angle)
        self.trail = []
        self.message = "飞行中..."
        self.msg_color = TEXT_C

    def update_ball(self, dt):
        """推进一帧。一帧内小球可能移动几十像素，因此拆成小步检测，避免跳过障碍物"""
        steps = max(1, math.ceil(self.ball[0] * dt / MAX_STEP))
        for _ in range(steps):
            self.step_ball(dt / steps)
            if not self.flying:
                break
        x, y = traj_point(*to_phys(*LAUNCH_POS), *self.ball, self.ball_t)
        self.trail.append(to_canvas(x, y))
        if not self.flying and not self.won:
            self.failed_trail = list(self.trail)

    def step_ball(self, dt):
        self.ball_t += dt
        x, y = traj_point(*to_phys(*LAUNCH_POS), *self.ball, self.ball_t)

        # 撞障碍物
        ox, oy, ow, oh = self.obstacle
        if ox <= x <= ox + ow and oy <= y <= oy + oh:
            self.flying = False
            self.message = "撞到障碍物，失败了！调整后再试（空格重发）"
            self.msg_color = BAD_C
            return
        # 命中目标
        txp, typ = to_phys(*self.target)
        if (x - txp) ** 2 + (y - typ) ** 2 <= (HIT_TOL / PX_PER_M) ** 2:
            self.flying = False
            self.won = True
            self.success += 1
            self.message = "命中目标！即将生成新目标..."
            self.msg_color = OK_C
            pygame.time.set_timer(pygame.USEREVENT, 1200, loops=1)
            return
        # 落地
        if y <= 0:
            self.flying = False
            self.message = "没有命中目标，失败了！调整后再试（空格重发）"
            self.msg_color = BAD_C

    # ---------- 绘制 ----------
    def draw(self):
        self.screen.fill(BG)
        # 地面
        pygame.draw.line(self.screen, GROUND, (0, GROUND_Y), (WIDTH, GROUND_Y), 3)
        pygame.draw.rect(self.screen, (235, 228, 215), (0, GROUND_Y + 2, WIDTH, HEIGHT - GROUND_Y))
        # 障碍物
        ox, oy, ow, oh = self.obstacle
        ocx, ocy = to_canvas(ox, oy)
        pygame.draw.rect(self.screen, OBST_C,
                         (ocx, ocy - oh * PX_PER_M, ow * PX_PER_M, oh * PX_PER_M))
        pygame.draw.rect(self.screen, (70, 70, 80),
                         (ocx, ocy - oh * PX_PER_M, ow * PX_PER_M, oh * PX_PER_M), 2)
        # 目标点
        pygame.draw.circle(self.screen, TARGET_C, self.target, TARGET_R)
        pygame.draw.circle(self.screen, (255, 255, 255), self.target, TARGET_R, 2)
        # 发射点
        pygame.draw.circle(self.screen, LAUNCH_C, LAUNCH_POS, 10)
        pygame.draw.line(self.screen, LAUNCH_C, LAUNCH_POS,
                         (LAUNCH_POS[0] + 40 * math.cos(math.radians(self.angle)),
                          LAUNCH_POS[1] - 40 * math.sin(math.radians(self.angle))), 3)
        # 上一次失败尝试的轨迹（仅保留最近一条）
        if self.failed_trail and not self.flying:
            pts = [(int(p[0]), int(p[1])) for p in self.failed_trail[::2]]
            if len(pts) > 1:
                pygame.draw.lines(self.screen, FAIL_TRAJ_C, False, pts, 2)
        # 飞行小球与拖尾
        for p in self.trail[::3]:
            pygame.draw.circle(self.screen, (240, 190, 110), (int(p[0]), int(p[1])), 2)
        if self.flying and self.ball:
            lx, ly = to_phys(*LAUNCH_POS)
            x, y = traj_point(lx, ly, self.ball[0], self.ball[1], self.ball_t)
            cx, cy = to_canvas(x, y)
            pygame.draw.circle(self.screen, BALL_C, (int(cx), int(cy)), 8)
        # HUD
        hud = self.font.render(
            f"角度: {self.angle:5.1f}°   初速度: {self.speed:5.1f} m/s   "
            f"尝试: {self.attempts}   命中: {self.success}", True, TEXT_C)
        self.screen.blit(hud, (20, 16))
        help_ = self.font.render(
            "↑/↓ 调角度   ←/→ 调初速度   空格 发射   R 换一个新目标", True, (110, 110, 115))
        self.screen.blit(help_, (20, 44))
        msg = self.big.render(self.message, True, self.msg_color)
        self.screen.blit(msg, (WIDTH // 2 - msg.get_width() // 2, 74))
        pygame.display.flip()

    # ---------- 主循环 ----------
    def run(self):
        while True:
            dt = self.clock.tick(60) / 1000.0
            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                if e.type == pygame.USEREVENT and self.won:
                    self.next_level()
                    self.message = "新目标已生成，继续挑战！"
                    self.msg_color = TEXT_C
                if e.type == pygame.KEYDOWN:
                    if e.key == pygame.K_SPACE:
                        self.fire()
                    elif e.key == pygame.K_r:
                        self.next_level()
                        self.message = "已换新目标，祝好运！"
                        self.msg_color = TEXT_C
            keys = pygame.key.get_pressed()
            if not self.flying:
                if keys[pygame.K_UP]:
                    self.angle = min(ANGLE_MAX, self.angle + 30 * dt)
                if keys[pygame.K_DOWN]:
                    self.angle = max(ANGLE_MIN, self.angle - 30 * dt)
                if keys[pygame.K_RIGHT]:
                    self.speed = min(SPEED_MAX, self.speed + 20 * dt)
                if keys[pygame.K_LEFT]:
                    self.speed = max(SPEED_MIN, self.speed - 20 * dt)
            if self.flying:
                self.update_ball(dt)
            self.draw()


if __name__ == "__main__":
    Game().run()

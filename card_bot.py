import time
import random
import threading
from pathlib import Path
import pyautogui as pag

# ============ 可选：按标题激活窗口（pip install pygetwindow） ============
try:
    import pygetwindow as gw
except Exception:
    gw = None

# ============ 配置区 ============
POS_Default = (800, 1715)
POS_Default_place = (972, 1311) #默认使用位置

POS_START_BATTLE = (800, 1715)   # 大厅“开始战斗”
POS_CARD_2 = (747, 1875)
POS_CARD_3 = (945, 1875)
POS_CARD_4 = (1173, 1875)
POS_CARD_5 = (1373, 1875)

# 使用卡牌坐标列表（每次随机一个）
USE_POSITIONS = [
    (972, 1311), #默认使用位置
    # (933, 1167), #中上
    (600, 640), #左桥头
    (1239, 606), #右桥头
    # (963, 1590), #沉底右
    # (933, 1590) #沉底左
]

# 战斗/结算时尝试点击的“结束/离开”按钮
POS_END_BATTLE = (987, 1869)

# 开始战斗后加载等待
WAIT_AFTER_START = 8.0

# 回到大厅后的缓冲
WAIT_AFTER_END_BASE = 1
WAIT_AFTER_END_JITTER = (0.5, 1.5)

# 点击后的随机等待
BASE_DELAY = 1.12
RANDOM_JITTER = (0.02, 0.10)

# 鼠标移动/硬点击
MOVE_BEFORE_CLICK = True
MOVE_DURATION = 0.08
HARD_CLICK_HOLD = 0.05  # 鼠标按住时长

# 大厅识别
LOBBY_IMG_PATH = Path("./lobby_a.png")
LOBBY_REGION = None      # 例如 (x, y, w, h)
LOBBY_CONFIDENCE = 0.65  # 装了 opencv 时可用

# 每多少步检测一次大厅（1=每轮都检测）
DETECT_EVERY_N_ACTIONS = 5

# 可选：窗口标题关键字（用于聚焦窗口；留空不启用）
WINDOW_TITLE_KEYWORD = ""

# ============ 运行状态 ============
running = False
paused = False
stop_flag = False

CARD_POSITIONS = [POS_CARD_2, POS_CARD_3, POS_CARD_4, POS_CARD_5]

# ============ 兼容“找不到图片”异常 ============
try:
    from pyautogui import ImageNotFoundException as PAGImageNotFound
except Exception:
    class PAGImageNotFound(Exception): pass
try:
    from pyscreeze import ImageNotFoundException as PYSImageNotFound
except Exception:
    class PYSImageNotFound(Exception): pass

def log(msg: str):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}")

def jitter_sleep(base=BASE_DELAY):
    time.sleep(base + random.uniform(*RANDOM_JITTER))

def focus_window(title_keyword: str = None):
    if not title_keyword or not gw:
        return
    try:
        titles = [t for t in gw.getAllTitles() if title_keyword.lower() in t.lower()]
        if titles:
            w = gw.getWindowsWithTitle(titles[0])[0]
            w.activate()
            log(f"激活窗口：{titles[0]}")
            time.sleep(0.15)
    except Exception:
        pass

def hard_click(x, y, hold=HARD_CLICK_HOLD):
    if MOVE_BEFORE_CLICK:
        pag.moveTo(x, y, duration=MOVE_DURATION + random.uniform(0, 0.05))
        log(f"移动到 {x},{y}")
    pag.mouseDown(x=x, y=y, button='left')
    time.sleep(hold)
    pag.mouseUp(x=x, y=y, button='left')
    log(f"点击 {x},{y}")
    jitter_sleep()

def safe_locate_on_screen(img_path, **kwargs):
    try:
        return pag.locateOnScreen(img_path, **kwargs)
    except (PAGImageNotFound, PYSImageNotFound):
        return None
    except Exception:
        return None

def is_lobby_visible():
    if not LOBBY_IMG_PATH.exists():
        log("未找到 lobby_a.png（按未命中处理）")
        return False
    kwargs = {}
    if LOBBY_REGION:
        kwargs["region"] = LOBBY_REGION
    if LOBBY_CONFIDENCE is not None:
        box = safe_locate_on_screen(str(LOBBY_IMG_PATH), confidence=LOBBY_CONFIDENCE, **kwargs)
        if box is not None:
            log(f"大厅检测：命中（confidence≈{LOBBY_CONFIDENCE}）")
            return True
    box = safe_locate_on_screen(str(LOBBY_IMG_PATH), **kwargs)
    if box is not None:
        log("大厅检测：命中（精确匹配）")
        return True
    log("大厅检测：未命中")
    return False

def wait_after_start():
    t = WAIT_AFTER_START + random.uniform(0.1, 0.4)
    log(f"开始战斗后等待 {t:.2f}s")
    time.sleep(t)

def wait_after_end():
    t = WAIT_AFTER_END_BASE + random.uniform(*WAIT_AFTER_END_JITTER)
    log(f"回大厅后缓冲等待 {t:.2f}s")
    time.sleep(t)

def random_card_click():
    idx = random.randrange(len(CARD_POSITIONS))
    x, y = CARD_POSITIONS[idx]
    log(f"随机点牌 #{idx+2} → ({x},{y})")
    hard_click(x, y)

def random_use_click():
    # 对应 USE_POSITIONS 的三个坐标：默认，左桥头，右桥头
    weights = [1/6, 1/3, 1/2]
    x, y = random.choices(
        [USE_POSITIONS[0], USE_POSITIONS[1], USE_POSITIONS[2]],
        weights=weights,
        k=1
    )[0]
    log(f"随机用卡位 → ({x},{y}) (权重 {weights})")
    hard_click(x, y)


def run_loop():
    while running and not stop_flag:
        # 确保在大厅；不在就尝试点“结束/离开”
        if not is_lobby_visible():
            log("不在大厅，尝试点结束/离开带回大厅")
            hard_click(*POS_END_BATTLE)
            time.sleep(0.5)

        # 在大厅→开始一局
        if is_lobby_visible():
            if WINDOW_TITLE_KEYWORD:
                focus_window(WINDOW_TITLE_KEYWORD)
            log(f"点击开始战斗：{POS_START_BATTLE}")
            hard_click(*POS_START_BATTLE)
            wait_after_start()
        else:
            log("仍未检测到大厅，继续尝试收尾")
            continue

        # 战斗循环
        action_count = 0
        while running and not stop_flag:
            while paused and running and not stop_flag:
                time.sleep(0.1)

            action_count += 1
            log(f"—— 动作回合 #{action_count} ——")

            random_card_click()
            random_use_click()

            log(f"尝试结束/离开：{POS_END_BATTLE}")
            hard_click(*POS_END_BATTLE)

            if action_count % DETECT_EVERY_N_ACTIONS == 0:
                log("检测是否回到大厅……")
                if is_lobby_visible():
                    log("检测到已回到大厅，准备开启下一局")
                    wait_after_end()
                    break  # 开始下一局

# ============ 键盘热键（更稳的阻塞方式） ============
def start_worker_thread():
    t = threading.Thread(target=worker, daemon=True)
    t.start()
    return t

def worker():
    while running and not stop_flag:
        while paused and running and not stop_flag:
            time.sleep(0.1)
        if not running or stop_flag:
            break
        run_loop()

def try_start_hotkeys():
    """尝试启动 pynput 监听；失败时抛异常"""
    from pynput import keyboard

    def on_press(key):
        global running, paused, stop_flag
        try:
            if key == keyboard.Key.f8:
                running = not running
                paused = False
                log(f"运行状态: {running}")
                if running:
                    start_worker_thread()
            elif key == keyboard.Key.f9:
                if running:
                    paused = not paused
                    log(f"暂停: {paused}")
            elif key == keyboard.Key.esc:
                stop_flag = True
                running = False
                paused = False
                log("ESC 退出")
                # 不强制停止监听线程，让主循环检测到 stop_flag 自然退出
        except Exception as e:
            log(f"[ERROR] on_press: {e}")

    listener = keyboard.Listener(on_press=on_press)
    listener.start()       # 后台启动
    log("热键就绪：F8 开/停，F9 暂停/继续，ESC 退出")
    return listener        # 返回监听器对象，避免被 GC

def main():
    pag.FAILSAFE = True  # 鼠标移到左上角会抛异常中断（紧急刹车）
    print("================================================")
    print("卡牌自动脚本（带详细日志）：大厅→开始→战斗循环→回大厅→重启")
    print("F8 开/停   F9 暂停/继续   ESC 退出")
    print("准备 lobby_a.png；建议窗口化/无边框窗口，缩放 100%")
    print("================================================")

    listener = None
    try:
        listener = try_start_hotkeys()
    except Exception as e:
        log(f"热键监听启动失败：{e}")
        log("降级：自动开始运行，Ctrl+C 退出（无热键）")
        # 直接开始
        global running
        running = True
        start_worker_thread()

    # 无论监听是否成功，都保持主线程阻塞，直到 stop_flag 为真
    try:
        while not stop_flag:
            time.sleep(0.5)
    except KeyboardInterrupt:
        log("收到 Ctrl+C，退出")
    finally:
        log("主线程结束。")

if __name__ == "__main__":
    main()

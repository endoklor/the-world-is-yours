#!/usr/bin/env python3
"""
Детализированный цветной ASCII-видеоарт.

Как это работает (почему получается детально):
  * кадр масштабируется так, что 1 ASCII-ячейка = CELL_W x CELL_H реальных пикселей;
  * для каждой ячейки берётся её пиксельный узор и сопоставляется (метод наименьших
    квадратов, одной матрицей) со ВСЕМИ печатными ASCII-символами -> выбирается символ,
    чья ФОРМА лучше всего повторяет контуры (края, буквы, диоды), а не только яркость;
  * цвет: в каждой ячейке считается цвет светлых пикселей (fg) и тёмных (bg),
    символ рисуется цветом fg поверх приглушённого bg -> цвета оригинала сохраняются;
  * плоские участки (небо, силуэт) заполняются символами по плотности, чтобы был «ASCII-вид».

Использование:
  python ascii_video.py [INPUT] [-o out.mp4] [--cols 320] [--bg 0.3]
  INPUT — путь к файлу ИЛИ ссылка (http/https), ссылка скачивается автоматически.
  По умолчанию видео открывается в отдельном окне (растягивается под размер окна;
  F — полный экран, Пробел — пауза, Q/Esc — выход), файл не создаётся.
  --terminal  — играть прямо в терминале (truecolor ANSI).
  --render    — записать mp4-файл.
  --frame N   — сохранить только один кадр N в PNG (быстрая проверка настроек).
Зависимости: numpy, opencv-python, pillow, ffmpeg в PATH.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

# >>> Вставь сюда ссылку на видео (или путь к файлу) между кавычками <<<
VIDEO_URL = "https://cdn.mp4tourl.com/video/free/4d8e6ec5-252f-4077-aa64-74df7951cc26.mp4"

CELL_W, CELL_H = 6, 12
FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf",
    "C:/Windows/Fonts/consolab.ttf",
    "C:/Windows/Fonts/consola.ttf",
    "/System/Library/Fonts/Menlo.ttc",
]
CHARS = [chr(c) for c in range(32, 127)]


def load_font(size):
    for p in FONT_CANDIDATES:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def build_atlas():
    """Атлас глифов: (N, CELL_H, CELL_W) float32 в [0,1]."""
    font = load_font(10)
    asc, desc = font.getmetrics()
    y0 = (CELL_H - (asc + desc)) // 2
    atlas = []
    for ch in CHARS:
        im = Image.new("L", (CELL_W, CELL_H), 0)
        ImageDraw.Draw(im).text((0, y0), ch, fill=255, font=font)
        atlas.append(np.asarray(im, np.float32) / 255.0)
    atlas = np.stack(atlas)
    # растягиваем контраст так, чтобы самый плотный символ был ~1.0
    atlas /= atlas.max()
    return atlas


class Renderer:
    def __init__(self, cols, bg_k):
        self.cols = cols
        self.bg_k = bg_k
        self.atlas = build_atlas()                      # N,h,w
        n = len(CHARS)
        self.G = self.atlas.reshape(n, -1)              # N,P
        self.gsq = (self.G ** 2).sum(1)                 # N
        self.dens = self.G.mean(1)                      # плотность символа
        # рампа плотности для плоских областей (отсортирована по плотности)
        order = np.argsort(self.dens)
        self.ramp = order
        self.ramp_d = self.dens[order]

    def process(self, frame_bgr, rows):
        """Возвращает (idx[rows,cols], fg[rows,cols,3], bg[rows,cols,3]) в 0..255 (RGB)."""
        cols = self.cols
        W, H = cols * CELL_W, rows * CELL_H
        interp = cv2.INTER_AREA if frame_bgr.shape[1] > W else cv2.INTER_CUBIC
        img = cv2.resize(frame_bgr, (W, H), interpolation=interp)
        rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB).astype(np.float32)
        lum = (0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2])
        # лёгкое размытие только для подбора формы: мелкие точки/диоды слипаются в штрихи
        lum_m = cv2.GaussianBlur(lum, (0, 0), 1.3)

        # -> ячейки: (rows, cols, P)
        def cells(a):
            a = a.reshape(rows, CELL_H, cols, CELL_W, *a.shape[2:])
            return a.transpose(0, 2, 1, 3, *range(4, a.ndim)).reshape(rows, cols, CELL_H * CELL_W, *a.shape[4:])

        Lc = cells(lum)                                  # R,C,P
        Lm = cells(lum_m)
        Cc = cells(rgb)                                  # R,C,P,3
        mean = Lc.mean(2)
        hi_mask = Lc >= mean[..., None]
        lo_mask = ~hi_mask
        nh = np.maximum(hi_mask.sum(2), 1)[..., None]
        nl = np.maximum(lo_mask.sum(2), 1)[..., None]
        fg = (Cc * hi_mask[..., None]).sum(2) / nh       # R,C,3
        bg = (Cc * lo_mask[..., None]).sum(2) / nl
        lo = Lc.min(2)
        hi = Lc.max(2)
        contrast = hi - lo
        lo_m, hi_m = Lm.min(2), Lm.max(2)

        # --- подбор символа по форме ---
        norm = (Lm - lo_m[..., None]) / np.maximum(hi_m - lo_m, 1.0)[..., None]   # 0..1
        flat = norm.reshape(-1, CELL_H * CELL_W)
        score = self.gsq[None, :] - 2.0 * flat @ self.G.T                    # меньше = лучше
        idx = score.argmin(1).reshape(rows, cols)

        # --- плоские ячейки: символ по плотности яркости ---
        is_flat = contrast < 22.0
        m = np.clip(mean / 255.0, 0, 1)
        # гамма, чтобы тёмные тона получали различимую разницу символов
        target = np.clip((m ** 0.55) * 1.25, 0, 1) * self.ramp_d[-1]
        pos = np.searchsorted(self.ramp_d, target).clip(0, len(self.ramp) - 1)
        idx_flat = self.ramp[pos]
        idx = np.where(is_flat, idx_flat, idx)
        # для плоских: fg ярче среднего, bg темнее -> виден «ASCII-узор» в цвете области
        meanc = Cc.mean(2)
        # плоские: фон = приглушённый средний цвет, fg подбирается так, чтобы
        # средняя яркость ячейки (фон + плотность символа) совпала с оригиналом
        d = np.maximum(self.dens[idx], 0.10)[..., None]
        bg_f = meanc * 0.35
        fg_f = bg_f + (meanc - bg_f) / d
        fg_f = fg_f * np.minimum(1.0, 255.0 / np.maximum(fg_f.max(2, keepdims=True), 1.0))  # без смены оттенка
        fg = np.where(is_flat[..., None], fg_f, fg)
        bg = np.where(is_flat[..., None], bg_f / max(self.bg_k, 1e-3), bg)
        return idx, fg, bg

    def paint(self, idx, fg, bg):
        """Рисует итоговое изображение RGB uint8."""
        rows, cols = idx.shape
        g = self.atlas[idx]                                           # R,C,h,w
        bgd = bg * self.bg_k                                          # приглушённый фон
        # fg слегка усиливаем, чтобы средняя яркость ячейки сохранялась
        fgc = np.clip(fg, 0, 255)
        out = bgd[:, :, None, None, :] + g[..., None] * (fgc - bgd)[:, :, None, None, :]
        out = out.transpose(0, 2, 1, 3, 4).reshape(rows * CELL_H, cols * CELL_W, 3)
        return np.clip(out, 0, 255).astype(np.uint8)


def fetch(src):
    if src.startswith(("http://", "https://")):
        # кеш: одна и та же ссылка скачивается только один раз
        import hashlib
        cache_dir = os.path.join(os.path.expanduser("~"), ".ascii_video_cache")
        os.makedirs(cache_dir, exist_ok=True)
        tmp = os.path.join(cache_dir, hashlib.sha1(src.encode()).hexdigest()[:16] + ".mp4")
        if os.path.exists(tmp) and os.path.getsize(tmp) > 0:
            print(f"Беру видео из кеша: {tmp}", file=sys.stderr)
            return tmp
        print("Скачиваю видео…", file=sys.stderr)
        from urllib.parse import urlparse
        u = urlparse(src)
        req = urllib.request.Request(src, headers={
            # многие сайты отдают 403 на «Python-urllib», поэтому представляемся браузером
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
            "Accept": "video/mp4,video/*;q=0.9,*/*;q=0.8",
            "Referer": f"{u.scheme}://{u.netloc}/",
        })
        try:
            with urllib.request.urlopen(req, timeout=60) as r, open(tmp + ".part", "wb") as f:
                shutil.copyfileobj(r, f)
            os.replace(tmp + ".part", tmp)
        except Exception as e:
            sys.exit(f"Не удалось скачать видео ({e}).\n"
                     "Нужна ПРЯМАЯ ссылка на файл (.mp4). Если сайт всё равно не пускает — "
                     "скачай видео вручную и впиши в VIDEO_URL путь к файлу, например r\"C:\\Users\\you\\Downloads\\video.mp4\"")
        return tmp
    return src


def gui_play(r, cap, fps, rows, loop=True, fullscreen=False, src=None):
    """Отдельное окно: кадр подстраивается под размер окна. F — полный экран, Пробел — пауза, Q/Esc — выход."""
    # 1) подготовка всех кадров (компактно: символ + 2 цвета на ячейку), с кешем на диске
    import hashlib
    frames = None
    cache_file = None
    if src and os.path.exists(src):
        st = os.stat(src)
        key = f"{os.path.abspath(src)}|{st.st_size}|{st.st_mtime_ns}|{r.cols}|{rows}|{r.bg_k}|{CELL_W}x{CELL_H}|v1"
        cdir = os.path.join(os.path.expanduser("~"), ".ascii_video_cache")
        os.makedirs(cdir, exist_ok=True)
        cache_file = os.path.join(cdir, "frames_" + hashlib.sha1(key.encode()).hexdigest()[:16] + ".npz")
        if os.path.exists(cache_file):
            try:
                z = np.load(cache_file)
                frames = list(zip(z["idx"], z["fg"], z["bg"]))
                print("Кадры загружены из кеша, ждать не нужно.", file=sys.stderr)
            except Exception:
                frames = None
    if frames is None:
        frames = []
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
        t0 = time.time()
        while True:
            ok, fr = cap.read()
            if not ok:
                break
            idx, fg, bg = r.process(fr, rows)
            frames.append((idx.astype(np.uint8), np.clip(fg, 0, 255).astype(np.uint8),
                           np.clip(bg, 0, 255).astype(np.uint8)))
            n = len(frames)
            if n % 10 == 0:
                el = time.time() - t0
                print(f"\rПодготовка кадров: {n}/{total}  осталось ~{el / n * (total - n):.0f}с   ",
                      end="", file=sys.stderr)
        if frames and cache_file:
            try:
                np.savez(cache_file + ".tmp.npz", idx=np.stack([f[0] for f in frames]),
                         fg=np.stack([f[1] for f in frames]), bg=np.stack([f[2] for f in frames]))
                os.replace(cache_file + ".tmp.npz", cache_file)
            except Exception:
                pass
    print("\rГотово, запускаю окно. F — полный экран, Пробел — пауза, Q/Esc — выход.   ", file=sys.stderr)
    if not frames:
        sys.exit("В видео нет кадров")

    win = "ASCII video"
    try:
        cv2.namedWindow(win, cv2.WINDOW_NORMAL)
    except cv2.error:
        sys.exit("В установленном OpenCV нет окон (opencv-python-headless).\n"
                 "Выполни: pip uninstall opencv-python-headless  и  pip install opencv-python")
    h0, w0 = rows * CELL_H, r.cols * CELL_W
    sc = min(1.0, 1280 / w0)
    cv2.resizeWindow(win, int(w0 * sc), int(h0 * sc))
    full = fullscreen
    if full:
        cv2.setWindowProperty(win, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)

    start = time.time()
    paused_at = None
    last_i = -1
    canvas = None
    while True:
        now = paused_at if paused_at is not None else time.time()
        i = int((now - start) * fps)
        if not loop and i >= len(frames):
            break
        i %= len(frames)
        if i != last_i or canvas is None:
            img = r.paint(*[a.astype(np.float32) if k else a for k, a in enumerate(frames[i])])
            last_i = i
            canvas = img
        # размер окна -> вписываем кадр с сохранением пропорций (чёрные поля)
        try:
            _, _, ww, wh = cv2.getWindowImageRect(win)
        except cv2.error:
            ww = wh = 0
        if ww < 16 or wh < 16:
            ww, wh = canvas.shape[1], canvas.shape[0]
        k = min(ww / canvas.shape[1], wh / canvas.shape[0])
        nw, nh = max(1, int(canvas.shape[1] * k)), max(1, int(canvas.shape[0] * k))
        interp = cv2.INTER_AREA if k < 1 else cv2.INTER_LINEAR
        out = np.zeros((wh, ww, 3), np.uint8)
        x, y = (ww - nw) // 2, (wh - nh) // 2
        out[y:y + nh, x:x + nw] = cv2.resize(canvas, (nw, nh), interpolation=interp)[..., ::-1]
        cv2.imshow(win, out)
        key = cv2.waitKey(1) & 0xFF
        if key in (ord("q"), 27):
            break
        if key == ord("f"):
            full = not full
            cv2.setWindowProperty(win, cv2.WND_PROP_FULLSCREEN,
                                  cv2.WINDOW_FULLSCREEN if full else cv2.WINDOW_NORMAL)
        if key == ord(" "):
            if paused_at is None:
                paused_at = time.time()
            else:
                start += time.time() - paused_at
                paused_at = None
        try:
            if cv2.getWindowProperty(win, cv2.WND_PROP_VISIBLE) < 1:
                break
        except cv2.error:
            break
    cv2.destroyAllWindows()


def terminal_play(r, cap, fps, rows):
    sys.stdout.write("\x1b[2J\x1b[?25l")
    try:
        t0 = time.time()
        n = 0
        while True:
            ok, fr = cap.read()
            if not ok:
                break
            idx, fg, bg = r.process(fr, rows)
            lines = []
            for y in range(rows):
                parts = []
                for x in range(r.cols):
                    c = fg[y, x].astype(int)
                    parts.append(f"\x1b[38;2;{c[0]};{c[1]};{c[2]}m{CHARS[idx[y, x]]}")
                lines.append("".join(parts))
            sys.stdout.write("\x1b[H" + "\x1b[0m\n".join(lines) + "\x1b[0m")
            sys.stdout.flush()
            n += 1
            wait = t0 + n / fps - time.time()
            if wait > 0:
                time.sleep(wait)
    finally:
        sys.stdout.write("\x1b[0m\x1b[?25h\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input", nargs="?", default=VIDEO_URL, help="ссылка/путь (по умолчанию VIDEO_URL в коде)")
    ap.add_argument("-o", "--output", default="ascii_video.mp4")
    ap.add_argument("--cols", type=int, default=320, help="число символов в строке (детализация)")
    ap.add_argument("--bg", type=float, default=0.30, help="яркость фона ячейки 0..1")
    ap.add_argument("--crf", type=int, default=16)
    ap.add_argument("--render", action="store_true", help="записать mp4 вместо окна")
    ap.add_argument("--terminal", action="store_true", help="играть в терминале вместо окна")
    ap.add_argument("--fullscreen", action="store_true", help="открыть окно сразу на весь экран")
    ap.add_argument("--once", action="store_true", help="не зацикливать")
    ap.add_argument("--frame", type=int, help="сохранить один кадр в PNG и выйти")
    a = ap.parse_args()

    if not a.input:
        sys.exit("Укажи ссылку в переменной VIDEO_URL в начале скрипта или аргументом")
    src = fetch(a.input)
    cap = cv2.VideoCapture(src)
    if not cap.isOpened():
        sys.exit("Не удалось открыть видео")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    vw = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    vh = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    # ячейка 6x12 -> символ вдвое выше ширины, пропорции сохраняются
    terminal = a.terminal and not a.render and a.frame is None
    gui = not a.terminal and not a.render and a.frame is None
    cols = a.cols - (a.cols % 2)
    if terminal:
        # подгоняем под окно терминала (символ в терминале ~ вдвое выше ширины)
        ts = shutil.get_terminal_size((120, 40))
        cols = ts.columns
        if cols * vh / vw / 2 > ts.lines - 1:
            cols = int((ts.lines - 1) * 2 * vw / vh)
    rows = max(2, int(round(cols * CELL_W * vh / vw / CELL_H)))
    if not terminal:
        rows -= rows % 2
    W, H = cols * CELL_W, rows * CELL_H
    r = Renderer(cols, a.bg)
    print(f"{vw}x{vh} @ {fps:.2f}fps, {total} кадров -> {cols}x{rows} символов, {W}x{H}px", file=sys.stderr)

    if gui:
        return gui_play(r, cap, fps, rows, loop=not a.once, fullscreen=a.fullscreen, src=src)
    if terminal:
        return terminal_play(r, cap, fps, rows)

    if a.frame is not None:
        cap.set(cv2.CAP_PROP_POS_FRAMES, a.frame)
        ok, fr = cap.read()
        img = r.paint(*r.process(fr, rows))
        cv2.imwrite(a.output if a.output.endswith(".png") else "frame.png", img[..., ::-1])
        return

    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", f"{fps}", "-i", "-", "-i", src,
           "-map", "0:v", "-map", "1:a?", "-c:v", "libx264", "-preset", "veryfast",
           "-crf", str(a.crf), "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest",
           "-movflags", "+faststart", a.output]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t0 = time.time()
    i = 0
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        p.stdin.write(r.paint(*r.process(fr, rows)).tobytes())
        i += 1
        if i % 10 == 0:
            el = time.time() - t0
            print(f"\r{i}/{total}  осталось ~{el / i * (total - i):.0f}с", end="", file=sys.stderr)
    p.stdin.close()
    p.wait()
    print(f"\nГотово: {a.output}", file=sys.stderr)


if __name__ == "__main__":
    main()

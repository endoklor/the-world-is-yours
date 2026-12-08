# 🎈 THE WORLD IS YOURS — Colored ASCII Video Art

[🇷🇺 Русский](#-русский) | [🇬🇧 English](#-english)

## 🇷🇺 Русский

Генеративный цветной ASCII-видеоарт по мотивам культовой ночной сцены с дирижаблем и бегущей неоновой строкой **«THE WORLD IS YOURS»** (*Лицо со шрамом / Scarface*).

Скрипт превращает этот кадр в живую типографскую мозаику в реальном времени: алгоритм подбирает каждый печатный символ **по его геометрической форме**, чтобы точно передать светящиеся диоды надписи, тёмный силуэт дирижабля и глубокий градиент сумеречного неба.

> 💡 *Ссылка на видео с дирижаблем уже вшита в код (`VIDEO_URL`) — арт запускается в одну команду сразу после установки библиотек.*

### 🌃 Почему эта сцена так выглядит в ASCII

В отличие от обычных фильтров, которые переводят картинку в текст только по яркости, этот движок проектировался специально под контрастные ночные сцены с мелкими источниками света:

1. **Контуры диодов и букв (Shape-matching):** каждый блок `6×12` пикселей сравнивается методом наименьших квадратов с атласом печатных ASCII-символов (`32–126`). Благодаря этому отдельные огоньки бегущей строки «THE WORLD IS YOURS» и тонкие детали гондолы не размываются, а складываются из подходящих по форме знаков.

2. **Неон на фоне ночи (Dual-Color Cells):** для каждой ячейки отдельно рассчитываются цвет светящегося символа и приглушённый цвет фона — тёплое красно-оранжевое свечение диодов остаётся насыщенным на фоне холодного синего неба.

3. **Фактура силуэта и неба:** на тёмном корпусе дирижабля и плавном градиенте ночного неба включается гамма-корректированная рампа плотности, сохраняющая выразительную «символьную» текстуру даже в глубоких тенях.

### ▶️ Быстрый запуск

1. **Установите зависимости:**

   ```
   pip install numpy opencv-python pillow
   ```

   *(Для рендера в `.mp4` со звуком также потребуется `ffmpeg` в системе).*

2. **Запустите видеоарт:**

   ```
   python ascii_video.py
   ```

   При первом запуске скрипт автоматически скачает видео, закеширует его локально (`~/.ascii_video_cache`), просчитает все ASCII-кадры и откроет окно плеера. Все последующие запуски происходят мгновенно.

### 🎛️ Режимы просмотра и экспорта

* **Полноэкранный режим (лучший способ смотреть эту сцену):**

  ```
  python ascii_video.py --fullscreen
  ```

* **Воспроизведение прямо в терминале (24-bit TrueColor ANSI):**

  ```
  python ascii_video.py --terminal
  ```

* **Рендер в `.mp4` с оригинальной звуковой дорожкой:**

  ```
  python ascii_video.py --render -o the_world_is_yours_ascii.mp4 --cols 320 --crf 16
  ```

* **Сохранить один кадр в PNG для обоев или превью:**

  ```
  python ascii_video.py --frame 120 -o blimp_ascii.png
  ```

* **Применить тот же стиль к своему видео:**

  ```
  python ascii_video.py path/to/video.mp4 --cols 320
  ```

### ⌨️ Управление в окне

* `F` — развернуть на весь экран / свернуть

* `Пробел` — пауза / продолжить

* `Q` или `Esc` — выход

### ⚙️ Основные параметры

| Параметр | По умолчанию | Назначение | 
| ----- | ----- | ----- | 
| `input` | `VIDEO_URL` | Ссылка на оригинальный ролик или путь к любому локальному видео | 
| `--cols` | `320` | Ширина сетки в символах (детализация диодов и контуров дирижабля) | 
| `--bg` | `0.30` | Яркость подложки ячеек (`0.0` — глубокий чёрный фон, `1.0` — полная яркость) | 
| `--crf` | `16` | Качество H.264 при экспорте через `--render` (меньше = выше качество) | 
| `--once` | `False` | Проиграть сцену один раз без зацикливания | 

### 📄 Лицензия

Исходный код проекта распространяется под лицензией [MIT](LICENSE). Визуальная отсылка к сцене из фильма *Scarface* используется исключительно в некоммерческих художественных целях; все права на оригинальный киноматериал принадлежат его законным правообладателям.

---

## 🇬🇧 English

A generative colored ASCII video art piece inspired by the iconic twilight blimp scene scrolling **"THE WORLD IS YOURS"** (*Scarface*).

The script turns the footage into a live typographic mosaic: every character is selected **not just by brightness, but by its geometric shape**, tracing the glowing LED matrix, the dark airship silhouette, and the deep twilight sky gradient.

> 💡 *The blimp video URL is already pre-configured in `VIDEO_URL`, so you can launch the artwork in a single command right after installing the dependencies.*

### 🌃 How the Visuals Work

Unlike conventional brightness-only ASCII filters, this engine is built to preserve sharp highlights and subtle dark gradients in nocturnal scenes:

1. **LED & Edge Geometry (Shape-Matching):** Each `6×12` pixel block is matched via least-squares comparison against an atlas of printable ASCII glyphs (`32–126`), ensuring individual diodes in *"THE WORLD IS YOURS"* and fine gondola contours remain crisp.

2. **Neon Against Night (Dual-Color Cells):** Foreground (glyph) and muted background colors are computed separately per cell, keeping the warm red-amber glow of the LED sign vivid against the deep blue sky.

3. **Silhouette & Sky Grain:** Low-contrast regions like the dark blimp hull and night sky gradient use a gamma-corrected density ramp so shadows retain a rich typographic texture.

### ▶️ Quick Start

1. **Install dependencies:**

   ```
   pip install numpy opencv-python pillow
   ```

   *(Optional: `ffmpeg` in your `PATH` is required only if you want to render an `.mp4` with audio).*

2. **Run the video art:**

   ```
   python ascii_video.py
   ```

   On the first run, the script automatically downloads and caches the video (`~/.ascii_video_cache`), pre-computes all ASCII frames, and launches the player window. Subsequent runs start instantaneously.

### 🎛️ Viewing & Export Modes

* **Fullscreen playback (recommended):**

  ```
  python ascii_video.py --fullscreen
  ```

* **Play directly inside your terminal (24-bit TrueColor ANSI):**

  ```
  python ascii_video.py --terminal
  ```

* **Render a standalone `.mp4` with the original soundtrack:**

  ```
  python ascii_video.py --render -o the_world_is_yours_ascii.mp4 --cols 320 --crf 16
  ```

* **Export a single frame as PNG (great for wallpapers or thumbnails):**

  ```
  python ascii_video.py --frame 120 -o blimp_ascii.png
  ```

* **Run with your own video file or URL:**

  ```
  python ascii_video.py path/to/video.mp4 --cols 320
  ```

### ⌨️ Player Controls

* `F` — Toggle Fullscreen

* `Space` — Pause / Resume

* `Q` or `Esc` — Quit

### ⚙️ Key Options

| Option | Default | Description | 
| ----- | ----- | ----- | 
| `input` | `VIDEO_URL` | Default artwork URL or path to any local video file | 
| `--cols` | `320` | Character columns across the frame (controls LED & edge detail) | 
| `--bg` | `0.30` | Cell background brightness (`0.0` = pure black background, `1.0` = full) | 
| `--crf` | `16` | H.264 CRF quality when using `--render` (lower = higher quality) | 
| `--once` | `False` | Play once instead of looping seamlessly | 

### 📄 License

The source code in this repository is licensed under the [MIT License](LICENSE). The visual reference to *Scarface* is used solely for non-commercial artistic purposes; all rights to the original footage belong to their respective copyright holders.
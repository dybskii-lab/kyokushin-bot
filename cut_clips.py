# -*- coding: utf-8 -*-
"""
Нарезка мастер-класса на короткие отрезки по техникам.

Использование:
  1) Заполните TIMESTAMPS ниже (id техники -> [начало_сек, конец_сек]).
  2) Запустите: python cut_clips.py

На выходе в папке clips/ появятся файлы <id>.mp4.
ffmpeg берётся из imageio-ffmpeg (уже в _tools).
"""
import sys, os, subprocess, json
sys.path.insert(0, "_tools")
import imageio_ffmpeg

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
SRC = "masterclass.mp4"
OUT = "clips"
os.makedirs(OUT, exist_ok=True)

# id техники -> [начало_сек, конец_сек]. Определены по расшифровке речи
# (инструктор объявляет название техники). При необходимости подправьте границы.
TIMESTAMPS = {
    # Стойки (демонстрация в начале ролика)
    "fudo_dachi": [10, 25],
    "uchi_hachiji_dachi": [20, 32],
    "yoi_dachi": [54, 72],
    "zenkutsu_dachi": [79, 95],
    # Удары руками
    "morote_tsuki": [350, 386],
    "oi_tsuki": [386, 423],
    # Блоки
    "jodan_uke": [640, 694],
    "gedan_barai": [740, 776],
    # Удары ногами
    "hiza_ganmen_geri": [836, 851],
    "kin_geri": [851, 923],
    # Иппон-кумитэ
    "ippon_kumite_1": [929, 988],
    "ippon_kumite_2": [988, 1023],
    # Ката
    "taikyoku_ichi": [1207, 1250],
}


def cut(name, start, end):
    out = os.path.join(OUT, name + ".mp4")
    dur = end - start
    cmd = [
        FFMPEG, "-y",
        "-ss", str(start),
        "-i", SRC,
        "-t", str(dur),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "26",
        "-c:a", "aac", "-b:a", "96k",
        "-movflags", "+faststart",
        out,
    ]
    print(f"[{name}] {start}-{end}s -> {out}")
    subprocess.run(cmd, check=True, capture_output=True)


if __name__ == "__main__":
    if not TIMESTAMPS:
        print("TIMESTAMPS пуст. Заполните словарь таймкодами и запустите снова.")
        sys.exit(1)
    if not os.path.exists(SRC):
        print(f"Нет исходного файла {SRC}")
        sys.exit(1)
    for name, (s, e) in TIMESTAMPS.items():
        try:
            cut(name, s, e)
        except subprocess.CalledProcessError as ex:
            print(f"ОШИБКА при нарезке {name}: {ex.stderr.decode(errors='ignore')[:500]}")
    print("ГОТОВО. Файлы в папке clips/")

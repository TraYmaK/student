#!/usr/bin/env python3
"""Замеры времени шифрования для лабораторной работы № 7."""
import os
import statistics
import subprocess
import sys
import time

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
FILES = os.path.join(ROOT, "files")
KEYS = os.path.join(ROOT, "keys")
ENC = os.path.join(ROOT, "encrypted")
BIG = os.path.join(FILES, "big.bin")
BIG_SIZE = os.path.getsize(BIG)
REPS = 5


def read(name, strip=True):
    with open(os.path.join(KEYS, name), encoding="utf-8") as fh:
        data = fh.read()
    return data.strip() if strip else data


AES128 = read("aes128.key")
AES256 = read("aes256.key")
DES3 = read("des3.key")
DES = read("des.key")
IV16 = read("iv16.hex")
IV8 = read("iv8.hex")
LEGACY = ["-provider", "legacy", "-provider", "default"]


def measure(cmd):
    start = time.perf_counter()
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL)
    return time.perf_counter() - start


def bench_enc(name, cipher, key, iv, extra=()):
    enc_file = os.path.join(ENC, "bench." + name + ".enc")
    dec_file = os.path.join(ENC, "bench." + name + ".dec")
    enc_cmd = ["openssl", "enc", "-" + cipher, *extra, "-K", key, "-iv", iv,
               "-in", BIG, "-out", enc_file]
    dec_cmd = ["openssl", "enc", "-d", "-" + cipher, *extra, "-K", key,
               "-iv", iv, "-in", enc_file, "-out", dec_file]
    enc_times = [measure(enc_cmd) for _ in range(REPS)]
    dec_times = [measure(dec_cmd) for _ in range(REPS)]
    os.remove(enc_file)
    os.remove(dec_file)
    enc = statistics.mean(enc_times)
    dec = statistics.mean(dec_times)
    speed = BIG_SIZE / enc / 1024 / 1024
    return name, enc, dec, speed


def bench_rsa_cli():
    """Полное время вызова pkeyutl (включая запуск процесса)."""
    block = os.path.join(FILES, "block245.bin")
    enc_file = os.path.join(ENC, "bench.rsa.enc")
    enc_cmd = ["openssl", "pkeyutl", "-encrypt", "-in", block, "-pubin",
               "-inkey", os.path.join(KEYS, "rsa2048_public.pem"),
               "-pkeyopt", "rsa_padding_mode:pkcs1", "-out", enc_file]
    dec_cmd = ["openssl", "pkeyutl", "-decrypt", "-in", enc_file,
               "-inkey", os.path.join(KEYS, "rsa2048_private.pem"),
               "-pkeyopt", "rsa_padding_mode:pkcs1", "-out", os.devnull]
    enc_times = [measure(enc_cmd) for _ in range(100)]
    dec_times = [measure(dec_cmd) for _ in range(100)]
    return statistics.mean(enc_times), statistics.mean(dec_times)


def rsa_speed():
    """Время одной операции RSA по данным openssl speed (без запуска процесса)."""
    out = subprocess.run(["openssl", "speed", "-seconds", "2", "rsa2048"],
                         check=True, capture_output=True, text=True).stdout
    for line in out.splitlines():
        parts = line.split()
        if parts and parts[0] == "rsa" and len(parts) >= 8:
            values = [p for p in parts
                      if p.endswith("s") and p[:-1].replace(".", "").isdigit()]
            # sign verify encrypt decrypt
            return float(values[2][:-1]), float(values[3][:-1])
    raise RuntimeError("не удалось разобрать вывод openssl speed rsa2048")


def main():
    print("Файл для симметричных замеров: big.bin, %d байт (%.0f МиБ)"
          % (BIG_SIZE, BIG_SIZE / 1024 / 1024))
    print("Число повторов: %d, в таблице --- среднее время." % REPS)
    print()
    print("Алгоритм          Шифрование, с   Расшифрование, с   Скорость шифрования, МиБ/с")
    print("-----------------  --------------  -----------------  ------------------------")

    results = [
        bench_enc("aes128", "aes-128-cbc", AES128, IV16),
        bench_enc("aes256", "aes-256-cbc", AES256, IV16),
        bench_enc("chacha20", "chacha20", AES256, IV16),
        bench_enc("des3", "des-ede3-cbc", DES3, IV8),
        bench_enc("des", "des-cbc", DES, IV8, LEGACY),
    ]
    for name, enc, dec, speed in results:
        print("%-17s  %14.6f  %17.6f  %24.2f" % (name, enc, dec, speed))

    print()
    print("RSA-2048, PKCS#1 v1.5, блок 245 байт:")
    cli_enc, cli_dec = bench_rsa_cli()
    rsa_enc, rsa_dec = rsa_speed()
    print("  время вызова pkeyutl целиком (100 повторов):")
    print("    шифрование %.3f мс, расшифрование %.3f мс"
          % (cli_enc * 1000, cli_dec * 1000))
    print("  из них около 5 мс приходится на запуск процесса openssl,")
    print("  поэтому для расчётов используется openssl speed:")
    print("    шифрование %.6f с/операция (%.0f операций/с)"
          % (rsa_enc, 1 / rsa_enc))
    print("    расшифрование %.6f с/операция (%.0f операций/с)"
          % (rsa_dec, 1 / rsa_dec))
    blocks = BIG_SIZE / 245
    print("  блоков по 245 байт в файле 64 МиБ: %.0f" % blocks)
    print("  оценка времени RSA-шифрования всего файла: %.1f с"
          % (blocks * rsa_enc))
    print("  оценка времени RSA-расшифрования всего файла: %.1f с"
          % (blocks * rsa_dec))

    aes256 = [r for r in results if r[0] == "aes256"][0]
    print()
    print("AES-256-CBC, тот же файл 64 МиБ: шифрование %.6f с,"
          " расшифрование %.6f с" % (aes256[1], aes256[2]))
    print("Отношение времени RSA-расшифрования к AES-256-CBC (оценка): %.0f раз"
          % (blocks * rsa_dec / aes256[2]))
    print("Отношение времени RSA-шифрования к AES-256-CBC (оценка): %.0f раз"
          % (blocks * rsa_enc / aes256[1]))


if __name__ == "__main__":
    main()

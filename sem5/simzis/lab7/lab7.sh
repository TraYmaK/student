#!/usr/bin/env bash
# Лабораторная работа № 7
# Установка, использование и анализ специализированных средств
# криптографического пакета OpenSSL
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"
FILES="files"
KEYS="keys"
ENC="encrypted"
LOGS="logs"

rm -rf "$FILES" "$KEYS" "$ENC" "$LOGS"
mkdir -p "$FILES" "$KEYS" "$ENC" "$LOGS"

section() {
    printf '\n===== %s =====\n\n' "$1"
}

check() {
    if cmp -s "$1" "$2"; then
        echo "  проверка: содержимое совпадает (cmp: OK)"
    else
        echo "  проверка: СОДЕРЖИМОЕ НЕ СОВПАДАЕТ"
        return 1
    fi
}

# ---------------------------------------------------------------- исходные файлы
echo ">>> Подготовка исходных файлов"
cat > "$FILES/sample1.txt" <<'EOF'
Средства и методы защиты информации в интеллектуальных системах.
Лабораторная работа № 7: криптографический пакет OpenSSL.
Симметричное шифрование, асимметричное шифрование, хэширование,
сертификаты X.509 и оценка производительности алгоритмов.
EOF

cat > "$FILES/sample2.txt" <<'EOF'
host = 127.0.0.1
port = 8443
protocol = tls1.3
cipher = AES-256-GCM
certificate = server.crt
private_key = server.key
EOF

head -c 1048576 /dev/urandom > "$FILES/sample3.bin"   # 1 МиБ
head -c 67108864 /dev/urandom > "$FILES/big.bin"      # 64 МиБ
head -c 1048576 /dev/zero \
    | openssl enc -aes-256-ctr \
        -K 000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f \
        -iv 00000000000000000000000000000000 > "$FILES/sample3.bin"
head -c 245 /dev/urandom > "$FILES/block245.bin"      # максимум для RSA-2048 PKCS#1 v1.5
ls -l "$FILES" | tee "$LOGS/00_files.txt"

# ---------------------------------------------------------------- 1. установка
{
    section "1. Версия и параметры установки OpenSSL"
    echo '$ openssl version -a'
    openssl version -a
    echo
    echo '$ openssl help'
    openssl help 2>&1 || true
    echo
    echo '$ openssl list -cipher-algorithms | head -n 25'
    openssl list -cipher-algorithms | head -n 25
    echo
    echo '$ openssl list -digest-algorithms | head -n 20'
    openssl list -digest-algorithms | head -n 20
} > "$LOGS/01_intro.txt" 2>&1
tail -n 20 "$LOGS/01_intro.txt"

# ---------------------------------------------------------------- 2. скорость
echo ">>> Тестирование производительности (может занять около минуты)"
{
    section "2.1. Симметричные алгоритмы"
    echo '$ openssl speed -seconds 3 -evp aes-128-cbc'
    openssl speed -seconds 3 -evp aes-128-cbc
    echo
    echo '$ openssl speed -seconds 3 -evp aes-256-cbc'
    openssl speed -seconds 3 -evp aes-256-cbc
    echo
    echo '$ openssl speed -seconds 3 -evp chacha20-poly1305'
    openssl speed -seconds 3 -evp chacha20-poly1305

    section "2.2. Устаревшие алгоритмы (провайдер legacy)"
    echo '$ openssl speed -seconds 3 -provider legacy -provider default des-cbc'
    openssl speed -seconds 3 -provider legacy -provider default des-cbc
    echo
    echo '$ openssl speed -seconds 3 -provider legacy -provider default des-ede3'
    openssl speed -seconds 3 -provider legacy -provider default des-ede3

    section "2.3. Хэш-функции"
    echo '$ openssl speed -seconds 3 md5 sha1 sha256 sha512'
    openssl speed -seconds 3 md5 sha1 sha256 sha512

    section "2.4. Асимметричный алгоритм RSA-2048"
    echo '$ openssl speed -seconds 3 rsa2048'
    openssl speed -seconds 3 rsa2048
} > "$LOGS/02_speed.txt" 2>&1

# ---------------------------------------------------------------- 3. ключи
{
    section "3. Создание криптографических ключей"

    echo '$ openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 -out keys/rsa2048_private.pem'
    openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 \
        -out "$KEYS/rsa2048_private.pem"
    openssl pkey -in "$KEYS/rsa2048_private.pem" -pubout \
        -out "$KEYS/rsa2048_public.pem"
    echo '  создан открытый ключ keys/rsa2048_public.pem'

    echo '$ openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:4096 -out keys/rsa4096_private.pem'
    openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:4096 \
        -out "$KEYS/rsa4096_private.pem"
    openssl pkey -in "$KEYS/rsa4096_private.pem" -pubout \
        -out "$KEYS/rsa4096_public.pem"
    echo '  создан открытый ключ keys/rsa4096_public.pem'

    echo '$ openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -out keys/ec_private.pem'
    openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 \
        -out "$KEYS/ec_private.pem"
    openssl pkey -in "$KEYS/ec_private.pem" -pubout -out "$KEYS/ec_public.pem"

    echo '$ openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -out keys/ec_peer_private.pem'
    openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 \
        -out "$KEYS/ec_peer_private.pem"
    openssl pkey -in "$KEYS/ec_peer_private.pem" -pubout \
        -out "$KEYS/ec_peer_public.pem"

    echo '$ openssl rand -hex 32 > keys/aes256.key'
    openssl rand -hex 32 > "$KEYS/aes256.key"
    echo '$ openssl rand -hex 16 > keys/aes128.key'
    openssl rand -hex 16 > "$KEYS/aes128.key"
    echo '$ openssl rand -hex 24 > keys/des3.key'
    openssl rand -hex 24 > "$KEYS/des3.key"
    echo '$ openssl rand -hex 8  > keys/des.key'
    openssl rand -hex 8  > "$KEYS/des.key"
    echo '$ openssl rand -hex 16 > keys/iv16.hex'
    openssl rand -hex 16 > "$KEYS/iv16.hex"
    echo '$ openssl rand -hex 8  > keys/iv8.hex'
    openssl rand -hex 8  > "$KEYS/iv8.hex"

    echo
    echo '$ ls -l keys'
    ls -l "$KEYS"
    echo
    echo '$ openssl pkey -in keys/rsa2048_private.pem -text -noout | head -n 3'
    openssl pkey -in "$KEYS/rsa2048_private.pem" -text -noout | head -n 3
    echo
    echo '$ openssl pkey -in keys/ec_private.pem -text -noout'
    openssl pkey -in "$KEYS/ec_private.pem" -text -noout
} > "$LOGS/03_keys.txt" 2>&1
tail -n 20 "$LOGS/03_keys.txt"

# ---------------------------------------------------------------- 4. симметричное
AES128_KEY="$(cat "$KEYS/aes128.key")"
AES256_KEY="$(cat "$KEYS/aes256.key")"
DES3_KEY="$(cat "$KEYS/des3.key")"
DES_KEY="$(cat "$KEYS/des.key")"
IV16="$(cat "$KEYS/iv16.hex")"
IV8="$(cat "$KEYS/iv8.hex")"
LEGACY=(-provider legacy -provider default)

{
    section "4. Симметричное шифрование и расшифрование файлов"

    echo "--- 4.1. AES-128-CBC, файл sample1.txt ---"
    echo '$ openssl enc -aes-128-cbc -K $AES128_KEY -iv $IV16 -in files/sample1.txt -out encrypted/sample1.aes128.enc'
    openssl enc -aes-128-cbc -K "$AES128_KEY" -iv "$IV16" \
        -in "$FILES/sample1.txt" -out "$ENC/sample1.aes128.enc"
    echo '$ openssl enc -d -aes-128-cbc -K $AES128_KEY -iv $IV16 -in encrypted/sample1.aes128.enc -out encrypted/sample1.aes128.dec'
    openssl enc -d -aes-128-cbc -K "$AES128_KEY" -iv "$IV16" \
        -in "$ENC/sample1.aes128.enc" -out "$ENC/sample1.aes128.dec"
    check "$FILES/sample1.txt" "$ENC/sample1.aes128.dec"

    echo
    echo "--- 4.2. AES-256-CBC, файл sample2.txt ---"
    echo '$ openssl enc -aes-256-cbc -K $AES256_KEY -iv $IV16 -in files/sample2.txt -out encrypted/sample2.aes256.enc'
    openssl enc -aes-256-cbc -K "$AES256_KEY" -iv "$IV16" \
        -in "$FILES/sample2.txt" -out "$ENC/sample2.aes256.enc"
    echo '$ openssl enc -d -aes-256-cbc -K $AES256_KEY -iv $IV16 -in encrypted/sample2.aes256.enc -out encrypted/sample2.aes256.dec'
    openssl enc -d -aes-256-cbc -K "$AES256_KEY" -iv "$IV16" \
        -in "$ENC/sample2.aes256.enc" -out "$ENC/sample2.aes256.dec"
    check "$FILES/sample2.txt" "$ENC/sample2.aes256.dec"

    echo
    echo "--- 4.3. ChaCha20, файл sample1.txt ---"
    echo '$ openssl enc -chacha20 -K $AES256_KEY -iv $IV16 -in files/sample1.txt -out encrypted/sample1.chacha20.enc'
    openssl enc -chacha20 -K "$AES256_KEY" -iv "$IV16" \
        -in "$FILES/sample1.txt" -out "$ENC/sample1.chacha20.enc"
    echo '$ openssl enc -d -chacha20 -K $AES256_KEY -iv $IV16 -in encrypted/sample1.chacha20.enc -out encrypted/sample1.chacha20.dec'
    openssl enc -d -chacha20 -K "$AES256_KEY" -iv "$IV16" \
        -in "$ENC/sample1.chacha20.enc" -out "$ENC/sample1.chacha20.dec"
    check "$FILES/sample1.txt" "$ENC/sample1.chacha20.dec"

    echo
    echo "--- 4.4. 3DES (DES-EDE3-CBC), файл sample2.txt ---"
    echo '$ openssl enc -des-ede3-cbc -K $DES3_KEY -iv $IV8 -in files/sample2.txt -out encrypted/sample2.des3.enc'
    openssl enc -des-ede3-cbc -K "$DES3_KEY" -iv "$IV8" \
        -in "$FILES/sample2.txt" -out "$ENC/sample2.des3.enc"
    echo '$ openssl enc -d -des-ede3-cbc -K $DES3_KEY -iv $IV8 -in encrypted/sample2.des3.enc -out encrypted/sample2.des3.dec'
    openssl enc -d -des-ede3-cbc -K "$DES3_KEY" -iv "$IV8" \
        -in "$ENC/sample2.des3.enc" -out "$ENC/sample2.des3.dec"
    check "$FILES/sample2.txt" "$ENC/sample2.des3.dec"

    echo
    echo "--- 4.5. DES-CBC (провайдер legacy), файл sample1.txt ---"
    echo '$ openssl enc -des-cbc -provider legacy -provider default -K $DES_KEY -iv $IV8 -in files/sample1.txt -out encrypted/sample1.des.enc'
    openssl enc -des-cbc "${LEGACY[@]}" -K "$DES_KEY" -iv "$IV8" \
        -in "$FILES/sample1.txt" -out "$ENC/sample1.des.enc"
    echo '$ openssl enc -d -des-cbc -provider legacy -provider default -K $DES_KEY -iv $IV8 -in encrypted/sample1.des.enc -out encrypted/sample1.des.dec'
    openssl enc -d -des-cbc "${LEGACY[@]}" -K "$DES_KEY" -iv "$IV8" \
        -in "$ENC/sample1.des.enc" -out "$ENC/sample1.des.dec"
    check "$FILES/sample1.txt" "$ENC/sample1.des.dec"

    echo
    echo "--- 4.6. Размеры исходных и зашифрованных файлов ---"
    echo '$ ls -l files/sample1.txt files/sample2.txt encrypted/*.enc'
    ls -l "$FILES/sample1.txt" "$FILES/sample2.txt" "$ENC"/*.enc

    echo
    echo "--- 4.7. Шифрование большого файла (64 МиБ), AES-256-CBC ---"
    echo '$ openssl enc -aes-256-cbc -K $AES256_KEY -iv $IV16 -in files/big.bin -out encrypted/big.aes256.enc'
    openssl enc -aes-256-cbc -K "$AES256_KEY" -iv "$IV16" \
        -in "$FILES/big.bin" -out "$ENC/big.aes256.enc"
    echo '$ openssl enc -d -aes-256-cbc -K $AES256_KEY -iv $IV16 -in encrypted/big.aes256.enc -out encrypted/big.aes256.dec'
    openssl enc -d -aes-256-cbc -K "$AES256_KEY" -iv "$IV16" \
        -in "$ENC/big.aes256.enc" -out "$ENC/big.aes256.dec"
    check "$FILES/big.bin" "$ENC/big.aes256.dec"
} > "$LOGS/04_symmetric.txt" 2>&1
tail -n 15 "$LOGS/04_symmetric.txt"

# ---------------------------------------------------------------- 5. асимметричное
{
    section "5. Асимметричное шифрование"

    echo "--- 5.1. RSA-2048, режим PKCS#1 v1.5, файл block245.bin (245 байт) ---"
    echo '$ openssl pkeyutl -encrypt -in files/block245.bin -pubin -inkey keys/rsa2048_public.pem -pkeyopt rsa_padding_mode:pkcs1 -out encrypted/block245.rsa2048.enc'
    openssl pkeyutl -encrypt -in "$FILES/block245.bin" \
        -pubin -inkey "$KEYS/rsa2048_public.pem" \
        -pkeyopt rsa_padding_mode:pkcs1 \
        -out "$ENC/block245.rsa2048.enc"
    echo '$ openssl pkeyutl -decrypt -in encrypted/block245.rsa2048.enc -inkey keys/rsa2048_private.pem -pkeyopt rsa_padding_mode:pkcs1 -out encrypted/block245.rsa2048.dec'
    openssl pkeyutl -decrypt -in "$ENC/block245.rsa2048.enc" \
        -inkey "$KEYS/rsa2048_private.pem" \
        -pkeyopt rsa_padding_mode:pkcs1 \
        -out "$ENC/block245.rsa2048.dec"
    check "$FILES/block245.bin" "$ENC/block245.rsa2048.dec"

    echo
    echo "--- 5.2. RSA-2048, режим OAEP (SHA-256), файл sample2.txt (118 байт) ---"
    echo '$ openssl pkeyutl -encrypt -in files/sample2.txt -pubin -inkey keys/rsa2048_public.pem -pkeyopt rsa_padding_mode:oaep -pkeyopt rsa_oaep_md:sha256 -out encrypted/sample2.rsa2048oaep.enc'
    openssl pkeyutl -encrypt -in "$FILES/sample2.txt" \
        -pubin -inkey "$KEYS/rsa2048_public.pem" \
        -pkeyopt rsa_padding_mode:oaep -pkeyopt rsa_oaep_md:sha256 \
        -out "$ENC/sample2.rsa2048oaep.enc"
    echo '$ openssl pkeyutl -decrypt -in encrypted/sample2.rsa2048oaep.enc -inkey keys/rsa2048_private.pem -pkeyopt rsa_padding_mode:oaep -pkeyopt rsa_oaep_md:sha256 -out encrypted/sample2.rsa2048oaep.dec'
    openssl pkeyutl -decrypt -in "$ENC/sample2.rsa2048oaep.enc" \
        -inkey "$KEYS/rsa2048_private.pem" \
        -pkeyopt rsa_padding_mode:oaep -pkeyopt rsa_oaep_md:sha256 \
        -out "$ENC/sample2.rsa2048oaep.dec"
    check "$FILES/sample2.txt" "$ENC/sample2.rsa2048oaep.dec"

    echo
    echo "--- 5.3. RSA-4096, режим PKCS#1 v1.5, файл block245.bin ---"
    echo '$ openssl pkeyutl -encrypt -in files/block245.bin -pubin -inkey keys/rsa4096_public.pem -pkeyopt rsa_padding_mode:pkcs1 -out encrypted/block245.rsa4096.enc'
    openssl pkeyutl -encrypt -in "$FILES/block245.bin" \
        -pubin -inkey "$KEYS/rsa4096_public.pem" \
        -pkeyopt rsa_padding_mode:pkcs1 \
        -out "$ENC/block245.rsa4096.enc"
    echo '$ openssl pkeyutl -decrypt -in encrypted/block245.rsa4096.enc -inkey keys/rsa4096_private.pem -pkeyopt rsa_padding_mode:pkcs1 -out encrypted/block245.rsa4096.dec'
    openssl pkeyutl -decrypt -in "$ENC/block245.rsa4096.enc" \
        -inkey "$KEYS/rsa4096_private.pem" \
        -pkeyopt rsa_padding_mode:pkcs1 \
        -out "$ENC/block245.rsa4096.dec"
    check "$FILES/block245.bin" "$ENC/block245.rsa4096.dec"

    echo
    echo "--- 5.4. Гибридная схема: ECDH (P-256) + AES-256-CBC ---"
    echo "Сторона A (получатель) имеет ec_private.pem, сторона B (отправитель) --- ec_peer_private.pem"
    echo '$ openssl pkeyutl -derive -inkey keys/ec_private.pem -peerkey keys/ec_peer_public.pem -out keys/ecdh_secret_a.bin'
    openssl pkeyutl -derive -inkey "$KEYS/ec_private.pem" \
        -peerkey "$KEYS/ec_peer_public.pem" -out "$KEYS/ecdh_secret_a.bin"
    echo '$ openssl pkeyutl -derive -inkey keys/ec_peer_private.pem -peerkey keys/ec_public.pem -out keys/ecdh_secret_b.bin'
    openssl pkeyutl -derive -inkey "$KEYS/ec_peer_private.pem" \
        -peerkey "$KEYS/ec_public.pem" -out "$KEYS/ecdh_secret_b.bin"
    check "$KEYS/ecdh_secret_a.bin" "$KEYS/ecdh_secret_b.bin"
    echo '$ openssl dgst -sha256 -binary keys/ecdh_secret_a.bin > keys/ecdh_aes.key'
    openssl dgst -sha256 -binary "$KEYS/ecdh_secret_a.bin" > "$KEYS/ecdh_aes.key"
    ECDH_KEY="$(openssl dgst -sha256 -r "$KEYS/ecdh_secret_a.bin" | awk '{print $1}')"
    echo "  сеансовый ключ AES-256 (SHA-256 от общего секрета): $ECDH_KEY"
    echo '$ openssl enc -aes-256-cbc -K $ECDH_KEY -iv $IV16 -in files/sample2.txt -out encrypted/sample2.ecdh_aes.enc'
    openssl enc -aes-256-cbc -K "$ECDH_KEY" -iv "$IV16" \
        -in "$FILES/sample2.txt" -out "$ENC/sample2.ecdh_aes.enc"
    echo '$ openssl enc -d -aes-256-cbc -K $ECDH_KEY -iv $IV16 -in encrypted/sample2.ecdh_aes.enc -out encrypted/sample2.ecdh_aes.dec'
    openssl enc -d -aes-256-cbc -K "$ECDH_KEY" -iv "$IV16" \
        -in "$ENC/sample2.ecdh_aes.enc" -out "$ENC/sample2.ecdh_aes.dec"
    check "$FILES/sample2.txt" "$ENC/sample2.ecdh_aes.dec"

    echo
    echo "--- 5.5. Размеры блоков и зашифрованных файлов ---"
    echo '$ ls -l files/block245.bin files/sample2.txt encrypted/block245.*.enc encrypted/sample2.rsa2048oaep.enc'
    ls -l "$FILES/block245.bin" "$FILES/sample2.txt" \
        "$ENC/block245.rsa2048.enc" "$ENC/block245.rsa4096.enc" \
        "$ENC/sample2.rsa2048oaep.enc"

    echo
    echo "--- 5.6. Попытка зашифровать файл, превышающий допустимый размер ---"
    echo '$ openssl pkeyutl -encrypt -in files/sample3.bin -pubin -inkey keys/rsa2048_public.pem -pkeyopt rsa_padding_mode:pkcs1 -out /dev/null'
    openssl pkeyutl -encrypt -in "$FILES/sample3.bin" \
        -pubin -inkey "$KEYS/rsa2048_public.pem" \
        -pkeyopt rsa_padding_mode:pkcs1 -out /dev/null 2>&1 || true
} > "$LOGS/05_asymmetric.txt" 2>&1
tail -n 15 "$LOGS/05_asymmetric.txt"

# ---------------------------------------------------------------- 6. хэширование
{
    section "6. Хэширование файлов"

    for f in sample1.txt sample2.txt sample3.bin; do
        for alg in md5 sha1 sha256 sha512; do
            echo "\$ openssl dgst -$alg files/$f"
            openssl dgst -"$alg" "$FILES/$f"
        done
        echo
    done

    section "6.4. Сравнение хэш-значений при повторном вычислении"
    echo '$ openssl dgst -sha256 files/sample1.txt (первый раз)'
    openssl dgst -sha256 "$FILES/sample1.txt"
    echo '$ openssl dgst -sha256 files/sample1.txt (повторно)'
    openssl dgst -sha256 "$FILES/sample1.txt"
    echo
    echo '$ cp files/sample1.txt /tmp/sample1_modified.txt; echo "лишняя строка" >> /tmp/sample1_modified.txt'
    cp "$FILES/sample1.txt" /tmp/sample1_modified.txt
    echo "лишняя строка" >> /tmp/sample1_modified.txt
    echo '$ openssl dgst -sha256 /tmp/sample1_modified.txt'
    openssl dgst -sha256 /tmp/sample1_modified.txt
    rm -f /tmp/sample1_modified.txt

    section "6.5. HMAC-SHA256 для файла sample1.txt"
    echo '$ openssl dgst -sha256 -hmac "secret-key" files/sample1.txt'
    openssl dgst -sha256 -hmac "secret-key" "$FILES/sample1.txt"
} > "$LOGS/06_hash.txt" 2>&1
cat "$LOGS/06_hash.txt"

# ---------------------------------------------------------------- 7. сертификат
{
    section "7. Самоподписанный сертификат X.509"

    echo '$ openssl req -x509 -newkey rsa:2048 -nodes -keyout keys/server_key.pem -out keys/server_cert.pem -days 365 -subj "/C=BY/ST=Minsk/L=Minsk/O=BSUIR/OU=IIT/CN=student.local" -addext "subjectAltName=DNS:student.local,IP:127.0.0.1" -addext "keyUsage=digitalSignature,keyEncipherment" -addext "extendedKeyUsage=serverAuth" -addext "basicConstraints=CA:FALSE"'
    openssl req -x509 -newkey rsa:2048 -nodes \
        -keyout "$KEYS/server_key.pem" -out "$KEYS/server_cert.pem" \
        -days 365 \
        -subj "/C=BY/ST=Minsk/L=Minsk/O=BSUIR/OU=IIT/CN=student.local" \
        -addext "subjectAltName=DNS:student.local,IP:127.0.0.1" \
        -addext "keyUsage=digitalSignature,keyEncipherment" \
        -addext "extendedKeyUsage=serverAuth" \
        -addext "basicConstraints=CA:FALSE" 2>/dev/null

    echo
    echo '$ openssl x509 -in keys/server_cert.pem -text -noout'
    openssl x509 -in "$KEYS/server_cert.pem" -text -noout

    echo
    echo '$ openssl x509 -in keys/server_cert.pem -noout -subject -issuer -dates -serial'
    openssl x509 -in "$KEYS/server_cert.pem" -noout \
        -subject -issuer -dates -serial
    echo
    echo '$ openssl x509 -in keys/server_cert.pem -noout -fingerprint -sha256'
    openssl x509 -in "$KEYS/server_cert.pem" -noout -fingerprint -sha256
    echo
    echo '$ openssl x509 -in keys/server_cert.pem -noout -pubkey | openssl dgst -sha256'
    openssl x509 -in "$KEYS/server_cert.pem" -noout -pubkey | openssl dgst -sha256
    echo '$ openssl pkey -in keys/server_key.pem -pubout | openssl dgst -sha256'
    openssl pkey -in "$KEYS/server_key.pem" -pubout | openssl dgst -sha256
    echo '  (одинаковые хэши подтверждают, что сертификат соответствует ключу)'

    echo
    echo '$ openssl verify -CAfile keys/server_cert.pem keys/server_cert.pem'
    openssl verify -CAfile "$KEYS/server_cert.pem" "$KEYS/server_cert.pem"
} > "$LOGS/07_cert.txt" 2>&1
tail -n 14 "$LOGS/07_cert.txt"

# ---------------------------------------------------------------- 8. замеры
echo ">>> Измерение времени шифрования и расшифрования"
{
    section "8. Замеры времени (Python, 5 повторов, среднее)"
    python3 "$ROOT/bench.py" "$ROOT"
} > "$LOGS/08_bench.txt" 2>&1
cat "$LOGS/08_bench.txt"

# ---------------------------------------------------------------- 9. сводка
{
    section "9. Контрольные суммы результатов"
    for f in "$FILES"/* "$ENC"/*; do
        printf '%-45s ' "$(basename "$f")"
        openssl dgst -sha256 "$f" | awk '{print $2}'
    done
} > "$LOGS/09_checksums.txt" 2>&1

echo
echo "Готово. Результаты:"
ls -l "$LOGS"

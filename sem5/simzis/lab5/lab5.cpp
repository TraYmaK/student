// Лабораторная работа №5.
// Асимметричное шифрование и электронная цифровая подпись (RSA).
//
// Программа реализует:
//   * генерацию пары ключей RSA (простые числа p и q длиной не менее 1024 бит);
//   * шифрование и расшифрование файлов произвольной длины;
//   * формирование и проверку цифровой подписи RSA-SHA256;
//   * автоматическое тестирование на 10 наборах данных.
//
// Все входные и выходные данные передаются через файлы:
//   открытый ключ, секретный ключ, исходное сообщение,
//   зашифрованное сообщение, файл подписи.
//
// Для возведения в степень по модулю используется метод последовательного
// возведения в квадрат и умножения (square-and-multiply).

#include <boost/multiprecision/cpp_int.hpp>

#include <algorithm>
#include <array>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <map>
#include <random>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

using boost::multiprecision::cpp_int;
using Bytes = std::vector<unsigned char>;

namespace {

// ---------------------------------------------------------------------------
// Служебные функции
// ---------------------------------------------------------------------------

std::string trim(const std::string& text) {
    const std::string spaces = " \t\r\n";
    const size_t first = text.find_first_not_of(spaces);
    if (first == std::string::npos) {
        return "";
    }
    const size_t last = text.find_last_not_of(spaces);
    return text.substr(first, last - first + 1);
}

Bytes readFileBytes(const std::string& path) {
    std::ifstream input(path, std::ios::binary);
    if (!input) {
        throw std::runtime_error("не удалось открыть файл: " + path);
    }
    Bytes data((std::istreambuf_iterator<char>(input)),
               std::istreambuf_iterator<char>());
    return data;
}

void writeFileBytes(const std::string& path, const Bytes& data) {
    std::ofstream output(path, std::ios::binary | std::ios::trunc);
    if (!output) {
        throw std::runtime_error("не удалось создать файл: " + path);
    }
    if (!data.empty()) {
        output.write(reinterpret_cast<const char*>(data.data()),
                     static_cast<std::streamsize>(data.size()));
    }
    if (!output) {
        throw std::runtime_error("ошибка записи файла: " + path);
    }
}

std::string toHex(const cpp_int& value) {
    if (value == 0) {
        return "0";
    }
    std::stringstream stream;
    stream << std::hex << value;
    return stream.str();
}

cpp_int fromHex(const std::string& text) {
    if (text.empty()) {
        throw std::runtime_error("пустое шестнадцатеричное значение");
    }
    return cpp_int("0x" + text);
}

size_t bitLength(const cpp_int& value) {
    if (value == 0) {
        return 0;
    }
    return static_cast<size_t>(boost::multiprecision::msb(value)) + 1;
}

// ---------------------------------------------------------------------------
// Генератор случайных чисел
// ---------------------------------------------------------------------------

std::mt19937_64& randomEngine() {
    static std::mt19937_64 engine([] {
        std::random_device device;
        std::seed_seq seed{device(), device(), device(), device(),
                           static_cast<unsigned>(
                               std::chrono::high_resolution_clock::now()
                                   .time_since_epoch()
                                   .count())};
        return std::mt19937_64(seed);
    }());
    return engine;
}

cpp_int randomBits(size_t bits) {
    if (bits == 0) {
        return 0;
    }
    std::uniform_int_distribution<int> digit(0, 15);
    std::uniform_int_distribution<int> firstDigit(8, 15);  // старший бит = 1

    std::string hex;
    hex.reserve((bits + 3) / 4);
    hex.push_back("0123456789abcdef"[firstDigit(randomEngine())]);
    while (hex.size() * 4 < bits) {
        hex.push_back("0123456789abcdef"[digit(randomEngine())]);
    }
    cpp_int value = fromHex(hex);
    value >>= static_cast<unsigned>(hex.size() * 4 - bits);
    return value;
}

cpp_int randomBelow(const cpp_int& limit) {
    const size_t bits = bitLength(limit);
    while (true) {
        cpp_int candidate = randomBits(bits);
        if (candidate < limit) {
            return candidate;
        }
    }
}

// ---------------------------------------------------------------------------
// Модульная арифметика
// ---------------------------------------------------------------------------

// Возведение в степень по модулю методом последовательного возведения
// в квадрат и умножения.
cpp_int modPow(cpp_int base, cpp_int exponent, const cpp_int& modulus) {
    if (modulus <= 0) {
        throw std::runtime_error("модуль должен быть положительным");
    }
    cpp_int result = 1;
    base %= modulus;
    if (base < 0) {
        base += modulus;
    }

    while (exponent > 0) {
        if ((exponent & 1) != 0) {
            result = (result * base) % modulus;
        }
        base = (base * base) % modulus;
        exponent >>= 1;
    }
    return result;
}

cpp_int gcd(cpp_int a, cpp_int b) {
    while (b != 0) {
        cpp_int remainder = a % b;
        a = b;
        b = remainder;
    }
    return a;
}

cpp_int modInverse(const cpp_int& value, const cpp_int& modulus) {
    cpp_int oldR = value % modulus;
    cpp_int r = modulus;
    cpp_int oldS = 1;
    cpp_int s = 0;

    while (r != 0) {
        const cpp_int quotient = oldR / r;
        cpp_int next = oldR - quotient * r;
        oldR = r;
        r = next;
        next = oldS - quotient * s;
        oldS = s;
        s = next;
    }

    if (oldR != 1) {
        throw std::runtime_error("обратный элемент не существует");
    }
    oldS %= modulus;
    if (oldS < 0) {
        oldS += modulus;
    }
    return oldS;
}

// ---------------------------------------------------------------------------
// Проверка простоты (деление на малые числа + тест Миллера—Рабина)
// ---------------------------------------------------------------------------

const std::vector<uint32_t>& smallPrimes() {
    static const std::vector<uint32_t> primes = [] {
        std::vector<uint32_t> result;
        for (uint32_t candidate = 2; candidate <= 5000; ++candidate) {
            bool prime = true;
            for (uint32_t divisor = 2; divisor * divisor <= candidate;
                 ++divisor) {
                if (candidate % divisor == 0) {
                    prime = false;
                    break;
                }
            }
            if (prime) {
                result.push_back(candidate);
            }
        }
        return result;
    }();
    return primes;
}

bool isProbablePrime(const cpp_int& number, int rounds) {
    if (number < 2) {
        return false;
    }
    for (uint32_t prime : smallPrimes()) {
        if (number == prime) {
            return true;
        }
        if (number % prime == 0) {
            return false;
        }
    }

    // Представление number - 1 = 2^s * d, где d нечётно.
    cpp_int d = number - 1;
    int s = 0;
    while ((d & 1) == 0) {
        d >>= 1;
        ++s;
    }

    for (int round = 0; round < rounds; ++round) {
        const cpp_int base = randomBelow(number - 3) + 2;
        cpp_int value = modPow(base, d, number);
        if (value == 1 || value == number - 1) {
            continue;
        }
        bool witness = true;
        for (int step = 1; step < s; ++step) {
            value = (value * value) % number;
            if (value == number - 1) {
                witness = false;
                break;
            }
        }
        if (witness) {
            return false;
        }
    }
    return true;
}

cpp_int generatePrime(size_t bits) {
    while (true) {
        cpp_int candidate = randomBits(bits);
        candidate |= 1;  // нечётное число
        if (isProbablePrime(candidate, 20)) {
            return candidate;
        }
    }
}

// ---------------------------------------------------------------------------
// SHA-256 (используется для цифровой подписи)
// ---------------------------------------------------------------------------

class Sha256 {
public:
    static std::string hexDigest(const Bytes& data) {
        const std::array<uint32_t, 8> digest = compute(data);
        std::stringstream stream;
        stream << std::hex << std::setfill('0');
        for (uint32_t word : digest) {
            stream << std::setw(8) << word;
        }
        return stream.str();
    }

private:
    static uint32_t rotateRight(uint32_t value, int shift) {
        return (value >> shift) | (value << (32 - shift));
    }

    static std::array<uint32_t, 8> compute(const Bytes& data) {
        static const std::array<uint32_t, 64> k = {
            0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5,
            0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
            0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3,
            0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
            0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc,
            0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
            0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7,
            0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
            0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13,
            0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
            0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3,
            0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
            0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5,
            0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
            0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208,
            0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
        };

        std::array<uint32_t, 8> h = {
            0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a,
            0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19,
        };

        Bytes message = data;
        const uint64_t bitLengthValue =
            static_cast<uint64_t>(data.size()) * 8;
        message.push_back(0x80);
        while (message.size() % 64 != 56) {
            message.push_back(0x00);
        }
        for (int shift = 56; shift >= 0; shift -= 8) {
            message.push_back(
                static_cast<unsigned char>((bitLengthValue >> shift) & 0xff));
        }

        for (size_t offset = 0; offset < message.size(); offset += 64) {
            std::array<uint32_t, 64> w{};
            for (size_t i = 0; i < 16; ++i) {
                w[i] = (static_cast<uint32_t>(message[offset + i * 4]) << 24) |
                       (static_cast<uint32_t>(message[offset + i * 4 + 1]) << 16) |
                       (static_cast<uint32_t>(message[offset + i * 4 + 2]) << 8) |
                       static_cast<uint32_t>(message[offset + i * 4 + 3]);
            }
            for (size_t i = 16; i < 64; ++i) {
                const uint32_t s0 = rotateRight(w[i - 15], 7) ^
                                    rotateRight(w[i - 15], 18) ^
                                    (w[i - 15] >> 3);
                const uint32_t s1 = rotateRight(w[i - 2], 17) ^
                                    rotateRight(w[i - 2], 19) ^
                                    (w[i - 2] >> 10);
                w[i] = w[i - 16] + s0 + w[i - 7] + s1;
            }

            uint32_t a = h[0];
            uint32_t b = h[1];
            uint32_t c = h[2];
            uint32_t d = h[3];
            uint32_t e = h[4];
            uint32_t f = h[5];
            uint32_t g = h[6];
            uint32_t hh = h[7];

            for (size_t i = 0; i < 64; ++i) {
                const uint32_t s1 = rotateRight(e, 6) ^ rotateRight(e, 11) ^
                                    rotateRight(e, 25);
                const uint32_t choice = (e & f) ^ ((~e) & g);
                const uint32_t temp1 = hh + s1 + choice + k[i] + w[i];
                const uint32_t s0 = rotateRight(a, 2) ^ rotateRight(a, 13) ^
                                    rotateRight(a, 22);
                const uint32_t majority = (a & b) ^ (a & c) ^ (b & c);
                const uint32_t temp2 = s0 + majority;

                hh = g;
                g = f;
                f = e;
                e = d + temp1;
                d = c;
                c = b;
                b = a;
                a = temp1 + temp2;
            }

            h[0] += a;
            h[1] += b;
            h[2] += c;
            h[3] += d;
            h[4] += e;
            h[5] += f;
            h[6] += g;
            h[7] += hh;
        }

        return h;
    }
};

// ---------------------------------------------------------------------------
// Ключи RSA и файловый формат
// ---------------------------------------------------------------------------

struct PublicKey {
    cpp_int n;
    cpp_int e;
};

struct PrivateKey {
    cpp_int n;
    cpp_int d;
    cpp_int p;
    cpp_int q;
};

const cpp_int kPublicExponent = 65537;

PublicKey generateKeys(size_t primeBits, const std::string& publicPath,
                       const std::string& privatePath, bool verbose) {
    const auto start = std::chrono::steady_clock::now();

    if (verbose) {
        std::cout << "Генерация простого числа p (" << primeBits
                  << " бит)..." << std::flush;
    }
    cpp_int p = generatePrime(primeBits);
    if (verbose) {
        std::cout << " готово\n";
        std::cout << "Генерация простого числа q (" << primeBits
                  << " бит)..." << std::flush;
    }

    cpp_int q;
    do {
        q = generatePrime(primeBits);
    } while (q == p);

    if (verbose) {
        std::cout << " готово\n";
    }

    cpp_int phi = (p - 1) * (q - 1);
    while (gcd(kPublicExponent, phi) != 1) {
        // Повторная генерация выполняется крайне редко: e = 65537 простое,
        // поэтому достаточно, чтобы p - 1 и q - 1 не делились на 65537.
        p = generatePrime(primeBits);
        q = generatePrime(primeBits);
        phi = (p - 1) * (q - 1);
    }

    const cpp_int d = modInverse(kPublicExponent, phi);
    const cpp_int actualN = p * q;

    {
        std::ofstream out(publicPath, std::ios::trunc);
        if (!out) {
            throw std::runtime_error("не удалось создать файл открытого ключа: " +
                                     publicPath);
        }
        out << "# RSA public key\n";
        out << "# p, q: " << primeBits << " bits each\n";
        out << "n=" << toHex(actualN) << "\n";
        out << "e=" << toHex(kPublicExponent) << "\n";
    }
    {
        std::ofstream out(privatePath, std::ios::trunc);
        if (!out) {
            throw std::runtime_error("не удалось создать файл секретного ключа: " +
                                     privatePath);
        }
        out << "# RSA private key\n";
        out << "# p, q: " << primeBits << " bits each\n";
        out << "n=" << toHex(actualN) << "\n";
        out << "d=" << toHex(d) << "\n";
        out << "p=" << toHex(p) << "\n";
        out << "q=" << toHex(q) << "\n";
    }

    const auto finish = std::chrono::steady_clock::now();
    if (verbose) {
        std::cout << "Длина n: " << bitLength(actualN) << " бит\n";
        std::cout << "Длина d: " << bitLength(d) << " бит\n";
        std::cout << "Открытая экспонента e = " << kPublicExponent << "\n";
        const std::string modulusHex = toHex(actualN);
        std::cout << "SHA-256(n) = "
                  << Sha256::hexDigest(Bytes(modulusHex.begin(),
                                             modulusHex.end()))
                  << "\n";
        std::cout << "Время генерации: "
                  << std::chrono::duration_cast<std::chrono::milliseconds>(
                         finish - start)
                         .count()
                  << " мс\n";
    }

    return PublicKey{actualN, kPublicExponent};
}

std::map<std::string, std::string> readKeyFile(const std::string& path) {
    std::ifstream input(path);
    if (!input) {
        throw std::runtime_error("не удалось открыть ключевой файл: " + path);
    }

    std::map<std::string, std::string> values;
    std::string line;
    while (std::getline(input, line)) {
        line = trim(line);
        if (line.empty() || line[0] == '#') {
            continue;
        }
        const size_t separator = line.find('=');
        if (separator == std::string::npos) {
            continue;
        }
        values[trim(line.substr(0, separator))] =
            trim(line.substr(separator + 1));
    }
    return values;
}

PublicKey loadPublicKey(const std::string& path) {
    const auto values = readKeyFile(path);
    if (values.count("n") == 0 || values.count("e") == 0) {
        throw std::runtime_error("в файле нет открытого ключа RSA: " + path);
    }
    PublicKey key{fromHex(values.at("n")), fromHex(values.at("e"))};
    if (key.n <= 0 || key.e <= 0) {
        throw std::runtime_error("некорректный открытый ключ: " + path);
    }
    return key;
}

PrivateKey loadPrivateKey(const std::string& path) {
    const auto values = readKeyFile(path);
    if (values.count("n") == 0 || values.count("d") == 0) {
        throw std::runtime_error("в файле нет секретного ключа RSA: " + path);
    }
    PrivateKey key{fromHex(values.at("n")), fromHex(values.at("d")), 0, 0};
    if (values.count("p") != 0 && values.count("q") != 0) {
        key.p = fromHex(values.at("p"));
        key.q = fromHex(values.at("q"));
    }
    if (key.n <= 0 || key.d <= 0) {
        throw std::runtime_error("некорректный секретный ключ: " + path);
    }
    return key;
}

// ---------------------------------------------------------------------------
// Блочное шифрование файла
// ---------------------------------------------------------------------------

// Максимальный размер блока в байтах: значение блока должно быть меньше n.
size_t blockSizeFor(const cpp_int& modulus) {
    return (bitLength(modulus) - 1) / 8;
}

cpp_int bytesToInt(const Bytes& data) {
    cpp_int value = 0;
    for (unsigned char byte : data) {
        value <<= 8;
        value += byte;
    }
    return value;
}

Bytes intToBytes(const cpp_int& value, size_t size) {
    Bytes data(size, 0);
    cpp_int current = value;
    for (size_t index = size; index > 0; --index) {
        data[index - 1] = static_cast<unsigned char>(
            (current & 0xff).convert_to<unsigned int>());
        current >>= 8;
    }
    return data;
}

void encryptFile(const std::string& publicPath, const std::string& inputPath,
                 const std::string& outputPath, bool verbose) {
    const PublicKey key = loadPublicKey(publicPath);
    const Bytes message = readFileBytes(inputPath);
    const size_t blockSize = blockSizeFor(key.n);
    if (blockSize == 0) {
        throw std::runtime_error("слишком малый модуль ключа");
    }

    const size_t blockCount =
        (message.size() + blockSize - 1) / blockSize;
    std::vector<cpp_int> encrypted;
    encrypted.reserve(blockCount);

    for (size_t index = 0; index < blockCount; ++index) {
        const size_t begin = index * blockSize;
        const size_t end = std::min(begin + blockSize, message.size());
        const Bytes block(message.begin() + static_cast<long>(begin),
                          message.begin() + static_cast<long>(end));
        const cpp_int value = bytesToInt(block);
        if (value >= key.n) {
            throw std::runtime_error("блок сообщения не меньше модуля n");
        }
        encrypted.push_back(modPow(value, key.e, key.n));
    }

    std::ofstream output(outputPath, std::ios::trunc);
    if (!output) {
        throw std::runtime_error("не удалось создать файл: " + outputPath);
    }
    output << "# RSA ciphertext\n";
    output << "# length=" << message.size() << "\n";
    output << "# block=" << blockSize << "\n";
    output << "# blocks=" << blockCount << "\n";
    for (const cpp_int& block : encrypted) {
        output << toHex(block) << "\n";
    }

    if (verbose) {
        std::cout << "Открытый ключ: " << publicPath << "\n";
        std::cout << "Исходное сообщение: " << inputPath << " ("
                  << message.size() << " байт)\n";
        std::cout << "Размер блока: " << blockSize << " байт\n";
        std::cout << "Блоков зашифровано: " << blockCount << "\n";
        std::cout << "Зашифрованное сообщение: " << outputPath << "\n";
    }
}

void decryptFile(const std::string& privatePath, const std::string& inputPath,
                 const std::string& outputPath, bool verbose) {
    const PrivateKey key = loadPrivateKey(privatePath);

    std::ifstream input(inputPath);
    if (!input) {
        throw std::runtime_error("не удалось открыть файл: " + inputPath);
    }

    size_t messageLength = 0;
    size_t blockSize = 0;
    size_t expectedBlocks = 0;
    std::vector<cpp_int> encrypted;
    std::string line;
    while (std::getline(input, line)) {
        line = trim(line);
        if (line.empty()) {
            continue;
        }
        if (line[0] == '#') {
            const size_t separator = line.find('=');
            if (separator == std::string::npos) {
                continue;
            }
            const std::string name = trim(line.substr(1, separator - 1));
            const std::string value = trim(line.substr(separator + 1));
            if (name == "length") {
                messageLength = static_cast<size_t>(std::stoull(value));
            } else if (name == "block") {
                blockSize = static_cast<size_t>(std::stoull(value));
            } else if (name == "blocks") {
                expectedBlocks = static_cast<size_t>(std::stoull(value));
            }
            continue;
        }
        encrypted.push_back(fromHex(line));
    }

    if (blockSize == 0) {
        throw std::runtime_error("некорректный заголовок шифртекста");
    }
    if (encrypted.size() != expectedBlocks) {
        throw std::runtime_error("число блоков не совпадает с заголовком");
    }

    Bytes message;
    message.reserve(messageLength);
    for (size_t index = 0; index < encrypted.size(); ++index) {
        const cpp_int block = modPow(encrypted[index], key.d, key.n);
        Bytes bytes = intToBytes(block, blockSize);
        const size_t begin =
            std::min(index * blockSize, messageLength);
        const size_t end = std::min(begin + blockSize, messageLength);
        if (begin < end) {
            message.insert(message.end(),
                           bytes.begin() + static_cast<long>(blockSize - (end - begin)),
                           bytes.end());
        }
    }

    if (message.size() != messageLength) {
        throw std::runtime_error("длина расшифрованного сообщения не совпадает");
    }

    writeFileBytes(outputPath, message);

    if (verbose) {
        std::cout << "Секретный ключ: " << privatePath << "\n";
        std::cout << "Блоков расшифровано: " << encrypted.size() << "\n";
        std::cout << "Расшифрованное сообщение: " << outputPath << " ("
                  << message.size() << " байт)\n";
    }
}

// ---------------------------------------------------------------------------
// Цифровая подпись RSA-SHA256
// ---------------------------------------------------------------------------

cpp_int messageHash(const Bytes& message) {
    return fromHex(Sha256::hexDigest(message));
}

void signFile(const std::string& privatePath, const std::string& messagePath,
              const std::string& signaturePath, bool verbose) {
    const PrivateKey key = loadPrivateKey(privatePath);
    const Bytes message = readFileBytes(messagePath);
    const cpp_int hash = messageHash(message);
    if (hash >= key.n) {
        throw std::runtime_error("хеш не меньше модуля n");
    }
    const cpp_int signature = modPow(hash, key.d, key.n);

    std::ofstream output(signaturePath, std::ios::trunc);
    if (!output) {
        throw std::runtime_error("не удалось создать файл подписи: " +
                                 signaturePath);
    }
    output << "# RSA-SHA256 signature\n";
    output << "s=" << toHex(signature) << "\n";

    if (verbose) {
        std::cout << "Сообщение: " << messagePath << " ("
                  << message.size() << " байт)\n";
        std::cout << "SHA-256: " << Sha256::hexDigest(message) << "\n";
        std::cout << "Подпись записана в файл: " << signaturePath << "\n";
    }
}

bool verifyFile(const std::string& publicPath, const std::string& messagePath,
                const std::string& signaturePath, bool verbose) {
    const PublicKey key = loadPublicKey(publicPath);
    const Bytes message = readFileBytes(messagePath);

    const auto values = readKeyFile(signaturePath);
    if (values.count("s") == 0) {
        throw std::runtime_error("в файле нет подписи: " + signaturePath);
    }
    const cpp_int signature = fromHex(values.at("s"));
    if (signature >= key.n) {
        return false;
    }

    const cpp_int recovered = modPow(signature, key.e, key.n);
    const cpp_int expected = messageHash(message);
    const bool valid = (recovered == expected);

    if (verbose) {
        std::cout << "Сообщение: " << messagePath << " ("
                  << message.size() << " байт)\n";
        std::cout << "SHA-256 сообщения:      " << Sha256::hexDigest(message)
                  << "\n";
        std::cout << "SHA-256 из подписи:     " << toHex(recovered) << "\n";
        std::cout << "Результат проверки: "
                  << (valid ? "подпись верна" : "подпись неверна") << "\n";
    }
    return valid;
}

// ---------------------------------------------------------------------------
// Автоматическое тестирование
// ---------------------------------------------------------------------------

size_t utf8Length(const std::string& text) {
    size_t count = 0;
    for (unsigned char character : text) {
        if ((character & 0xC0) != 0x80) {
            ++count;
        }
    }
    return count;
}

std::string padLeft(const std::string& text, size_t width) {
    const size_t length = utf8Length(text);
    return length >= width ? text : std::string(width - length, ' ') + text;
}

std::string padRight(const std::string& text, size_t width) {
    const size_t length = utf8Length(text);
    return length >= width ? text : text + std::string(width - length, ' ');
}

Bytes makePattern(size_t size) {
    Bytes data(size);
    for (size_t index = 0; index < size; ++index) {
        data[index] = static_cast<unsigned char>(index & 0xff);
    }
    return data;
}

Bytes makeRandomBytes(size_t size) {
    Bytes data(size);
    std::uniform_int_distribution<int> byte(0, 255);
    for (unsigned char& value : data) {
        value = static_cast<unsigned char>(byte(randomEngine()));
    }
    return data;
}

int runTests(size_t primeBits) {
    std::cout << "Лабораторная работа №5. RSA: шифрование и ЭЦП\n";
    std::cout << "Режим: автоматическое тестирование (10 наборов данных)\n\n";

    const std::string publicPath = ".lab5_test_public.key";
    const std::string privatePath = ".lab5_test_private.key";
    std::cout << "Генерация ключей RSA (p и q по " << primeBits
              << " бит)...\n";
    generateKeys(primeBits, publicPath, privatePath, true);

    const std::vector<std::pair<std::string, Bytes>> datasets = {
        {"пустое сообщение", {}},
        {"1 байт 'R'", {'R'}},
        {"ASCII Hello, RSA!", Bytes{'H', 'e', 'l', 'l', 'o', ',', ' ',
                                    'R', 'S', 'A', '!'}},
        {"текст на русском (UTF-8)", Bytes{
            0xD0, 0x90, 0xD1, 0x81, 0xD0, 0xB8, 0xD0, 0xBC, 0xD0, 0xBC,
            0xD0, 0xB5, 0xD1, 0x82, 0xD1, 0x80, 0xD0, 0xB8, 0xD1, 0x8F,
            0x20, 0xD0, 0xB8, 0x20, 0xD0, 0xAD, 0xD0, 0xA6, 0xD0, 0x9F}},
        {"31 байт", makePattern(31)},
        {"32 байта", makePattern(32)},
        {"255 байт (один блок)", makePattern(255)},
        {"256 байт (два блока)", makePattern(256)},
        {"1000 случайных байт", makeRandomBytes(1000)},
        {"10000 случайных байт", makeRandomBytes(10000)},
    };

    std::cout << "\n";
    std::cout << padRight("№", 3) << padRight("Набор данных", 26)
              << padLeft("Байт", 6) << padLeft("Блоков", 7)
              << padLeft("Шифр,байт", 10) << padLeft("Шифр", 6)
              << padLeft("Подпись", 8) << padLeft("Подмена", 8)
              << padLeft("Время,мс", 9) << "\n";

    size_t passed = 0;
    for (size_t index = 0; index < datasets.size(); ++index) {
        const std::string messagePath = ".lab5_test_message.bin";
        const std::string encryptedPath = ".lab5_test_encrypted.txt";
        const std::string decryptedPath = ".lab5_test_decrypted.bin";
        const std::string tamperedPath = ".lab5_test_tampered.bin";
        const std::string signaturePath = ".lab5_test_signature.txt";

        const Bytes& message = datasets[index].second;
        writeFileBytes(messagePath, message);

        const auto start = std::chrono::steady_clock::now();
        encryptFile(publicPath, messagePath, encryptedPath, false);
        decryptFile(privatePath, encryptedPath, decryptedPath, false);
        signFile(privatePath, messagePath, signaturePath, false);

        const bool decryptedEquals =
            (readFileBytes(decryptedPath) == message);
        const bool signatureValid =
            verifyFile(publicPath, messagePath, signaturePath, false);

        Bytes tampered = message;
        if (tampered.empty()) {
            tampered.push_back('X');
        } else {
            tampered.back() ^= 0x01;
        }
        writeFileBytes(tamperedPath, tampered);
        const bool tamperRejected =
            !verifyFile(publicPath, tamperedPath, signaturePath, false);

        const auto finish = std::chrono::steady_clock::now();
        const auto elapsed =
            std::chrono::duration_cast<std::chrono::milliseconds>(finish -
                                                                  start)
                .count();

        size_t blockCount = 0;
        {
            std::ifstream encrypted(encryptedPath);
            std::string line;
            while (std::getline(encrypted, line)) {
                if (!line.empty() && line[0] == '#') {
                    const size_t separator = line.find('=');
                    if (separator != std::string::npos &&
                        trim(line.substr(1, separator - 1)) == "blocks") {
                        blockCount = static_cast<size_t>(
                            std::stoull(trim(line.substr(separator + 1))));
                    }
                }
            }
        }
        const auto encryptedSize =
            static_cast<size_t>(std::ifstream(encryptedPath, std::ios::ate)
                                    .tellg());

        const bool ok = decryptedEquals && signatureValid && tamperRejected;
        if (ok) {
            ++passed;
        }

        std::cout << padRight(std::to_string(index + 1), 3)
                  << padRight(datasets[index].first, 26)
                  << padLeft(std::to_string(message.size()), 6)
                  << padLeft(std::to_string(blockCount), 7)
                  << padLeft(std::to_string(encryptedSize), 10)
                  << padLeft(decryptedEquals ? "OK" : "ОШИБКА", 6)
                  << padLeft(signatureValid ? "OK" : "ОШИБКА", 8)
                  << padLeft(tamperRejected ? "OK" : "ОШИБКА", 8)
                  << padLeft(std::to_string(elapsed), 9) << "\n";
    }

    for (const std::string& path :
         {publicPath, privatePath, std::string(".lab5_test_message.bin"),
          std::string(".lab5_test_encrypted.txt"),
          std::string(".lab5_test_decrypted.bin"),
          std::string(".lab5_test_tampered.bin"),
          std::string(".lab5_test_signature.txt")}) {
        std::remove(path.c_str());
    }

    std::cout << "\nИтог: пройдено " << passed << " из " << datasets.size()
              << " наборов данных.\n";
    return passed == datasets.size() ? 0 : 1;
}

void printUsage() {
    std::cout
        << "Использование:\n"
        << "  lab5 keygen <бит> <открытый ключ> <секретный ключ>\n"
        << "  lab5 encrypt <открытый ключ> <сообщение> <шифртекст>\n"
        << "  lab5 decrypt <секретный ключ> <шифртекст> <сообщение>\n"
        << "  lab5 sign <секретный ключ> <сообщение> <подпись>\n"
        << "  lab5 verify <открытый ключ> <сообщение> <подпись>\n"
        << "  lab5 hash <файл>\n"
        << "  lab5 test [бит]\n";
}

}  // namespace

int main(int argc, char* argv[]) {
    try {
        if (argc < 2) {
            printUsage();
            return 1;
        }

        const std::string command = argv[1];

        if (command == "keygen") {
            if (argc != 5) {
                printUsage();
                return 1;
            }
            const size_t bits = static_cast<size_t>(std::stoul(argv[2]));
            if (bits < 1024) {
                std::cerr << "Ошибка: по заданию длина p и q должна быть "
                             "не менее 1024 бит.\n";
                return 1;
            }
            std::cout << "Лабораторная работа №5. Генерация ключей RSA\n";
            generateKeys(bits, argv[3], argv[4], true);
            std::cout << "Открытый ключ: " << argv[3] << "\n";
            std::cout << "Секретный ключ: " << argv[4] << "\n";
            return 0;
        }

        if (command == "encrypt") {
            if (argc != 5) {
                printUsage();
                return 1;
            }
            std::cout << "Лабораторная работа №5. Шифрование RSA\n";
            encryptFile(argv[2], argv[3], argv[4], true);
            return 0;
        }

        if (command == "decrypt") {
            if (argc != 5) {
                printUsage();
                return 1;
            }
            std::cout << "Лабораторная работа №5. Расшифрование RSA\n";
            decryptFile(argv[2], argv[3], argv[4], true);
            return 0;
        }

        if (command == "sign") {
            if (argc != 5) {
                printUsage();
                return 1;
            }
            std::cout << "Лабораторная работа №5. Формирование ЭЦП\n";
            signFile(argv[2], argv[3], argv[4], true);
            return 0;
        }

        if (command == "verify") {
            if (argc != 5) {
                printUsage();
                return 1;
            }
            std::cout << "Лабораторная работа №5. Проверка ЭЦП\n";
            const bool valid = verifyFile(argv[2], argv[3], argv[4], true);
            return valid ? 0 : 2;
        }

        if (command == "hash") {
            if (argc != 3) {
                printUsage();
                return 1;
            }
            std::cout << Sha256::hexDigest(readFileBytes(argv[2])) << "\n";
            return 0;
        }

        if (command == "test") {
            const size_t bits =
                (argc >= 3) ? static_cast<size_t>(std::stoul(argv[2])) : 1024;
            if (bits < 1024) {
                std::cerr << "Ошибка: длина p и q должна быть не менее "
                             "1024 бит.\n";
                return 1;
            }
            return runTests(bits);
        }

        printUsage();
        return 1;
    } catch (const std::exception& error) {
        std::cerr << "Ошибка: " << error.what() << "\n";
        return 1;
    }
}

#include <cstdint>
#include <exception>
#include <iostream>
#include <limits>
#include <string>
#include <vector>

using namespace std;

namespace {

constexpr uint64_t kPrime = 9679;
constexpr uint64_t kMinimumSecret = 1;
constexpr uint64_t kMaximumSecret = kPrime - 2;

uint64_t modularPower(uint64_t base, uint64_t exponent, uint64_t modulus) {
    uint64_t result = 1;
    base %= modulus;

    while (exponent > 0) {
        if (exponent % 2 == 1) {
            result = (result * base) % modulus;
        }
        base = (base * base) % modulus;
        exponent /= 2;
    }

    return result;
}

bool isPrime(uint64_t value) {
    if (value < 2) {
        return false;
    }
    for (uint64_t divisor = 2; divisor * divisor <= value; ++divisor) {
        if (value % divisor == 0) {
            return value == divisor;
        }
    }
    return true;
}

bool isPrimitiveRoot(uint64_t candidate, uint64_t prime) {
    vector<bool> visited(static_cast<size_t>(prime), false);
    uint64_t value = 1;

    for (uint64_t power = 0; power < prime - 1; ++power) {
        if (visited[static_cast<size_t>(value)]) {
            return false;
        }
        visited[static_cast<size_t>(value)] = true;
        value = (value * candidate) % prime;
    }

    return value == 1;
}

uint64_t findPrimitiveRoot(uint64_t prime) {
    for (uint64_t candidate = 2; candidate < prime; ++candidate) {
        if (isPrimitiveRoot(candidate, prime)) {
            return candidate;
        }
    }
    return 0;
}

uint64_t readSecret(const string& participant) {
    while (true) {
        cout << "Введите секретный показатель " << participant << " ("
             << kMinimumSecret << ".." << kMaximumSecret << "): ";

        string line;
        if (!getline(cin, line)) {
            cout << "\nВвод прерван.\n";
            return 0;
        }

        try {
            size_t parsed = 0;
            const unsigned long long value = stoull(line, &parsed, 10);
            if (!line.empty() &&
                parsed == line.size() &&
                value >= kMinimumSecret &&
                value <= kMaximumSecret) {
                return static_cast<uint64_t>(value);
            }
        } catch (const exception&) {
        }

        cout << "Введите целое число из указанного диапазона.\n";
    }
}

}

int main() {
    cout << "Лабораторная работа №4. Открытое распространение ключей\n";
    cout << "Вариант 26. Протокол Диффи–Хеллмана.\n\n";

    if (!isPrime(kPrime)) {
        cout << "Ошибка: заданное число P не является простым.\n";
        return 1;
    }

    const uint64_t generator = findPrimitiveRoot(kPrime);
    if (generator == 0) {
        cout << "Ошибка: первообразный элемент не найден.\n";
        return 1;
    }

    cout << "Открытые параметры протокола:\n";
    cout << "  P = " << kPrime << "\n";
    cout << "  g = " << generator
         << " (первообразный элемент по модулю P)\n\n";

    const uint64_t aliceSecret = readSecret("Алисы");
    if (aliceSecret == 0) {
        return 1;
    }
    const uint64_t bobSecret = readSecret("Боба");
    if (bobSecret == 0) {
        return 1;
    }

    const uint64_t alicePublic =
        modularPower(generator, aliceSecret, kPrime);
    const uint64_t bobPublic =
        modularPower(generator, bobSecret, kPrime);
    const uint64_t aliceShared =
        modularPower(bobPublic, aliceSecret, kPrime);
    const uint64_t bobShared =
        modularPower(alicePublic, bobSecret, kPrime);

    cout << "\nШаги протокола:\n";
    cout << "  Алиса передаёт A = g^a mod P = "
         << alicePublic << "\n";
    cout << "  Боб передаёт B = g^b mod P = "
         << bobPublic << "\n";
    cout << "  Алиса вычисляет K_A = B^a mod P = "
         << aliceShared << "\n";
    cout << "  Боб вычисляет K_B = A^b mod P = "
         << bobShared << "\n";

    if (aliceShared == bobShared) {
        cout << "\nОбщий секрет успешно совпал: " << aliceShared << "\n";
        return 0;
    }

    cout << "\nОшибка: общие секреты не совпали.\n";
    return 1;
}

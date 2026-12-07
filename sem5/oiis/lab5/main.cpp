#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <numeric>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

using namespace std;

struct Image {
    int width = 0;
    int height = 0;
    int maxValue = 255;
    int channels = 0;
    vector<unsigned char> pixels;
};

enum class AnaglyphMethod {
    True,
    Gray,
    Color,
    HalfColor,
    Optimized
};

struct Options {
    string leftPath;
    string rightPath;
    string outputPrefix;
    int maxDisparity = 64;
    int windowSize = 7;
    int alignShift = -1;          // -1 means automatic alignment
    bool automaticAlignment = true;
    bool leftRightCheck = true;
    string truthPath;
    double truthScale = 0.25;
    vector<pair<int, int>> points;
};

struct DisparityStats {
    size_t validCount = 0;
    int minValue = 0;
    int maxValue = 0;
    double mean = 0.0;
    double median = 0.0;
    double p5 = 0.0;
    double p95 = 0.0;
    double validPercent = 0.0;
};

struct ErrorStats {
    bool available = false;
    size_t compared = 0;
    double mae = 0.0;
    double rmse = 0.0;
    double within1 = 0.0;
    double within2 = 0.0;
};

namespace {

// ---------------------------------------------------------------------------
// PGM/PPM input and output
// ---------------------------------------------------------------------------

string readToken(istream& input, const string& fieldName) {
    string token;
    char character = '\0';

    while (input.get(character)) {
        if (isspace(static_cast<unsigned char>(character))) {
            continue;
        }
        if (character == '#') {
            input.ignore(numeric_limits<streamsize>::max(), '\n');
            continue;
        }
        token.push_back(character);
        break;
    }

    if (token.empty()) {
        throw runtime_error("Missing " + fieldName + " in image header.");
    }

    while (input.get(character)) {
        if (isspace(static_cast<unsigned char>(character))) {
            input.unget();
            break;
        }
        token.push_back(character);
    }

    return token;
}

int parsePositiveInt(const string& value, const string& fieldName) {
    size_t processed = 0;
    long long parsed = 0;
    try {
        parsed = stoll(value, &processed);
    } catch (const exception&) {
        throw runtime_error("Invalid " + fieldName + ": " + value);
    }
    if (processed != value.size() || parsed <= 0 ||
        parsed > numeric_limits<int>::max()) {
        throw runtime_error("Invalid " + fieldName + ": " + value);
    }
    return static_cast<int>(parsed);
}

void consumeHeaderSeparator(istream& input) {
    char separator = '\0';
    if (!input.get(separator) ||
        !isspace(static_cast<unsigned char>(separator))) {
        throw runtime_error("Image data must follow the header separator.");
    }
    if (separator == '\r' && input.peek() == '\n') {
        input.get();
    }
}

Image readImage(const string& filePath) {
    ifstream input(filePath, ios::binary);
    if (!input) {
        throw runtime_error("Cannot open input file: " + filePath);
    }

    const string magic = readToken(input, "image format");
    int channels = 0;
    if (magic == "P5") {
        channels = 1;
    } else if (magic == "P6") {
        channels = 3;
    } else {
        throw runtime_error(
            "Unsupported format. Use binary PGM (P5) or PPM (P6).");
    }

    const int width =
        parsePositiveInt(readToken(input, "image width"), "image width");
    const int height =
        parsePositiveInt(readToken(input, "image height"), "image height");
    const int maxValue = parsePositiveInt(
        readToken(input, "maximum color value"), "maximum color value");

    if (maxValue > 255) {
        throw runtime_error(
            "Only images with a maximum color value from 1 to 255 are supported.");
    }

    consumeHeaderSeparator(input);

    const size_t w = static_cast<size_t>(width);
    const size_t h = static_cast<size_t>(height);
    const size_t c = static_cast<size_t>(channels);
    if (w > numeric_limits<size_t>::max() / h ||
        w * h > numeric_limits<size_t>::max() / c) {
        throw runtime_error("Image dimensions are too large.");
    }

    Image image{width, height, maxValue, channels,
                vector<unsigned char>(w * h * c)};
    input.read(reinterpret_cast<char*>(image.pixels.data()),
               static_cast<streamsize>(image.pixels.size()));
    if (input.gcount() != static_cast<streamsize>(image.pixels.size())) {
        throw runtime_error("Input file contains fewer pixels than expected.");
    }
    return image;
}

void writeImage(const Image& image, const string& filePath) {
    ofstream output(filePath, ios::binary);
    if (!output) {
        throw runtime_error("Cannot open output file: " + filePath);
    }

    output << (image.channels == 1 ? "P5" : "P6") << '\n'
           << image.width << ' ' << image.height << '\n'
           << image.maxValue << '\n';
    output.write(reinterpret_cast<const char*>(image.pixels.data()),
                 static_cast<streamsize>(image.pixels.size()));
    if (!output) {
        throw runtime_error("Failed to write output file: " + filePath);
    }
}

// ---------------------------------------------------------------------------
// Minimal PNG writer (stored deflate blocks, no external libraries)
// ---------------------------------------------------------------------------

void appendBigEndian(vector<unsigned char>& bytes, uint32_t value) {
    bytes.push_back(static_cast<unsigned char>((value >> 24) & 0xff));
    bytes.push_back(static_cast<unsigned char>((value >> 16) & 0xff));
    bytes.push_back(static_cast<unsigned char>((value >> 8) & 0xff));
    bytes.push_back(static_cast<unsigned char>(value & 0xff));
}

uint32_t crc32(const vector<unsigned char>& bytes) {
    uint32_t crc = 0xffffffff;
    for (unsigned char byte : bytes) {
        crc ^= byte;
        for (int bit = 0; bit < 8; ++bit) {
            crc = (crc >> 1) ^ (0xedb88320 & -(crc & 1));
        }
    }
    return ~crc;
}

uint32_t adler32(const vector<unsigned char>& bytes) {
    constexpr uint32_t modulo = 65521;
    uint32_t sumA = 1;
    uint32_t sumB = 0;
    for (unsigned char byte : bytes) {
        sumA = (sumA + byte) % modulo;
        sumB = (sumB + sumA) % modulo;
    }
    return (sumB << 16) | sumA;
}

void writePngChunk(ofstream& output, const string& type,
                   const vector<unsigned char>& data) {
    vector<unsigned char> crcInput(type.begin(), type.end());
    crcInput.insert(crcInput.end(), data.begin(), data.end());

    vector<unsigned char> length;
    appendBigEndian(length, static_cast<uint32_t>(data.size()));
    output.write(reinterpret_cast<const char*>(length.data()),
                 static_cast<streamsize>(length.size()));
    output.write(type.data(), static_cast<streamsize>(type.size()));
    output.write(reinterpret_cast<const char*>(data.data()),
                 static_cast<streamsize>(data.size()));

    vector<unsigned char> crc;
    appendBigEndian(crc, crc32(crcInput));
    output.write(reinterpret_cast<const char*>(crc.data()),
                 static_cast<streamsize>(crc.size()));
}

vector<unsigned char> createPngImageData(const Image& image) {
    const size_t rowSize = static_cast<size_t>(image.width) * image.channels;
    vector<unsigned char> rawData;
    rawData.reserve((rowSize + 1) * static_cast<size_t>(image.height));

    for (int y = 0; y < image.height; ++y) {
        rawData.push_back(0);
        const size_t rowStart = static_cast<size_t>(y) * rowSize;
        rawData.insert(rawData.end(), image.pixels.begin() + rowStart,
                       image.pixels.begin() + rowStart + rowSize);
    }

    vector<unsigned char> compressedData{0x78, 0x01};
    size_t position = 0;
    while (position < rawData.size()) {
        const size_t blockSize =
            min<size_t>(65535, rawData.size() - position);
        const bool isLastBlock = position + blockSize == rawData.size();
        compressedData.push_back(isLastBlock ? 0x01 : 0x00);

        const uint16_t length = static_cast<uint16_t>(blockSize);
        compressedData.push_back(static_cast<unsigned char>(length & 0xff));
        compressedData.push_back(
            static_cast<unsigned char>((length >> 8) & 0xff));
        const uint16_t invertedLength = static_cast<uint16_t>(~length);
        compressedData.push_back(
            static_cast<unsigned char>(invertedLength & 0xff));
        compressedData.push_back(
            static_cast<unsigned char>((invertedLength >> 8) & 0xff));

        compressedData.insert(compressedData.end(),
                              rawData.begin() + position,
                              rawData.begin() + position + blockSize);
        position += blockSize;
    }

    vector<unsigned char> checksum;
    appendBigEndian(checksum, adler32(rawData));
    compressedData.insert(compressedData.end(), checksum.begin(),
                          checksum.end());
    return compressedData;
}

void writePng(const Image& image, const string& filePath) {
    ofstream output(filePath, ios::binary);
    if (!output) {
        throw runtime_error("Cannot open PNG output file: " + filePath);
    }

    const unsigned char signature[] = {0x89, 0x50, 0x4e, 0x47,
                                       0x0d, 0x0a, 0x1a, 0x0a};
    output.write(reinterpret_cast<const char*>(signature),
                 static_cast<streamsize>(sizeof(signature)));

    vector<unsigned char> header;
    appendBigEndian(header, static_cast<uint32_t>(image.width));
    appendBigEndian(header, static_cast<uint32_t>(image.height));
    header.push_back(8);
    header.push_back(image.channels == 1 ? 0 : 2);
    header.push_back(0);
    header.push_back(0);
    header.push_back(0);
    writePngChunk(output, "IHDR", header);
    writePngChunk(output, "IDAT", createPngImageData(image));
    writePngChunk(output, "IEND", {});

    if (!output) {
        throw runtime_error("Failed to write PNG file: " + filePath);
    }
}

// ---------------------------------------------------------------------------
// Image helpers
// ---------------------------------------------------------------------------

unsigned char clampToByte(int value) {
    return static_cast<unsigned char>(clamp(value, 0, 255));
}

unsigned char clampToByte(double value) {
    return clampToByte(static_cast<int>(lround(value)));
}

int scaledValue(unsigned char value, int maxValue) {
    if (maxValue == 255) {
        return value;
    }
    return static_cast<int>(
        lround(static_cast<double>(value) * 255.0 / maxValue));
}

Image toRgb(const Image& source) {
    Image result;
    result.width = source.width;
    result.height = source.height;
    result.maxValue = 255;
    result.channels = 3;
    const size_t pixelCount =
        static_cast<size_t>(source.width) * static_cast<size_t>(source.height);
    result.pixels.resize(pixelCount * 3);

    for (size_t pixel = 0; pixel < pixelCount; ++pixel) {
        if (source.channels == 1) {
            const unsigned char gray =
                static_cast<unsigned char>(scaledValue(
                    source.pixels[pixel], source.maxValue));
            result.pixels[pixel * 3] = gray;
            result.pixels[pixel * 3 + 1] = gray;
            result.pixels[pixel * 3 + 2] = gray;
        } else {
            result.pixels[pixel * 3] = static_cast<unsigned char>(
                scaledValue(source.pixels[pixel * 3], source.maxValue));
            result.pixels[pixel * 3 + 1] = static_cast<unsigned char>(
                scaledValue(source.pixels[pixel * 3 + 1], source.maxValue));
            result.pixels[pixel * 3 + 2] = static_cast<unsigned char>(
                scaledValue(source.pixels[pixel * 3 + 2], source.maxValue));
        }
    }
    return result;
}

vector<unsigned char> toGray(const Image& rgb) {
    const size_t pixelCount =
        static_cast<size_t>(rgb.width) * static_cast<size_t>(rgb.height);
    vector<unsigned char> gray(pixelCount);
    for (size_t pixel = 0; pixel < pixelCount; ++pixel) {
        const double red = rgb.pixels[pixel * 3];
        const double green = rgb.pixels[pixel * 3 + 1];
        const double blue = rgb.pixels[pixel * 3 + 2];
        gray[pixel] = clampToByte(
            0.299 * red + 0.587 * green + 0.114 * blue);
    }
    return gray;
}

double luminance(int red, int green, int blue) {
    return 0.299 * red + 0.587 * green + 0.114 * blue;
}

// ---------------------------------------------------------------------------
// Anaglyph construction
// ---------------------------------------------------------------------------

Image makeAnaglyph(const Image& left, const Image& right,
                   AnaglyphMethod method) {
    const size_t pixelCount =
        static_cast<size_t>(left.width) * static_cast<size_t>(left.height);
    Image result;
    result.width = left.width;
    result.height = left.height;
    result.maxValue = 255;
    result.channels = 3;
    result.pixels.resize(pixelCount * 3);

    for (size_t pixel = 0; pixel < pixelCount; ++pixel) {
        const int lr = left.pixels[pixel * 3];
        const int lg = left.pixels[pixel * 3 + 1];
        const int lb = left.pixels[pixel * 3 + 2];
        const int rr = right.pixels[pixel * 3];
        const int rg = right.pixels[pixel * 3 + 1];
        const int rb = right.pixels[pixel * 3 + 2];

        const double leftGray = luminance(lr, lg, lb);
        const double rightGray = luminance(rr, rg, rb);

        double red = 0.0;
        double green = 0.0;
        double blue = 0.0;

        switch (method) {
            case AnaglyphMethod::True:
                red = leftGray;
                green = 0.0;
                blue = rightGray;
                break;
            case AnaglyphMethod::Gray:
                red = leftGray;
                green = rightGray;
                blue = rightGray;
                break;
            case AnaglyphMethod::Color:
                red = lr;
                green = rg;
                blue = rb;
                break;
            case AnaglyphMethod::HalfColor:
                red = leftGray;
                green = rg;
                blue = rb;
                break;
            case AnaglyphMethod::Optimized:
                red = 0.7 * lg + 0.3 * lb;
                red = 255.0 * pow(red / 255.0, 1.0 / 1.5);
                green = rg;
                blue = rb;
                break;
        }

        result.pixels[pixel * 3] = clampToByte(red);
        result.pixels[pixel * 3 + 1] = clampToByte(green);
        result.pixels[pixel * 3 + 2] = clampToByte(blue);
    }
    return result;
}

string methodName(AnaglyphMethod method) {
    switch (method) {
        case AnaglyphMethod::True:
            return "true";
        case AnaglyphMethod::Gray:
            return "gray";
        case AnaglyphMethod::Color:
            return "color";
        case AnaglyphMethod::HalfColor:
            return "half";
        case AnaglyphMethod::Optimized:
            return "optimized";
    }
    return "unknown";
}

// ---------------------------------------------------------------------------
// Stereo pair layout: side-by-side, cross-eye and row interlace
// ---------------------------------------------------------------------------

Image makeSideBySide(const Image& first, const Image& second, int gap) {
    Image result;
    result.width = first.width + gap + second.width;
    result.height = first.height;
    result.maxValue = 255;
    result.channels = 3;
    result.pixels.assign(
        static_cast<size_t>(result.width) * result.height * 3, 255);

    for (int y = 0; y < result.height; ++y) {
        for (int x = 0; x < first.width; ++x) {
            const size_t source = (static_cast<size_t>(y) * first.width + x) * 3;
            const size_t target =
                (static_cast<size_t>(y) * result.width + x) * 3;
            for (int c = 0; c < 3; ++c) {
                result.pixels[target + c] = first.pixels[source + c];
            }
        }
        for (int x = 0; x < second.width; ++x) {
            const size_t source =
                (static_cast<size_t>(y) * second.width + x) * 3;
            const size_t target = (static_cast<size_t>(y) * result.width +
                                   first.width + gap + x) * 3;
            for (int c = 0; c < 3; ++c) {
                result.pixels[target + c] = second.pixels[source + c];
            }
        }
    }
    return result;
}

Image makeInterlaced(const Image& left, const Image& right) {
    Image result = left;
    for (int y = 1; y < result.height; y += 2) {
        const size_t rowStart = static_cast<size_t>(y) * result.width * 3;
        for (size_t i = 0; i < static_cast<size_t>(result.width) * 3; ++i) {
            result.pixels[rowStart + i] = right.pixels[rowStart + i];
        }
    }
    return result;
}

// Align the pair so that the object at disparity `shift` is placed at the
// screen plane. The common field of view is left[shift..w-1] and
// right[0..w-shift-1], therefore shift columns are cropped in total.
void alignPair(const Image& left, const Image& right, int shift,
               Image& alignedLeft, Image& alignedRight) {
    shift = clamp(shift, 0, left.width - 2);
    const int width = left.width - shift;

    alignedLeft.width = width;
    alignedRight.width = width;
    alignedLeft.height = left.height;
    alignedRight.height = right.height;
    alignedLeft.maxValue = alignedRight.maxValue = 255;
    alignedLeft.channels = alignedRight.channels = 3;
    alignedLeft.pixels.assign(static_cast<size_t>(width) * left.height * 3, 0);
    alignedRight.pixels.assign(static_cast<size_t>(width) * right.height * 3,
                               0);

    for (int y = 0; y < left.height; ++y) {
        for (int x = 0; x < width; ++x) {
            const int leftX = x + shift;
            const int rightX = x;
            const size_t target = (static_cast<size_t>(y) * width + x) * 3;
            const size_t leftSource =
                (static_cast<size_t>(y) * left.width + leftX) * 3;
            const size_t rightSource =
                (static_cast<size_t>(y) * right.width + rightX) * 3;
            for (int c = 0; c < 3; ++c) {
                alignedLeft.pixels[target + c] = left.pixels[leftSource + c];
                alignedRight.pixels[target + c] =
                    right.pixels[rightSource + c];
            }
        }
    }
}

// ---------------------------------------------------------------------------
// Block matching (SAD) and disparity post-processing
// ---------------------------------------------------------------------------

struct PaddedGray {
    int width = 0;
    int height = 0;
    int padLeft = 0;
    int padTop = 0;
    vector<unsigned char> pixels;
};

PaddedGray padGray(const vector<unsigned char>& gray, int width, int height,
                   int padLeft, int padRight, int padTop, int padBottom) {
    PaddedGray result;
    result.width = width + padLeft + padRight;
    result.height = height + padTop + padBottom;
    result.padLeft = padLeft;
    result.padTop = padTop;
    result.pixels.resize(static_cast<size_t>(result.width) * result.height);

    for (int y = 0; y < result.height; ++y) {
        const int sourceY = clamp(y - padTop, 0, height - 1);
        for (int x = 0; x < result.width; ++x) {
            const int sourceX = clamp(x - padLeft, 0, width - 1);
            result.pixels[static_cast<size_t>(y) * result.width + x] =
                gray[static_cast<size_t>(sourceY) * width + sourceX];
        }
    }
    return result;
}

// step = -1: search the other image to the left (left-to-right disparity)
// step = +1: search the other image to the right (right-to-left disparity)
vector<int> computeDisparity(const PaddedGray& base, const PaddedGray& other,
                             int width, int height, int windowSize,
                             int maxDisparity, int step) {
    const int half = windowSize / 2;
    vector<int> disparity(static_cast<size_t>(width) * height, -1);

    for (int y = 0; y < height; ++y) {
        const int baseRow = y + base.padTop;
        const int otherRow = y + other.padTop;
        for (int x = 0; x < width; ++x) {
            const int baseX = x + base.padLeft;
            const int otherStartX = x + other.padLeft;

            int bestCost = numeric_limits<int>::max();
            int bestDisparity = 0;

            for (int d = 0; d <= maxDisparity; ++d) {
                const int otherX = otherStartX + step * d;
                int cost = 0;

                for (int dy = -half; dy <= half && cost < bestCost; ++dy) {
                    const unsigned char* baseRowPtr =
                        base.pixels.data() +
                        static_cast<size_t>(baseRow + dy) * base.width + baseX;
                    const unsigned char* otherRowPtr =
                        other.pixels.data() +
                        static_cast<size_t>(otherRow + dy) * other.width +
                        otherX;
                    for (int dx = -half; dx <= half; ++dx) {
                        cost += abs(static_cast<int>(baseRowPtr[dx]) -
                                    static_cast<int>(otherRowPtr[dx]));
                    }
                }

                if (cost < bestCost) {
                    bestCost = cost;
                    bestDisparity = d;
                }
            }

            disparity[static_cast<size_t>(y) * width + x] = bestDisparity;
        }
    }
    return disparity;
}

vector<int> medianFilterDisparity(const vector<int>& disparity, int width,
                                  int height, int radius) {
    vector<int> result = disparity;
    vector<int> window;
    window.reserve(static_cast<size_t>(2 * radius + 1) *
                   static_cast<size_t>(2 * radius + 1));

    for (int y = 0; y < height; ++y) {
        for (int x = 0; x < width; ++x) {
            const size_t center = static_cast<size_t>(y) * width + x;
            if (disparity[center] < 0) {
                continue;
            }

            window.clear();
            for (int dy = -radius; dy <= radius; ++dy) {
                const int yy = y + dy;
                if (yy < 0 || yy >= height) {
                    continue;
                }
                for (int dx = -radius; dx <= radius; ++dx) {
                    const int xx = x + dx;
                    if (xx < 0 || xx >= width) {
                        continue;
                    }
                    const int value =
                        disparity[static_cast<size_t>(yy) * width + xx];
                    if (value >= 0) {
                        window.push_back(value);
                    }
                }
            }

            if (!window.empty()) {
                const size_t middle = window.size() / 2;
                nth_element(window.begin(), window.begin() + middle,
                            window.end());
                result[center] = window[middle];
            }
        }
    }
    return result;
}

vector<int> leftRightCheck(const vector<int>& leftDisparity,
                           const vector<int>& rightDisparity, int width,
                           int height, int tolerance) {
    vector<int> result = leftDisparity;
    for (int y = 0; y < height; ++y) {
        for (int x = 0; x < width; ++x) {
            const size_t index = static_cast<size_t>(y) * width + x;
            const int d = leftDisparity[index];
            if (d < 0) {
                continue;
            }
            const int rightX = x - d;
            if (rightX < 0) {
                result[index] = -1;
                continue;
            }
            const int rightValue =
                rightDisparity[static_cast<size_t>(y) * width + rightX];
            if (rightValue < 0 || abs(rightValue - d) > tolerance) {
                result[index] = -1;
            }
        }
    }
    return result;
}

// ---------------------------------------------------------------------------
// Disparity statistics, error metrics and visualization
// ---------------------------------------------------------------------------

double percentile(const vector<int>& sorted, double fraction) {
    if (sorted.empty()) {
        return 0.0;
    }
    const double position = fraction * (sorted.size() - 1);
    const size_t lower = static_cast<size_t>(floor(position));
    const size_t upper = static_cast<size_t>(ceil(position));
    const double weight = position - lower;
    return sorted[lower] * (1.0 - weight) + sorted[upper] * weight;
}

DisparityStats computeDisparityStats(const vector<int>& disparity) {
    DisparityStats stats;
    vector<int> values;
    values.reserve(disparity.size());
    double sum = 0.0;

    for (int value : disparity) {
        if (value >= 0) {
            values.push_back(value);
            sum += value;
        }
    }

    stats.validCount = values.size();
    stats.validPercent = 100.0 * values.size() / disparity.size();
    if (values.empty()) {
        return stats;
    }

    sort(values.begin(), values.end());
    stats.minValue = values.front();
    stats.maxValue = values.back();
    stats.mean = sum / values.size();
    stats.median = percentile(values, 0.5);
    stats.p5 = percentile(values, 0.05);
    stats.p95 = percentile(values, 0.95);
    return stats;
}

ErrorStats computeError(const vector<int>& disparity,
                        const vector<double>& truth, int width, int height) {
    ErrorStats stats;
    double absoluteSum = 0.0;
    double squaredSum = 0.0;

    for (int i = 0; i < width * height; ++i) {
        const size_t index = static_cast<size_t>(i);
        if (disparity[index] < 0 || truth[index] <= 0.0) {
            continue;
        }
        const double error = abs(disparity[index] - truth[index]);
        absoluteSum += error;
        squaredSum += error * error;
        ++stats.compared;
        if (error <= 1.0) {
            ++stats.within1;
        }
        if (error <= 2.0) {
            ++stats.within2;
        }
    }

    if (stats.compared == 0) {
        return stats;
    }

    stats.available = true;
    stats.mae = absoluteSum / stats.compared;
    stats.rmse = sqrt(squaredSum / stats.compared);
    stats.within1 = 100.0 * stats.within1 / stats.compared;
    stats.within2 = 100.0 * stats.within2 / stats.compared;
    return stats;
}

vector<double> readTruth(const string& path, int width, int height,
                         double scale) {
    Image image = readImage(path);
    if (image.width != width || image.height != height) {
        throw runtime_error(
            "Ground-truth disparity map has a different size.");
    }
    if (image.channels != 1) {
        throw runtime_error(
            "Ground-truth disparity map must be a PGM image.");
    }

    vector<double> truth(static_cast<size_t>(width) * height, 0.0);
    for (size_t i = 0; i < truth.size(); ++i) {
        const double value = image.pixels[i] * scale;
        truth[i] = value > 0.0 ? value : 0.0;
    }
    return truth;
}

Image colorizeDisparity(const vector<int>& disparity, int width, int height,
                        int maxDisparity) {
    Image result;
    result.width = width;
    result.height = height;
    result.maxValue = 255;
    result.channels = 3;
    result.pixels.assign(static_cast<size_t>(width) * height * 3, 0);

    const double scale = maxDisparity > 0 ? 1.0 / maxDisparity : 0.0;
    for (size_t i = 0; i < disparity.size(); ++i) {
        const int d = disparity[i];
        if (d < 0) {
            continue;
        }
        const double t = clamp(d * scale, 0.0, 1.0);
        const double red = clamp(1.5 - abs(4.0 * t - 3.0), 0.0, 1.0);
        const double green = clamp(1.5 - abs(4.0 * t - 2.0), 0.0, 1.0);
        const double blue = clamp(1.5 - abs(4.0 * t - 1.0), 0.0, 1.0);
        result.pixels[i * 3] = clampToByte(red * 255.0);
        result.pixels[i * 3 + 1] = clampToByte(green * 255.0);
        result.pixels[i * 3 + 2] = clampToByte(blue * 255.0);
    }
    return result;
}

Image normalizeDisparity(const vector<int>& disparity, int width, int height,
                         int maxDisparity) {
    Image result;
    result.width = width;
    result.height = height;
    result.maxValue = 255;
    result.channels = 1;
    result.pixels.assign(static_cast<size_t>(width) * height, 0);

    for (size_t i = 0; i < disparity.size(); ++i) {
        if (disparity[i] < 0) {
            continue;
        }
        result.pixels[i] = maxDisparity > 0
                               ? clampToByte(
                                     static_cast<int>(lround(255.0 * disparity[i] / maxDisparity)))
                               : 0;
    }
    return result;
}

// ---------------------------------------------------------------------------
// Command line
// ---------------------------------------------------------------------------

int parseIntArgument(const string& value, const string& name) {
    size_t processed = 0;
    long long parsed = 0;
    try {
        parsed = stoll(value, &processed);
    } catch (const exception&) {
        throw runtime_error("Invalid value for " + name + ": " + value);
    }
    if (processed != value.size() || parsed < 0 ||
        parsed > numeric_limits<int>::max()) {
        throw runtime_error("Invalid value for " + name + ": " + value);
    }
    return static_cast<int>(parsed);
}

pair<int, int> parsePoint(const string& value) {
    const size_t comma = value.find(',');
    if (comma == string::npos) {
        throw runtime_error("Point must have the form x,y: " + value);
    }
    const int x = parseIntArgument(value.substr(0, comma), "--point x");
    const int y = parseIntArgument(value.substr(comma + 1), "--point y");
    return {x, y};
}

void printUsage() {
    cout << "Usage:\n"
         << "  ./stereo_app <left.pgm|left.ppm> <right.pgm|right.ppm> "
            "<output_prefix> [options]\n\n"
         << "Options:\n"
         << "  --max-disparity=N   maximum searched disparity, default 64\n"
         << "  --window=N          odd SAD window size, default 7\n"
         << "  --align=auto|none|N alignment shift for anaglyph, default auto\n"
         << "  --no-lr-check       disable left-right consistency check\n"
         << "  --truth=FILE        ground-truth disparity PGM for evaluation\n"
         << "  --truth-scale=0.25  scale factor for the ground truth, default 0.25\n"
         << "  --point=x,y         measure disparity at a pixel (repeatable)\n"
         << "  --help              show this help\n";
}

Options parseArguments(int argc, char** argv) {
    if (argc < 2) {
        throw runtime_error("No arguments given.");
    }
    for (int i = 1; i < argc; ++i) {
        if (string(argv[i]) == "--help" || string(argv[i]) == "-h") {
            printUsage();
            exit(0);
        }
    }
    if (argc < 4) {
        throw runtime_error(
            "Expected two input images and an output prefix.");
    }

    Options options;
    options.leftPath = argv[1];
    options.rightPath = argv[2];
    options.outputPrefix = argv[3];

    for (int i = 4; i < argc; ++i) {
        const string argument = argv[i];
        const size_t equals = argument.find('=');
        const string name =
            equals == string::npos ? argument : argument.substr(0, equals);
        const string value =
            equals == string::npos ? "" : argument.substr(equals + 1);

        if (name == "--max-disparity") {
            options.maxDisparity =
                parseIntArgument(value, "--max-disparity");
        } else if (name == "--window") {
            options.windowSize = parseIntArgument(value, "--window");
        } else if (name == "--align") {
            if (value == "auto") {
                options.automaticAlignment = true;
                options.alignShift = -1;
            } else if (value == "none") {
                options.automaticAlignment = false;
                options.alignShift = 0;
            } else {
                options.automaticAlignment = false;
                options.alignShift = parseIntArgument(value, "--align");
            }
        } else if (name == "--no-lr-check") {
            options.leftRightCheck = false;
        } else if (name == "--truth") {
            options.truthPath = value;
        } else if (name == "--truth-scale") {
            try {
                options.truthScale = stod(value);
            } catch (const exception&) {
                throw runtime_error("Invalid value for --truth-scale: " +
                                    value);
            }
            if (!(options.truthScale > 0.0)) {
                throw runtime_error("--truth-scale must be positive.");
            }
        } else if (name == "--point") {
            options.points.push_back(parsePoint(value));
        } else {
            throw runtime_error("Unknown option: " + argument);
        }
    }

    if (options.maxDisparity < 1 || options.maxDisparity > 256) {
        throw runtime_error("--max-disparity must be from 1 to 256.");
    }
    if (options.windowSize < 3 || options.windowSize % 2 == 0) {
        throw runtime_error("--window must be an odd number not less than 3.");
    }
    if (options.leftPath == options.rightPath) {
        throw runtime_error("Left and right images must be different files.");
    }
    if (options.outputPrefix.empty()) {
        throw runtime_error("Output prefix must not be empty.");
    }
    return options;
}

string formatDouble(double value, int precision = 2) {
    ostringstream stream;
    stream << fixed << setprecision(precision) << value;
    return stream.str();
}

void writeErrorStats(ostream& report, const string& name,
                     const ErrorStats& stats) {
    if (!stats.available) {
        report << name << ": no common valid pixels with ground truth.\n";
        return;
    }
    report << name << ": compared " << stats.compared
           << ", MAE " << formatDouble(stats.mae)
           << " px, RMSE " << formatDouble(stats.rmse)
           << " px, <=1 px " << formatDouble(stats.within1) << " %"
           << ", <=2 px " << formatDouble(stats.within2) << " %\n";
}

}  // namespace

int main(int argc, char** argv) {
    try {
        const Options options = parseArguments(argc, argv);
        const auto startTime = chrono::steady_clock::now();

        Image leftSource = readImage(options.leftPath);
        Image rightSource = readImage(options.rightPath);
        if (leftSource.width != rightSource.width ||
            leftSource.height != rightSource.height) {
            throw runtime_error(
                "Left and right images must have the same dimensions.");
        }

        const Image left = toRgb(leftSource);
        const Image right = toRgb(rightSource);
        const int width = left.width;
        const int height = left.height;

        const vector<unsigned char> leftGray = toGray(left);
        const vector<unsigned char> rightGray = toGray(right);

        const int half = options.windowSize / 2;
        const int horizontalPadding = options.maxDisparity + half;
        const PaddedGray leftPadded =
            padGray(leftGray, width, height, horizontalPadding,
                    horizontalPadding, half, half);
        const PaddedGray rightPadded =
            padGray(rightGray, width, height, horizontalPadding,
                    horizontalPadding, half, half);

        const vector<int> rawLeft =
            computeDisparity(leftPadded, rightPadded, width, height,
                             options.windowSize, options.maxDisparity, -1);
        const vector<int> rawRight =
            computeDisparity(rightPadded, leftPadded, width, height,
                             options.windowSize, options.maxDisparity, 1);

        vector<int> checked = rawLeft;
        if (options.leftRightCheck) {
            checked =
                leftRightCheck(rawLeft, rawRight, width, height, 1);
        }
        const vector<int> disparity =
            medianFilterDisparity(checked, width, height, 1);

        const DisparityStats stats = computeDisparityStats(disparity);

        vector<double> truth;
        if (!options.truthPath.empty()) {
            truth = readTruth(options.truthPath, width, height,
                              options.truthScale);
        }

        ErrorStats rawError;
        ErrorStats checkedError;
        ErrorStats finalError;
        if (!truth.empty()) {
            rawError = computeError(rawLeft, truth, width, height);
            checkedError = computeError(checked, truth, width, height);
            finalError = computeError(disparity, truth, width, height);
        }

        int shift = 0;
        if (options.automaticAlignment) {
            shift = static_cast<int>(lround(stats.median));
        } else {
            shift = options.alignShift;
        }
        shift = clamp(shift, 0, width - 2);

        Image alignedLeft;
        Image alignedRight;
        alignPair(left, right, shift, alignedLeft, alignedRight);

        const AnaglyphMethod methods[] = {
            AnaglyphMethod::True, AnaglyphMethod::Gray,
            AnaglyphMethod::Color, AnaglyphMethod::HalfColor,
            AnaglyphMethod::Optimized};

        for (AnaglyphMethod method : methods) {
            const Image anaglyph =
                makeAnaglyph(alignedLeft, alignedRight, method);
            writePng(anaglyph,
                     options.outputPrefix + "_anaglyph_" +
                         methodName(method) + ".png");
        }

        const Image halfColor =
            makeAnaglyph(alignedLeft, alignedRight,
                         AnaglyphMethod::HalfColor);
        writeImage(halfColor, options.outputPrefix + "_anaglyph.ppm");

        const Image sideBySide = makeSideBySide(left, right, 8);
        writePng(sideBySide, options.outputPrefix + "_side_by_side.png");

        const Image crossEye = makeSideBySide(right, left, 8);
        writePng(crossEye, options.outputPrefix + "_cross_eye.png");

        const Image interlaced = makeInterlaced(alignedLeft, alignedRight);
        writePng(interlaced, options.outputPrefix + "_interlaced.png");

        const Image disparityColor =
            colorizeDisparity(disparity, width, height, stats.maxValue);
        writePng(disparityColor,
                 options.outputPrefix + "_disparity.png");
        writeImage(
            normalizeDisparity(disparity, width, height, stats.maxValue),
            options.outputPrefix + "_disparity.pgm");

        const auto finishTime = chrono::steady_clock::now();
        const double elapsedMs =
            chrono::duration<double, milli>(finishTime - startTime).count();

        ofstream reportFile(options.outputPrefix + "_report.txt");
        if (!reportFile) {
            throw runtime_error("Cannot open report file for writing.");
        }

        ostringstream text;
        text << "Stereoscopic processing report\n"
             << "Left image:  " << options.leftPath << " (" << width << "x"
             << height << ")\n"
             << "Right image: " << options.rightPath << " (" << width << "x"
             << height << ")\n"
             << "SAD window: " << options.windowSize
             << ", maximum disparity: " << options.maxDisparity << " px\n"
             << "Alignment shift: " << shift << " px"
             << (options.automaticAlignment ? " (automatic, median disparity)"
                                            : " (manual)")
             << "\n\n";

        if (stats.validCount > 0) {
            text << "Disparity (final map): valid " << stats.validCount
                 << " of " << static_cast<size_t>(width) * height << " ("
                 << formatDouble(stats.validPercent, 1) << " %), min "
                 << stats.minValue << ", max " << stats.maxValue << ", mean "
                 << formatDouble(stats.mean) << ", median "
                 << formatDouble(stats.median) << ", p5 "
                 << formatDouble(stats.p5) << ", p95 "
                 << formatDouble(stats.p95) << " px\n";
        } else {
            text << "Disparity: no valid values.\n";
        }

        if (!truth.empty()) {
            text << "\nGround-truth comparison:\n";
            writeErrorStats(text, "  raw SAD", rawError);
            writeErrorStats(text, "  after left-right check", checkedError);
            writeErrorStats(text, "  after median filter", finalError);
        }

        if (!options.points.empty()) {
            text << "\nMeasurements at selected points (x, y):\n";
            for (const auto& point : options.points) {
                const int x = point.first;
                const int y = point.second;
                if (x < 0 || x >= width || y < 0 || y >= height) {
                    text << "  (" << x << ", " << y
                         << "): outside the image\n";
                    continue;
                }
                const size_t index = static_cast<size_t>(y) * width + x;
                const int d = disparity[index];
                text << "  (" << x << ", " << y << "): ";
                if (d < 0) {
                    text << "disparity undefined";
                } else {
                    text << "disparity " << d << " px";
                    if (stats.median > 0.0) {
                        text << ", relative distance "
                             << formatDouble(stats.median / d, 3)
                             << " (median plane = 1.000)";
                    }
                    if (!truth.empty() && truth[index] > 0.0) {
                        text << ", true " << formatDouble(truth[index])
                             << " px";
                    }
                }
                text << "\n";
            }
        }

        text << "\nElapsed time: " << formatDouble(elapsedMs, 1) << " ms\n";
        reportFile << text.str();
        if (!reportFile) {
            throw runtime_error("Failed to write report file.");
        }

        cout << text.str();
        cout << "\nOutputs written with prefix: " << options.outputPrefix
             << "\n";
        return 0;
    } catch (const exception& error) {
        cerr << "Error: " << error.what() << "\n";
        return 1;
    }
}

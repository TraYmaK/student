#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>
#include <vector>

using namespace std;

struct Image {
    int width = 0;
    int height = 0;
    int maxValue = 0;
    int channels = 0;
    vector<unsigned char> pixels;
};

struct ChannelStats {
    double mean = 0.0;
    double deviation = 0.0;
    int minValue = 0;
    int maxValue = 0;
    double entropy = 0.0;
};

namespace {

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
    size_t processedCharacters = 0;
    long long parsedValue = 0;

    try {
        parsedValue = stoll(value, &processedCharacters);
    } catch (const exception&) {
        throw runtime_error("Invalid " + fieldName + ": " + value);
    }

    if (processedCharacters != value.size() || parsedValue <= 0 ||
        parsedValue > numeric_limits<int>::max()) {
        throw runtime_error("Invalid " + fieldName + ": " + value);
    }

    return static_cast<int>(parsedValue);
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
            "Unsupported format. Use binary PGM (P5) or binary PPM (P6).");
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

    const size_t widthAsSize = static_cast<size_t>(width);
    const size_t heightAsSize = static_cast<size_t>(height);
    const size_t channelsAsSize = static_cast<size_t>(channels);
    if (widthAsSize > numeric_limits<size_t>::max() / heightAsSize ||
        widthAsSize * heightAsSize >
            numeric_limits<size_t>::max() / channelsAsSize) {
        throw runtime_error("Image dimensions are too large.");
    }

    const size_t pixelCount = widthAsSize * heightAsSize * channelsAsSize;
    Image image{width, height, maxValue, channels,
                vector<unsigned char>(pixelCount)};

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

string pathWithoutExtension(const string& filePath) {
    const size_t slashPosition = filePath.find_last_of("/\\");
    const size_t dotPosition = filePath.find_last_of('.');
    if (dotPosition == string::npos ||
        (slashPosition != string::npos && dotPosition < slashPosition)) {
        return filePath;
    }
    return filePath.substr(0, dotPosition);
}

string pathExtension(const string& filePath) {
    const size_t slashPosition = filePath.find_last_of("/\\");
    const size_t dotPosition = filePath.find_last_of('.');
    if (dotPosition == string::npos ||
        (slashPosition != string::npos && dotPosition < slashPosition)) {
        return "";
    }
    return filePath.substr(dotPosition + 1);
}

string makePngPath(const string& filePath) {
    const string extension = pathExtension(filePath);
    const string base = pathWithoutExtension(filePath);
    if (extension.empty()) {
        return filePath + "_result.png";
    }
    return base + "_" + extension + ".png";
}

int scaleToFullRange(int value, int maxValue) {
    if (maxValue == 255) {
        return value;
    }
    return static_cast<int>(
        lround(static_cast<double>(value) * 255.0 / maxValue));
}

unsigned char clampToByte(int value) {
    return static_cast<unsigned char>(clamp(value, 0, 255));
}

int luminanceAt(const Image& image, size_t pixelIndex) {
    if (image.channels == 1) {
        return scaleToFullRange(image.pixels[pixelIndex], image.maxValue);
    }

    const size_t index = pixelIndex * 3;
    const int red = scaleToFullRange(image.pixels[index], image.maxValue);
    const int green =
        scaleToFullRange(image.pixels[index + 1], image.maxValue);
    const int blue =
        scaleToFullRange(image.pixels[index + 2], image.maxValue);
    return static_cast<int>(lround(0.299 * red + 0.587 * green + 0.114 * blue));
}

vector<double> buildLuminanceHistogram(const Image& image) {
    vector<double> histogram(256, 0.0);
    const size_t pixelCount =
        static_cast<size_t>(image.width) * static_cast<size_t>(image.height);

    for (size_t pixel = 0; pixel < pixelCount; ++pixel) {
        histogram[static_cast<size_t>(luminanceAt(image, pixel))] += 1.0;
    }

    return histogram;
}

vector<unsigned char> buildEqualizationLut(const vector<double>& histogram) {
    constexpr int levels = 256;

    double total = 0.0;
    for (double count : histogram) {
        total += count;
    }
    if (total <= 0.0) {
        throw runtime_error("Histogram is empty.");
    }

    vector<double> cumulative(levels, 0.0);
    double sum = 0.0;
    for (int value = 0; value < levels; ++value) {
        sum += histogram[static_cast<size_t>(value)];
        cumulative[static_cast<size_t>(value)] = sum;
    }

    double firstNonZero = 0.0;
    for (double value : cumulative) {
        if (value > 0.0) {
            firstNonZero = value;
            break;
        }
    }

    vector<unsigned char> lut(levels, 0);
    if (total - firstNonZero <= 0.0) {
        // The image consists of a single brightness level, so equalization
        // cannot increase the contrast. Leave the values unchanged.
        for (int value = 0; value < levels; ++value) {
            lut[static_cast<size_t>(value)] =
                static_cast<unsigned char>(value);
        }
        return lut;
    }

    const double denominator = total - firstNonZero;
    for (int value = 0; value < levels; ++value) {
        const double adjusted =
            (cumulative[static_cast<size_t>(value)] - firstNonZero) /
            denominator;
        lut[static_cast<size_t>(value)] = clampToByte(
            static_cast<int>(lround(adjusted * (levels - 1))));
    }

    return lut;
}

Image equalizeGrayscale(const Image& source, const vector<unsigned char>& lut) {
    Image result = source;
    const size_t pixelCount = static_cast<size_t>(source.width) *
                              static_cast<size_t>(source.height);

    for (size_t pixel = 0; pixel < pixelCount; ++pixel) {
        const int value = scaleToFullRange(source.pixels[pixel], source.maxValue);
        int equalized = lut[static_cast<size_t>(value)];
        if (source.maxValue != 255) {
            equalized = static_cast<int>(lround(
                static_cast<double>(equalized) * source.maxValue / 255.0));
        }
        result.pixels[pixel] = static_cast<unsigned char>(equalized);
    }

    return result;
}

Image equalizeColor(const Image& source, const vector<unsigned char>& lut) {
    Image result = source;
    const size_t pixelCount = static_cast<size_t>(source.width) *
                              static_cast<size_t>(source.height);

    for (size_t pixel = 0; pixel < pixelCount; ++pixel) {
        const size_t index = pixel * 3;
        const double red =
            static_cast<double>(scaleToFullRange(source.pixels[index],
                                                 source.maxValue));
        const double green =
            static_cast<double>(scaleToFullRange(source.pixels[index + 1],
                                                 source.maxValue));
        const double blue =
            static_cast<double>(scaleToFullRange(source.pixels[index + 2],
                                                 source.maxValue));

        const double luminance = 0.299 * red + 0.587 * green + 0.114 * blue;
        const double chromaBlue =
            128.0 - 0.168736 * red - 0.331264 * green + 0.5 * blue;
        const double chromaRed =
            128.0 + 0.5 * red - 0.418688 * green - 0.081312 * blue;

        const int luminanceValue = clamp(static_cast<int>(lround(luminance)),
                                         0, 255);
        const double equalizedLuminance = static_cast<double>(
            lut[static_cast<size_t>(luminanceValue)]);

        const int newRed = clampToByte(static_cast<int>(lround(
            equalizedLuminance + 1.402 * (chromaRed - 128.0))));
        const int newGreen = clampToByte(static_cast<int>(lround(
            equalizedLuminance - 0.344136 * (chromaBlue - 128.0) -
            0.714136 * (chromaRed - 128.0))));
        const int newBlue = clampToByte(static_cast<int>(lround(
            equalizedLuminance + 1.772 * (chromaBlue - 128.0))));

        const auto toSourceRange = [&source](int value) {
            if (source.maxValue == 255) {
                return value;
            }
            return static_cast<int>(lround(
                static_cast<double>(value) * source.maxValue / 255.0));
        };

        result.pixels[index] =
            static_cast<unsigned char>(toSourceRange(newRed));
        result.pixels[index + 1] =
            static_cast<unsigned char>(toSourceRange(newGreen));
        result.pixels[index + 2] =
            static_cast<unsigned char>(toSourceRange(newBlue));
    }

    return result;
}

Image equalizeBrightness(const Image& source) {
    const vector<double> histogram = buildLuminanceHistogram(source);
    const vector<unsigned char> lut = buildEqualizationLut(histogram);
    return source.channels == 1 ? equalizeGrayscale(source, lut)
                                : equalizeColor(source, lut);
}

ChannelStats computeStats(const vector<double>& histogram) {
    ChannelStats stats;
    double total = 0.0;
    double weightedSum = 0.0;
    double entropy = 0.0;

    stats.minValue = 255;
    for (int value = 0; value < 256; ++value) {
        const double count = histogram[static_cast<size_t>(value)];
        total += count;
        weightedSum += count * value;
        if (count > 0.0) {
            stats.minValue = min(stats.minValue, value);
            stats.maxValue = max(stats.maxValue, value);
        }
    }

    if (total <= 0.0) {
        stats.minValue = 0;
        return stats;
    }

    stats.mean = weightedSum / total;

    double squaredSum = 0.0;
    for (int value = 0; value < 256; ++value) {
        const double count = histogram[static_cast<size_t>(value)];
        const double difference = value - stats.mean;
        squaredSum += count * difference * difference;
        if (count > 0.0) {
            const double probability = count / total;
            entropy -= probability * log2(probability);
        }
    }

    stats.deviation = sqrt(squaredSum / total);
    stats.entropy = entropy;
    return stats;
}

Image renderHistogram(const vector<double>& histogram) {
    constexpr int binWidth = 2;
    constexpr int imageHeight = 256;
    Image image{256 * binWidth, imageHeight, 255, 1,
                vector<unsigned char>((256 * binWidth) * imageHeight, 0)};

    double maximum = 0.0;
    for (double count : histogram) {
        maximum = max(maximum, count);
    }
    if (maximum <= 0.0) {
        return image;
    }

    const double maximumLog = log1p(maximum);
    for (int bin = 0; bin < 256; ++bin) {
        const double normalized =
            log1p(histogram[static_cast<size_t>(bin)]) / maximumLog;
        const int barHeight = static_cast<int>(
            lround(normalized * static_cast<double>(imageHeight - 1)));
        for (int y = 0; y < barHeight; ++y) {
            const int row = imageHeight - 1 - y;
            for (int offset = 0; offset < binWidth; ++offset) {
                const int x = bin * binWidth + offset;
                image.pixels[static_cast<size_t>(row) * image.width + x] = 255;
            }
        }
    }

    return image;
}

void printStats(const string& caption, const ChannelStats& stats) {
    cout << caption << ": mean = " << stats.mean
         << ", deviation = " << stats.deviation
         << ", min = " << stats.minValue << ", max = " << stats.maxValue
         << ", entropy = " << stats.entropy << '\n';
}

void printUsage(const char* programName) {
    cerr << "Usage: " << programName
         << " <input.pgm|input.ppm> <output.pgm|output.ppm>\n";
}

}  // namespace

int main(int argc, char* argv[]) {
    if (argc != 3) {
        printUsage(argv[0]);
        return 1;
    }

    const string inputPath = argv[1];
    const string outputPath = argv[2];
    if (inputPath == outputPath) {
        cerr << "Error: input and output files must be different.\n";
        return 1;
    }

    try {
        const Image source = readImage(inputPath);
        const vector<double> histogramBefore = buildLuminanceHistogram(source);
        const Image equalized = equalizeBrightness(source);
        const vector<double> histogramAfter =
            buildLuminanceHistogram(equalized);

        writeImage(equalized, outputPath);
        const string pngPath = makePngPath(outputPath);
        writePng(equalized, pngPath);

        const string resultBase = pathWithoutExtension(outputPath);
        const string histogramBeforePath = resultBase + "_hist_before.png";
        const string histogramAfterPath = resultBase + "_hist_after.png";
        writePng(renderHistogram(histogramBefore), histogramBeforePath);
        writePng(renderHistogram(histogramAfter), histogramAfterPath);

        const ChannelStats statsBefore = computeStats(histogramBefore);
        const ChannelStats statsAfter = computeStats(histogramAfter);
        printStats("Before", statsBefore);
        printStats("After ", statsAfter);

        cout << "Histogram equalization completed successfully.\n"
             << "Raster result: " << outputPath << '\n'
             << "PNG result: " << pngPath << '\n'
             << "Histogram before: " << histogramBeforePath << '\n'
             << "Histogram after: " << histogramAfterPath << '\n';
    } catch (const exception& error) {
        cerr << "Error: " << error.what() << '\n';
        return 1;
    }

    return 0;
}

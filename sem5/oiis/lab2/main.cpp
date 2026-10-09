#include <algorithm>
#include <array>
#include <cctype>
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

    const int width = parsePositiveInt(readToken(input, "image width"), "image width");
    const int height =
        parsePositiveInt(readToken(input, "image height"), "image height");
    const int maxValue =
        parsePositiveInt(readToken(input, "maximum color value"), "maximum color value");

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

    const size_t pixelCount =
        widthAsSize * heightAsSize * channelsAsSize;
    Image image{width, height, maxValue, channels, vector<unsigned char>(pixelCount)};

    input.read(reinterpret_cast<char*>(image.pixels.data()),
               static_cast<streamsize>(image.pixels.size()));
    if (input.gcount() != static_cast<streamsize>(image.pixels.size())) {
        throw runtime_error("Input file contains fewer pixels than expected.");
    }

    return image;
}

unsigned char pixelAt(const Image& image, int x, int y, int channel) {
    const int clampedX = clamp(x, 0, image.width - 1);
    const int clampedY = clamp(y, 0, image.height - 1);
    const size_t index =
        (static_cast<size_t>(clampedY) * image.width + clampedX) *
            image.channels +
        channel;
    return image.pixels[index];
}

Image medianFilter(const Image& source) {
    Image result = source;

    for (int y = 0; y < source.height; ++y) {
        for (int x = 0; x < source.width; ++x) {
            for (int channel = 0; channel < source.channels; ++channel) {
                array<unsigned char, 9> neighborhood{};
                int position = 0;

                for (int offsetY = -1; offsetY <= 1; ++offsetY) {
                    for (int offsetX = -1; offsetX <= 1; ++offsetX) {
                        neighborhood[position++] =
                            pixelAt(source, x + offsetX, y + offsetY, channel);
                    }
                }

                sort(neighborhood.begin(), neighborhood.end());
                const size_t resultIndex =
                    (static_cast<size_t>(y) * source.width + x) *
                        source.channels +
                    channel;
                result.pixels[resultIndex] = neighborhood[4];
            }
        }
    }

    return result;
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
    const size_t rowSize =
        static_cast<size_t>(image.width) * image.channels;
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
        const size_t blockSize = min<size_t>(65535, rawData.size() - position);
        const bool isLastBlock = position + blockSize == rawData.size();
        compressedData.push_back(isLastBlock ? 0x01 : 0x00);

        const uint16_t length = static_cast<uint16_t>(blockSize);
        compressedData.push_back(static_cast<unsigned char>(length & 0xff));
        compressedData.push_back(static_cast<unsigned char>((length >> 8) & 0xff));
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
    compressedData.insert(compressedData.end(), checksum.begin(), checksum.end());
    return compressedData;
}

string makePngPath(const string& inputPath) {
    const size_t slashPosition = inputPath.find_last_of("/\\");
    const size_t dotPosition = inputPath.find_last_of('.');
    const size_t extensionPosition =
        dotPosition == string::npos ||
                (slashPosition != string::npos && dotPosition < slashPosition)
            ? inputPath.size()
            : dotPosition;

    if (extensionPosition == inputPath.size()) {
        return inputPath + "_result.png";
    }

    const string sourceName = inputPath.substr(0, extensionPosition);
    const string sourceExtension = inputPath.substr(extensionPosition + 1);
    return sourceName + "_result_" + sourceExtension + ".png";
}

void writePng(const Image& image, const string& filePath) {
    ofstream output(filePath, ios::binary);
    if (!output) {
        throw runtime_error("Cannot open PNG output file: " + filePath);
    }

    const unsigned char signature[] = {
        0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a};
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
    const string pngPath = makePngPath(inputPath);
    if (inputPath == outputPath) {
        cerr << "Error: input and output files must be different.\n";
        return 1;
    }
    if (pngPath == outputPath) {
        cerr << "Error: output file must have a .pgm or .ppm extension.\n";
        return 1;
    }

    try {
        const Image source = readImage(inputPath);
        const Image filtered = medianFilter(source);
        writeImage(filtered, outputPath);
        writePng(filtered, pngPath);
    } catch (const exception& error) {
        cerr << "Error: " << error.what() << '\n';
        return 1;
    }

    cout << "Median filtering completed successfully.\n"
         << "Raster result: " << outputPath << '\n'
         << "PNG result: " << pngPath << '\n';
    return 0;
}

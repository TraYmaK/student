#include <opencv2/imgcodecs.hpp>
#include <opencv2/imgproc.hpp>

#include <iostream>
#include <stdexcept>
#include <string>

using namespace cv;
using namespace std;

void saveImage(const Mat& image, const string& path) {
    if (!imwrite(path, image)) {
        throw runtime_error("Cannot write output file: " + path);
    }
}

int main(int argc, char* argv[]) {
    if (argc != 3) {
        cerr << "Usage: " << argv[0] << " <input-image> <result-prefix>\n";
        return 1;
    }

    const string inputPath = argv[1];
    const string resultPrefix = argv[2];
    const Mat source = imread(inputPath, IMREAD_UNCHANGED);
    if (source.empty()) {
        cerr << "Error: cannot open input image: " << inputPath << '\n';
        return 1;
    }

    try {
        Mat median;
        medianBlur(source, median, 3);
        saveImage(median, resultPrefix + "_median.png");

        Mat mean;
        blur(source, mean, Size(3, 3));
        saveImage(mean, resultPrefix + "_mean.png");

        Mat gaussian;
        GaussianBlur(source, gaussian, Size(3, 3), 0);
        saveImage(gaussian, resultPrefix + "_gaussian.png");

        const Mat sharpenKernel =
            (Mat_<float>(3, 3) << 0, -1, 0, -1, 5, -1, 0, -1, 0);
        Mat sharpen;
        filter2D(source, sharpen, -1, sharpenKernel);
        saveImage(sharpen, resultPrefix + "_sharpen.png");

        Mat gray;
        if (source.channels() == 1) {
            gray = source;
        } else if (source.channels() == 4) {
            cvtColor(source, gray, COLOR_BGRA2GRAY);
        } else {
            cvtColor(source, gray, COLOR_BGR2GRAY);
        }

        GaussianBlur(gray, gray, Size(3, 3), 0);
        Mat gradientX;
        Mat gradientY;
        Sobel(gray, gradientX, CV_32F, 1, 0, 3);
        Sobel(gray, gradientY, CV_32F, 0, 1, 3);
        Mat sobel;
        magnitude(gradientX, gradientY, sobel);
        normalize(sobel, sobel, 0, 255, NORM_MINMAX, CV_8U);
        saveImage(sobel, resultPrefix + "_sobel.png");
    } catch (const exception& error) {
        cerr << "Error: " << error.what() << '\n';
        return 1;
    }

    cout << "Five OpenCV filters completed successfully.\n";
    return 0;
}

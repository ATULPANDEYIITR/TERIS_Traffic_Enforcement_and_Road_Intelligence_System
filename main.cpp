#include <cmath>
#include <cstdlib>
#include <iomanip>
#include <iostream>
#include <limits>
#include <string>

namespace {
constexpr const char* kVersion = "1.1.1";

struct SpeedScreeningResult {
    bool candidate{};
    double observed{};
    double limit{};
    double excess{};
    const char* severity{"none"};
};

bool parse_number(const char* input, double& value) {
    if (input == nullptr || *input == '\0') return false;
    char* end = nullptr;
    value = std::strtod(input, &end);
    return end != input && *end == '\0' && std::isfinite(value);
}

bool screen_speed(double observed, double limit, SpeedScreeningResult& result) {
    if (!std::isfinite(observed) || !std::isfinite(limit) || observed < 0.0 || limit < 5.0 || limit > 200.0 || observed > 400.0) {
        return false;
    }
    result.observed = observed;
    result.limit = limit;
    result.candidate = observed > limit;
    result.excess = result.candidate ? observed - limit : 0.0;
    if (!result.candidate) {
        result.severity = "none";
    } else if (observed / limit >= 1.5) {
        result.severity = "critical";
    } else if (observed / limit >= 1.25) {
        result.severity = "high";
    } else {
        result.severity = "moderate";
    }
    return true;
}

int self_test() {
    SpeedScreeningResult result;
    if (!screen_speed(60.0, 60.0, result) || result.candidate) return 1;
    if (!screen_speed(61.0, 60.0, result) || !result.candidate || std::string(result.severity) != "moderate") return 1;
    if (!screen_speed(75.0, 60.0, result) || std::string(result.severity) != "high") return 1;
    if (!screen_speed(90.0, 60.0, result) || std::string(result.severity) != "critical") return 1;
    if (screen_speed(-1.0, 60.0, result)) return 1;
    if (screen_speed(80.0, 0.0, result)) return 1;
    std::cout << "TERIS edge screening self-test passed.\n";
    return 0;
}

void usage(const char* executable) {
    std::cout << "Usage:\n"
              << "  " << executable << " --version\n"
              << "  " << executable << " --self-test\n"
              << "  " << executable << " --screen-speed OBSERVED_KPH SPEED_LIMIT_KPH\n";
}
}  // namespace

int main(int argc, char** argv) {
    if (argc == 2 && std::string(argv[1]) == "--version") {
        std::cout << "TERIS edge engine " << kVersion << '\n';
        return 0;
    }
    if (argc == 2 && std::string(argv[1]) == "--self-test") return self_test();
    if (argc == 4 && std::string(argv[1]) == "--screen-speed") {
        double observed = 0.0;
        double limit = 0.0;
        SpeedScreeningResult result;
        if (!parse_number(argv[2], observed) || !parse_number(argv[3], limit) || !screen_speed(observed, limit, result)) {
            std::cerr << "error: speeds must be finite numbers; observed must be 0..400 and limit 5..200 kph\n";
            return 2;
        }
        std::cout << std::boolalpha << std::setprecision(6)
                  << "{\"candidate\":" << result.candidate
                  << ",\"observed_speed_kph\":" << result.observed
                  << ",\"speed_limit_kph\":" << result.limit
                  << ",\"excess_kph\":" << result.excess
                  << ",\"severity\":\"" << result.severity << "\""
                  << ",\"human_review_required\":" << result.candidate << "}\n";
        return 0;
    }
    usage(argv[0]);
    return argc == 1 || (argc == 2 && std::string(argv[1]) == "--help") ? 0 : 2;
}

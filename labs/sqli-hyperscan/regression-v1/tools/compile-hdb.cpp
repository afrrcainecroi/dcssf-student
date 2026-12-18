// Standalone Hyperscan serializer for deterministic teaching fixtures.
// This program links only libhs; it does not include or compile DCSSF/VA code.
#include <hs/hs.h>

#include <fstream>
#include <iostream>
#include <cstdlib>
#include <string>
#include <vector>

int main(int argc, char **argv) {
    if (argc < 3) {
        std::cerr << "usage: compile-hdb OUTPUT PATTERN...\n";
        return 2;
    }
    const std::string output = argv[1];
    std::vector<const char *> expressions;
    std::vector<unsigned> flags;
    std::vector<unsigned> ids;
    for (int i = 2; i < argc; ++i) {
        expressions.push_back(argv[i]);
        flags.push_back(HS_FLAG_CASELESS | HS_FLAG_DOTALL);
        ids.push_back(static_cast<unsigned>(i - 2));
    }

    hs_database_t *database = nullptr;
    hs_compile_error_t *error = nullptr;
    const hs_error_t compile_status = hs_compile_multi(
        expressions.data(), flags.data(), ids.data(),
        static_cast<unsigned>(expressions.size()), HS_MODE_BLOCK,
        nullptr, &database, &error);
    if (compile_status != HS_SUCCESS || database == nullptr) {
        std::cerr << "hs_compile_multi failed: "
                  << (error && error->message ? error->message : "unknown error")
                  << " (" << compile_status << ")\n";
        if (error) hs_free_compile_error(error);
        return 1;
    }

    char *bytes = nullptr;
    size_t length = 0;
    const hs_error_t serialize_status = hs_serialize_database(database, &bytes, &length);
    hs_free_database(database);
    if (serialize_status != HS_SUCCESS || bytes == nullptr || length == 0) {
        std::cerr << "hs_serialize_database failed: " << serialize_status << "\n";
        std::free(bytes);
        return 1;
    }

    std::ofstream stream(output, std::ios::binary | std::ios::trunc);
    stream.write(bytes, static_cast<std::streamsize>(length));
    stream.close();
    std::free(bytes);
    if (!stream) {
        std::cerr << "could not write complete database to " << output << "\n";
        return 1;
    }
    std::cout << "SERIALIZED " << output << " bytes=" << length
              << " patterns=" << expressions.size() << " mode=BLOCK flags=CASELESS,DOTALL\n";
    return 0;
}

#pragma once
#include <filesystem>
#include <string>
namespace rex{ inline std::string path_to_utf8(const std::filesystem::path&p){return p.string();} }

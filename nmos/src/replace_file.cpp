// Replaces a file in one step, so that a reader never sees half of it.
#include "replace_file.h"

#include <cstdio>
#include <fstream>

namespace aes67
{
    bool replace_file(const std::string& file, const std::string& text)
    {
        const auto tmp = file + ".tmp";
        {
            std::ofstream out(tmp, std::ios::trunc);
            if (!(out << text << std::flush))
                return false;
        }
        return std::rename(tmp.c_str(), file.c_str()) == 0;
    }
}  // namespace aes67

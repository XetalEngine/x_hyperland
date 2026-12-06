// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once
#include "motion.hpp"
#include <chrono>
#include <filesystem>
#include <fstream>
#include <optional>
#include <string>
#include <json-c/json.h>

namespace Minimize __attribute__((visibility("hidden"))) {
// Session-private geometry from Waybar. No files are read on the render path.
inline std::optional<Rect> waybarTarget(const std::filesystem::path& path,const std::string& address,
                                      double width,double height) {
    std::error_code error;const auto bytes=std::filesystem::file_size(path,error);
    if(error || bytes>256*1024)return {};
    std::ifstream file(path);std::string data(bytes,'\0');
    if(!file.read(data.data(),data.size()))return {};
    auto parser=json_tokener_new_ex(12);auto root=json_tokener_parse_ex(parser,data.data(),data.size());
    const bool parsed=json_tokener_get_error(parser)==json_tokener_success;json_tokener_free(parser);
    std::optional<Rect> result;
    if(parsed && root && json_object_is_type(root,json_type_object)) {
        json_object *stamp=nullptr,*windows=nullptr,*bounds=nullptr;
        const auto now=std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now().time_since_epoch()).count();
        if(json_object_object_get_ex(root,"time_us",&stamp) && json_object_is_type(stamp,json_type_int) &&
           json_object_get_int64(stamp)<=now && json_object_get_int64(stamp)>now-3000000 &&
           json_object_object_get_ex(root,"windows",&windows) && json_object_is_type(windows,json_type_object) &&
           json_object_object_get_ex(windows,address.c_str(),&bounds) && json_object_is_type(bounds,json_type_array) && json_object_array_length(bounds)==4) {
            double value[4];bool valid=true;
            for(int i=0;i<4;++i){auto item=json_object_array_get_idx(bounds,i);
                if(!json_object_is_type(item,json_type_int) && !json_object_is_type(item,json_type_double)){valid=false;break;}
                value[i]=json_object_get_double(item);valid=valid&&std::isfinite(value[i]);}
            if(valid && value[0]>=0 && value[1]>=0 && value[2]>=4 && value[2]<=96 && value[3]>=4 && value[3]<=96 &&
               value[0]+value[2]<=width && value[1]+value[3]<=height)result=Rect{value[0],value[1],value[2],value[3]};
        }
    }
    if(root)json_object_put(root);
    return result;
}
}

// SPDX-License-Identifier: LGPL-2.1-or-later
#pragma once

#include <filesystem>
#include <fstream>
#include <map>
#include <set>
#include <string>
#include <vector>
#include "../Console/FusionEvents.h"

namespace FusionStoreLinks {
namespace fs = std::filesystem;

// Archive additions are scanned in a private copy. Its logical root names
// retain their original source paths in a NUL-delimited map for this call.
inline HRESULT prepare(CDirItems &files) {
  if (!files.SymLinks || FusionEvents::descriptor() < 0) return S_OK;
  std::map<fs::path, fs::path> origins;
  if (const char *file = getenv("FUSION_7ZIP_SOURCE_ROOTS")) {
    std::ifstream in(file);
    if (!in) return E_FAIL;
    std::string member, source;
    while (std::getline(in, member, '\0')) {
      if (!std::getline(in, source, '\0')) return E_FAIL;
      // Two incoming roots with the same name have a transfer conflict.
      // Their provenance is ambiguous, so leave their links as captured.
      auto inserted = origins.emplace(member, source);
      if (!inserted.second && inserted.first->second != source) inserted.first->second.clear();
    }
    if (!in.eof()) return E_FAIL;
  }
  std::error_code error;
  const fs::path cwd = fs::current_path(error);
  if (error) return E_FAIL;
  auto sourcePath = [&](unsigned i) -> fs::path {
    if (origins.empty()) return (cwd / files.GetPhyPath(i).Ptr()).lexically_normal();
    const fs::path member(us2fs(files.GetLogPath(i)).Ptr());
    for (fs::path root = member; root.has_relative_path(); root = root.parent_path()) {
      auto original = origins.find(root);
      if (original == origins.end()) continue;
      if (original->second.empty()) break;
      return root == member ? original->second : original->second / member.lexically_relative(root);
    }
    return {};
  };
  std::map<fs::path, std::vector<unsigned>> wanted;
  std::set<unsigned> machineLinks;
  FOR_VECTOR (i, files.Items) {
    const auto &bytes = files.Items[i].ReparseData;
    if (!bytes.Size()) continue;
    fs::path target(std::string(reinterpret_cast<const char *>(static_cast<const Byte *>(bytes)), bytes.Size()));
    if (target.is_absolute()) {
      machineLinks.insert(i);
    } else {
      const fs::path member(us2fs(files.GetLogPath(i)).Ptr());
      const fs::path local = (member.parent_path() / target).lexically_normal();
      if (!local.empty() && *local.begin() == "..") machineLinks.insert(i);
      else if (origins.empty() && (target.native().find("..") == std::string::npos || target == target.lexically_normal())) continue;
      const fs::path source = sourcePath(i);
      if (source.empty()) continue;
      target = source.parent_path() / target;
    }
    wanted[target].push_back(i);
  }
  if (wanted.empty()) return S_OK;
  std::map<fs::path, fs::path> alternatives, members;
  std::set<fs::path> names;
  for (const auto &group : wanted) {
    names.insert(group.first);
    // Look up the actual parent on the sender for an alias through another
    // directory alias or internal "..". Keep the final component as a link.
    auto below = [&](const fs::path &root) {
      if (root.empty()) return false;
      const fs::path relative = group.first.lexically_normal().lexically_relative(root);
      return !relative.empty() && *relative.begin() != "..";
    };
    bool inSource = origins.empty() && below(cwd);
    for (const auto &origin : origins) if (below(origin.second)) { inSource = true; break; }
    if (!inSource) continue;
    const fs::path parent = fs::canonical(group.first.parent_path(), error);
    if (error) continue;
    const fs::path resolved = group.first.has_filename() ? (parent / group.first.filename()).lexically_normal() : parent;
    alternatives.emplace(group.first, resolved);
    names.insert(resolved);
  }
  FOR_VECTOR (i, files.Items) {
    const auto match = names.find(sourcePath(i));
    if (match == names.end()) continue;
    const fs::path member(us2fs(files.GetLogPath(i)).Ptr());
    auto inserted = members.emplace(*match, member);
    if (!inserted.second && inserted.first->second != member) inserted.first->second.clear();
  }
  unsigned external = 0;
  UString first;
  for (const auto &group : wanted) {
    auto match = members.find(group.first);
    const auto alternate = alternatives.find(group.first);
    if (match == members.end() && alternate != alternatives.end()) match = members.find(alternate->second);
    for (unsigned index : group.second) {
      const UString name = files.GetLogPath(index);
      if (match == members.end() || match->second.empty()) {
        if (machineLinks.count(index)) {
          if (external == 0) first = name;
          ++external;
        }
        continue;
      }
      const fs::path member(us2fs(name).Ptr());
      const std::string target = match->second.lexically_relative(member.parent_path()).native();
      if (target.empty()) return E_FAIL;
      CDirItem &item = files.Items[index];
      item.ReparseData.CopyFrom(reinterpret_cast<const Byte *>(target.data()), target.size());
      item.Size = target.size();
    }
  }
  if (external)
    FusionEvents::send("\"event\":\"unmapped_links\",\"count\":" + std::to_string(external)
                       + ",\"first\":" + FusionEvents::quote(first));
  return S_OK;
}
}

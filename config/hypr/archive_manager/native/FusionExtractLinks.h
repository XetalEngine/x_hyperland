// SPDX-License-Identifier: LGPL-2.1-or-later
#pragma once

#include <filesystem>
#include <map>
#include <set>
#include <string>
#include <vector>
#include "../Console/FusionEvents.h"
#include "FusionLinkTarget.h"

namespace FusionExtractLinks {
namespace fs = std::filesystem;

struct Alias {
  unsigned index;
  std::vector<std::string> candidates;
  size_t matches = 0;
};

// At this stage 7-Zip has stripped the leading slash from an absolute link.
// Match complete path components in the archive namespace, never host files.
inline std::vector<std::string> candidates(const fs::path &member, const fs::path &captured) {
  if (member.empty() || captured.empty() || captured.has_root_path()) return {};
  for (const auto &part : captured)
    if (part.empty() || part == "." || part == "..") return {};
  const std::string &path = captured.native();
  const std::string marker = "/" + member.begin()->string();
  std::vector<std::string> result{path}; // A link already relative to the image root.
  for (size_t pos = path.find(marker); pos != std::string::npos; pos = path.find(marker, pos + 1)) {
    const size_t end = pos + marker.size();
    if (end == path.size() || path[end] == '/') result.push_back(path.substr(pos + 1));
  }
  return result;
}

inline HRESULT countMembers(const CArc &archive, std::map<std::string, unsigned> &occurrences) {
  UInt32 count;
  RINOK(archive.Archive->GetNumberOfItems(&count))
  for (UInt32 i = 0; i < count; ++i) {
    UString name;
    RINOK(archive.GetItem_Path2(i, name))
    auto found = occurrences.find(us2fs(name).Ptr());
    if (found != occurrences.end()) ++found->second;
  }
  return S_OK;
}

// A legacy absolute target can name a file below a bundled directory alias.
// Expand its parent in the archive namespace and verify the final member.
inline fs::path throughAliases(fs::path path, const std::map<fs::path, unsigned> &byName,
                             const CObjectVector<CPostLink> &links) {
  std::set<unsigned> visited;
  for (;;) {
    bool changed = false;
    fs::path prefix;
    for (const auto &component : path.parent_path()) {
      prefix /= component;
      const auto name = byName.find(prefix);
      if (name == byName.end()) continue;
      if (name->second >= links.Size()) return {};
      const CLinkInfo &link = links[name->second].LinkInfo;
      if (!link.isRelative || link.isWindowsPath || !visited.insert(name->second).second) return {};
      const fs::path redirect(us2fs(link.LinkPath).Ptr());
      if (redirect.empty() || redirect.has_root_path() || redirect != redirect.lexically_normal()) return {};
      path = (prefix.parent_path() / redirect / path.lexically_relative(prefix)).lexically_normal();
      if (path.empty() || path.has_root_path() || *path.begin() == "..") return {};
      changed = true;
      break;
    }
    if (!changed) return visited.empty() ? fs::path() : path;
  }
}

inline HRESULT setRelative(CPostLink &entry, const fs::path &target) {
  const fs::path member(us2fs(entry.item_Path).Ptr());
  const fs::path relative = target.lexically_relative(member.parent_path());
  if (relative.empty() || relative.has_root_path()) return E_FAIL;
  entry.LinkInfo.LinkPath = fs2us(FString(relative.c_str()));
  entry.LinkInfo.isRelative = true;
  return S_OK;
}

inline void defer(CPostLink &entry, const UString &target, size_t matches) {
  FusionEvents::send("\"event\":\"error\",\"stage\":\"link\",\"code\":" + std::to_string(matches)
      + ",\"path\":" + FusionEvents::quote(entry.item_Path) + ",\"target\":" + FusionEvents::quote(target));
  entry.LinkInfo.LinkPath.Empty(); // Remove its placeholder before creating any links.
}

inline HRESULT restore(const CArc &archive, CObjectVector<CPostLink> &links,
                       const CArchiveExtractCallback &callback) {
  std::vector<Alias> pending;
  std::map<std::string, unsigned> counts;
  const bool canDefer = getenv("FUSION_7ZIP_DEFER_LINKS") && FusionEvents::descriptor() >= 0;
  FOR_VECTOR (i, links) {
    CPostLink &entry = links[i];
    const CLinkInfo &link = entry.LinkInfo;
    if (link.LinkType != k_LinkType_PureSymLink || link.isWindowsPath) continue;
    if (link.isRelative) {
      const fs::path raw(us2fs(link.LinkPath).Ptr());
      const fs::path member(us2fs(entry.item_Path).Ptr());
      const fs::path target = (member.parent_path() / raw).lexically_normal();
      if (canDefer && !target.empty() && *target.begin() == ".." && raw == raw.lexically_normal())
        defer(entry, link.LinkPath, 0);
      continue;
    }
    pending.push_back({i, candidates(us2fs(entry.item_Path).Ptr(), us2fs(link.LinkPath).Ptr())});
    for (const auto &path : pending.back().candidates) counts.emplace(path, 0);
  }
  if (pending.empty()) return S_OK;
  RINOK(countMembers(archive, counts))
  std::map<fs::path, unsigned> byName;
  FOR_VECTOR (i, links) {
    if (links[i].LinkInfo.LinkType != k_LinkType_PureSymLink) continue;
    auto inserted = byName.emplace(us2fs(links[i].item_Path).Ptr(), i);
    if (!inserted.second) inserted.first->second = links.Size();
  }

  // Prefer exact member names. Only scan for additional candidate names if a
  // directory alias supplies one. Never read file payloads to resolve names.
  std::map<std::string, std::string> indirect;
  for (;;) {
    std::vector<Alias> waiting;
    for (auto &alias : pending) {
      alias.matches = 0;
      fs::path target;
      for (const auto &path : alias.candidates) {
        unsigned count = counts.at(path);
        auto via = indirect.find(path);
        if (!count && via != indirect.end()) count = counts.at(via->second);
        alias.matches += count;
        if (count) target = path;
      }
      if (alias.matches == 1) { RINOK(setRelative(links[alias.index], target)) }
      else waiting.push_back(std::move(alias));
    }
    pending.swap(waiting);
    if (pending.empty()) return S_OK;
    std::map<std::string, unsigned> additional;
    bool expanded = false;
    for (const auto &alias : pending) for (const auto &path : alias.candidates) {
      if (counts.at(path) || indirect.count(path)) continue;
      const fs::path via = throughAliases(path, byName, links);
      if (via.empty()) continue;
      indirect.emplace(path, via.native());
      if (!counts.count(via.native())) additional.emplace(via.native(), 0);
      expanded = true;
    }
    if (!expanded) break;
    if (!additional.empty()) { RINOK(countMembers(archive, additional)) counts.merge(additional); }
  }
  for (const auto &alias : pending) {
    CPostLink &entry = links[alias.index];
    if (canDefer) {
      defer(entry, UString(L"/") + entry.LinkInfo.LinkPath, alias.matches);
    } else {
      const std::string message = "Cannot restore symbolic link. Source path matches "
          + std::to_string(alias.matches) + " archived targets";
      RINOK(callback.SendMessageError2(0, message.c_str(), us2fs(entry.item_Path), us2fs(entry.LinkInfo.LinkPath)))
      return E_FAIL;
    }
  }
  return S_OK;
}

// A directory alias may itself point through another alias. The normal
// containment check can succeed as soon as that target has been installed.
// A pass with no progress runs the normal error-reporting path exactly once.
template<class Create>
inline HRESULT install(CObjectVector<CPostLink> &links, bool staged, Create create) {
  std::vector<unsigned> pending;
  FOR_VECTOR (i, links)
    if (!links[i].LinkInfo.LinkPath.IsEmpty()) pending.push_back(i);
  bool mayRetry = staged;
  while (!pending.empty()) {
    std::vector<unsigned> waiting;
    for (unsigned i : pending) {
      CPostLink &entry = links[i];
      auto &link = entry.LinkInfo;
      if (staged && link.LinkType == k_LinkType_PureSymLink && link.isRelative && !link.isWindowsPath) {
        const fs::path raw(us2fs(link.LinkPath).Ptr());
        const fs::path clean = raw.lexically_normal();
        if (raw != clean && raw.native().find("/..") != std::string::npos) {
          const fs::path parent = fs::path(us2fs(entry.item_Path).Ptr()).parent_path();
          if (FusionLinks::sameTargetInStaging((parent/raw).c_str(), (parent/clean).c_str()))
            link.LinkPath = fs2us(FString(clean.c_str()));
          else if (mayRetry) { waiting.push_back(i); continue; }
        }
      }
      bool deferred = false;
      RINOK(create(entry, mayRetry ? &deferred : nullptr))
      if (deferred) waiting.push_back(i);
    }
    mayRetry = mayRetry && waiting.size() < pending.size();
    pending.swap(waiting);
  }
  return S_OK;
}
}

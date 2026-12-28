// SPDX-License-Identifier: LGPL-2.1-or-later
#pragma once

#include <fcntl.h>
#include <limits.h>
#include <linux/openat2.h>
#include <stdlib.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <unistd.h>

namespace FusionLinks {
inline int openInStaging(const char *relativePath) {
  const char *value = getenv("FUSION_7ZIP_STAGING_FD");
  if (!value || !*value)
    return -1;
  char *end;
  const long directory = strtol(value, &end, 10);
  if (*end || directory < 0 || directory > INT_MAX)
    return -1;

  // Resolve the whole target from the private extraction root in one lookup.
  // O_PATH checks its location without opening the target for reading or writing.
  struct open_how how = {};
  how.flags = O_PATH | O_CLOEXEC;
  how.resolve = RESOLVE_BENEATH | RESOLVE_NO_MAGICLINKS;
  return static_cast<int>(syscall(SYS_openat2, directory, relativePath, &how, sizeof(how)));
}
inline bool targetInStaging(const char *relativePath) {
  const int target = openInStaging(relativePath);
  if (target < 0)
    return false;
  close(target);
  return true;
}
inline bool sameTargetInStaging(const char *original, const char *simplified) {
  const int left = openInStaging(original);
  if (left < 0) return false;
  const int right = openInStaging(simplified);
  struct stat a, b;
  const bool same = right >= 0 && fstat(left, &a) == 0 && fstat(right, &b) == 0
      && a.st_dev == b.st_dev && a.st_ino == b.st_ino;
  if (right >= 0) close(right);
  close(left);
  return same;
}
}

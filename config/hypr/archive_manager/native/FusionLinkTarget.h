// SPDX-License-Identifier: LGPL-2.1-or-later
#pragma once

#include <fcntl.h>
#include <limits.h>
#include <linux/openat2.h>
#include <stdlib.h>
#include <sys/syscall.h>
#include <unistd.h>

namespace FusionLinks {
inline bool targetInStaging(const char *relativePath) {
  const char *value = getenv("FUSION_7ZIP_STAGING_FD");
  if (!value || !*value)
    return false;
  char *end;
  const long directory = strtol(value, &end, 10);
  if (*end || directory < 0 || directory > INT_MAX)
    return false;

  // Resolve the whole target from the private extraction root in one lookup.
  // O_PATH checks its location without opening the target for reading or writing.
  struct open_how how = {};
  how.flags = O_PATH | O_CLOEXEC;
  how.resolve = RESOLVE_BENEATH | RESOLVE_NO_MAGICLINKS;
  const int target = static_cast<int>(syscall(SYS_openat2, directory, relativePath, &how, sizeof(how)));
  if (target < 0)
    return false;
  close(target);
  return true;
}
}

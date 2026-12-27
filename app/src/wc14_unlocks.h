// wc14-nx (2026-12-27): what the game keeps locked, opened one kind at a time. See wc14_unlocks.cpp.
#pragma once

struct Wc14UnlockRow {
  const char* key;  // the setting (all false by default)
  const char* label[2];  // English, Spanish
  const char* help[2];
};
extern const Wc14UnlockRow kWc14UnlockRows[];
extern const int kWc14UnlockRowCount;

/* Shared active-area sampling for the trace, offline capture and live stream. */
#ifndef MB2_REFERENCE_H
#define MB2_REFERENCE_H
#include "snes.h"
#include <stdio.h>
#include <stdlib.h>

enum { RGB_BYTES = 256 * 224 * 3, PCM_PAIRS = 735 };

static void reference_rgb(const Ppu *p, uint8_t *rgb) {
  const uint8_t *ptr = p->pixelBuffer + (p->evenFrame ? 0 : 239 * 2048) + 4;
  for (int i = 0; i < 224 * 256; i++, ptr += 8) {
    rgb[3*i] = ptr[2];
    rgb[3*i+1] = ptr[1];
    rgb[3*i+2] = ptr[0];
  }
}

static Snes *reference_open(const char *path) {
  FILE *fp = fopen(path, "rb");
  if (!fp) { perror(path); return NULL; }
  long len = fseek(fp, 0, SEEK_END) ? -1 : ftell(fp);
  if ((len != 3145728 && len != 3146240) || fseek(fp, 0, SEEK_SET)) {
    fprintf(stderr, "Expected a 3 MiB US cartridge with optional 512-byte header\n");
    fclose(fp);
    return NULL;
  }
  uint8_t *data = malloc((size_t)len);
  int ok = data && fread(data, 1, (size_t)len, fp) == (size_t)len;
  fclose(fp);
  if (!ok) { free(data); fprintf(stderr, "Could not read cartridge\n"); return NULL; }
  Snes *sn = snes_init();
  ok = sn && snes_loadRom(sn, data, (int)len);
  free(data);
  if (!ok) {
    if (sn) snes_free(sn);
    return NULL;
  }
  snes_setPixelFormat(sn, pixelFormatXRGB);
  return sn;
}
#endif

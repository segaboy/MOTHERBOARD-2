/* Cold-boot SNES peer for a bounded BootHush comparison. No video files. */
#ifndef _WIN32
#define _POSIX_C_SOURCE 200809L
#endif
#include "reference.h"
#include <ctype.h>
#include <errno.h>
#include <limits.h>
#include <string.h>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#else
#include <unistd.h>
#endif

/* LakeSnes prints cartridge information to stdout. Preserve its diagnostics
 * on stderr and put only fixed-size binary packets on the original stream. */
static FILE *open_pipe(void) {
#ifdef _WIN32
  if (_isatty(1)) return NULL;
  int fd = _dup(1);
  if (fd < 0 || _dup2(2, 1) < 0 || _setmode(fd, _O_BINARY) < 0) return NULL;
  return _fdopen(fd, "wb");
#else
  if (isatty(1)) return NULL;
  int fd = dup(STDOUT_FILENO);
  if (fd < 0 || dup2(STDERR_FILENO, STDOUT_FILENO) < 0) return NULL;
  return fdopen(fd, "wb");
#endif
}

static int number(const char *s, char **end) {
  if (!isdigit((unsigned char)*s)) return -1;
  errno = 0;
  char *tail;
  long n = strtol(s, &tail, 10);
  if (errno || n > INT_MAX || (!end && *tail)) return -1;
  if (end) *end = tail;
  return (int)n;
}

typedef struct { int frame, buttons, line; } Event;

static int next_event(FILE *in, Event *key) {
  char line[128];
  while (in && fgets(line, sizeof(line), in)) {
    ++key->line;
    if (!strchr(line, '\n') && !feof(in)) return -1;
    char *p = line;
    while (isspace((unsigned char)*p)) ++p;
    if (!*p) continue;
    int frame = number(p, &p);
    if (frame <= key->frame || (*p != ',' && !isspace((unsigned char)*p))) return -1;
    while (isspace((unsigned char)*p)) ++p;
    if (*p == ',') ++p;
    while (isspace((unsigned char)*p)) ++p;
    int buttons = number(p, &p);
    while (isspace((unsigned char)*p)) ++p;
    if (*p || buttons < 0 || buttons > 4095) return -1;
    key->frame = frame;
    key->buttons = buttons;
    return 1;
  }
  return in && ferror(in) ? -1 : 0;
}

typedef struct { uint8_t rgb[RGB_BYTES]; int16_t pcm[PCM_PAIRS * 2]; } Packet;
_Static_assert(sizeof(Packet) == 174972, "Unexpected frame layout");

static int run(Snes *sn, FILE *in, FILE *out, int stop, int first, int stride) {
  static Packet packet;
  Event key = {-1, 0, 0};
  int pending = next_event(in, &key);
  for (int t = 0; t < stop; ++t) {
    if (pending > 0 && key.frame == t) {
      sn->input1->currentState = (uint16_t)key.buttons;
      pending = next_event(in, &key);
    }
    if (pending < 0) {
      fprintf(stderr, "Invalid pad event on line %d\n", key.line);
      return 1;
    }
    snes_runFrame(sn);
    if (t < first || (t - first) % stride) continue;
    reference_rgb(sn->ppu, packet.rgb);
    snes_setSamples(sn, packet.pcm, PCM_PAIRS);
    if (fwrite(&packet, 1, sizeof(packet), out) != sizeof(packet)) {
      perror("SNES comparison pipe");
      return 2;
    }
  }
  return 0;
}

int main(int argc, char **argv) {
  int stop = argc > 2 ? number(argv[2], NULL) : -1;
  int first = argc > 4 ? number(argv[4], NULL) : 0;
  int stride = argc > 5 ? number(argv[5], NULL) : 1;
  if (argc > 6 || first < 0 || stop <= first || stride <= 0) {
    fprintf(stderr, "live ROM STOP [PAD.csv|-] [FIRST=0] [STRIDE=1]\n");
    return 1;
  }
  const uint16_t one = 1;
  if (*(const uint8_t *)&one != 1) {
    fprintf(stderr, "A little-endian host is required\n");
    return 1;
  }
  FILE *out = open_pipe();
  if (!out) { fprintf(stderr, "Pipe binary stdout to a comparison reader\n"); return 1; }
  setvbuf(out, NULL, _IONBF, 0);
  FILE *in = NULL;
  if (argc > 3 && strcmp(argv[3], "-")) {
    in = fopen(argv[3], "r");
    if (!in) { perror(argv[3]); return 1; }
  }
  Snes *sn = reference_open(argv[1]);
  if (!sn) return 1;
  int result = run(sn, in, out, stop, first, stride);
  snes_free(sn);
  if (in) fclose(in);
  if (fclose(out)) return 2;
  return result;
}

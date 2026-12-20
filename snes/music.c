/* Isolated, offline SPC700 playback for a verified US cartridge.
 * music.py owns the payload and the output buffer. No file or host audio I/O. */
#include "snes.h"
#include <string.h>

enum { ROM_SIZE = 0x300000, RATE = 32000 };

static unsigned word(const uint8_t *p) {
  return p[0] | ((unsigned)p[1] << 8);
}

/* Upload the same length/address/data blocks used by the US sound driver.
 * The pack directory stores the HiROM bank before its little-endian offset. */
static bool upload(Apu *apu, const uint8_t *rom, unsigned id) {
  if (id == 0xff) return true;
  const uint8_t *entry = rom + 0x4f947 + 3 * id;
  if (entry[0] < 0xc0) return false;
  unsigned p = ((entry[0] - 0xc0) << 16) + word(entry + 1);
  while (p + 2 <= ROM_SIZE) {
    unsigned size = word(rom + p);
    if (!size) return true;
    if (p + 4 + size > ROM_SIZE) return false;
    unsigned target = word(rom + p + 2);
    if (target + size > sizeof(apu->ram)) return false;
    memcpy(apu->ram + target, rom + p + 4, size);
    p += 4 + size;
  }
  return false;
}

#ifdef _WIN32
__declspec(dllexport)
#endif
int render_music(const uint8_t *rom, int size, int song, int frames, int16_t *stereo) {
  if (!rom || size != ROM_SIZE || song < 1 || song > 191 ||
      frames < 1 || frames > 600 * RATE || !stereo) return 0;
  Snes *sn = snes_init();
  if (!sn) return 0;
  int written = 0;
  if (!snes_loadRom(sn, rom, size)) goto done;
  /* Let the cartridge initialize its resident audio driver. At frame 130
   * the CPU is waiting on the publisher card and the music port is idle. */
  for (int frame = 0; frame < 130; ++frame) snes_runFrame(sn);
  Apu *apu = sn->apu;
  if (apu->inPorts[0] || apu->outPorts[0]) goto done;
  const uint8_t *packs = rom + 0x4f70a + 3 * (song - 1);
  for (int i = 0; i < 3; ++i) {
    if (!upload(apu, rom, packs[i])) goto done;
  }
  apu->inPorts[0] = song;
  /* Advance only the APU. One DSP pair arrives every 32 SPC cycles.
   * Bypass frame-based resampling and keep the driver's initial silence. */
  Dsp *dsp = apu->dsp;
  for (; written < frames; ++written) {
    uint16_t before = dsp->sampleOffset;
    for (int n = 0; n < 32 && dsp->sampleOffset == before; ++n)
      spc_runOpcode(apu->spc);
    if (dsp->sampleOffset == before) break;
    stereo[2 * written] = dsp->sampleOutL;
    stereo[2 * written + 1] = dsp->sampleOutR;
  }
done:
  snes_free(sn);
  return written;
}

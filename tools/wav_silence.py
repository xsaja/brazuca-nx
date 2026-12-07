# Diagnostic: share of silent 256-sample frames (all channels exactly zero) in a float32 WAV (audio_dump_output_s).
import sys
import numpy as np
raw = open(sys.argv[1], 'rb').read()
i = raw.find(b'data'); n = int.from_bytes(raw[i + 4:i + 8], 'little')
ch = int.from_bytes(raw[22:24], 'little')
d = np.frombuffer(raw[i + 8:i + 8 + n], dtype=np.float32).reshape(-1, ch)
F = 256; nf = len(d) // F
z = np.abs(d[:nf * F]).reshape(nf, F * ch).max(axis=1) == 0
per = z[:nf // 187 * 187].reshape(-1, 187).mean(axis=1) * 100
print('silent frames %d of %d (%.1f%%); per second %s' % (z.sum(), nf, 100 * z.mean(), np.round(per).astype(int).tolist()))

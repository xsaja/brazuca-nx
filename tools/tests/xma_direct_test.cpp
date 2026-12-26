// wc14-nx (2026-12-26): avpriv_xmaframes_decode_direct (sdk/thirdparty/FFmpeg/libavcodec/wmaprodec.c) against
// avcodec_send_packet + avcodec_receive_frame, on real XMA frames of a match (tools/wc14_xma_grab.py takes them from a PC run):
//  - one codec for each way: every sample's bits and every return equal;
//  - one codec that changes way at random: equal too (the two may be mixed);
//  - one frame in 23 damaged (bytes changed, cut short): equal, and the frames after it.
// Then the time of each way. Build and run: tools/tests/xma_direct_test.sh
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <random>
#include <vector>

extern "C" {
#include "libavcodec/avcodec.h"
#include "libavutil/channel_layout.h"
int avpriv_xmaframes_decode_direct(AVCodecContext* avctx, const uint8_t* data, int size, uint8_t** planes);
}

struct Group {
  uint32_t rate, channels;
  std::vector<std::vector<uint8_t>> frames;
};
struct Out {
  int ret;
  float pcm[2][512];
};

static AVCodecContext* Open(const Group& g) {
  const AVCodec* codec = avcodec_find_decoder(AV_CODEC_ID_XMAFRAMES);
  AVCodecContext* c = avcodec_alloc_context3(codec);
  c->sample_rate = int(g.rate);
  c->channels = int(g.channels);
  c->flags2 |= AV_CODEC_FLAG2_SKIP_MANUAL;
  if (avcodec_open2(c, codec, nullptr) < 0) std::abort();
  return c;
}
// As XmaContext does it: a packet with a buffer of its own that never holds the data.
static void Api(AVCodecContext* c, AVPacket* p, AVFrame* f, const std::vector<uint8_t>& d, uint32_t channels, Out& o) {
  p->data = const_cast<uint8_t*>(d.data());
  p->size = int(d.size()) - AV_INPUT_BUFFER_PADDING_SIZE;
  o.ret = avcodec_send_packet(c, p);
  if (o.ret >= 0) o.ret = avcodec_receive_frame(c, f);
  if (o.ret == 0) {
    for (uint32_t ch = 0; ch < channels; ++ch) std::memcpy(o.pcm[ch], f->data[ch], sizeof(o.pcm[ch]));
    o.ret = 1;
  } else if (o.ret == AVERROR(EAGAIN)) {
    o.ret = 0;
  }
  av_frame_unref(f);
}
static void Direct(AVCodecContext* c, const std::vector<uint8_t>& d, Out& o) {
  uint8_t* planes[2] = {reinterpret_cast<uint8_t*>(o.pcm[0]), reinterpret_cast<uint8_t*>(o.pcm[1])};
  o.ret = avpriv_xmaframes_decode_direct(c, d.data(), int(d.size()) - AV_INPUT_BUFFER_PADDING_SIZE, planes);
}

int main(int argc, char** argv) {
  av_log_set_level(AV_LOG_QUIET);
  std::vector<Group> groups;
  FILE* file = argc > 1 ? std::fopen(argv[1], "rb") : nullptr;
  if (!file) return std::printf("no frames file\n"), 2;
  char tag[4];
  while (std::fread(tag, 1, 4, file) == 4) {
    uint32_t h[3], n;
    if (std::memcmp(tag, "XGRP", 4) || std::fread(h, 4, 3, file) != 3) return 2;
    Group g{h[0], h[1], {}};
    for (uint32_t i = 0; i < h[2]; ++i) {
      if (std::fread(&n, 4, 1, file) != 1 || n > 8192) return 2;
      std::vector<uint8_t> d(n + AV_INPUT_BUFFER_PADDING_SIZE);
      if (std::fread(d.data(), 1, n, file) != n) return 2;
      g.frames.push_back(std::move(d));
    }
    groups.push_back(std::move(g));
  }
  std::fclose(file);
  AVPacket* p = av_packet_alloc();
  p->buf = av_buffer_alloc(128 * 1024);
  AVFrame* f = av_frame_alloc();
  static Out a, b, m;
  long bad = 0, all = 0, sound = 0, none = 0, errors = 0;
  for (int damaged = 0; damaged < 2; ++damaged) {
    std::mt19937 r(1234);
    for (const Group& g : groups) {
      AVCodecContext *ca = Open(g), *cb = Open(g), *cm = Open(g);
      const size_t bytes = 2048 * g.channels;
      for (std::vector<uint8_t> d : g.frames) {
        if (damaged && r() % 23 == 0) {
          const size_t n = d.size() - AV_INPUT_BUFFER_PADDING_SIZE;
          if (r() & 1) {
            for (int k = 0; k < 3; ++k) d[3 + r() % (n - 3)] ^= uint8_t(r() | 1);
          } else {
            d.resize(1 + r() % n + AV_INPUT_BUFFER_PADDING_SIZE);
          }
        }
        a = b = m = {};
        Api(ca, p, f, d, g.channels, a);
        Direct(cb, d, b);
        if (r() & 1) Direct(cm, d, m);
        else Api(cm, p, f, d, g.channels, m);
        ++all;
        if (a.ret == 1) {
          ++sound;
          for (size_t i = 0; i < 512; ++i) none += a.pcm[0][i] != 0.0f;
        } else {
          ++errors;
        }
        const bool same = a.ret == b.ret && a.ret == m.ret &&
                          (a.ret != 1 || (!std::memcmp(a.pcm, b.pcm, bytes) && !std::memcmp(a.pcm, m.pcm, bytes)));
        if (!same && bad++ < 5) std::printf("  differs: frame %ld, returns %d %d %d\n", all, a.ret, b.ret, m.ret);
      }
      avcodec_free_context(&ca), avcodec_free_context(&cb), avcodec_free_context(&cm);
    }
    std::printf("%s: %ld frames so far, %ld with sound, %ld refused, %ld different\n", damaged ? "damaged" : "as they are", all,
                sound, errors, bad);
  }
  double ns[2] = {1e30, 1e30};
  for (int turn = 0; turn < 8; ++turn) {
    long n = 0;
    double t = 0;
    for (const Group& g : groups) {
      AVCodecContext* c = Open(g);
      const auto t0 = std::chrono::steady_clock::now();
      for (const auto& d : g.frames) turn & 1 ? Direct(c, d, a) : Api(c, p, f, d, g.channels, a), ++n;
      t += std::chrono::duration<double, std::nano>(std::chrono::steady_clock::now() - t0).count();
      avcodec_free_context(&c);
    }
    ns[turn & 1] = std::min(ns[turn & 1], t / double(n));
  }
  std::printf("%.0f ns a frame by the calls, %.0f direct (%.2f), on this PC\n", ns[0], ns[1], ns[1] / ns[0]);
  std::printf(bad || !sound || !none ? "FAIL\n" : "OK\n");
  return bad || !sound || !none;
}

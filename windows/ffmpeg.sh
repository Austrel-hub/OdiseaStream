#!/usr/bin/env bash
# FFmpeg n8.1.3, sin bibliotecas externas de códecs.
set -euo pipefail
rev=1041abdc962f4cc4f394aa8de9dc5236c0c3b9e7
mkdir -p salida
curl -fLsS --retry 3 "https://codeload.github.com/FFmpeg/FFmpeg/tar.gz/$rev" -o salida/FFmpeg-n8.1.3.tar.gz
tar xzf salida/FFmpeg-n8.1.3.tar.gz
cd "FFmpeg-$rev"
./configure --arch=x86_64 --target-os=mingw32 --enable-cross-compile \
  --cross-prefix=x86_64-w64-mingw32- --cc=x86_64-w64-mingw32-gcc-posix \
  --disable-autodetect --disable-network --disable-debug --disable-doc \
  --disable-ffplay --disable-ffprobe \
  --disable-indevs --enable-indev=lavfi --disable-outdevs --disable-hwaccels \
  --disable-encoders --enable-encoder=mpeg2video,mpeg4,mp2,aac,pcm_s16le,wrapped_avframe,rawvideo \
  --disable-muxers --enable-muxer=mpegts,mpeg2video,mp2,mp4,null,rawvideo,wav,adts \
  --extra-cflags=-O2 --extra-ldflags="-static -static-libgcc"
make -j"$(nproc)" ffmpeg.exe > ../build.log 2>&1 || { tail -60 ../build.log; exit 1; }
x86_64-w64-mingw32-objdump -p ffmpeg.exe | grep 'DLL Name' > ../imports.txt
cat ../imports.txt
if grep -Ei 'libgcc|winpthread|libstdc' ../imports.txt; then exit 1; fi
cp ffmpeg.exe COPYING.LGPLv2.1 LICENSE.md ../salida/
cd ../salida
sha256sum * > checksums.txt

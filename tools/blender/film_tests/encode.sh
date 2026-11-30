#!/bin/bash
# encode.sh FRAMES_PATTERN OUT.mp4  -> H.264 crf 16, yuv420p, BT.709 tagged, 24 fps
set -e
ffmpeg -y -v error -framerate 24 -i "$1" -vf "scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p" \
  -c:v libx264 -preset slow -crf 16 -pix_fmt yuv420p -colorspace bt709 -color_primaries bt709 -color_trc bt709 \
  -color_range tv -movflags +faststart "$2"
ffprobe -v error -show_entries stream=width,height,nb_frames,color_space,color_primaries,color_transfer,pix_fmt -of csv=p=0 "$2"

#!/usr/bin/env bash
# The 2x2 comparison video: A the Omni clip, B keyframe + code motion, C code only, and the input keyframe.
#   compare.sh <omni clip.mp4> <b.mp4> <c.mp4> <keyframe.jpg> <font.ttf> <out.mp4>
set -euo pipefail
omni=$1 b=$2 c=$3 kf=$4 font=$5 out=$6
lbl() { echo "drawtext=fontfile='$font':text='$1':fontsize=20:fontcolor=white:box=1:boxcolor=black@0.6:boxborderw=8:x=12:y=h-th-14"; }
ffmpeg -y -loglevel error -t 6 -i "$omni" -t 6 -i "$b" -t 4 -stream_loop 1 -i "$c" -loop 1 -t 6 -i "$kf" -filter_complex "\
[0:v]fps=24,scale=640:360,setsar=1,$(lbl 'A  Gemini Omni clip')[a];\
[1:v]fps=24,scale=640:360,setsar=1,$(lbl 'B  Same keyframe, motion in code')[b];\
[2:v]fps=24,scale=640:360,setsar=1,trim=duration=6,$(lbl 'C  Code only, no model calls')[c];\
[3:v]fps=24,scale=640:360,setsar=1,$(lbl 'Input keyframe for A and B')[d];\
[a][b][c][d]xstack=inputs=4:layout=0_0|640_0|0_360|640_360[v]" -map "[v]" -t 6 -c:v libx264 -preset slow -crf 19 -pix_fmt yuv420p "$out"
echo "wrote $out"

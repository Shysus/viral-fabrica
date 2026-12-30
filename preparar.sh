#!/bin/bash
# Instala o que a fabrica usa. Pode ser colado em Setup script, no ambiente do Claude Code: ai' a instalacao fica guardada entre as sessoes.
set -e
V=https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1
P="kokoro-onnx==0.7.0 onnxruntime==1.32.0 opencv-python-headless==5.1.0.95 pillow==13.0.0 numpy==2.6.0 resvg-py==0.6.0 imageio-ffmpeg==0.8.2"
bibliotecas() {
  [ -x /opt/fabrica/bin/python ] && /opt/fabrica/bin/python -c 'import kokoro_onnx, cv2, resvg_py, imageio_ffmpeg' 2>/dev/null && return
  if command -v uv >/dev/null; then
    uv venv -q --clear --python 3.13 /opt/fabrica && uv pip install -q --python /opt/fabrica/bin/python $P
  else
    python3 -m venv /opt/fabrica && /opt/fabrica/bin/pip install -q $P
  fi
}
voz() { # nome, resumo esperado
  mkdir -p /opt/fabrica-vozes && cd /opt/fabrica-vozes
  echo "$2  $1" | sha256sum -c --status 2>/dev/null && return
  curl -fsSL --retry 4 -o "$1" "$V/$1" && echo "$2  $1" | sha256sum -c --status || { echo "O arquivo de voz $1 veio diferente do esperado."; exit 1; }
}
bibliotecas & a=$!
voz kokoro-v1.0.onnx beb0d1848dee9a49da392cc3df26958d46cfa35d321edf434f52949153f0df3a & b=$!
voz voices-v1.0.bin bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d & c=$!
wait $a && wait $b && wait $c
touch /opt/fabrica-vozes/pronto
echo "Fabrica pronta."

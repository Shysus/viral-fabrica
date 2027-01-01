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
tres() { # O Blender, so' quando aparece a primeira cena 3D.
  [ -f /opt/fabrica3d/pronto ] && return
  if command -v uv >/dev/null; then
    uv venv -q --clear --python 3.13 /opt/fabrica3d && uv pip install -q --python /opt/fabrica3d/bin/python bpy==5.3.1
  else
    python3.13 -m venv /opt/fabrica3d && /opt/fabrica3d/bin/pip install -q bpy==5.3.1
  fi
  if ! /opt/fabrica3d/bin/python -c 'import bpy' 2>/tmp/bpy.txt; then # Faltam bibliotecas de sistema em imagens enxutas.
    (apt-get update -qq && apt-get install -y -qq libxi6 libxxf86vm1 libxfixes3 libxrender1 libxkbcommon0 libsm6 libice6 libgl1 libegl1 libgomp1) >/dev/null 2>&1 || true
    /opt/fabrica3d/bin/python -c 'import bpy' || { cat /tmp/bpy.txt; exit 1; }
  fi
  touch /opt/fabrica3d/pronto
  echo "Blender pronto."
}
[ "$1" = 3d ] && { tres; exit; }
bibliotecas & a=$!
voz kokoro-v1.0.onnx beb0d1848dee9a49da392cc3df26958d46cfa35d321edf434f52949153f0df3a & b=$!
voz voices-v1.0.bin bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d & c=$!
wait $a && wait $b && wait $c
touch /opt/fabrica-vozes/pronto
echo "Fabrica pronta."

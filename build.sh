#!/bin/zsh
# 앱을 만든다. --install 을 붙이면 ~/Applications 에 설치한다.
set -e
cd ${0:A:h}
[ -f models/s3gen.safetensors ] || { echo "먼저 ./setup.sh 를 실행하세요."; exit 1; }
# 만든 사람의 폴더 경로가 앱에 남지 않게 한다
export RUSTFLAGS="--remap-path-prefix=$HOME=~"
(cd mac && cargo build --release --locked)
NAME="내 목소리 스튜디오"; VER=$(sed -n 's/^version = "\(.*\)"/\1/p' mac/Cargo.toml | head -1)
B=dist/"$NAME.app"; T=mac/target/icon; rm -rf "$B" $T; mkdir -p "$B/Contents/MacOS" "$B/Contents/Resources" $T/i.iconset
cp mac/target/release/voice-studio "$B/Contents/MacOS/"
.venv/bin/python mac/icon.py $T/icon.png
for s in 16 32 128 256 512; do
  sips -z $s $s $T/icon.png --out $T/i.iconset/icon_${s}x${s}.png >/dev/null
  sips -z $((s*2)) $((s*2)) $T/icon.png --out $T/i.iconset/icon_${s}x${s}@2x.png >/dev/null
done
iconutil -c icns $T/i.iconset -o "$B/Contents/Resources/icon.icns"
sed "s/@VERSION@/$VER/g" mac/Info.plist > "$B/Contents/Info.plist"
# 음성 엔진: 파이썬 + 라이브러리 + 변환 모델을 앱 안에 통째로 넣는다
E="$B/Contents/Resources/engine"; mkdir -p "$E"
cp -Rc "$(.venv/bin/python -c 'import sys;print(sys.base_prefix)')" "$E/python"
cp -Rc .venv/lib/python3.11/site-packages/ "$E/python/lib/python3.11/site-packages/"
rm -rf "$E"/python/lib/python3.11/{test,idlelib,tkinter} "$E"/python/lib/python3.11/site-packages/_virtualenv.*(N)
cp engine/{server.py,voice_core.py,index.html,dict.md} THIRD_PARTY_NOTICES.md "$E/"; cp -Rc models "$E/models"; chmod -R u+w "$E"
L="$E/python/lib/libpython3.11.dylib"; install_name_tool -id @rpath/libpython3.11.dylib "$L" 2>/dev/null; codesign --force -s - "$L" 2>/dev/null
LC_ALL=C sed -i "" "s#$HOME#~#g" "$E"/python/lib/python3.11/_sysconfigdata_*.py
find "$E" -name __pycache__ -type d -prune -exec rm -rf {} +
PYTHONDONTWRITEBYTECODE=1 "$E/python/bin/python3" -m compileall -q -j 0 -s "$E" -p engine --invalidation-mode unchecked-hash "$E" >/dev/null 2>&1 || true
codesign --force -s - "$B"
echo "만들어짐: $B"
if [ "$1" = "--install" ]; then
  mkdir -p ~/Applications; rm -rf ~/Applications/"$NAME.app"; cp -Rc "$B" ~/Applications/; echo "설치됨: ~/Applications/$NAME.app"
fi

#!/bin/zsh
# 다른 맥에 설치할 dmg를 dist/ 에 만든다. 먼저 ./build.sh
set -e
cd ${0:A:h}
VER=$(sed -n 's/^version = "\(.*\)"/\1/p' mac/Cargo.toml | head -1); D=dist/dmg
rm -rf $D; mkdir -p $D; cp -Rc dist/"내 목소리 스튜디오.app" $D/; ln -s /Applications $D/Applications; cp "mac/설치 안내.txt" $D/
hdiutil create -quiet -volname "내 목소리 스튜디오" -srcfolder $D -fs APFS -format ULFO -ov "dist/my-voice-studio-$VER.dmg"
rm -rf $D; (cd dist && shasum -a 256 "my-voice-studio-$VER.dmg" | tee "my-voice-studio-$VER.dmg.sha256")
